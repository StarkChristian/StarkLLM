"""Facts of a letter: what kind of document it is, who sent it, when, its reference numbers, amounts, bank accounts
and dates (docs/document-inbox-design.md, B3).

Found by fixed rules for English, German, French, Spanish, Italian and Turkish letters (locale_rules.py), never by the language model, so every value is text that stands
on a page of the document (what the local model adds as "please check" is kept apart: second_reader.py); each fact carries that page and the line it was read from, and the UI links to it. The
facts feed the inbox (suggested title, case) and can be handed to the model, which then does not have to find them.
"""
import hashlib
import re
from typing import Dict, List, Optional

from app.services.dates_service import (
    AMOUNT, DATE_PATTERNS, OLD_BEFORE, ORGANISATION, PLACE_DATE, amount_parts, _amount_text, _is_fee, day_of, is_log_line, is_rate, is_total,
    letter_date_line, letter_dates,
)
from app.services.document_checks import bank_accounts, findings, ibans
from app.services import locale_rules

# Kinds of documents, most specific first: a "Mahnung" from an "Inkassobüro" is debt collection, a
# "Kündigungsbestätigung" is a confirmation and not a contract, a "Beitragsrechnung" of an insurer is an invoice.
# Each kind: words in the heading (first lines) count first, then anywhere in the letter. The words of every
# language are in locale_rules.TYPES.
TYPES = locale_rules.type_patterns()
_TYPE_RES = [(k, re.compile(locale_rules.WB + r"(" + p + r")", re.IGNORECASE)) for k, p in TYPES]
# Kinds whose subject line decides even when a label above it names another kind ("Contrato", "Réf. bail" and
# "Sözleşme No" above "Actualización anual de la renta", "Révision annuelle de votre loyer", "Kira bedeli artış
# bildirimi"; scenario round 50): a short line anywhere on the first page.
STRONG_KINDS = ("rent_increase",)
_STRONG_RES = [(k, rx) for k, rx in _TYPE_RES if k in STRONG_KINDS]
# The kinds that announce a change of an amount: the old and the new amount and the difference (amount_change)
CHANGE_KINDS = ("rent_increase", "price_change")
# a screenshot of a text message: "Nachricht von +44 7700 900123 heute 09:14", then "PaketExpress: Ihr Paket …"
MESSAGE = re.compile(rf"^\s*({locale_rules.MESSAGE_WORDS})\b\s*(?P<from>.*)$", re.IGNORECASE)
# "zwischen Dieter Brand, vertreten durch …": the other party of a contract
BETWEEN = re.compile(rf"^\s*({locale_rules.BETWEEN_WORDS})\s+(?P<name>[^,(\n]+?)(\s*,|\s*\(|\s+({locale_rules.BETWEEN_AND})\b|$)",
                     re.IGNORECASE)

# "Kundennummer: 4400-118-27", "Rechnung Nr. 2026-4471", "Az.: 3 C 112/26", "Policy number: AB-1234"
REFERENCE_LABELS = locale_rules.REFERENCE_LABELS
_REF_VALUE = r"\s*[:#.]?\s*(?P<v>[A-Z0-9][A-Z0-9/\-.]*(?:[ ][A-Z0-9][A-Z0-9/\-.]*){0,3})"
# the label must end where a word ends: "refund 12" is not a reference
# In Chinese and Japanese the words around it touch the label ("您的客户编号为8841207", "お客様番号は4417です")
_CJK = "\u3040-\u30ff\u3400-\u9fff"
_REF_RES = [(k, re.compile(r"(?:(?<![\wÄÖÜäöüß])|(?<=[" + _CJK + r"]))(?P<label>" + p + r")(?:(?![^\W\d_])|(?:为|是|は|が)(?=\s*[:#]?\s*[A-Z0-9]))"
                           + _REF_VALUE + r"(?![A-Z0-9/\-.]|[一-鿿]{1,4}\d|(?<=/)[^\W\d_]|[^\S\n]*[年月日])", re.IGNORECASE)) for k, p in REFERENCE_LABELS]
# a line that is only the label of a reference number and its value ("\u0631\u0642\u0645 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 UF-2026-10-118", "病历号",
# "請求書番号"): it names a kind of document ("\u0641\u0627\u062a\u0648\u0631\u0629", "請求書") without being the subject of the letter
# Only the labels of those languages: a German "Rechnung Nr. 5975" is the subject of the letter.
_LABEL_LINE = re.compile(r"^\s*(?:" + locale_rules.DATA_REFERENCE_LABELS + r")\s*[:#.]?\s*[A-Z0-9/\-.() ]*$", re.IGNORECASE) \
    if locale_rules.DATA_REFERENCE_LABELS else re.compile(r"(?!)")


