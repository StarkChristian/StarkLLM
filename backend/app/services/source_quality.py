"""An honest "no good source" (StarkLLM 2.7, option 5).

When no retrieved passage answers the question well, the answer must not guess from whatever came back. This module
decides that from the retrieval itself, without asking a model. Two signals:

* the score: with the multilingual reranker installed (reranker.py) the best reranker score of the passages that go to
  the answer; without it the best cosine similarity between the question and those passages;
* shared words: whether any content word of the question (5+ letters, no stop word; compared by its first five
  letters, so "Urlaubstage" meets "Resturlaub", "tetkikinden" meets "tetkikten") appears in the first three passages.
  In Japanese and Chinese a word is a pair of kanji or katakana (search_words.py).

Weak is: a reranker score under RERANK_WEAK, or under RERANK_WEAK_NO_WORDS when no word is shared; without the reranker,
a similarity under VECTOR_WEAK_NO_WORDS when no word is shared.

The thresholds come from the labelled eval in eval/retrieval (48 questions with an answer and 12 without, in de, en,
fr, es, it, tr) and are set so that no answerable question of the eval is flagged: a wrong "no good source" hides a
correct answer, so the check fires only on clearly weak retrieval. That is also its limit, written down in
eval/retrieval/README.md: on the eval it catches 2 of the 12 unanswerable questions with the reranker and none without
it. A question next to a real document (household insurance when only a car insurance exists) scores like an
answerable one and is left to the model's own refusal rule and the term check of chat.py.

2.8, a third signal: the subject of the question (absent_topic). The evaluation of 2.8.0-p1 (40 questions the
documents cannot answer, no reranker) got the notice 0 times: a question about a thing no letter names ("How much is my
monthly subsidy?", in Persian) shared the generic word "monthly" with a rent letter, and the model gave the new rent as
the subsidy. The topic words of a question (its content words without the words every bill and question has: amount,
monthly, pay, letter ...) are looked up in the passages and in every document of the workspace; when none of them is
anywhere, no passage is about the question. Only for a question in the language of its passages.

The chat shows the notice only for a question that is about the user's documents: the strict document mode, or a
question with a possessive or document word ("my", "mein", "ma facture", "faturam" ...). "What is the capital of
France?" in a workspace with letters is answered normally.
"""
import re
from typing import Callable, Dict, Iterable, List, Optional

RERANK_WEAK = 0.30            # lowest best score of an answerable eval question: 0.325
RERANK_WEAK_NO_WORDS = 0.36   # ... of one that shares no word with its passages: 0.379
VECTOR_WEAK_NO_WORDS = 0.45   # lowest best similarity of an answerable eval question: 0.452 (nomic-embed-text)
# The similarity scale depends on the embedding model: qwen3-embedding gives correct passages 0.31-0.37, where
# nomic-embed-text gives 0.58 (eval/retrieval/intl.py, 2.7). The same 0.45 would hide correct answers there. Per model
# a little under its lowest answerable question of that eval; a model not listed gives no "weak" from similarity alone.
VECTOR_WEAK_NO_WORDS_BY_MODEL = {
    "nomic-embed-text": VECTOR_WEAK_NO_WORDS,
    "bge-m3": 0.38,
    "snowflake-arctic-embed2": 0.25,
    "granite-embedding": 0.60,
    "embeddinggemma": 0.31,
    "qwen3-embedding": 0.29,
    "paraphrase-multilingual": 0.33,
}
SHARED_WORD_PASSAGES = 3

