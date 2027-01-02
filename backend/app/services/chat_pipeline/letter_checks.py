"""Which documents a question is about and which warnings an answer gets: words not in any document, the topic
lookup, scam questions, the warnings about documents (moved from app/api/chat.py, issue #564)."""
import re
import logging
from app.db import models
from app.services.rag_service import rag_service
from app.services.document_checks import findings, ibans, sender_key
from app.services.locale_rules import ARITHMETIC, bounded, compiled, normalize_digits
from app.services import pasted_scam, scam_contacts
from app.services import picture_text
from app.services import source_quality, whole_question, judged_letter, cjk_question, list_question
from app.services import abbreviations, named_files, search_rank
from app.services import meant_letter, scam_alert, scam_premise
from app.services.without_documents import asked_without_documents
from typing import Optional
from app.services.chat_pipeline import short_words
from app.services.chat_pipeline.citations import (
    _citation_filename,
)

logger = logging.getLogger("app.api.chat")


# language_of and its word lists live in services/language_detect.py (2.7: the document search uses them too; it
# also names Arabic, Persian, Chinese, Japanese ... questions by their script)


# Nouns of the question that appear in no document: a small model otherwise answers "how much is my household
# insurance?" with the car insurance premium. Only capitalised words inside the question (German nouns, names) count;
# everyday words that every letter has are left out.
_GENERIC_NOUNS = {
    "dokument", "dokumente", "dokumenten", "brief", "briefe", "briefen", "schreiben", "unterlagen", "datei", "dateien",
    "termin", "termine", "terminen", "frist", "fristen", "betrag", "beträge", "beitrag", "beiträge", "kosten", "rechnung",
    "rechnungen", "woche", "wochen", "monat", "monate", "monaten", "jahres", "jahresende", "ende", "liste", "zahlung",
    "zahlungen", "geld", "euro", "betrug", "mahnung", "frage", "fragen", "hilfe", "worten", "sprache", "dank",
}


# Everyday words and the words letters use for the same thing: "Autoversicherung" is in no letter, but the car
# insurer writes "Kfz-Versicherung". Without these, the note "not in any document" made the model refuse.
_SYNONYMS = {
    "auto": ("kfz", "fahrzeug", "pkw", "wagen"), "kfz": ("auto", "fahrzeug", "pkw"),
    "handy": ("mobilfunk", "mobil", "smartphone"), "strom": ("energie", "stadtwerke", "abschlag"),
    "gas": ("energie", "stadtwerke", "abschlag"), "miete": ("miet", "mietvertrag", "kaltmiete", "warmmiete"),
    "nebenkosten": ("betriebskosten",), "betriebskosten": ("nebenkosten",), "kaution": ("mietsicherheit",),
    "gehalt": ("entgelt", "lohn", "netto", "brutto"), "lohn": ("entgelt", "gehalt"), "steuer": ("finanzamt", "steuerbescheid"),
    "arzt": ("praxis", "dr. med", "orthopäd"), "arbeitsamt": ("agentur für arbeit", "jobcenter"),
    "jobcenter": ("agentur für arbeit",), "versicherung": ("versicherungs",), "gebühren": ("entgelt", "kosten"),
    "gebühr": ("entgelt", "kosten"), "rundfunk": ("beitragsservice",), "gym": ("fitness",), "fitnessstudio": ("fitness",),
}


def _terms_missing(message: str, workspace_id: int, user_id: int, use_kb: bool) -> list:
    # capitalised words that do not start a sentence (German nouns and names)
    words = re.findall(r"(?<![.!?:]\s)(?<=[\s,(\"'])([A-ZÄÖÜ][\wäöüß-]{5,})", message or "")
    terms = [w for w in dict.fromkeys(words) if w.lower() not in _GENERIC_NOUNS][:4]
    if not terms:
        return []
    def plain(x):
        return x.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    try:
        from app.db.session import SessionLocal
        db = SessionLocal()
        try:
            names = [plain(n) for (n,) in db.query(models.Document.filename)
                     .filter(models.Document.workspace_id == workspace_id).all()]
        finally:
            db.close()
        cols = [rag_service.get_or_create_collection(workspace_id, user_id)]
        if use_kb:
            cols.append(rag_service.get_or_create_kb_collection(user_id))
        missing = []
        def in_documents(word):
            if any(plain(word) in n for n in names):
                return True  # in a file name ("Fitnessstudio_Kuendigung.pdf")
            for form in {word, word.lower(), word.capitalize()}:
                for col in cols:
                    if col.get(where_document={"$contains": form}, limit=1, include=[]).get("ids"):
                        return True
            return False

        def synonyms_found(part):
            return any(in_documents(x) or in_documents(x.capitalize()) for x in _SYNONYMS.get(part, ()))

        def compound_found(word):
            # German compounds: "Mietkaution" is found when "Miet…" and "…kaution" both are ("Miete", "Kaution"),
            # "Kündigungsfrist" via "Kündigung" + "Frist"; "Hausratversicherung" stays missing without "Hausrat"
            w = word.lower()
            for i in range(4, len(w) - 3):
                head, tail = w[:i], w[i:]
                tails = {tail, tail.rstrip("s")} | ({tail[:-2]} if tail.endswith("en") and len(tail) > 5 else set())
                head_found = in_documents(head) or in_documents(head.rstrip("s")) or synonyms_found(head)
                if head_found and any(len(x) >= 4 and (in_documents(x) or synonyms_found(x)) for x in tails):
                    return True
            return False

        for term in terms:
            parts = [p for p in term.split("-") if len(p) >= 4] or [term]
            if not (in_documents(term) or synonyms_found(term.lower())
                    or all(in_documents(p) or compound_found(p) for p in parts)):
                missing.append(term)
        return missing
    except Exception as e:
        logger.warning(f"term check skipped: {e}")
        return []