def _line_of(text: str, start: int, end: int) -> str:
    left = text.rfind("\n", 0, start) + 1
    right = text.find("\n", end)
    return re.sub(r"\s+", " ", text[left:right if right >= 0 else len(text)]).strip()[:200]


def _first_lines(text: str, n: int = 12) -> str:
    return "\n".join([l for l in (text or "").splitlines() if l.strip()][:n])


def _fact(value, page: int, text: str, **extra) -> Dict:
    return {"value": value, "page": page, "text": text, **extra}


def _lines(pages: Dict[int, str], n: int = 14) -> List[str]:
    return [l.strip() for l in (pages[min(pages)] or "").splitlines() if l.strip()][:n]


def _type_in(line: str):
    """The type named earliest in a line ("Beitragsrechnung für das Versicherungsjahr": invoice, not insurance)."""
    hits = [(m.start(), i, kind, m) for i, (kind, rx) in enumerate(_TYPE_RES) for m in [rx.search(line)] if m]
    return min(hits, key=lambda h: (h[0], h[1])) if hits else None


# the legal form at the end of a firm's name: "Kalkan Sigorta A.Ş.", "Harbourline Insurance plc", "Luminia Energía, S.L."
LEGAL_FORM = re.compile(r"(?<!\w)(?:gmbh|ag|eg|kg|ohg|e\.\s?v\.|ltd\.?|limited|plc|llc|inc\.?|corp\.?|bank|"
                        r"a\.\s?[şs]\.?|ltd\.?\s?şti\.?|s\.\s?a\.?|s\.\s?l\.?|s\.\s?a\.\s?s\.?|sarl|sas|"
                        r"s\.\s?r\.\s?l\.?|s\.\s?p\.\s?a\.?|spa|srl)(?!\w)", re.IGNORECASE)


# the name of a firm or an office in a script without legal forms after the name: "例野電力株式会社", "示例市税务局…分局",
# "\u0634\u0631\u0643\u0629 …", "\u0628\u06cc\u0645\u0647 … (\u0633\u0647\u0627\u0645\u06cc \u0639\u0627\u0645)": a sender, even when a kind of document is in its name ("保险", "\u0628\u06cc\u0645\u0647", "税务")
ORG_NAME = re.compile(locale_rules.ORG_NAME, re.IGNORECASE) if locale_rules.ORG_NAME else None


def _is_title(line: str) -> bool:
    """A first line that is the document's title ("Wohnraummietvertrag"), not a sender."""
    return len(line.split()) <= 3 and bool(_type_in(line)) and not LEGAL_FORM.search(line) \
        and not (ORG_NAME and ORG_NAME.search(line))


def _firm_line(line: str) -> bool:
    """A short line that ends in a firm's legal form: "Harbourline Insurance plc", "Kalkan Sigorta A.Ş."."""
    m = None
    for m in LEGAL_FORM.finditer(line):
        pass
    return bool(m) and len(line.split()) <= 7 and not line[m.end():].strip(" .,") and m.start() > 0


def doc_type(pages: Dict[int, str]) -> Optional[Dict]:
    """The kind of document. Line 1 is normally the sender ("Kurpfalz Direkt Versicherung AG" says nothing about the
    letter), so the subject is looked for below it, the earliest line first ("Beitragsrechnung für das
    Versicherungsjahr 2027" before a later "Kündigung: …"). Then the first line, then the whole letter."""
    if not pages:
        return None
    first_page = min(pages)
    lines = _lines(pages)
    if not lines:
        return None
    if MESSAGE.match(lines[0]):
        return _fact("message", first_page, lines[0], word=MESSAGE.match(lines[0]).group(1))
    top = _type_in(lines[0])
    if top and (top[2] == "debt_collection" or _is_title(lines[0])):  # "Inkassobüro …", "Wohnraummietvertrag"
        return _fact(top[2], first_page, lines[0], word=top[3].group(1))
    for line in _lines(pages, 60):
        if len(line.split()) > 10:
            continue  # a line of the body, not a subject
        for kind, rx in _STRONG_RES:
            m = rx.search(line)
            if m:
                return _fact(kind, first_page, line[:200], word=m.group(1))
    for line in lines[1:]:
        if _LABEL_LINE.match(line):
            continue
        hit = _type_in(line)
        if hit:
            return _fact(hit[2], first_page, line[:200], word=hit[3].group(1))
    if top:
        return _fact(top[2], first_page, lines[0], word=top[3].group(1))
    for page in sorted(pages):
        for kind, rx in _TYPE_RES:
            m = rx.search(pages[page])
            if m:
                return _fact(kind, page, _line_of(pages[page], m.start(), m.end()), word=m.group(1))
    return None


