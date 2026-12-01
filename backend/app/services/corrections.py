"""Letters that replace earlier ones: a corrected bill and the bill it corrects.

Scenario round §49 (2.6.1): only the English corrected phone bill was marked as replacing the earlier one. The German,
French and Italian corrections were missed, and the old bills stayed in the inbox and the payment list:
  - "Diese Rechnung ersetzt die Rechnung Nr. ZM-2026-1187 vom 12.11.2026": the "." of "Nr." ended the sentence before
    the date;
  - "Cette facture annule et remplace la facture n° FB-2611-30482 du 12/11/2026": the letters' own dates ("Date de
    facture" with the date on the next line) were not read, so the dates could not be compared;
  - "Sostituisce e annulla la bolletta n. LE-26-0918832 del 12/11/2026": both at once.

A letter replaces an earlier one only when it says so about a bill (locale_rules "replaces_bill", "bill_replaced",
"corrected_bill", ten languages). A word of correction next to the number of a bill is not enough: a partial credit, an
instalment plan, a corrected address, a new bank account, a reimbursed fee, a notice that does NOT replace the bill hid
9 of 20 bills that were still due from the inbox's dates, the deadlines, the payments and the tax package. Then
  1. it names the earlier letter's own number ("FB-2611-30482", which is not "FB-2611-30482-R"), and both letters come
     from the same sender (the first line, or the same customer number); or
  2. it names the earlier letter's date, and both letters come from the same sender, and the numbers do not say that
     another bill of that day is meant; or
  3. it names neither but calls itself a corrected bill ("facture rectificative", "düzeltme faturası"), and the earlier
     letter is the latest one before it from the same sender to the same customer number.
When it is not clear, both letters stay visible: a bill shown once too often can be checked, a hidden one is not paid.
Rules only, no model call; the same for every place that reads letters.
"""
import re
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Sequence, Set

from app.services.dates_service import AMOUNT, _first_date, date_order, find_dates, letter_date, sender
from app.services.document_checks import sender_key
from app.services.locale_rules import DATA, REFERENCE_LABELS, RULES, rule

_LATIN = ("de", "en", "fr", "es", "it", "tr")


def _words(name: str):
    """A rule as one expression: whole words in Latin script; in the others words stand next to each other or with
    particles in front, so no word limits there."""
    others = rule(name, [c for c in DATA if RULES.get(name, {}).get(c)])
    latin = "|".join(f"(?:{RULES[name][c]})" for c in _LATIN if RULES[name].get(c))
    return rf"(?<!\w)(?:{latin})(?!\w)" + (f"|{others}" if others else "")


def _each(name: str):
    """One expression per language (named groups may not repeat in one expression)."""
    return [re.compile(rf"(?<!\w)(?:{RULES[name][c]})(?!\w)", re.IGNORECASE) for c in _LATIN if RULES[name].get(c)]


# what the letter says about the bill it replaces; the text is read with single spaces (_one_line)
REPLACES_BILL = re.compile(_words("replaces_bill"), re.IGNORECASE)
BILL_REPLACED = _each("bill_replaced")
# a letter that calls itself a corrected bill
CORRECTED_LETTER = re.compile(_words("corrected_bill"), re.IGNORECASE)
# ... by these words only when it also names an amount ("Korrektur der Rechnung 4711: Ihr Name war falsch geschrieben")
WEAK_TITLE = re.compile(r"^(?:korrektur |correction |rectification )", re.IGNORECASE)
DISREGARD = re.compile(_words("disregard_bill"), re.IGNORECASE)
STAYS_DUE = re.compile(_words("bill_stays_due"), re.IGNORECASE)
NOT_MEANT = re.compile(_words("bill_not_meant"), re.IGNORECASE)
TITLE_LEAD = 30  # characters in front of "Rechnungskorrektur" in its heading ("Stornierung und Rechnungskorrektur")
NOT_BEFORE = re.compile(r"(?:(?<!\w)(?:nicht|not|non|no|ne|n['’])" + "".join(f"|{RULES['not_before'][c]}" for c in DATA if RULES["not_before"].get(c)) + r")\s*$",
                        re.IGNORECASE)