def _topic_lookup(workspace_id: int, user_id: int, use_kb: bool):
    """present(word) for source_quality.absent_topic: is the word (its first letters, in each spelling of
    source_quality.search_forms) in a file name or in the text of any document of the workspace, and of the knowledge
    base when it is on? When the index cannot be read, every word counts as found (no notice)."""
    from app.db.session import SessionLocal
    seen = {}
    state = {}

    def setup():
        db = SessionLocal()
        try:
            state["names"] = [source_quality._normal(n) for (n,) in db.query(models.Document.filename)
                              .filter(models.Document.workspace_id == workspace_id).all()]
        finally:
            db.close()
        cols = [rag_service.get_or_create_collection(workspace_id, user_id)]
        if use_kb:
            cols.append(rag_service.get_or_create_kb_collection(user_id))
        state["cols"] = cols

    def present(word: str) -> bool:
        if word in seen:
            return seen[word]
        try:
            if not state:
                setup()
            key, forms = source_quality.topic_key(word), source_quality.search_forms(word)
            found = (not forms or any(key in n for n in state["names"])
                     or any(col.get(where_document={"$contains": f}, limit=1, include=[]).get("ids")
                            for f in forms for col in state["cols"]))
        except Exception as e:
            logger.warning(f"topic lookup skipped: {e}")
            found = True
        seen[word] = bool(found)
        return seen[word]
    return present


# told to the model when no passage answers the question well (source_quality.py); the app shows its own notice
NO_GOOD_SOURCE_NOTE = (
    "\nNO GOOD SOURCE (checked by StarkLLM): no passage of the user's documents answers this question well, so none is "
    "given. If the question is about the user's own documents, letters or data, say plainly in one or two sentences, in "
    "your own words, that you did not find the answer in the documents; do not guess and do not invent names, numbers "
    "or dates. If it is a general question, answer it from general knowledge and say that this is not from the "
    "documents. Do not mention or quote this check.\n")


# words that are generic for the "not in any document" check but do name a letter ("Ist die Mahnung echt?"): they
# point at a document only when the question names no particular sender or subject of another one
_NAMES_A_LETTER = {
    "mahnung", "rechnung", "rechnungen", "betrug", "zahlung", "beitrag", "brief", "briefe", "schreiben", "bescheid",
    "letter", "letters", "notice", "reminder", "invoice", "invoices", "statement", "scam", "fraud",
    "lettre", "lettres", "facture", "factures", "courrier", "relance", "rappel", "arnaque", "escroquerie",
    "carta", "cartas", "factura", "facturas", "aviso", "recibo", "recordatorio", "notificación", "estafa", "fraude",
    "lettera", "lettere", "avviso", "fattura", "fatture", "bolletta", "bollette", "sollecito", "truffa",
    "mektup", "mektubu", "fatura", "faturası", "faturam", "bildirim", "ihtarname", "hatırlatma", "dolandırıcılık", "sahte",
}