_DATE_LABEL = rf"(?:{locale_rules.rule('letter_date_label')})"
_DATE_TAIL = re.compile(rf"(?<=\S)\s+{_DATE_LABEL}\s*[:：]\s*[^:：]{{0,24}}\d{{4}}[^:：\w]{{0,3}}$", re.IGNORECASE)
_DATE_LINE = re.compile(rf"^\W{{0,3}}(?:{_DATE_LABEL})\s*[:：]?\s*(?=[^:：]*\d)(?P<rest>[^:：]{{4,40}})$", re.IGNORECASE)


def date_line(line: str) -> bool:
    """A line that holds the label of a date and the date, or a date alone, and nothing else ("Datum: 25. November 2026", "日付：2026年11月25日")."""
    line = locale_rules.normalize_digits(line).strip()
    m = _DATE_LINE.match(line)
    rest = m.group("rest") if m else line
    for p in DATE_PATTERNS:
        hit = p.search(rest)
        if hit and not re.search(r"[^\W\d_]{3,}", re.sub(_DAY_WORDS, "", rest[:hit.start()] + rest[hit.end():])):
            return True
    return False


_DAY_WORDS = re.compile(r"(?<!\w)(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|lundi|mardi|"
                        r"mercredi|jeudi|vendredi|samedi|dimanche|lunes|martes|miércoles|jueves|viernes|sábado|domingo|lunedì|martedì|mercoledì|"
                        r"giovedì|venerdì|sabato|domenica|pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar|den)(?!\w)|\w*曜日|星期.", re.IGNORECASE)


def sender(pages: Dict[int, str]) -> Optional[Dict]:
    """Who the letter is from. In a business letter the sender's name is on top (letterhead). A contract starts with
    its title and names the other party after "zwischen"; a screenshot of a text message names the sender in front
    of the text ("PaketExpress: …") or only a phone number. Lines that are only a time, date or number are skipped."""
    if not pages:
        return None
    first_page = min(pages)
    raw = [re.sub(r"\s+", " ", l) for l in _lines(pages, 20)]
    # "Date: 25 November 2026" is never who the letter is from; behind a name ("Pierosa S.p.A. Data: 20 novembre 2026") it is cut off
    lines = [_DATE_TAIL.sub("", l) for l in raw if not date_line(l)]
    dated_first = bool(raw) and date_line(raw[0])
    lines = [l for l in lines if len(l) >= 3 and re.search(r"[^\W\d_]{2,}|\+\d", l)
             and not re.fullmatch(r"[\d\s:.,/\-]+(uhr|am|pm)?", l, re.IGNORECASE)]
    if not lines:
        return None
    if dated_first and not (_firm_line(lines[0]) or _organisation_line(lines[0])):
        return firm_sender(pages)  # the line below a date line may be the reader or the subject
    msg = MESSAGE.match(lines[0])
    if msg:
        named = re.match(r"^([\w .&-]{2,30}):\s", lines[1]) if len(lines) > 1 else None
        if named:
            return _fact(named.group(1).strip(), first_page, lines[1][:200])
        number = re.search(r"\+?[\d][\d ()/-]{5,}\d", msg.group("from"))
        return _fact((number.group(0) if number else msg.group("from"))[:80].strip(), first_page, lines[0][:200])
    if _is_title(lines[0]):
        for line in lines[1:4]:
            m = BETWEEN.match(line)
            if m:
                return _fact(m.group("name").strip()[:80], first_page, line[:200])
        # a letterhead whose short name looks like a title ("Harbourline Insurance"), the full name below it
        # ("Harbourline Insurance plc"): the full name is the sender (§50)
        first_word = lines[0].split()[0].lower()
        for line in lines[1:4]:
            if _firm_line(line) and line.split()[0].lower() == first_word:
                return _fact(line[:80], first_page, line[:200])
        return None
    speaker = _speaker(lines, first_page)
    if speaker:
        return speaker
    if (_address_line(lines[0]) and not _organisation_line(lines[0])) or (_not_a_name(lines[0]) and not _NOT_A_NAME.match(lines[0])):
        # a letterhead the OCR glued to its address column ("Musikschule Klangwerk Musterstadt e. V. Brunnengasse 5,
        # 12345 Musterstadt Telefon …"): the firm's name up to its legal form. The photo of a letterhead whose address
        # column the OCR reads first ("Sanayi Mah. Enerji Cad. No: 4", §51 tr-01): an address is never the sender; the
        # firm's name is on another line of the page.
        cut = _firm_segment(lines[0])
        return _fact(cut, first_page, lines[0][:200]) if cut else firm_sender(pages)
    if _not_a_name(lines[0]):
        return None
    name = re.split(r"\s+[-–|·]\s+", lines[0])[0].strip()  # "Finanzamt Rheinstadt - Vollstreckungsstelle"
    name = _LOGO_NOISE.sub("", name) or name
    return _fact(name[:80], first_page, lines[0][:200])