NOT_BEHIND = re.compile("|".join(RULES["not_behind"][c] for c in DATA if RULES["not_behind"].get(c)) or "(?!)", re.IGNORECASE)
# in front of the date of the replaced letter: "vom", "of", "dated", "du", "del", "in data", "de fecha"
DATE_OF = re.compile(rf"(?<!\w)(?:{rule('replaces_of')}|{rule('document_date_ref')})\s+", re.IGNORECASE)
DATE_BEHIND = re.compile(r"\s*tarihli\b", re.IGNORECASE)
# the letter's own number: the label at the start of a line, the number behind it or on the next line
OWN_NUMBER = re.compile(r"^[ \t]*(?:" + dict(REFERENCE_LABELS)["invoice_number"] + r")(?![^\W\d_])[ \t]*[:：#.°º]*[ \t]*\n?[ \t]*(?P<v>[A-Za-z0-9][A-Za-z0-9/-]{3,})[ \t]*$",
                        re.IGNORECASE | re.MULTILINE)
CUSTOMER = re.compile(rf"(?<!\w)(?:{rule('customer_number_label')})(?!\w)[ \t]*[:#]?[ \t]*\n?[ \t]*(?P<v>[^\n]{{3,40}})",
                      re.IGNORECASE)
# the label of the letter's date on a line of its own, the date on the next line ("Date de facture\n12/11/2026",
# "Data emissione\n12/11/2026"); dates_service.letter_date reads the label and the date on one line
DATE_LABEL_LINE = re.compile(rf"^[ \t]*(?:{rule('letter_date_label')})(?:[ \t]+[^\W\d_]+){{0,2}}[ \t]*:?[ \t]*$",
                             re.IGNORECASE | re.MULTILINE)
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9/-]*")
A_DATE = re.compile(r"^\d{1,4}[./-]\d{1,2}[./-]\d{1,4}$")
# where a sentence ends: ". " after a word of four letters or a number, not after "Nr." or "n." ("bolletta n. LE-26-…")
SENTENCE_END = re.compile(r"(?:(?<=[^\W\d_]{4})|(?<=\d))[.;!?](?=\s+[^\W\d_])|\n\s*\n")
WINDOW = 120


def _flat(text: str) -> str:
    # a number cut at the end of a line ("LE-26-\n0918832") is one number again
    return re.sub(r"(?<=[A-Za-z0-9])-[ \t]*\n[ \t]*(?=[A-Za-z0-9])", "-", text or "")


def _norm(token: str) -> str:
    return re.sub(r"[\s.]", "", token).strip("-/").upper()


def _is_reference(token: str) -> bool:
    """A letter's number ("ZM-2026-1187", "MRT2026001174520", "FB-2611-30482"), not a date, a year or a postcode."""
    token = token.strip("-/")
    digits = sum(c.isdigit() for c in token)
    if len(token) < 5 or digits < 3 or A_DATE.match(token):
        return False
    if token.isdigit():
        return len(token) >= 6
    # an IBAN is an account, not a letter
    return not re.match(r"^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$", token.upper())


def references(text: str) -> Set[str]:
    return {_norm(t) for t in TOKEN.findall(_flat(text)) if _is_reference(t)}


def customer_numbers(text: str) -> Set[str]:
    """The customer, account or contract numbers of a letter, written without spaces ("FB-0071 4430" -> "FB-00714430")."""
    out = set()
    for m in CUSTOMER.finditer(_flat(text)):
        value = re.match(r"[A-Za-z0-9][A-Za-z0-9 ./-]*", m.group("v").strip())
        if not value:
            continue
        number = _norm(re.split(r"\s{2,}", value.group(0))[0])
        if len(number) >= 4 and sum(c.isdigit() for c in number) >= 3:
            out.add(number)
    return out


def written(text: str) -> Optional[str]:
    """The date the letter was written, ISO: "Datum: 12.11.2026", or the label on a line and the date on the next."""
    found = letter_date(text)
    if found:
        return found
    order = date_order(text or "")
    for m in DATE_LABEL_LINE.finditer(text or ""):
        rest = text[m.end():].lstrip("\n")
        line = rest.split("\n", 1)[0]
        d = _first_date(line, order)
        if d:
            return d.isoformat()
    return None


def _sentence(text: str, start: int, end: int):
    """The part of the sentence after the word and, for Turkish, the part before it."""
    after = text[end:end + WINDOW]
    stop = SENTENCE_END.search(after)
    after = after[:stop.start()] if stop else after
    before = text[max(0, start - WINDOW):start]
    if start > WINDOW:
        before = before[next((i for i, ch in enumerate(before) if ch.isspace()), len(before)):]  # no half number
    # the sentence starts after the last sentence end, or at a line that starts with a capital ("Bu fatura, …")
    stops = list(SENTENCE_END.finditer(before)) + list(re.finditer(r"\n(?=[A-ZÄÖÜÇĞİŞ])", before))
    before = before[max(s.end() for s in stops):] if stops else before
    return before, after