# Words of a question that name nothing in particular: function and question words, "amount", "year", "pay", "summarise",
# "genuine". The red warning box above an answer about the rent (scenario round §49, fr/it/tr) came from such words:
# "notre", "avant", "della", "quest'anno", "kadar" are in the fake letter too.
_QUESTION_FILLER = {
    # German
    "meine", "meinen", "meiner", "meinem", "unser", "unsere", "unseren", "unserer", "unserem", "haben", "hatte",
    "bekommen", "können", "sollte", "sollen", "müssen", "welche", "welcher", "welches", "diese", "dieser", "dieses",
    "einen", "einer", "eines", "einem", "wegen", "bitte", "wieviel", "warum", "wofür", "woher", "dürfen", "schon",
    "immer", "jetzt", "heute", "nicht", "bisher", "genau", "wirklich", "etwas", "alles", "allen", "ihnen", "ihrer",
    "ihren", "zusammen", "fasse", "zusammenfassen", "erkläre", "erklären", "steht", "stehen", "nächste", "nächsten",
    "zahlen", "bezahlen", "betrag", "jahres", "jahre", "monat", "monate", "gefälscht", "spätestens",
    # English
    "about", "which", "where", "there", "their", "these", "those", "would", "could", "should", "latest", "earliest",
    "summarise", "summarize", "explain", "please", "still", "really", "genuine", "authentic", "against", "since",
    "after", "before", "until", "every", "other", "first", "between", "within", "amount", "total", "price", "costs",
    "year", "years", "month", "months", "today", "letters", "documents", "document", "according",
    # French
    "notre", "votre", "nôtre", "nous", "quand", "combien", "quelle", "quelles", "quels", "avant", "après", "depuis",
    "partir", "cette", "celle", "celui", "comment", "pourquoi", "doit", "devons", "devez", "faire", "viennent",
    "vient", "encore", "toujours", "entre", "jusqu", "résume", "résumez", "résumer", "explique", "expliquez", "pouvons",
    "sommes", "avons", "avez", "leurs", "montant", "année", "années", "payer", "authentique", "vraie", "est-elle",
    "est-ce", "demande", "selon", "prochaine", "prochain",
    # Spanish
    "cuándo", "cuando", "cuánto", "cuanto", "cuánta", "cuántas", "cuántos", "nuestro", "nuestra", "nuestros",
    "nuestras", "tengo", "tiene", "tenemos", "puedo", "puede", "podemos", "hasta", "desde", "antes", "después",
    "sobre", "entre", "quién", "dónde", "donde", "porque", "resume", "resumir", "explica", "debemos", "pagar",
    "todavía", "mucho", "estas", "estos", "cuáles", "importe", "auténtica", "auténtico", "verdadera", "según",
    "próxima", "próximo", "próximas", "próximos",
    # Italian
    "quando", "quanto", "quanta", "quanti", "quante", "nostro", "nostra", "nostri", "nostre", "posso", "possiamo",
    "dobbiamo", "della", "delle", "dello", "degli", "dalla", "dalle", "nella", "nelle", "negli", "sulla", "sulle",
    "quest", "questo", "questa", "questi", "queste", "quella", "quello", "rispetto", "prima", "dopo", "entro",
    "perché", "riassumi", "riassumere", "spiega", "ancora", "sempre", "tutte", "tutti", "costa", "anche", "molto",
    "importo", "pagare", "autentica", "autentico", "tardi", "secondo", "prossima", "prossimo",
    # Turkish
    "kadar", "nedir", "neden", "nasıl", "hangi", "hangisi", "benim", "bizim", "sizin", "zaman", "itibaren", "gelen",
    "olarak", "yapılmış", "gerekiyor", "gerekir", "özetle", "açıkla", "toplam", "tutar", "tutarı", "güncel", "şimdi",
    "bugün", "sonra", "önce", "arasında", "içinde", "gerçek", "ödemem", "ödeme", "ödemeli", "geçerli", "artıyor",
    "sonraki",
}
# a question whether a letter is genuine: about the document the search found first, however it is worded
_AUTHENTICITY = {
    "echt", "gefälscht", "betrug", "genuine", "real", "fake", "authentic", "scam", "fraud", "authentique", "vraie",
    "fausse", "arnaque", "auténtica", "auténtico", "verdadera", "falsa", "estafa", "autentica", "autentico", "vera",
    "truffa", "gerçek", "sahte", "dolandırıcılık",
}
# "Which of these letters is a scam?", "\u0623\u064a \u0631\u0633\u0627\u0644\u0629 \u0627\u062d\u062a\u064a\u0627\u0644\u064a\u0629\u061f", "\u54ea\u5c01\u4fe1\u662f\u8bc8\u9a97\uff1f": a question about scams among the letters, in any language
# of locale_rules (rule "scam_question")
SCAM_QUESTION = compiled("scam_question")


def is_scam_question(message: str) -> bool:
    # also "Is the email about my failed payment genuine?" (#617)
    return bool(SCAM_QUESTION.search(message or "")) or scam_premise.asks_genuine(message)