# Address and contact lines of a letterhead, in the six languages: "Sanayi Mah. Enerji Cad. No: 4", "Brunnengasse 5",
# "27 Mill Road", "Flat 3", "12 rue de la Paix", "C/ Mayor 5", "Via Roma 12", "12345 Musterstadt", "Telefon 0123 …".
# Street words need a house number on the line, so a firm called "Via Verde" or "Court Services" is no address.
_ADDRESS = re.compile(
    r"\b(?:mah(?:alle(?:si)?)?|cad(?:de(?:si)?)?|sok(?:a[kğg]ı?)?|bulvar[ıi]?|blv)\.?\s.*\d|\bno\s?:\s?\d|"
    r"[^\W\d_](?:stra(?:ß|ss)e|str\.|weg|gasse|allee|platz|chaussee)\s+\d|"
    r"^\s*\d+[a-z]?,?\s+(?:[^\W\d_][\w'’-]*\s+){1,4}(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr|way|close|"
    r"court|place|crescent|terrace|row|square)\b|"
    r"^\s*(?:flat|apartment|apt\.?|suite|unit)\s+\d|\bp\.?\s?o\.?\s+box\b|^\s*postfach\b|"
    r"^\s*\d{1,4}(?:\s?(?:bis|ter))?,?\s+(?:rue|avenue|av\.|boulevard|bd|place|chemin|all[ée]e|impasse|quai|route)\b|"
    r"^\s*(?:c/|calle|avda\.?|avenida|plaza|paseo|camino|ronda|via|viale|piazza|corso|largo|vicolo)\s+\S.*\d|"
    r"^\s*\d{4,5}\s+[^\W\d_]{3,}|"
    r"^\s*(?:tel(?:efon|éfono|efono|\.)?|phone|fax|e-?mail|www\.|https?://|[çc]a[ğg]r[ıi] merkezi)"
    # Arabic, Persian, Chinese and Japanese addresses: "\u0634\u0627\u0631\u0639 …", "\u0635.\u0628. 00000", "\u062e\u06cc\u0627\u0628\u0627\u0646 … \u067e\u0644\u0627\u06a9 12", "〒000-0000", "…路88号", "邮编"
    + (rf"|(?:{locale_rules.ADDRESS_LINE})" if locale_rules.ADDRESS_LINE else ""), re.IGNORECASE)


def _address_line(line: str) -> bool:
    """A line of an address or of contact details, never a sender: "Sanayi Mah. Enerji Cad. No: 4", "Brunnengasse 5"."""
    return bool(_ADDRESS.search(line)) and not _firm_line(line)


def _organisation_line(line: str) -> bool:
    """A name that says it is an organisation's and has no number, though a word of it is also a street's: "Residents of
    Green Lane" in Persian ("\u0647\u06cc\u0626\u062a \u0633\u0627\u06a9\u0646\u0627\u0646 \u06a9\u0648\u0686\u0647 \u0633\u0628\u0632")."""
    return bool(ORGANISATION.search(line)) and not re.search(r"\d|@", line) and len(line.split()) <= 7


_NAME_JOINS = {"&", "+", "und", "and", "et", "y", "e", "ve", "di", "de", "del", "della", "von", "van", "der", "du",
               "la", "le", "les", "el", "-", "–", "·"}


def _name_cased(text: str) -> bool:
    """Every word of a name starts with a capital letter, apart from little joining words: "Kranich & Söhne
    Hausverwaltung" is a name, "Banka havalesi/EFT" is none."""
    words = [w for w in text.split() if re.search(r"[^\W\d_]", w)]
    return bool(words) and all(w[:1].isupper() or w.lower() in _NAME_JOINS for w in words)


def _firm_segment(line: str) -> Optional[str]:
    """The firm's name at the start of a line, up to its legal form: "Musikschule Klangwerk Musterstadt e. V." of
    "Musikschule Klangwerk Musterstadt e. V. Brunnengasse 5, 12345 Musterstadt". None when the line does not start
    with one."""
    m = LEGAL_FORM.search(line)
    if not m or m.start() == 0:
        return None
    head = re.split(r"\s+[-–|·»]\s+", line[:m.start()])[-1].strip()
    head = _LOGO_NOISE.sub("", head) or head
    name = f"{head} {line[m.start():m.end()]}".strip()
    if not 2 <= len(name.split()) <= 7 or not _name_cased(head) or _address_line(head):
        return None
    return name[:80]


# the label in front of a payee in the payment box: "Empfänger Musikschule Klangwerk e. V.", "Alıcı: Martı İletişim A.Ş."
_PAYEE_LABEL = re.compile(r"^(?:empf[äa]nger|zahlungsempf[äa]nger|kontoinhaber|recipient|payee|account (?:name|holder)|"
                          r"b[ée]n[ée]ficiaire|titulaire|beneficiario|titular|intestatario|al[ıi]c[ıi]|hesap sahibi)"
                          r"\s*:?\s+", re.IGNORECASE)