# possessive words: a question about the user's own things ("my rent", "ma facture"), in the interface languages.
# Not "I" or "ich": "How do I bake bread?" is no question about the documents.
_PERSONAL = {
    "en": r"\b(my|our)\b",
    "de": r"\b(mein|meine|meinen|meinem|meiner|meines|unser|unsere|unseren|unserem|unserer)\b",
    "fr": r"\b(mon|ma|mes|notre|nos)\b",
    "es": r"\b(mi|mis|nuestro|nuestra|nuestros|nuestras)\b",
    "it": r"\b(mio|mia|miei|mie|nostro|nostra|nostri|nostre)\b",
    "pt": r"\b(meu|minha|meus|minhas|nosso|nossa|nossos|nossas)\b",
    "ru": r"\b(мо[йяеёию]|моего|моей|моему|мо[её]м|моим|моими|моих|наш|наша|наше|наши|нашу|нашего|нашей|нашему|нашем|нашим|нашими|наших|"
          r"у меня|у нас)\b",
    "uk": r"\b(мій|моя|моє|мої|мою|мого|моєї|моєму|моїй|моїм|моїми|моїх|наш|наша|наше|наші|нашу|нашого|нашої|нашому|нашій|"
          r"нашим|нашими|наших|у мене|в мене|у нас|в нас)\b",
    "hi": r"(?<![\u0900-\u0963\u0971-\u097f])(मेर[ाेी]|हमार[ाेी])(?![\u0900-\u0963\u0971-\u097f])",
    # the owner stands after its thing ("sewa saya", "tagihan listrik kami", "kontrakku"); "saya" in front of a verb is
    # "I" ("bagaimana cara saya membuat roti?"). Only for Indonesian text (about_documents): "-ku" ends words elsewhere.
    "id": r"\b(?!(?:apakah|apa|kapan|siapa|berapa|bagaimana|gimana|mengapa|kenapa|mana|dimana|bisakah|bolehkah|haruskah|dapatkah|perlukah|"
          r"bisa|boleh|harus|dapat|perlu|yang|agar|supaya|kalau|jika|bila|lalu|dan|atau|maka|tolong|mohon|cara|karena|sebab|tapi|tetapi|"
          r"bahwa|apabila|ketika|saat|waktu|setelah|sebelum|sudah|belum|tidak|akan)\b)[a-z]{3,} (?:saya|aku|kami|kita|gue|gua)\b"
          r"(?! (?:me[mn]?[a-z]{3,}|ber[a-z]{3,}|mau|ingin|(?:bisa|dapat|boleh|perlu|akan|sedang|sudah|belum|tidak|harus|wajib) (?!di)))"
          r"|\b(?:milik|punya) ?(?:saya|aku|ku|kami|kita|gue|gua)\b"
          r"|\b(?!(?:buku|suku|saku|laku|kaku|paku|baku|beku|siku|kuku|berlaku|perilaku|pelaku|bangku|tungku|maluku|membeku|terpaku)\b)[a-z]{3,}ku\b",
    # benim/bizim, or a noun with a first-person possessive ending: faturam, evim, primim, pasaportumun, iznim
    "tr": r"\b(benim|bizim)\b|\b\w{3,}(?:ım|im|um|üm|m)(?:ın|in|un|ün|ı|i|u|ü)?\b",
    # 2.7: questions in other scripts about the user's letters (scenario test §49). Chinese and Japanese have no
    # spaces, so no word boundaries there.
    "ar": r"(?<!\w)(\u0644\u064a|\u0639\u0646\u062f\u064a|\u0639\u0644\u064a|\u0639\u0644\u064a\u0651)(?!\w)",
    "fa": r"(?<!\w)(\u0645\u0646|\u0645\u0627)(?!\w)|\u200c\u0627\u0645(?!\w)",
    "zh": r"我",
    "ja": r"私|僕|わたし|うち",
}
# document words; German ones also inside compounds ("Stromrechnung", "Mietvertrag")
_DOCUMENT_WORDS = (
    r"\b(document|documents|file|files|letter|letters|invoice|bill|contract|policy|payslip|statement|"
    r"dokument\w*|datei\w*|fichier|lettre|courrier|facture|contrat|bulletin|"
    r"documento|documentos|archivo|carta|factura|contrato|nómina|nomina|póliza|"
    r"documenti|lettera|fattura|bolletta|contratto|polizza|busta|"
    r"arquivo|arquivos|boleto|apólice|apolice|holerite|contracheque|extrato|"
    r"документ\w*|файл\w*|письм\w+|сч[её]т\w*|квитанци\w+|договор\w*|полис\w*|выписк\w+|справк\w+|"
    r"лист(?:а|і|ом|у|ів|ами|ах|и)?|рахун(?:ок|ку|ки|ків|ком|ках)|квитанці\w+|догов[іо]р\w*|поліс\w*|виписк\w+|довідк\w+|платіжк\w+|"
    r"belge|belgeler|dosya|mektup|fatura|sözleşme|poliçe|bordro|"
    # Indonesian; not bare "polis" (Turkish: police), not "surat asmak" (Turkish: to sulk)
    r"dokumen|berkas|surat(?!\s+asm)|tagihan|faktur|kontrak|polis asuransi|slip gaji|rekening koran|ku[iw]tansi|struk)\b"
    r"|(\u0631\u0633\u0627\u0644\u0629|\u0627\u0644\u0631\u0633\u0627\u0644\u0629|\u0641\u0627\u062a\u0648\u0631\u0629|\u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629|\u0639\u0642\u062f|\u0648\u062b\u064a\u0642\u0629|\u0645\u0633\u062a\u0646\u062f|\u062e\u0637\u0627\u0628|\u0646\u0627\u0645\u0647|\u0642\u0628\u0636|\u0633\u0646\u062f|\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0628\u06cc\u0645\u0647|\u0645\u0627\u0644\u06cc\u0627\u062a"
    r"|信|账单|帳單|文件|合同|发票|發票|保险|保險|請求書|書類|手紙|契約|保険)"
    r"|(rechnung|vertrag|bescheid|schreiben|abrechnung|versicherungsschein|police\b)"
    r"|(?<![\u0900-\u0963\u0971-\u097f])(दस्तावेज़?|फ़?ाइल|पत्र|चिट्ठी|बिल(?![\u0900-\u0963\u0971-\u097f])|इनवॉइस|चालान|अनुबंध|एग्रीमेंट|पॉलिसी|वेतन पर्ची|सैलरी स्लिप|स्टेटमेंट|रसीद|नोटिस)"
)
_TURKISH = re.compile(r"[ışğ]|\b(mı|mi|mu|mü|ne|kaç|nasıl|hangi|nerede|neden)\b")
_INDONESIAN = re.compile(r"\b(apakah|apa|kapan|berapa|bagaimana|gimana|siapa|mengapa|kenapa|di ?mana|yang|saya|aku|kami|tidak|nggak|gak|"
                         r"sudah|udah|belum|harus|bisa|untuk|dengan|ini|itu)\b")