def _judged_letter_only(ws_results, message: str, workspace_id: int, user_id: int) -> list:
    """"Is <one letter> genuine or a scam?": that letter's passages alone (services/judged_letter.py). Only for a
    question with a word like "scam": one that only asks whether a letter is genuine (#617, scam_premise.asks_genuine)
    keeps every passage in the search's order. MSI, #624 (15 Dec 2026, qwen3.8:27b, everyday-v1.1 Q21 "Is the email
    about my failed payment genuine?"): reading the mail alone left the telecom terms out of the sources (9 of 30
    instead of 30 of 30 on main), and with them the domain rule that tells the real address from the mail's."""
    if not SCAM_QUESTION.search(message or "") or pasted_scam.pasted(message):
        return ws_results
    return judged_letter.only(ws_results, message, lambda: _document_heads(ws_results, workspace_id, user_id),
                              _is_about, _citation_filename)


# acronyms a question may contain that name no letter in particular
_COMMON_ACRONYMS = {"iban", "bic", "eur", "usd", "gbp", "try", "pdf", "png", "jpg", "kdv", "iva", "tva", "vat", "mwst"}
_WORD = r"[^\W\d_]"


def _lower(text: str) -> str:
    return (text or "").replace("İ", "i").lower()


def _question_words(message: str):
    """(words, acronyms) of the question that may name a document: words of five letters or more, and short names in
    capitals ("TARI", "BCE", "SGK"), which are matched as whole words."""
    words = [w for w in re.findall(rf"{_WORD}{{5,}}", _lower(message)) if w not in _QUESTION_FILLER]
    acronyms = [w.lower() for w in re.findall(r"(?<!\w)[A-ZÄÖÜÇĞİŞ]{3,4}(?!\w)", message or "")
                if w.lower() not in _COMMON_ACRONYMS]
    return list(dict.fromkeys(words)), list(dict.fromkeys(acronyms))


_CJK_LETTERS = re.compile(r"[぀-ヿ㐀-鿿가-힯]")


def _common_word(word: str) -> bool:
    """A word every letter may use (source_quality.GENERIC_TOPIC_WORDS: "account", "payment", "pay" in Persian): it
    names no letter. "What interest rate does my savings account pay?" is not about the fake tax notice that says "your
    bank accounts will be frozen" (2.8.0-p4 un-en-04), nor is a question about paying the electricity bill about the
    forged collection notice (ctl-fa-01). Words in CJK scripts are not judged."""
    return not _CJK_LETTERS.search(word) and not source_quality.topic_words(word)


# German compounds whose last part names a kind of letter: "Steuerbescheid" is the "Bescheid ... Einkommensteuer" of
# the tax office, which holds neither the whole word nor its first seven letters (Topol, 2.9.0, D63: "Ist der
# Steuerbescheid echt oder Betrug?" named no letter, so the scam warning of the flagged refund mail stayed and the answer
# judged the mail). German only, by this fixed list; other languages are matched as before.
_LETTER_KIND_ENDINGS = ("bescheid", "abrechnung", "rechnung", "mahnung", "schreiben", "brief")


def _compound_in(word: str, head: str) -> bool:
    """A German compound ending in a kind of letter: its last part is in the document and its first part (or a word
    letters use for it, _SYNONYMS) starts a word there. "steuerbescheid": "Bescheid" and "Einkommensteuer" do not
    count for the first part (not at a word start), "Steuernummer" or "Finanzamt" do."""
    tail = next((e for e in _LETTER_KIND_ENDINGS if word.endswith(e)), None)
    front = word[:-len(tail)] if tail else ""
    if len(front) < 3 or not re.fullmatch(r"[a-zäöüß]+", word) or tail not in head:
        return False
    return any(re.search(rf"(?<!{_WORD})" + re.escape(f[:7]), head) for f in (front,) + _SYNONYMS.get(front, ()))


def _matched(message: str, file: str, text: str, generic: bool, whole: bool = False) -> set:
    """The words of the question found in the document's file name and its beginning (sender, subject), or in all of
    its text when whole. generic: only the words that name a kind of letter ("Mahnung"); else only the others."""
    head = (file or "") + " " + ((text or "") if whole else (text or "")[:600])
    head = _lower(head).replace("_", " ").replace("-", " ")
    words, acronyms = _question_words(message)
    found = set()
    for word in words:
        if (word in _NAMES_A_LETTER) != generic:
            continue
        if word in _GENERIC_NOUNS and word not in _NAMES_A_LETTER:
            continue
        if not generic and _common_word(word):
            continue
        # from the start of a word: "inkassobüro" ~ "Inkasso", "zollgebühr" ~ "Zollgebühr", but not "kündigung" in
        # "Pfändungsankündigung"
        if re.search(rf"(?<!{_WORD})" + re.escape(word[:7]), head) or (not generic and _compound_in(word, head)):
            found.add(word)
    if not generic:
        found |= {a for a in acronyms if re.search(rf"(?<!{_WORD}){re.escape(a)}(?!{_WORD})", head)}
        found |= {w for w in short_words.words(message) if short_words.in_text(w, head)}  # Persian/Arabic "gas" (D64)
        # a short name and its full name: "HMRC" in the question, "HM Revenue and Customs" in the letter (D66)
        raw = (text or "") if whole else (text or "")[:600]
        found |= {g[0].lower() for g in abbreviations.groups(message) if abbreviations.in_text(g, raw, file or "")}
    return found