def firm_sender(pages: Dict[int, str]) -> Optional[Dict]:
    """The firm a letter is from when its first line is no name (an address, a glued column): a line of the first page
    that is a firm's name and nothing else ("Omeksehir Elektrik Perakende Satis A.S." in the footer), else the firm's
    name at the start of a line of the letterhead. None when there is none: no sender is better than an address."""
    if not pages:
        return None
    first_page = min(pages)
    lines = [_PAYEE_LABEL.sub("", re.sub(r"\s+", " ", l).strip()) for l in (pages[first_page] or "").splitlines() if l.strip()]
    for line in lines:
        if _firm_line(line) and not _address_line(line):
            name = _LOGO_NOISE.sub("", line) or line
            m = None
            for m in LEGAL_FORM.finditer(name):
                pass
            if _name_cased(name[:m.start()] if m else name):
                return _fact(name[:80], first_page, line[:200])
    for line in lines[:20]:
        cut = _firm_segment(line)
        if cut:
            return _fact(cut, first_page, line[:200])
    # the return address above the window: "Cabinet dentaire des Remparts - 5 rue des Remparts - 99000 Villexemple"
    for line in lines[:20]:
        parts = [x.strip() for x in re.split(r"\s+[-–|·»]\s+", line) if x.strip()]
        if len(parts) >= 2 and _address_line(parts[1]) and not _address_line(parts[0]) \
                and 2 <= len(parts[0].split()) <= 7 and parts[0][:1].isupper() and not re.search(r"\d", parts[0]):
            return _fact(parts[0][:80], first_page, line[:200])
    return None


# A recording written down ("[00:00:00] Guten Abend, … hier spricht Sabine Albers, die Klassenlehrerin von Lea."): the
# person who introduces themselves at the start is who the recording is from (§51, de-10).
_TRANSCRIPT_LINE = re.compile(r"^\[\d{2}:\d{2}:\d{2}\]\s")
_SPEAKER = re.compile(
    r"\b(?:hier (?:spricht|ist)|mein name ist|this is|my name is|je m['’]appelle|le habla|me llamo|mi chiamo|"
    r"benim adım|adım)\s+(?P<name>(?:(?:Dr\.|Frau|Herr|Mrs?\.|Ms\.|Madame|Monsieur|Señora?|Signora?)\s+)?"
    r"[A-ZÄÖÜÉÈÁÍÓÚÇŞİ][\w'’-]+(?:\s+[A-ZÄÖÜÉÈÁÍÓÚÇŞİ][\w'’-]+){1,2})")


def _speaker(lines: List[str], page: int) -> Optional[Dict]:
    """The person who introduces themselves in the first lines of a recording written down, or None."""
    if not lines or not _TRANSCRIPT_LINE.match(lines[0]):
        return None
    for line in lines[:3]:
        m = _SPEAKER.search(line)
        if m:
            return _fact(m.group("name").strip()[:80], page, line[:200])
    return None


# OCR of a logo in front of the letterhead: "Oo Orneksehir Elektrik A.S.", "© Stadtwerke …", "» Sampleton …"
_LOGO_NOISE = re.compile(r"^(?:[^\w\s]{1,3}|(?=[A-Za-z]{1,2}\b)(?![A-Z]{1,2}\b)[A-Za-z]{1,2})\s+(?=[^\W\d_]{4,})")


# First lines of files that are not letters (seen on a real PC, 12 Nov 2026): "# Project card" (Markdown),
# "<catalog><product id=…" (XML), "Sheet: Inventory" (a spreadsheet as text), "2026-11-07 02:00:01 INFO backup
# started" (a log), "Columns: supplier,city,…" (a CSV file), '"service": "billing-api",' (JSON), "The image shows a
# photograph of …" (the description of a photo), or a sentence.
_NOT_A_NAME = re.compile(r"^\s*([#<{\[|>*=\"']|(sheet|tabelle|feuille|hoja|foglio|sayfa)\s*:|(columns|spalten|colonnes|columnas|colonne|sütunlar)\s*:|"
                         r"\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}|"
                         r"(the|this|a|an) (image|photo|picture|screenshot)\b|(das|dieses|ein) (bild|foto)\b|auf dem (bild|foto)\b|"
                         r"(l['’]image|cette image|la photo|une photo|la imagen|esta imagen|una foto|una imagen|l['’]immagine|"
                         r"questa immagine|una foto|bu (resim|görsel|fotoğraf))\b)",
                         re.IGNORECASE)


_ARABIC_LETTER = re.compile("[\u0621-\u064a\u066e-\u06d3]")