_QUESTION = re.compile(
    r"[?？\u061f]|^\s*(what|when|where|who|which|how|why|is|are|do|does|did|can|could|should|"
    r"was|wann|wo|wer|wie|welche\w*|warum|ist|sind|muss|kann|darf|habe|hat|"
    r"que|quel\w*|quand|où|qui|comment|combien|pourquoi|est-ce|"
    r"qué|cuándo|dónde|quién|cómo|cuánt\w*|cuál\w*|por qué|"
    r"che|cosa|quando|dove|chi|come|quant\w*|qual\w*|perché|"
    r"o que|onde|quem|como|quais|por que|devo|posso|preciso|"
    r"что|когда|где|кто|как(?:ой|ая|ое|ие|ую|ого)?|сколько|почему|зачем|нужно ли|можно ли|должен ли|должна ли|"
    r"що|коли|де|хто|як(?:ий|а|е|і|ого|ому|у|им)?|скільки|чому|навіщо|чи|"
    r"ne|ne zaman|nerede|kim|nasıl|kaç|hangi|neden|"
    r"apa|apakah|kapan|di ?mana|siapa|bagaimana|gimana|berapa|mengapa|kenapa|haruskah|bisakah|bolehkah|perlukah|adakah)\b"
    r"|(?<![\u0900-\u0963\u0971-\u097f])(?:क्या|कब|कहाँ|कहां|कौन|कैसे|कितन[ाेी]|क्यों|किस|किसे|किसको)(?![\u0900-\u0963\u0971-\u097f])",  # Hindi: the question word stands anywhere
    re.IGNORECASE,
)


def vector_threshold(embedding_model: Optional[str] = None) -> Optional[float]:
    """The similarity under which passages without a shared word are weak, for the embedding model in use; None for a
    model the eval has not measured."""
    if embedding_model is None:
        from app.services.rag_service import rag_service
        embedding_model = rag_service.embedding_model
    name = (embedding_model or "").lower().split("/")[-1].split(":")[0]
    for key, value in VECTOR_WEAK_NO_WORDS_BY_MODEL.items():
        if name == key or name.startswith(key):
            return value
    return None


def best(results: Iterable[Dict], key: str) -> Optional[float]:
    vals = [float(r[key]) for r in results or [] if isinstance(r.get(key), (int, float))]
    return max(vals) if vals else None


def content_words(message: str) -> List[str]:
    """The question's content words, folded like the keyword search folds them ("Kündigung" -> "kuendigung")."""
    from app.services.rag_service import _fold, ENGLISH_STOP_WORDS, GERMAN_STOP_WORDS, OTHER_STOP_WORDS
    stop = ENGLISH_STOP_WORDS | GERMAN_STOP_WORDS | OTHER_STOP_WORDS
    from app.services import search_words
    folded = _fold(message or "")
    words = [w for w in re.findall(r"\w+", folded) if len(w) >= 5 and w not in stop and not w.isdigit()]
    # Japanese and Chinese have no spaces: a clause is one "word" there and never met a letter. Their nouns count as
    # pairs of kanji or katakana (search_words.py), so a Japanese question about a Japanese letter shares words.
    return list(dict.fromkeys(words + search_words.strong_pairs(folded)))