@dataclass
class Correction:
    refs: Set[str] = field(default_factory=set)   # numbers of the letters it replaces
    dates: Set[str] = field(default_factory=set)  # dates of the letters it replaces, ISO
    titled: bool = False                          # it calls itself a corrected bill


def _one_line(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"(?<=\S)\s*\n\s*\n\s*", " ¶ ", _flat(text)))


def _add(out: Correction, part: str, order, turkish: bool = False):
    part = part.split("¶")[0]  # an empty line ends what belongs together
    out.refs |= {_norm(t) for t in TOKEN.findall(part) if _is_reference(t)}
    for d in DATE_OF.finditer(part):
        when = _first_date(part[d.end():d.end() + 30], order)
        if when:
            out.dates.add(when.isoformat())
            break
    if turkish:
        for d in DATE_BEHIND.finditer(part):
            when = _first_date(part[max(0, d.start() - 22):d.start()], order)
            if when:
                out.dates.add(when.isoformat())


def correction(text: str) -> Optional[Correction]:
    """What a letter says it replaces, or None when it replaces nothing (also when the old bill stays due)."""
    flat = _one_line(text)
    if STAYS_DUE.search(flat):
        return None
    order = date_order(text)
    out, found = Correction(), False
    for m in REPLACES_BILL.finditer(flat):
        _, after = _sentence(flat, m.start(), m.end())
        if NOT_BEFORE.search(flat[max(0, m.start() - 16):m.start()]) or NOT_BEHIND.search(after):
            continue
        found = True
        # the Japanese words hold the number themselves
        _add(out, m.group(0) + " " + after if not m.group(0)[-1:].isascii() else after, order)
    for pattern in BILL_REPLACED:
        for m in pattern.finditer(flat):
            found = True
            _add(out, next(v for k, v in m.groupdict().items() if v), order, turkish=True)
    for m in CORRECTED_LETTER.finditer(flat):
        # a heading or the start of a line or sentence, not "you ask us for a corrected invoice", "a corrected invoice follows"
        lead = re.split(r"[.!?:;¶]\s|¶", flat[:m.start()])[-1]
        if not _starts_a_line(text, m.group(0)) and len(lead.strip()) > 12:
            continue
        if WEAK_TITLE.match(m.group(0)) and not AMOUNT.search(text or ""):
            continue
        found = out.titled = True
        _, after = _sentence(flat, m.start(), m.end())
        _add(out, after, order)
    if out.titled:  # "Corrected invoice. Please disregard invoice 4711."
        for m in DISREGARD.finditer(flat):
            before, after = _sentence(flat, m.start(), m.end())
            _add(out, before[-60:].split("¶")[-1], order, turkish=True)
            _add(out, after[:60], order)
    if not found:
        return None
    for sentence in re.split(r"(?<=[^\W\d_]{4}[.!?。])\s+|¶", flat):
        if NOT_MEANT.search(sentence):
            out.refs -= {_norm(t) for t in TOKEN.findall(sentence) if _is_reference(t)}
    # the customer number is on every letter of the sender, it names none of them ("FB-0071 4430", "FB00714430")
    customers = {re.sub(r"[^A-Z0-9]", "", c) for c in customer_numbers(text)}
    out.refs = {r for r in out.refs if not any(c.startswith(re.sub(r"[^A-Z0-9]", "", r)) for c in customers)}
    out.refs -= own_numbers(text)
    return out


def _starts_a_line(text: str, words: str) -> bool:
    pattern = r"\s+".join(re.escape(w) for w in words.split())
    return bool(re.search(rf"(?m)^[^\n.!?:,]{{0,{TITLE_LEAD}}}(?<!\w){pattern}", _flat(text), re.IGNORECASE))


def own_numbers(text: str) -> Set[str]:
    """The numbers a letter gives itself ("Rechnungsnummer: ZM-2026-1187" on a line of its own)."""
    return {_norm(m.group("v")) for m in OWN_NUMBER.finditer(_flat(text)) if _is_reference(m.group("v"))}


@dataclass
class Letter:
    text: str
    sender: str
    key: str
    written: Optional[str]
    refs: Set[str]
    customers: Set[str]
    correction: Optional[Correction]
    own: Set[str] = field(default_factory=set)
    amounts: Set[str] = field(default_factory=set)


def letter(text: str) -> Letter:
    text = _flat(text)
    return Letter(text=text, sender=sender(text), key=sender_key(text), written=written(text), refs=references(text),
                  customers=customer_numbers(text), correction=correction(text), own=own_numbers(text),
                  amounts={re.sub(r"\D", "", m.group(0)) for m in AMOUNT.finditer(text or "")})