def _not_a_name(line: str) -> bool:
    """A first line that cannot be a sender: markup, a log line, a photo description or a whole sentence."""
    # a PDF can put spaces inside Arabic words ("\u0627\u0644\u062f\u0631\u0639 \u0644\u0644 \u062a \u0623\u0645 \u064a \u0646 \u0627\u0644 \u062a\u0643\u0627 \u0641 \u0644 \u064a"): one or two letters alone are no word
    words = [w for w in line.split() if not (len(w) <= 2 and _ARABIC_LETTER.match(w))]
    return bool(_NOT_A_NAME.match(line)) or len(words) > 8 or (
        len(words) >= 5 and line.rstrip().endswith(".") and not _firm_line(line))


def written_on(pages: Dict[int, str]) -> Optional[Dict]:
    """The date the letter was written: "Datum: 03.11.2026", "Date: 11/03/2026" or "Rheinstadt, 03.11.2026"."""
    for page in sorted(pages):
        found = letter_date_line(pages[page] or "")
        if found:
            return _fact(found[0], page, found[1][:200])
    return None


def references(pages: Dict[int, str]) -> List[Dict]:
    """Customer, invoice, contract, policy, tax and file numbers. A value needs a digit; IBANs are listed apart."""
    out, seen = [], set()
    for page in sorted(pages):
        text = pages[page] or ""
        banks = {a["key"] for a in bank_accounts(text)}  # "Account number: 123456789" next to a routing number is a bank account
        for kind, rx in _REF_RES:
            for m in rx.finditer(text):
                value = m.group("v").strip(" .,;:)(-/")
                # "Kundennummer 4400-118-27 Datum" -> stop at a word without digits
                parts = value.split(" ")
                while len(parts) > 1 and not re.search(r"\d", parts[-1]):
                    parts.pop()
                value = " ".join(parts)
                if m.group("label") in ("编号", "流水号") and any(p.fullmatch(value) for p in DATE_PATTERNS):
                    continue  # "编号 2026-11-20" is a day; a file number may look like one ("Aktenzeichen 1405/08/27")
                if not re.search(r"\d", value) or len(value) < 3 or ibans(value) or re.sub(r"\D", "", value) in banks:
                    continue
                key = re.sub(r"\W", "", value).upper()  # the same number under two labels is listed once, the more specific label first
                if key in seen:
                    continue
                seen.add(key)
                out.append(_fact(value, page, _line_of(text, m.start(), m.end()), kind=kind, label=m.group("label")))
    return out


def amounts(pages: Dict[int, str], limit: int = 12) -> List[Dict]:
    """Amounts of money with their line. value is as the document writes it plus the currency code ("1.234,56 EUR",
    "$1,234.56" -> "1,234.56 USD"); number is the same value as "1234.56". role "fee" for fees, "old" for an amount
    that was replaced ("statt bisher 4,90 EUR") and "rate" for a price per unit ("£3.00/m³", "0,32 €/kWh"), so they
    are not taken for what is due. total is True for the sum to pay under its label ("Total due £63.40",
    "Gesamtbetrag: 84,20 EUR"): it comes first, and the same sum written again ("Subtotal £63.40", "the total due of
    63.40 GBP") is not listed a second time."""
    found, seen = [], set()
    for page in sorted(pages):
        text = pages[page] or ""
        for m in AMOUNT.finditer(text):
            value = _amount_text(m)
            line = _line_of(text, m.start(), m.end())
            if (value, line) in seen:
                continue
            seen.add((value, line))
            before = text[max(0, m.start() - 30):m.start()]
            role = "old" if OLD_BEFORE.search(before) else ("fee" if _is_fee(text, m) else ("rate" if is_rate(text, m) else None))
            _, number, currency = amount_parts(m)
            found.append(_fact(value, page, line, role=role, number=number, currency=currency,
                               total=role is None and is_total(text, m)))
            if len(found) >= 400:  # a letter has a few; a long table is cut, as before
                break
    totals = {(a["number"], a["currency"]) for a in found if a["total"]}
    out, listed = [], set()
    for a in [a for a in found if a["total"]] + [a for a in found if not a["total"]]:
        key = (a["number"], a["currency"])
        if a["role"] is None and key in totals:
            if key in listed:
                continue  # the total once
            listed.add(key)
        out.append(a)
    return out[:limit]


def accounts(pages: Dict[int, str]) -> List[Dict]:
    """Bank accounts: IBAN, and where the letter names them US routing and account numbers, UK sort codes and
    account numbers, Australian BSB, and BIC/SWIFT. kind says which."""
    out, seen = [], set()
    for page in sorted(pages):
        text = pages[page] or ""
        for acc in bank_accounts(text):
            if (acc["kind"], acc["key"]) in seen:
                continue
            seen.add((acc["kind"], acc["key"]))
            out.append(_fact(acc["value"], page, _line_of(text, acc["start"], acc["end"]), kind=acc["kind"]))
    return out