def shares_words(message: str, results: List[Dict]) -> Optional[bool]:
    """Does a content word of the question appear in the first passages? None when the question has none."""
    from app.services.rag_service import _fold
    words = content_words(message)
    if not words:
        return None
    texts = [_fold(r.get("content") or "") for r in results[:SHARED_WORD_PASSAGES]]
    return any(w[:5] in t for w in words for t in texts)


def _with_bridge(message: str, results: List[Dict]) -> str:
    """The question plus its translation for the search, when it had one (query_bridge.py)."""
    bridge = next((r.get("_bridge_query") for r in results or [] if r.get("_bridge_query")), None)
    return f"{message or ''} {bridge}".strip() if bridge else (message or "")


def assess(results: List[Dict], message: str = "", embedding_model: Optional[str] = None) -> Dict:
    """{"weak": bool, "signal": "reranker" | "vector" | None, "best": float | None, "shared_words": bool | None}.
    No passages at all is not "weak" here: then the prompt already says there are none."""
    results = list(results or [])
    if not results:
        return {"weak": False, "signal": None, "best": None, "shared_words": None}
    # a question in another script was also searched in the documents' language (query_bridge.py): its words count
    shared = shares_words(_with_bridge(message, results), results)
    no_words = shared is False
    score = best(results, "_rerank_score")
    if score is not None:
        weak = score < RERANK_WEAK or (no_words and score < RERANK_WEAK_NO_WORDS)
        return {"weak": weak, "signal": "reranker", "best": round(score, 4), "shared_words": shared}
    sim = best(results, "_vector_sim")
    if sim is not None:
        limit = vector_threshold(embedding_model)
        return {"weak": bool(no_words and limit is not None and sim < limit), "signal": "vector", "best": round(sim, 4),
                "shared_words": shared}
    return {"weak": False, "signal": None, "best": None, "shared_words": shared}


def names_documents(message: str) -> bool:
    """Does the message name a letter, a bill, a contract, a document ...?"""
    return bool(re.search(_DOCUMENT_WORDS, (message or "").lower()))


def about_documents(message: str, strict_document_mode: bool) -> bool:
    """Is the message a question about the user's own documents (so "nothing found" is worth a notice)?"""
    if strict_document_mode:
        return True
    text = (message or "").strip().lower()
    if not text or not _QUESTION.search(text):
        return False
    if re.search(_DOCUMENT_WORDS, text):
        return True
    # the Turkish endings would also match English words ("system"): only for Turkish text
    turkish = bool(_TURKISH.search(text))
    indonesian = not turkish and bool(_INDONESIAN.search(text))
    return any(re.search(p, text) for lang, p in _PERSONAL.items() if (lang != "tr" or turkish) and (lang != "id" or indonesian))