def _title(text: str) -> str:
    """The first two lines of a document: normally its sender."""
    return "\n".join([line for line in (text or "").splitlines() if line.strip()][:2])


def _about_words(message: str, file: str, text: str, generic: bool) -> bool:
    return bool(_matched(message, file, text, generic))


def _is_about(message: str, file: str, text: str, others=()) -> bool:
    """Does the question refer to this document? Its sender, subject or file name shares a word with the question
    ("Finanzamt", "Inkasso", "Paket", "gewonnen"). A word that only names a kind of letter ("Mahnung") counts only
    when the question names no particular sender among the other documents: "Die Stadtwerke haben mir eine Mahnung
    geschickt" is about the Stadtwerke, not about the tax office's reminder. A document that shares fewer of the
    question's words than another one, and no word of its own, is not the one meant."""
    mine = _matched(message, file, text, generic=False)
    if mine:
        titled = _matched(message, file, _title(text), generic=False) & mine
        for f, t in others:
            if f == file:
                continue
            theirs = _matched(message, f, t, generic=False)
            if mine < theirs:
                return False
            # the same words, but in the other document's name or sender and not in this one's: "my insurance" is
            # the insurer's renewal ("Harbourline Insurance"), not the fake tax letter that mentions "National
            # Insurance" further down
            if mine <= theirs and not titled and _matched(message, f, _title(t), generic=False) & mine:
                return False
        return True
    if not _about_words(message, file, text, generic=True):
        return False
    return not any(_about_words(message, f, t, generic=False) for f, t in others if f != file)


def _vague(message: str) -> bool:
    """A short question that names nothing in particular ("Was soll ich tun?", "Ist das echt?", "Is this letter
    genuine?"): it is about the document the search found first. A longer one without names ("E quanto costa in più
    rispetto a quest'anno?") follows an earlier question and is not about the first match.
    A Chinese or Japanese question whether a letter is genuine is about the first match too (cjk_question)."""
    if cjk_question.asks_genuine(message):
        return True
    words, acronyms = _question_words(message)
    if acronyms or not all(w in _NAMES_A_LETTER or w in _GENERIC_NOUNS for w in words):
        return False
    tokens = re.findall(rf"{_WORD}+", _lower(message))
    return len(tokens) <= 6 or any(t in _AUTHENTICITY for t in tokens)


# a number, an operator (a sign or a word of the ten languages) and a number: "751,000 + 1", "12 mal 7", "\u06f7\u06f5\u06f1 \u0628\u0647 \u0627\u0636\u0627\u0641\u0647 \u06f1"
_SUM = re.compile(r"\d[\d.,\u066b\u066c\u060c\u00a0\u202f ]*?\s*(?:[+*\u00d7\u00f7=^]|\s[-/]\s|" + bounded(ARITHMETIC) + r")\s*[-(]?\d",
                  re.IGNORECASE)


def _calculation(message: str) -> bool:
    """A sum to work out that names no letter ("What is 751,000 + 1?", Persian, R1 of #438). It is about no document,
    also when the search brought one or a number of it: no warning of a document comes with the answer."""
    text = normalize_digits(message or "")
    return bool(_SUM.search(text)) and not source_quality.names_documents(text)


def _numbers(text: str) -> set:
    """Amounts and case numbers as digits ("1 248,60" -> "124860"); a year is in nearly every letter and is left out."""
    out = set()
    for n in re.findall(r"\d[\d.,\u00a0\u202f ]*\d", text or ""):
        digits = re.sub(r"\D", "", n)
        if len(digits) >= 3 and not (len(digits) == 4 and 1900 <= int(digits) <= 2100):
            out.add(digits)
    return out


def _mentions(message: str, file: str, text: str) -> bool:
    """The question shares a number (an amount, a case number) or a word of its subject with anything in the document.
    A word every letter may use ("account", "payment") is not the subject: "What interest rate does my savings account
    pay?" is not about the fake tax notice that says "your bank accounts will be frozen" (2.8.0-p3, un-en-04). A
    question without subject words (CJK, only common words) keeps every shared word."""
    if _numbers(message) & _numbers(text):
        return True
    shared = _matched(message, file, text, generic=False, whole=True)
    topic = {source_quality.topic_key(w) for w in source_quality.topic_words(message) + short_words.words(message)}
    if not topic:
        return bool(shared)
    return any(source_quality.topic_key(w) in topic for w in shared)