def dates(pages: Dict[int, str], added=None) -> List[Dict]:
    """The dates of a letter (dates_service.letter_dates); added: the day the document was added."""
    return [_fact(f.date, page, f.text, kind=f.kind, amount=f.amount, time=f.time, line=f.line,
                  **({"ambiguous": True, "readings": f.readings, "literal": f.literal} if f.ambiguous else {}),
                  **({"impossible": True} if f.impossible else {}),
                  **({"notice": f.notice} if f.notice else {}), **({"cancel": True} if f.cancel else {}))
            for page, f in letter_dates(pages, added)]


def _norm(value: str) -> str:
    """Letters and digits only, without accents, so a photo and a PDF of the same letter match."""
    return re.sub(r"[^0-9a-z]", "", locale_rules.strip_accents(value or ""))


_STOP = {"für", "fuer", "der", "die", "das", "des", "und", "von", "vom", "the", "of", "and", "for", "&", "-",
         "le", "la", "les", "du", "de", "des", "et", "el", "los", "las", "del", "y", "il", "lo", "gli", "di", "della", "e", "ve"}


def case_key(facts: Dict) -> Optional[str]:
    """What groups letters into one case: the sender, so every letter of "Finanzamt Rheinstadt" is together.
    The two first words are used ("Finanzamt Rheinstadt - Vollstreckungsstelle" and "Finanzamt Rheinstadt" match)."""
    s = facts.get("sender")
    if not s:
        return None
    words = [w for w in re.findall(r"[\w+]+", s["value"].lower()) if w not in _STOP]
    return " ".join(words[:2]) or None


# Files that are data, notes or program code, never letters, whatever dates they contain (MSI test, 15 Nov 2026:
# an app.log counted as a new letter and its timestamp showed as an expired deadline).
NOT_LETTER_EXTENSIONS = frozenset({
    ".log", ".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".env", ".properties", ".md", ".markdown", ".rst", ".sql", ".py", ".js", ".mjs", ".ts", ".jsx", ".tsx", ".java",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".sh", ".bat", ".ps1", ".css", ".scss", ".kt",
    ".swift", ".lua", ".r",
})
_STRUCTURE_START = re.compile(r"^\s*(\{|\[\s*[\[{\"]|<\?xml|<!doctype|<[A-Za-z][\w:.-]*[\s/>])", re.IGNORECASE)


# "The image shows a photograph of a meeting room sign ...": what the vision model wrote about a photo
_PHOTO_DESCRIPTION = re.compile(r"^\s*(the|this|a|an) (image|photo|picture|screenshot)\s+(shows|depicts|contains|is)\b|"
                                r"^\s*(das|dieses|ein) (bild|foto)\s+(zeigt|enthält|ist)\b", re.IGNORECASE)


def machine_file_name(filename: Optional[str]) -> bool:
    """True for a file type that is data, a note format or program code: .log, .csv, .json, .xml, .yaml, .md, …"""
    name = (filename or "").strip().lower()
    return "." in name and "." + name.rsplit(".", 1)[1] in NOT_LETTER_EXTENSIONS


def machine_text(full: str) -> bool:
    """True when the text is a log (half of its lines start with a bare timestamp or a log level), JSON/XML structure
    or the description of a photo, whatever the file is called. A letter has none of these."""
    lines = [l for l in (full or "").splitlines() if l.strip()]
    if not lines:
        return False
    if _PHOTO_DESCRIPTION.match(lines[0]):
        return True
    if _STRUCTURE_START.match(lines[0]) and (len(lines) > 1 or lines[0].rstrip().endswith(("}", "]", ">"))):
        return True
    return len(lines) >= 2 and sum(1 for l in lines if is_log_line(l)) * 2 >= len(lines)


# A book, a manual or a long report is no letter (MSI test of 2.3.0, N30: Moby-Dick was an "invoice" from
# "MOBY-DICK;" with "1,000,000 GBP" and a scam badge, Effi Briest too, in the inbox among the new letters). The same
# limits as for the layered summaries (summaries.MIN_PAGES, MIN_CHARS): letters, bills and notices are far shorter.
LONG_PAGES = 30
LONG_CHARS = 60_000


def is_long_document(pages: Dict[int, str]) -> bool:
    """True for a document of LONG_PAGES pages or LONG_CHARS characters of text: a book, manual or report."""
    texts = {p: t for p, t in (pages or {}).items() if (t or "").strip()}
    numbered = [p for p in texts if isinstance(p, int)]
    return (max(numbered, default=0) >= LONG_PAGES or len(texts) >= LONG_PAGES
            or sum(len(t) for t in texts.values()) >= LONG_CHARS)


def is_machine_document(pages: Dict[int, str], filename: Optional[str] = None) -> bool:
    """A log, table, JSON, XML, YAML, Markdown note, photo description or program code: never a letter, and its dates are not deadlines."""
    return machine_file_name(filename) or machine_text("\n".join((pages or {})[p] or "" for p in sorted(pages or {})))