# ---- 2.8: the subject of the question is in no document (absent_topic) -----------------------------------------------
# Topic words are content words of 5+ letters (Latin and other alphabets) or 4+ letters (Arabic script, after the
# article "al-" and its forms), without the words below: the words every bill, letter and question has. They are
# written folded (rag_service._fold: lower case, umlauts as "ae", no accents) and, for Arabic script, normalised
# (_normal: Persian yeh and kaf, alef without hamza, teh marbuta as heh). A word of a question counts as found when the
# first five letters (Latin) or four letters (Arabic script) of it are in a text: "membership" meets "memberships",
# "subsidy" meets "subsidies". Chinese and Japanese questions have no such words here (their pairs of kanji are too
# short for a safe "nowhere").
TOPIC_MIN_LATIN = 5
TOPIC_MIN_ARABIC = 4
TOPIC_KEY_LATIN = 5
TOPIC_KEY_ARABIC = 4
GENERIC_TOPIC_WORDS = {
    # English
    "amount", "amounts", "total", "price", "prices", "costs", "charge", "charges", "monthly", "month", "months", "yearly",
    "annual", "annually", "weekly", "quarter", "quarterly", "today", "tomorrow", "payment", "payments", "paying",
    "deadline", "deadlines", "dates", "until", "about", "which", "where", "there", "their", "these", "those", "would",
    "could", "should", "please", "letter", "letters", "document", "documents", "notice", "statement", "invoice",
    "invoices", "bills", "account", "accounts", "number", "money", "current", "currently", "still", "really", "latest",
    "earliest", "every", "other", "first", "second", "third", "within", "before", "after", "since", "between",
    "according", "increase", "increases", "increased", "decrease", "going", "lower", "higher", "cheaper", "change",
    "changes", "changed", "receive", "transfer", "deposit", "deposited", "explain", "summarise", "summarize", "genuine",
    "authentic", "right", "correct", "wrong", "happen", "doing", "needs", "exactly", "pounds", "euros", "dollars",
    "rials", "dirham", "dirhams", "expire", "expires", "expiry", "valid", "until", "remaining", "outstanding", "overdue",
    "files", "folder", "folders", "contain", "contains", "written", "write", "listed", "inside", "attached",
    # German
    "betrag", "betraege", "summe", "gesamt", "kosten", "kostet", "preis", "preise", "monat", "monate", "monatlich",
    "monatliche", "monatlichen", "jaehrlich", "jaehrliche", "jahres", "quartal", "woche", "wochen", "heute", "morgen",
    "zahlen", "bezahlen", "zahlung", "zahlungen", "faellig", "fristen", "datum", "termin", "brief", "briefe",
    "schreiben", "dokument", "dokumente", "rechnung", "rechnungen", "konto", "ueberweisung", "ueberweisen", "erhoeht",
    "erhoehung", "steigt", "sinkt", "billiger", "teurer", "wieviel", "wirklich", "genau", "immer", "jetzt", "schon",
    "welche", "welcher", "welches", "unsere", "unseren", "unserer", "unserem", "meine", "meinen", "meiner", "meinem",
    "haben", "bekommen", "kommt", "stimmt", "richtig", "falsch", "gefaelscht", "spaetestens", "naechste", "naechsten",
    "datei", "dateien", "ordner", "liegen", "liegt", "steht", "stehen", "enthaelt", "enthalten",
    # French, Spanish, Italian
    "montant", "combien", "payer", "paiement", "mensuel", "mensuelle", "annuel", "annuelle", "facture", "factures",
    "lettre", "courrier", "compte", "notre", "votre", "quand", "avant", "apres", "depuis", "jusqu", "cette",
    "prochain", "prochaine", "augmente", "augmentation", "baisse", "vraiment", "importe", "cuanto", "cuanta", "pagar",
    "pagos", "mensual", "anual", "factura", "facturas", "carta", "documento", "cuenta", "nuestro", "nuestra", "hasta",
    "desde", "antes", "despues", "proximo", "proxima", "aumenta", "importo", "totale", "quanto", "quanta", "pagare",
    "pagamento", "mensile", "annuale", "fattura", "bolletta", "lettera", "nostro", "nostra", "entro", "prima", "dopo",
    "prossimo", "prossima", "davvero", "fichier", "fichiers", "dossier", "archivo", "archivos", "carpeta", "cartella",
    # Turkish (folded: "ö" as "oe", "ü" as "ue", "ş" and "ç" without their marks)
    "tutar", "tutarı", "toplam", "oedeme", "oedemem", "oedemeli", "aylık", "yıllık", "fatura", "faturam", "faturası",
    "mektup", "belge", "hesap", "kadar", "zaman", "nedir", "neden", "hangi", "sonraki", "artıyor", "gercek",
    # Persian
    "\u0642\u0627\u0628\u0644",
    "\u0645\u0627\u0647\u0627\u0646\u0647", "\u0645\u0627\u0647\u06cc\u0627\u0646\u0647",
    "\u0633\u0627\u0644\u0627\u0646\u0647", "\u0647\u0641\u062a\u06af\u06cc", "\u0645\u0628\u0644\u063a",
    "\u067e\u0631\u062f\u0627\u062e\u062a", "\u0628\u067e\u0631\u062f\u0627\u0632\u0645",
    "\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u0645", "\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f",
    "\u067e\u0631\u062f\u0627\u062e\u062a\u06cc", "\u0648\u0627\u0631\u06cc\u0632", "\u0647\u0632\u06cc\u0646\u0647",
    "\u0642\u06cc\u0645\u062a", "\u0686\u0642\u062f\u0631", "\u062a\u0627\u0631\u06cc\u062e",
    "\u0645\u0647\u0644\u062a", "\u0633\u0631\u0631\u0633\u06cc\u062f", "\u0627\u0645\u0631\u0648\u0632",
    "\u0641\u0631\u062f\u0627", "\u0646\u0627\u0645\u0647", "\u0627\u0633\u0646\u0627\u062f",
    "\u0645\u062f\u0627\u0631\u06a9", "\u062d\u0633\u0627\u0628", "\u0634\u0645\u0627\u0631\u0647",
    "\u0631\u06cc\u0627\u0644", "\u062a\u0648\u0645\u0627\u0646", "\u0627\u0641\u0632\u0627\u06cc\u0634",
    "\u06a9\u0627\u0647\u0634", "\u06a9\u0645\u062a\u0631", "\u0628\u06cc\u0634\u062a\u0631",
    "\u06a9\u062c\u0627\u0633\u062a", "\u0686\u0637\u0648\u0631", "\u0686\u06af\u0648\u0646\u0647",
    "\u0628\u0627\u06cc\u062f", "\u0644\u0637\u0641\u0627", "\u0647\u0633\u062a\u0645",
    "\u0647\u0633\u062a\u0646\u062f", "\u0628\u0631\u0627\u06cc", "\u0686\u06cc\u0633\u062a",
    "\u06a9\u062f\u0627\u0645", "\u062f\u0627\u0631\u0645", "\u062f\u0627\u0631\u06cc\u0645",
    "\u062f\u0627\u0631\u062f", "\u06a9\u0646\u06cc\u062f", "\u06a9\u0646\u06cc\u0645",
    "\u0645\u06cc\u0634\u0648\u062f", "\u062e\u0648\u0627\u0633\u062a\u0647", "\u062f\u0631\u0633\u062a",
    "\u0648\u0627\u0642\u0639\u06cc", "\u062c\u0639\u0644\u06cc", "\u062e\u0644\u0627\u0635\u0647",
    "\u062a\u0648\u0636\u06cc\u062d", "\u0627\u06cc\u0646\u06a9\u0647", "\u0627\u062e\u0631\u06cc\u0646",
    "\u0628\u0639\u062f\u06cc", "\u0642\u0628\u0644\u06cc", "\u0645\u0627\u0646\u062f\u0647",
    "\u0628\u0627\u0642\u06cc", "\u0628\u062f\u0647\u06cc", "\u0647\u0633\u062a", "\u0628\u0648\u062f\u0647",
    "\u06a9\u0631\u062f\u0647", "\u06a9\u0631\u062f\u0645", "\u06a9\u0646\u0646\u062f", "\u0628\u0627\u0634\u062f",
    "\u0646\u06cc\u0633\u062a", "\u0645\u0646\u0642\u0636\u06cc",
    # Arabic
    "\u0634\u0647\u0631\u06cc", "\u0634\u0647\u0631\u06cc\u0627", "\u0633\u0646\u0648\u06cc",
    "\u0645\u0628\u0644\u063a", "\u06cc\u0628\u0644\u063a", "\u062a\u0628\u0644\u063a", "\u0627\u062f\u0641\u0639",
    "\u0646\u062f\u0641\u0639", "\u06cc\u062f\u0641\u0639", "\u0633\u062f\u0627\u062f",
    "\u062a\u06a9\u0644\u0641\u0647", "\u0645\u0648\u0639\u062f", "\u0631\u0633\u0648\u0645",
    "\u0641\u0627\u062a\u0648\u0631\u0647", "\u0631\u0633\u0627\u0644\u0647", "\u0648\u062b\u06cc\u0642\u0647",
    "\u0645\u0633\u062a\u0646\u062f", "\u062f\u0631\u0647\u0645", "\u062f\u0631\u0647\u0645\u0627",
    "\u062f\u0631\u0627\u0647\u0645", "\u0632\u06cc\u0627\u062f\u0647", "\u0627\u0646\u062e\u0641\u0627\u0636",
    "\u06cc\u0646\u062e\u0641\u0636", "\u06cc\u0631\u062a\u0641\u0639", "\u0627\u0631\u062a\u0641\u0627\u0639",
    "\u0644\u0645\u0627\u0630\u0627", "\u0635\u062d\u06cc\u062d", "\u0627\u0644\u06cc\u0633",
    "\u062a\u0637\u0644\u0628", "\u06cc\u0637\u0644\u0628", "\u0645\u0633\u062a\u062d\u0642",
    "\u0645\u062a\u0628\u0642\u06cc", "\u0627\u0644\u0630\u06cc", "\u0627\u0644\u062a\u06cc",
    "\u0639\u0646\u062f\u06cc", "\u062a\u0646\u062a\u0647\u06cc", "\u06cc\u0646\u062a\u0647\u06cc",
    "\u0635\u0644\u0627\u062d\u06cc\u0647", "\u062c\u062f\u06cc\u062f", "\u062c\u062f\u06cc\u062f\u0647",
    "\u0642\u062f\u06cc\u0645", "\u0647\u0646\u0627\u06a9", "\u06a9\u0627\u0646\u062a",
}
# The words of a comparison ("higher", "or", "which one") are no subject either. MSI, 12 Dec 2026 (tr Q7, "Kira m\u0131
# yoksa fatura m\u0131 daha y\u00fcksek?"): "yoksa" and "y\u00fcksek" were the topic words, no letter has them, and the rent
# contract and the bill were left out; the answer said there is no rent amount. Written as in a question; folded and
# normalised when used (_comparison_words).
COMPARISON_WORDS = (
    "higher lower bigger larger smaller greater cheaper dearer expensive compare compared comparison which "
    "h\u00f6her niedriger gr\u00f6\u00dfer kleiner teurer billiger vergleich vergleiche oder "
    "\u00e9lev\u00e9 \u00e9lev\u00e9e sup\u00e9rieur inf\u00e9rieur comparer comparaison lequel laquelle "
    "mayor menor comparar comparaci\u00f3n "
    "maggiore minore confronta confronto oppure "
    "y\u00fcksek d\u00fc\u015f\u00fck fazla pahal\u0131 ucuz b\u00fcy\u00fck k\u00fc\u00e7\u00fck yoksa hangisi hangisinin "
    "kar\u015f\u0131la\u015ft\u0131r "
    "\u0628\u06cc\u0634\u062a\u0631 \u06a9\u0645\u062a\u0631 \u0628\u0627\u0644\u0627\u062a\u0631 "
    "\u06af\u0631\u0627\u0646\u062a\u0631 \u0627\u0631\u0632\u0627\u0646\u062a\u0631 \u0645\u0642\u0627\u06cc\u0633\u0647 "
    "\u06a9\u062f\u0627\u0645\u06cc\u06a9 "
    "\u0623\u0639\u0644\u0649 \u0623\u0643\u062b\u0631 \u0623\u0643\u0628\u0631 \u0623\u0635\u063a\u0631 \u0623\u0631\u062e\u0635 "
    "\u0623\u063a\u0644\u0649 \u0645\u0642\u0627\u0631\u0646\u0629 \u0623\u064a\u0647\u0645\u0627").split()