def _starts_document(meta: dict) -> bool:
    """Is this passage the beginning of its document (first page, first chunk)? A passage without the place it was
    taken from (old index, a whole letter) counts as the beginning."""
    meta = meta or {}
    return meta.get("chunk") in (None, 1) and meta.get("page") in (None, 0)


def _document_heads(results, workspace_id: int, user_id: int, kb_results=()) -> dict:
    """{file: its beginning} for _is_about, which reads a document's sender and subject in its first lines. A passage
    from the middle of a letter does not start with them: the second chunk of the OCR text of the fake tax notice (a
    photo, 2.8.0-p4 un-en-04) begins with "...your bank accounts will be frozen", and "What interest rate does my
    savings account pay?" counted as a question about it. The beginning is the retrieved passage that starts the
    document, else the document's first passage in the search index, else nothing (the file name still counts)."""
    heads, missing = {}, {}
    kb_ids = {id(r) for r in (kb_results or [])}
    for r in results:
        meta = r.get("metadata") or {}
        file = _citation_filename(meta)
        if _starts_document(meta):
            heads.setdefault(file, r.get("content") or "")
        elif id(r) not in kb_ids and meta.get("source"):
            missing.setdefault(file, meta["source"])
    missing = {f: src for f, src in missing.items() if f not in heads}
    if missing:
        try:
            col = rag_service.get_or_create_collection(workspace_id, user_id)
            for file, source in missing.items():
                got = col.get(where={"$and": [{"source": source}, {"chunk": 1}]}, include=["documents", "metadatas"],
                              limit=20)
                first = [(m or {}, t) for t, m in zip(got.get("documents") or [], got.get("metadatas") or [])
                         if _starts_document(m or {})]
                if first:
                    heads[file] = first[0][1] or ""
        except Exception as e:  # the file name alone is then the document's beginning
            logger.warning(f"document beginnings skipped: {e}")
    return heads


def _about_all(message: str, ranked, texts, about) -> bool:
    """A summary of all the documents, or a question which documents there are ("Which documents do I have?",
    list_question.py), is about every one of them, not about the best match of the search."""
    if list_question.asks_for_list(message):
        return True
    return (whole_question.is_summary_question(message) and not named_files.named(message, set(ranked))
            and (whole_question.names_several(message) or not any(about(f) for f in texts)))