def _same_sender(a: Letter, b: Letter) -> bool:
    return bool(a.sender and a.sender == b.sender) or bool(a.key and len(a.key) >= 6 and a.key == b.key)


def _same_party(a: Letter, b: Letter) -> bool:
    return _same_sender(a, b) or bool(a.customers & b.customers)


def _earlier(old: Letter, new: Letter) -> bool:
    return not (old.written and new.written and old.written > new.written)


def _form(ref: str) -> str:
    return re.sub(r"\d", "0", ref)


def _has_something_new(new: Letter, old: Letter) -> bool:
    """The letter that replaces a bill is a bill itself: with its own number, or with an amount the old one does not name.
    Else the old bill would leave the lists and nothing would stand in its place."""
    return bool(new.own - old.refs or new.amounts - old.amounts)


def replaces(new: Letter, old: Letter) -> bool:
    """Rules 1 and 2: the correction new names old by its number or by its date."""
    c = new.correction
    if not c or old is new or not _earlier(old, new) or not _has_something_new(new, old):
        return False
    named = c.refs & old.refs
    if old.correction:
        named -= old.correction.refs  # another correction of the same bill only names it, it is not that bill
    if old.own:
        named &= old.own  # it only mentions the replaced bill (a letter about it), it is another one
    elif any(_form(r) == _form(n) for n in named for r in old.refs - named - old.customers - new.refs):
        return False  # a statement or reminder that lists several bills is none of them
    if named and _same_party(new, old):
        return True
    if not (old.written and old.written in c.dates and _same_sender(new, old)):
        return False
    # the date alone: not when the numbers say that another bill of that day is meant
    return not c.refs or not (old.own or {r for r in old.refs if _form(r) in {_form(x) for x in c.refs}})


def replaced_flags(texts: Sequence[Optional[str]]) -> List[bool]:
    """For each text (None for a document that is no letter, a book for example): True when a later letter replaces
    it."""
    letters = [letter(t) if t else None for t in texts]
    flags = [False] * len(letters)
    for j, new in enumerate(letters):
        if not new or not new.correction:
            continue
        hit = False
        for i, old in enumerate(letters):
            if old and i != j and replaces(new, old):
                flags[i] = hit = True
        c = new.correction
        # it names a number: then that letter is meant, and it is not here
        if hit or not c.titled or c.refs:
            continue
        # rule 3: "facture rectificative" without the old number: the latest earlier letter of the same sender to the
        # same customer number
        if not new.written or not new.customers:
            continue
        candidates = [(old.written, i) for i, old in enumerate(letters)
                      if old and i != j and old.written and old.written < new.written and not old.correction
                      and _same_sender(new, old) and old.customers & new.customers and _has_something_new(new, old)
                      and (date.fromisoformat(new.written) - date.fromisoformat(old.written)).days <= 120]
        if candidates:
            flags[max(candidates)[1]] = True
    return flags


# words a correction contains, for the search in the index (Chroma's $contains is case-sensitive; the stems cover
# "Korrigierte" and "korrigiert", "Sostituisce" and "sostituisce", "Düzeltme" and "düzeltme")
INDEX_WORDS = ["ersetz", "orrigiert", "orrektur", "erichtigt", "eplace", "eplacing", "upersede", "orrected", "orrection", "mended",
               "evised", "emplac", "ectificati", "ectifié", "orrigée", "ustitu", "eemplaza", "orregida", "ostitui", "ettifica", "orretta",
               "yerine geç", "üzelt"] + [w for c in DATA for w in DATA[c].get("correction_index", [])]


# written behind the amounts and deadlines of a replaced letter in the text the model reads (chat._ws_passage): a small
# model that was only told once, above the letter, still called its amount payable
VOID_AMOUNT = " [replaced: no longer due]"
VOID_DATE = " [replaced: no longer applies]"
_WRITTEN_DATE = re.compile(r"(?<![\d./-])\d{1,4}[./-]\d{1,2}[./-]\d{2,4}(?![\d/-]|\.\d)|(?<!\d)\d{1,2}\.?(?:st|nd|rd|th|er)?[ \u00a0]+[^\W\d_]{3,12}\.?,?[ \u00a0]+\d{4}(?!\d)")


def _void_places(text: str, whole: str) -> dict:
    """{end: (amount or date as written, note)} of the amounts and deadlines of a passage of a replaced letter."""
    over = {d.date for d in find_dates(whole, written=written(whole)) if d.kind in ("deadline", "payment", "objection")}
    order = date_order(whole)
    places = {m.end(): (m.group(0).strip(), VOID_AMOUNT) for m in AMOUNT.finditer(text)}
    for m in _WRITTEN_DATE.finditer(text):
        found = _first_date(m.group(0), order)
        if found and found.isoformat() in over:
            places[m.end()] = (m.group(0).strip(), VOID_DATE)
    return places