_COMPARISON_KEYS: set = set()


def _comparison_words() -> set:
    if not _COMPARISON_KEYS:
        _COMPARISON_KEYS.update(_arabic_core(w) if _ARABIC_SCRIPT.search(w) else _normal(w) for w in COMPARISON_WORDS)
    return _COMPARISON_KEYS


_ARABIC_SCRIPT = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc]")
_CJK = re.compile("[぀-ヿ㐀-鿿가-힯]")
_AR_NORMAL = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0629": "\u0647",
                            "\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                            "\u200c": None, "\u0640": None})
# the article and its forms with a preposition: "al-", "wa-l-", "bi-l-", "fa-l-", "ka-l-", "li-l-"
_AR_ARTICLE = ("\u0648\u0627\u0644", "\u0628\u0627\u0644", "\u0641\u0627\u0644", "\u06a9\u0627\u0644",
               "\u0644\u0644", "\u0627\u0644")
# the letters an Arabic or Persian text may write in several ways, for the lookup in the raw text of the documents:
# yeh and kaf in their Arabic and Persian forms, alef with hamza or madda at the start of a word
_AR_SPELLINGS = {"\u06cc": ("\u06cc", "\u064a"), "\u06a9": ("\u06a9", "\u0643")}
_AR_FIRST_ALEF = ("\u0627", "\u0623", "\u0625", "\u0622")
MAX_SPELLINGS = 24