def _document_warnings(ws_results, kb_results, workspace_id: int, user_id: int, message: str = "",
                       web_answered: bool = False, listed=(), flagged=(), removal: Optional[list] = None,
                       unasked: Optional[list] = None) -> list:
    """Rule-based warnings about the retrieved passages (see document_checks). When a passage asks for payment to an
    account, the other letters of the same sender in the workspace are looked up too, so a fake letter is compared
    with the real ones even if those were not retrieved for this question. listed: files the answer is given as a
    whole besides the passages (the letters of the payment overview); a warning about one of them is kept.
    flagged: the letters with the inbox's scam badge as passages {"file", "text"}, for a question about scams
    (is_scam_question): their warning is kept unless the question names another letter and not them. removal: a list
    that gets the scam findings of the passages that are no warning of this answer (their contacts are still taken
    out of it, scam_contacts.for_answer)."""
    if asked_without_documents(message):
        return []  # "answer without my documents": no document is a source, none gets a warning (R1 of #438)
    calculation = _calculation(message)
    flagged = [p for p in (flagged or []) if p.get("file")]
    flagged_files = {p["file"] for p in flagged}
    passages, described = [], []
    for r in list(ws_results or []) + list(kb_results or []):
        meta = r.get("metadata") or {}
        # what a vision model wrote about a picture is checked apart: its account numbers are compared with nothing
        (described if picture_text.read_by_model(meta, r.get("id")) else passages).append(
            {"file": _citation_filename(meta), "text": r.get("content") or "",
             # an account number the reader of a scan got wrong, recorded at import (rag_service._add_picture_text)
             "unreadable": [x for x in str(meta.get("unreadable_accounts") or "").split(" | ") if x]})
    # a flagged letter is checked in full, not only in the passage the search may have brought of it
    passages = [p for p in passages if p["file"] not in flagged_files] + [dict(p) for p in flagged if not p.get("read_by_model")]
    described += [dict(p) for p in flagged if p.get("read_by_model")]
    try:
        senders = {(p["text"].strip().splitlines() or [""])[0][:60] for p in passages if ibans(p["text"])}
        if senders:
            col = rag_service.get_or_create_collection(workspace_id, user_id)
            for first_line in senders:
                phrase = " ".join(first_line.split()[:2])
                if len(phrase) < 6:
                    continue
                got = col.get(where_document={"$contains": phrase}, include=["documents", "metadatas"], limit=30)
                for text, meta in zip(got.get("documents") or [], got.get("metadatas") or []):
                    if sender_key(text) == sender_key(first_line) and not picture_text.read_by_model(meta):
                        passages.append({"file": _citation_filename(meta or {}), "text": text})
    except Exception as e:  # a warning that cannot be computed must never block the answer
        logger.warning(f"document checks skipped: {e}")
    found = findings(passages)
    known = {(f["kind"], f.get("file")) for f in found}
    found += [{**f, "read_by_model": True} for f in findings(described)
              if "file" in f and (f["kind"], f["file"]) not in known]
    passages = passages + described
    # Only documents the question is about get a warning: retrieval always brings a few passages, and a red box for a
    # fake letter that merely came along with a question about the rent contract made every answer look alarming.
    # The best match counts as relevant; others when the question names their sender, subject or file.
    texts = {}
    for p in passages:
        texts[p["file"]] = texts.get(p["file"], "") + "\n" + p["text"]
    ranked = [_citation_filename(r.get("metadata") or {}) for r in search_rank.best_first(ws_results) + list(kb_results or [])]
    top = ranked[:1]
    retrieved = set(ranked) | flagged_files  # documents found only to compare bank accounts are not sources of the answer

    # what _is_about reads of each document: its beginning, not the middle passage the search happened to bring
    all_results = list(ws_results or []) + list(kb_results or [])
    searched = {_citation_filename(r.get("metadata") or {}) for r in all_results}
    heads = {f: ("" if f in searched else t) for f, t in texts.items()}  # letters of the sender compared: as found
    heads.update(_document_heads(all_results, workspace_id, user_id, kb_results))
    for p in sorted(flagged, key=lambda p: not p.get("read_by_model")):
        heads[p["file"]] = p["text"]  # a flagged letter is given whole (its own text over what a model wrote of it)
    others = list(heads.items())

    meant_scams = _meant_scams(message, {f: t for f, t in heads.items() if f in retrieved}, found)

    def about(file):
        return file in meant_scams or _is_about(message, file, heads.get(file, ""), others)

    # A summary of all the documents is about every one of them. MSI, 2.8.1-beta.3 (13 Dec 2026, es Q1 "Resume
    # brevemente los tres documentos."): the parcel SMS was summed up as a fee of 1,50 EUR, never called suspicious,
    # because no warning about it reached the prompt.
    # A summary of one letter ("Riassumi l'avviso TARI.") is about that letter alone.
    whole = _about_all(message, ranked, texts, about)

    def relevant(file, listing=True):
        text = texts.get(file, "")
        if (listing and file in listed) or about(file) or whole:
            return True
        if calculation:
            return False  # "751,000 + 1": a sum, whatever the search brought (R1 of #438)
        if cjk_question.names_other(message, file, heads.get(file, ""), others):
            return False  # "学校的通知……是诈骗吧？": about the school letter, not the scams the inbox marks (zh/ja Q13)
        if file in flagged_files:
            # "Which letters are scams?": the letters the inbox marks, unless the question names another letter
            return not any(about(f) for f, _ in others if f not in flagged_files)
        # with web results, the best document match of a web question (VAT rate, weather) is no reason for a warning
        if file not in top or web_answered:
            return False
        # The best match counts for a question that names nothing in particular ("Was soll ich tun?", "Ist das
        # echt?") or shares a word or an amount with it. A fake letter that the search put first for "De combien
        # augmente notre loyer ?" is not (scenario round §49: the red box sat above 10 unrelated answers).
        if any(about(f) for f, _ in others if f != file):
            return False
        # the only document found is the one the answer is built from, unless the question's subject is not in it at
        # all: "What interest rate does my savings account pay?" in a workspace whose only match was the fake tax
        # notice began with the scam warning (2.8.0-p3, un-en-04). absent_topic leaves a question in another
        # language than the letter to the rule above.
        # A question that is not about the user's letters at all ("Wie spät ist es in Tokio?", a sum, a question in
        # another language than the letter) is not answered from it either (R1 of #438): no "my", no letter, no bill.
        only = (len(retrieved) == 1 and source_quality.about_documents(message, False)
                and not source_quality.absent_topic(message, [{"content": text}]))
        return only or _vague(message) or _mentions(message, file, text)

    # the question describes the demand itself ("The National Tax Office wants 1,486 pounds in gift cards", 2.8 un-en-10):
    # a retrieved letter that demands payment by vouchers is the one it is about, also when the genuine letter of the
    # same office came first and shares the question's words
    demand_asked = any(f.get("kind") == "scam_signs" for f in found) and scam_alert.asked_in_question(message)
    out = []
    for f in found:
        files = [f["file"]] if "file" in f else [x for a in f.get("accounts", []) for x in a.get("files", [])]
        if "file" in f:
            # a scam or a manipulated letter: also when it is the best match for a vague question
            demanded = (demand_asked and f.get("kind") == "scam_signs" and "voucher_payment" in (f.get("signs") or ())
                        and any(x in retrieved for x in files))
            keep = demanded or any(x in retrieved and relevant(x) for x in files)
            if keep and not demanded and not any(x in retrieved and relevant(x, listing=False) for x in files):
                # Only in the payment overview: "When is the bill due?" lists every letter, the scam SMS too (kit 2.8.1,
                # Topol, ja Q3). Its warning waits for the answer and is kept when the answer uses that letter
                # (_sources_used, "waiting_warnings").
                f = {**f, "listed_only": True}
        else:
            # two accounts of one sender: only when the question is about that sender (a genuine tax notice that is
            # merely the best match for a question about medicine gives no warning)
            keep = any(about(x) for x in files)
        if keep:
            out.append(f)
    if pasted_scam.pasted(message):
        # the question carries its own message ("Ist diese SMS ein Betrug?" and the SMS): a document is what it is about
        # only when the question names its file or the document holds a link, number or address of that message
        # (Topol, 2.8.1-beta.2: the workspace's scam SMS got the red box above the answer about a pasted DHL notice)
        asked = set(scam_contacts.contacts(message))

        def meant(x):
            return bool(x) and (x.lower() in message.lower() or bool(asked & set(scam_contacts.contacts(texts.get(x, "")))))
        out = [f for f in out if any(meant(x) for x in ([f["file"]] if "file" in f
                                                        else [y for a in f.get("accounts", []) for y in a.get("files", [])]))]
    # The links and phone numbers of a scam are taken out of EVERY answer, whatever the question (scam_contacts.py).
    # MSI, 2.8.1-beta.3 (13 Dec 2026, fr and it Q1, a summary of all documents): the answer gave the SMS's
    # "http://transporteur-reexpedition-fr.top/track", because the scam SMS was not what the question was about, so its
    # finding was dropped above and its contacts never reached the removal. A finding left out here
    # gets no box and no prompt note, but goes to `removal`, the findings whose contacts the answer may not give.
    if removal is not None:
        removal += [f for f in found if f.get("kind") == "scam_signs" and f.get("contacts")
                    and not any(g.get("kind") == "scam_signs" and g.get("file") == f.get("file") for g in out)]
    if unasked is not None:  # retrieved scams that are no warning of this question: they wait for the answer
        unasked += _unasked_scams(found, out, retrieved)
    return out