def document_facts(pages: Dict[int, str], filename: Optional[str] = None, added=None) -> Dict:
    """All facts of one document; pages is {page number (1-based): text}. The file name is used to recognise files
    that are never letters (a log, a table, JSON, Markdown, program code). added: the day the document was added (a date
    without a year in a letter without a date is counted from it)."""
    # Persian, Arabic-Indic and full-width digits as Latin ones (one character for one): "\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644" is 751,000 IRR
    pages = {p: locale_rules.normalize_digits(t) for p, t in (pages or {}).items() if (t or "").strip()}
    full = "\n".join(pages[p] for p in sorted(pages))
    if is_long_document(pages):
        # no letter: no kind, sender, amounts or dates, and no scam signs (a novel's "a million pounds" is no demand).
        # The checks are not run over the whole book either (7 s for Moby-Dick, on every home page): the passages a
        # chat answer uses are checked for instructions to an AI and hidden text as before (chat._document_warnings).
        return {"type": None, "sender": None, "date": None, "references": [], "amounts": [], "accounts": [], "dates": [],
                "warnings": [],
                "fingerprint": hashlib.sha1(_norm(full)[:4000].encode()).hexdigest() if full else None,
                "letter": False, "long": True, "case": None}
    machine = machine_file_name(filename) or machine_text(full)
    facts = {
        "type": None if machine else doc_type(pages),
        "sender": None if machine else sender(pages),
        "date": None if machine else written_on(pages),
        "references": [] if machine else references(pages),
        "amounts": [] if machine else amounts(pages),
        "accounts": [] if machine else accounts(pages),
        "dates": [] if machine else dates(pages, added),
        "warnings": sorted({f["kind"] for f in findings([{"file": "-", "text": full}])
                            if f["kind"] in ("scam_signs", "ai_instructions", "hidden_text")}),
        # the same letter as a photo and as a PDF has the same text after OCR noise is removed
        "fingerprint": hashlib.sha1(_norm(full)[:4000].encode()).hexdigest() if full else None,
    }
    # Only letters get a sender, a case and a place among the new letters of the inbox. A note, a manual, a
    # spreadsheet or a photo has none of these, and its first line is not a sender.
    facts["letter"] = bool(facts["type"] or facts["references"] or facts["date"] or facts["dates"] or facts["accounts"]
                           or facts["warnings"])
    if not facts["letter"]:
        facts["sender"] = None
    facts["case"] = case_key(facts)
    return facts


def amount_change(facts: Dict) -> Optional[Dict]:
    """The change a rent increase or a change of prices announces: {"old", "new", "increase"}, each one of the letter's
    amounts, when the letter names all three (738,00 EUR, 820,00 EUR, 82,00 EUR). By the numbers only, so it is the
    same in every language: two amounts of one currency, the old one first and the new one right behind it (only
    the difference may stand between them: "640,00 / 14,08 / 654,08"), and an amount that is their difference. So the
    rent plus the operating costs ("738,00 + 210,00 = 948,00", three lines apart) is no change.
    None for other letters, and when the letter does not name the three (scenario round 50: the reply to the Kranich
    rent increase objected to "738,00 EUR", the old rent)."""
    from decimal import Decimal, InvalidOperation
    if ((facts or {}).get("type") or {}).get("value") not in CHANGE_KINDS:
        return None
    found = []
    for a in facts.get("amounts", []):
        if a.get("role") == "fee":
            continue
        try:
            found.append((Decimal(str(a.get("number"))), a))
        except (InvalidOperation, ValueError):
            continue
    for i, (old, a_old) in enumerate(found):
        for j in (i + 1, i + 2):
            if j >= len(found):
                break
            new, a_new = found[j]
            if new <= old or a_new.get("currency") != a_old.get("currency"):
                continue
            diff = new - old
            if j == i + 2 and found[i + 1][0] != diff:
                continue
            if diff >= old:
                continue  # an increase is less than the old amount (210,00 + 738,00 = 948,00 is a sum of two parts)
            hit = next((a for n, a in found if n == diff and a is not a_old and a is not a_new
                        and a.get("currency") == a_old.get("currency")), None)
            if hit:
                return {"old": a_old, "new": a_new, "increase": hit}
    return None


_CACHE: Dict[str, Dict] = {}


def document_facts_cached(pages: Dict[int, str], filename: Optional[str] = None, added=None) -> Dict:
    from datetime import date
    # without a day the dates are counted from today, which another day must not find in the cache
    day = str(day_of(added) or date.today())
    key = hashlib.sha1(repr((sorted((pages or {}).items()), filename, day)).encode("utf-8", "ignore")).hexdigest()
    if key not in _CACHE:
        if len(_CACHE) > 5000:
            _CACHE.clear()
        _CACHE[key] = document_facts(pages, filename, added)
    return _CACHE[key]