def _normal(text: str) -> str:
    """Folded like the keyword search (rag_service._fold), with one spelling of the Arabic-script letters."""
    from app.services.rag_service import _fold
    return _fold(text or "").translate(_AR_NORMAL)


def _arabic_core(word: str) -> str:
    core = _normal(word)
    for article in _AR_ARTICLE:
        if core.startswith(article) and len(core) - len(article) >= 3:
            return core[len(article):]
    return core


def topic_words(message: str) -> List[str]:
    """The words of the question that name its subject, as written (for Arabic script: normalised, without the
    article). "How much is my monthly gym membership?" -> ["membership"]."""
    from app.services.rag_service import ENGLISH_STOP_WORDS, GERMAN_STOP_WORDS, OTHER_STOP_WORDS
    stop = ENGLISH_STOP_WORDS | GERMAN_STOP_WORDS | OTHER_STOP_WORDS | GENERIC_TOPIC_WORDS | _comparison_words()
    out = []
    for token in re.findall(r"\w+", message or ""):
        if token.isdigit() or _CJK.search(token) or any(c.isdigit() for c in token):
            continue
        if _ARABIC_SCRIPT.search(token):
            core = _arabic_core(token)
            if len(core) >= TOPIC_MIN_ARABIC and core not in stop and _normal(token) not in stop:
                out.append(core)
            continue
        folded = _normal(token)
        if len(folded) >= TOPIC_MIN_LATIN and folded not in stop and folded.rstrip("s") not in stop:
            out.append(token)
    return list(dict.fromkeys(out))