def _meant_scams(message: str, heads: dict, found: list) -> list:
    """The scam letter that "Is the email about my failed payment genuine?" or "... that's my bill, right?" means,
    whatever the search ranked first (meant_letter.py, #667), as a list of one; its finding is marked "meant"."""
    if not (scam_premise.asks_genuine(message) or scam_premise.leading(message)):
        return []
    files = meant_letter.among(message, heads, [f["file"] for f in found if f.get("kind") == "scam_signs"])
    for f in found:
        if f.get("kind") == "scam_signs" and f.get("file") in files:
            f["meant"] = True
    return files


def _unasked_scams(found: list, out: list, retrieved: set) -> list:
    """The scams that were retrieved but are no warning of this question. They wait for the answer like a letter only
    listed in the payment overview: the box comes when the answer uses that letter (_sources_used). MSI, 2.8.1-beta.4
    (13 Dec 2026, ja Q08 "How many days until the energy debit?"): the answer said that a transfer to the fake
    reminder's account "may take priority", and no warning came with it."""
    warned = {g.get("file") for g in out if g.get("kind") == "scam_signs"}
    return [{k: v for k, v in f.items() if k != "listed_only"} for f in found
            if f.get("kind") == "scam_signs" and f.get("file") in retrieved and f.get("file") not in warned]


def _with_unasked(waiting: list, unasked: list) -> list:
    """The waiting warnings with the retrieved scams the question is not about (_unasked_scams), each file once."""
    files = {w.get("file") for w in waiting}
    return waiting + [w for w in unasked if w.get("file") not in files]


def _waiting(warnings: list):
    """(the warnings of the answer, those that wait for it). A warning about a letter that is only in the payment
    overview (the question is not about it) gets neither the box, the line in front of the answer nor the safety notes
    of the prompt (the overview marks a scam itself); it is shown when the answer uses that letter (_sources_used). The
    removal of a scam's phone numbers and links from the answer still knows of it."""
    return ([w for w in warnings if not w.get("listed_only")],
            [{k: v for k, v in w.items() if k != "listed_only"} for w in warnings if w.get("listed_only")])