def mark_void(text: str, whole: str = "") -> str:
    """The passage of a replaced letter with a note behind each amount and each deadline. whole: the whole letter."""
    places = _void_places(text, whole or text)
    for end in sorted(places, reverse=True):
        text = text[:end] + places[end][1] + text[end:]
    return text


def void_facts(whole: str, limit: int = 3):
    """(amounts, deadlines) of a replaced letter as they are written in it, at most limit of each."""
    places = _void_places(whole, whole)
    amounts, deadlines = (list(dict.fromkeys(places[end][0] for end in sorted(places) if places[end][1] == note))[:limit]
                          for note in (VOID_AMOUNT, VOID_DATE))
    return amounts, deadlines


# the notes above as a model may write them again, and the mark behind a label (chat._ws_passage)
_NOTES = re.compile(r"[ \t ]*\[\s*replaced\s*:\s*no\s+longer\s+(?:due|applies)\s*\]"
                    r"|[ \t ]*\(\s*replaced\s+by\s[^\n]{1,300}?,\s*no\s+longer\s+valid\s*:\s*nothing\s+in\s+it\s+is\s+to\s+be"
                    r"\s+paid\s+or\s+done\s*\)", re.IGNORECASE)
_NOTE_STARTS = tuple(re.sub(r"\s+", "", x).lower() for x in (VOID_AMOUNT, VOID_DATE, "(replaced by "))
_MARK_END = re.compile(r"\(replacedby.*,nolongervalid:nothinginitistobepaidordone\)")
_HELD = 400  # the longest piece of an answer that is held back because it may still become a note


def strip_void(text: str) -> str:
    """The text without the notes of mark_void and the mark of a replaced letter: they are for the model only."""
    return _NOTES.sub("", text or "")


def _may_become_a_note(piece: str) -> bool:
    flat = re.sub(r"\s+", "", piece).lower()
    if any(start.startswith(flat) for start in _NOTE_STARTS):
        return True
    return flat.startswith("(replacedby") and "\n" not in piece.strip() and len(piece) < _HELD and not _MARK_END.match(flat)


class VoidNotes:
    """Takes the notes out of a streamed answer, however the chunks cut them: feed() per chunk, finish() at the end."""

    def __init__(self):
        self.buf = ""

    def feed(self, chunk: str) -> str:
        text = strip_void(self.buf + (chunk or ""))
        at = len(text)
        for i, ch in enumerate(text):
            if ch in "[(" and len(text) - i < _HELD and _may_become_a_note(text[i:]):
                at = i
                break
        # the space in front of a note goes with it
        while at and text[at - 1] in " \t ":
            at -= 1
        self.buf = text[at:]
        return text[:at]

    def finish(self) -> str:
        rest, self.buf = strip_void(self.buf), ""
        # a note the model did not finish
        unfinished = re.match(r"[ \t\u00a0]*(?:\[\s*replaced\s*:|\(\s*replaced\s+by\s[^\n]*,\s*no\s+longer\s+valid)", rest, re.IGNORECASE)
        return "" if unfinished else rest


def lists_several(old_text: str, new_text: str) -> bool:
    """Does old_text name, next to a number the correction new_text names, another number of the same form ("ZW-2026-0614"
    and "ZW-2026-0588")? Then it is a statement or a reminder about several bills, not the bill that is replaced."""
    new, old = letter(new_text), letter(old_text)
    named = new.correction.refs & old.refs if new.correction else set()
    forms = {re.sub(r"\d", "0", r) for r in named}
    return any(re.sub(r"\d", "0", r) in forms for r in old.refs - named - old.customers - new.refs)


def replaces_letter(new_text: str, old_text: str) -> bool:
    """replaces() for the texts of two whole letters."""
    return replaces(letter(new_text), letter(old_text))


def replaces_passage(new_text: str, old_text: str) -> bool:
    """For two passages of the index (the chat): does the correction new_text replace the letter old_text is from?
    A passage often lacks the letterhead, so a long number of the old letter is enough by itself."""
    new, old = letter(new_text), letter(old_text)
    if replaces(new, old):
        return True
    c = new.correction
    if not c or not _earlier(old, new):
        return False
    named = c.refs & old.refs
    if old.correction:
        named -= old.correction.refs
    return any(len(r) >= 8 and any(ch.isalpha() for ch in r) or len(r) >= 10 for r in named)