def topic_key(word: str) -> str:
    """What is compared: the first letters of the word, folded and normalised."""
    if _ARABIC_SCRIPT.search(word):
        return _arabic_core(word)[:TOPIC_KEY_ARABIC]
    return _normal(word)[:TOPIC_KEY_LATIN]


def search_forms(word: str) -> List[str]:
    """The spellings of the word's key to look for in the raw text of the documents (the search index compares text as
    it is): "Membe", "membe", "MEMBE"; for Arabic script each way of writing yeh, kaf and alef. Empty when there would
    be too many: then the word is not looked up and counts as found."""
    if _ARABIC_SCRIPT.search(word):
        key = topic_key(word)
        forms = [""]
        for i, c in enumerate(key):
            spellings = _AR_FIRST_ALEF if (i == 0 and c == "\u0627") else _AR_SPELLINGS.get(c, (c,))
            forms = [f + s for f in forms for s in spellings]
            if len(forms) > MAX_SPELLINGS:
                return []
        # a word of four letters whose key ends in heh may end in teh marbuta in the text
        if key.endswith("\u0647") and len(_arabic_core(word)) == TOPIC_KEY_ARABIC:
            forms += [f[:-1] + "\u0629" for f in forms]
        return forms
    raw = word[:TOPIC_KEY_LATIN]
    return list(dict.fromkeys([raw, raw.lower(), raw.capitalize(), raw.upper()]))


def _same_language(message: str, results: List[Dict]) -> bool:
    """Is the question in the language of its first passages? An English question about German letters shares no word
    with them, and a question in another script is searched through a translation (query_bridge.py)."""
    from app.services.language_detect import language_of
    lang = language_of(message or "")
    if not lang:
        return False
    return any(language_of((r.get("content") or "")[:1500]) == lang for r in results[:SHARED_WORD_PASSAGES])


def absent_topic(message: str, results: List[Dict], present: Optional[Callable[[str], bool]] = None) -> List[str]:
    """The topic words of a question that no passage and no document has (none of them anywhere), or []. present(word)
    looks a word up in every document of the workspace (chat.py: the search index and the file names); without it only
    the passages are read. [] when the question has no topic word, is not in the passages' language, or one of its
    topic words is found: the question is about a thing the documents name, and the other signals decide."""
    from app.services import abbreviations
    results = list(results or [])
    words, named = topic_words(message), abbreviations.groups(message)
    if not (words or named) or not results or not _same_language(message, results):
        return []
    texts = [_normal(r.get("content") or "") for r in results]
    if any(topic_key(w) in t for w in words for t in texts):
        return []
    # a short name of an office and its full names (D66): "HMRC" is found as "HM Revenue and Customs"
    if any(abbreviations.in_text(g, r.get("content") or "") for g in named for r in results):
        return []
    if present is not None:
        for w in words + [f for g in named for f in _group_words(g)]:
            try:
                if present(w):
                    return []
            except Exception:
                return []  # when it cannot be looked up, it counts as found: no notice
    return words + [g[0] for g in named]


def _group_words(group) -> List[str]:
    """What is looked up of a short name in all documents: the short name and the subject words of its full names
    ("Revenue", "Customs" of "HM Revenue and Customs"). One of them found is enough: no notice rather than a wrong one."""
    short, full = group
    return list(dict.fromkeys([short] + [w for name in full for w in topic_words(name)]))


def no_good_source(results: List[Dict], message: str, *, strict_document_mode: bool, whole_document: bool = False,
                   named_files: bool = False, overview: bool = False, chat_answers: bool = False,
                   present: Optional[Callable[[str], bool]] = None) -> Optional[Dict]:
    """The notice for the answer (a warning of kind "no_good_source") or None. Not for questions about a whole document
    (they are answered from its summaries), a file the user named, or the list of all letters (dates and payments).
    present(word): does any document of the workspace contain the word (absent_topic). chat_answers: the question points
    back at this chat and names no document (chat_reference.py): "What did we decide?" is answered from the chat."""
    if whole_document or named_files or overview or chat_answers or not results:
        return None
    if any(r.get("_exact_code") for r in results):
        return None  # a passage holds the code or number the question asks for (exact_codes.py)
    if not about_documents(message, strict_document_mode) and not about_documents(
            _with_bridge("", results), strict_document_mode):
        return None
    quality = assess(results, message)
    if quality["weak"]:
        return {"kind": "no_good_source", "signal": quality["signal"], "score": quality["best"]}
    # the subject: only when the caller can look words up in all documents (chat.py), so a word that is in a letter
    # the search did not bring never gives the notice
    if present is not None and absent_topic(message, results, present):
        return {"kind": "no_good_source", "signal": "topic", "score": quality["best"]}
    return None
