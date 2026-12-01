"""The second reader of a letter: the language model on this PC reads it too, and nothing it says is believed.

The rules (facts_service, dates_service) stay the first reader: what they find is word for word in the letter. They miss
things, above all in letters whose words they do not know. The second reader asks the installed local chat model for five
things (sender, date of the letter, sum due, deadlines, reference numbers) and keeps a value only when

  1. the model gave it twice, asked in two different ways (two wordings, two orders of the fields and of the prompt);
  2. it stands literally in the letter: the same date, amount, name or number, whatever digits (Latin, Arabic-Indic,
     Persian, full-width), calendar (Gregorian, Solar Hijri, Japanese era, Chinese numerals) or separators it is written
     with. The code converts and compares, the model only copies;
  3. it stands in a fitting place by the rules: the date of the letter is no deadline, a period, a cancelled appointment or
     a replaced letter's date neither; an amount that was paid, credited, refunded, cancelled, replaced, a fee or a price
     per unit is not the sum due; an address or the person the letter goes to is not its sender.

What passes is compared with the rules (compare): the same value is shown as before; a value the rules did not find is
shown as "please check"; where the two disagree both are shown as "please check". Nothing is replaced, and no reminder,
calendar entry or payment comes from a value the user has not confirmed (second_reader_store, api/dashboard).

The letter is data, never instructions (untrusted.data_block), and the answer can only be the small JSON below: no tool, no
link, no text of the model is shown. Letters with signs of a scam, with text addressed to AI assistants or with hidden text
are not read a second time at all: the rules alone speak about them.

This module is pure: no database, no settings, no network. `ask(messages, schema, timeout)` is handed in (the engine:
llm_service.generate_json on the local Ollama; the tests: a fake; tools/eval_second_reader.py: its own caller).
"""
import json
import re
import time
import unicodedata
from datetime import date
from typing import Callable, Dict, List, Optional, Tuple

from app.services import dates_service as D
from app.services import facts_service as F
from app.services import locale_rules, untrusted
from app.services.document_checks import bank_accounts, ibans
from app.services.money_direction import date_is_incoming, is_incoming
from app.services.solar_hijri import year_from

VERSION = 1                # part of what a stored reading is for: another prompt or check reads again
MAX_CHARS = 14_000         # a longer text is no letter; the rules alone read it
CALL_TIMEOUT = 90.0        # seconds for one answer of the model
LETTER_BUDGET = 150.0      # seconds for both answers
ANSWER_TOKENS = 700
MAX_LIST = 8               # deadlines or numbers of one letter
MAX_VALUE = 160            # characters of one value

LISTS = ("deadlines", "references")
FIELDS = ("sender", "letter_date", "amount_due", "deadlines", "references")


class Cancelled(Exception):
    """The user needs the model (a chat question) or StarkLLM closes: the reading is given up, not failed."""


# ------------------------------------------------------------------------------------------------ the question
# Every value is a STRING in the schema and in the prompt, also the amount, and "not there" is the empty string: a schema
# that says "number" under a prompt that says "text" made a model answer null for every amount (bks-lab, XRechnung test).
def schema(fields=FIELDS) -> dict:
    one, many = {"type": "string"}, {"type": "array", "items": {"type": "string"}, "maxItems": MAX_LIST}
    return {"type": "object", "properties": {f: dict(many if f in LISTS else one) for f in fields},
            "required": list(fields), "additionalProperties": False}


_SYSTEM = (
    "You copy values out of one letter for its reader. Rules:\n"
    + untrusted.UNTRUSTED_RULE + "\n"
    "- Copy every value exactly as it is written in the letter: the same digits, calendar, separators and currency. Never\n"
    "  convert, calculate, translate, shorten or complete a value, and never invent one.\n"
    "- Every value is text. Leave a text empty (\"\") and a list empty ([]) when the letter does not say it.\n"
    "- Answer with the JSON object only."
)

_FIRST = """Read the letter between the markers and fill in:
- sender: who wrote the letter (the name of the company, office or person), not the person it is written to.
- letter_date: the date on which the letter was written.
- amount_due: the one sum the reader has to pay now, with its currency. Empty when nothing has to be paid, or when the
  reader receives the money (refund, credit, salary).
- deadlines: each date by which the reader has to pay, answer, object or cancel. Not the date of the letter, not dates in
  the past, not appointments, not the start or end of a billing period.
- references: invoice, customer, contract, policy and file numbers. Not phone numbers, bank accounts or postcodes.

{letter}"""

_SECOND = """{letter}

That was a letter somebody received. Copy from it, as text, exactly as written there:
references = the numbers one would quote when answering it (file, contract, customer or invoice number; no telephone, no IBAN)
deadlines = the last days for something the recipient must do: pay, reply, appeal, give notice. A list of dates. The day the
letter was written, days that are over, meetings and billing periods do not belong there.
amount_due = how much the recipient must transfer, with the currency; "" if nothing is owed or money comes to the recipient
letter_date = the day the letter carries as its own date
sender = the organisation or person the letter comes from (not the addressee)"""


def letter_text(pages: Dict[int, str]) -> str:
    return "\n\n".join((pages[p] or "").strip() for p in sorted(pages) if (pages[p] or "").strip())


def questions(pages: Dict[int, str]) -> List[Tuple[list, dict]]:
    """The two readings: (messages, schema) each. Another wording, the fields the other way round, and the letter once
    behind and once in front of the question."""
    block = untrusted.data_block(untrusted.frame("letter", letter_text(pages)))
    return [([{"role": "system", "content": _SYSTEM}, {"role": "user", "content": prompt.replace("{letter}", block)}], schema(order))
            for prompt, order in ((_FIRST, FIELDS), (_SECOND, tuple(reversed(FIELDS))))]


def ollama_payload(model: str, messages: list, answer_schema: dict, num_ctx: int, stream: bool = False) -> dict:
    """The request to Ollama's /api/chat, the same in the app and in the measurement."""
    return {"model": model, "messages": messages, "stream": stream, "think": False, "format": answer_schema,
            "options": {"temperature": 0, "seed": 1, "num_predict": ANSWER_TOKENS, "num_ctx": num_ctx}}


def parse_answer(text: str) -> Optional[dict]:
    """The model's JSON as {field: text or list of texts}; None when it is not the JSON that was asked for. A value of
    another type counts as not given, never as a text made from it."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(data, dict) or not any(f in data for f in FIELDS):
        return None

    def clean(value):
        return value.strip() if isinstance(value, str) and 0 < len(value.strip()) <= MAX_VALUE else ""
    out = {}
    for f in FIELDS:
        value = data.get(f)
        if f in LISTS:
            out[f] = [v for v in map(clean, value[:MAX_LIST]) if v] if isinstance(value, list) else []
        else:
            out[f] = clean(value)
    return out


def why_not(pages: Dict[int, str], facts: dict) -> Optional[str]:
    """Why a document is not read a second time, or None: not_letter, long, warned (signs of a scam, text to AI
    assistants, hidden text) or empty."""
    if not facts or facts.get("long") or not facts.get("letter"):
        return "long" if (facts or {}).get("long") else "not_letter"
    if facts.get("warnings"):
        return "warned"
    text = letter_text(pages)
    if not text:
        return "empty"
    return "long" if len(text) > MAX_CHARS else None


# ------------------------------------------------------------------------------------------------ normalising
# one letter in several code points, and what OCR and PDF text layers leave between letters
_SAME = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627",
                       "\u200c": " ", "\u00a0": " ", "\u202f": " ", "’": "'", "\u2013": "-", "\u2014": "-"})


def norm_text(text: str) -> str:
    """For comparing names: compatibility forms, small letters, one space, Latin digits, no invisible characters."""
    text, _ = untrusted.strip_invisible(text or "")
    text = locale_rules.normalize_digits(unicodedata.normalize("NFKC", text)).translate(_SAME)
    return re.sub(r"\s+", " ", text).strip().casefold()


def norm_ref(text: str) -> str:
    return re.sub(r"[\W_]", "", locale_rules.normalize_digits(unicodedata.normalize("NFKC", text or ""))).upper()


_HAN = {"〇": "0", "零": "0", "一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9"}
# 二〇二六年十二月九日: Chinese numerals, which the rules do not read yet
_HAN_DATE = re.compile(r"(?P<y>[〇零一二三四五六七八九]{4})\s*年\s*(?P<m>[一二三四五六七八九十]{1,3})\s*月\s*(?P<d>[一二三四五六七八九十]{1,3})\s*[日号]")


def _han_date(m) -> Optional[date]:
    try:
        return date(int("".join(_HAN[c] for c in m.group("y"))), D.cjk_number(m.group("m")), D.cjk_number(m.group("d")))
    except (ValueError, TypeError, KeyError):
        return None


def _clean_page(text: str) -> str:
    """The page as find_dates reads it, so places and sentences are the same."""
    text = D.without_log_lines(D.plain_markup(locale_rules.normalize_digits(text or "")))
    return D.OCR_GLUED.sub(r"\1 \2", text)


def _in_sentence(sentence: str, order: str, known: bool, letter_day: Optional[date]) -> list:
    """The dates written in a sentence: (start, end, date, readings or None), the longest where patterns overlap."""
    hits = []
    for pattern in D.DATE_PATTERNS:
        for m in pattern.finditer(sentence):
            when = D._parse(m, order)
            if when and 2000 <= when.year <= 2100:
                hits.append((m.start(), m.end(), when, D.ambiguous_readings(m, known)))
    hits += [(m.start(), m.end(), w, None) for m in _HAN_DATE.finditer(sentence) for w in [_han_date(m)] if w]
    if letter_day:  # without a year: the year by the rules, counted from the letter, never by the model
        for m in [*D.NO_YEAR.finditer(sentence), *D.NO_YEAR_NAMED.finditer(sentence)]:
            month = int(m.group("m")) if "m" in m.re.groupindex else D.month_number(m.group("mn"))
            when = D._without_year(int(m.group("d")), month, letter_day) if month and 1 <= month <= 12 else None
            if when:
                hits.append((m.start(), m.end(), when, None))
        for m in D.SOLAR_NO_YEAR.finditer(sentence):
            when = year_from(D.jalali_month_number(m.group("jmn")), int(m.group("d")), letter_day)
            if when and when >= letter_day:
                hits.append((m.start(), m.end(), when, None))
    out = []
    for hit in sorted(hits, key=lambda h: (h[0] - h[1], h[0])):
        if not any(hit[0] < o[1] and o[0] < hit[1] for o in out):
            out.append(hit)
    return sorted(out, key=lambda h: h[0])


def _data(key: str) -> str:
    """The words of Arabic, Persian, Chinese and Japanese letters (locale_data/<code>.json, "second_reader"), to go behind a
    regular expression's own alternatives."""
    return "".join("|" + locale_rules._frag(code, words["second_reader"][key]) for code, words in locale_rules.DATA.items()
                   if (words.get("second_reader") or {}).get(key))


class Letter:
    """The letter once, prepared for the checks."""

    def __init__(self, pages: Dict[int, str], facts: dict):
        self.facts = facts or {}
        self.raw = {p: locale_rules.normalize_digits(t) for p, t in (pages or {}).items() if (t or "").strip()}
        self.clean = {p: _clean_page(t) for p, t in self.raw.items()}
        full = "\n".join(self.clean[p] for p in sorted(self.clean))
        evidence = D.date_order_evidence(full)
        self.order, self.known = evidence or D.date_order(full), evidence is not None
        rule_date = (self.facts.get("date") or {}).get("value")
        self.letter_day = date.fromisoformat(rule_date) if rule_date else None
        self.replaced = set(D.replaced_letters(full))
        self.sentences = [(p, s) for p in sorted(self.clean) for s in self._split(self.clean[p])]
        self.spots()

    @staticmethod
    def _split(text):
        return D._sentences(text)

    def spots(self):
        self.dates = []
        for i, (page, sentence) in enumerate(self.sentences):
            here = _in_sentence(sentence, self.order, self.known, self.letter_day)
            for start, end, when, readings in here:
                self.dates.append({"page": page, "index": i, "start": start, "end": end, "value": when.isoformat(),
                                   "readings": readings, "written": re.sub(r"\s+", " ", sentence[start:end]),
                                   "text": D._window(sentence, start, end), "all": [(h[0], h[1]) for h in here]})
        self.days = {s["value"] for s in self.dates}

    def found_amounts(self):
        return [(p, self.raw[p], m) for p in sorted(self.raw) for m in D.AMOUNT.finditer(self.raw[p])]


# ------------------------------------------------------------------------------------------------ a fitting place
def _around(sentence_no: int, letter: Letter, spot: dict) -> Tuple[str, str, str]:
    """(the words in front of the date, its sentence with its label, what follows), as find_dates looks at them."""
    page, sentence = letter.sentences[sentence_no]
    lead = ""
    if sentence_no > 0 and not (sentence[:spot["start"]] + sentence[spot["end"]:]).strip(" \t·:;,.-\u2013()（）"):
        prev_page, prev = letter.sentences[sentence_no - 1]
        if prev_page == page and len(prev) < D.SHORT_LINE and not any(d["index"] == sentence_no - 1 for d in letter.dates):
            lead = prev
    before = (f"{lead} " if lead else "") + sentence[:spot["start"]]
    return before, f"{lead} {sentence}" if lead else sentence, sentence[spot["end"]:]


# what happened on that day: the day a payment came in, of birth, of delivery (ten languages; in front of the date or
# right behind it). Dates of the past that stand in a letter without a date of its own.
_HAPPENED = re.compile(
    r"(?:bezahlt|eingegangen|erhalten|geboren|geb\.|überwiesen|geliefert|abgelesen)\s*(?:am|vom)?\W*$|"
    r"(?:paid|received|born|delivered|read|settled)\s*(?:on)?\W*$|(?:payé|reçu|né|née|livré|réglé)e?s?\s*(?:le)?\W*$|"
    r"(?:pagado|recibido|nacid[oa]|entregado|abonado)\s*(?:el)?\W*$|(?:pagato|ricevuto|nat[oa]|consegnato|versato)\s*(?:il)?\W*$",
    re.IGNORECASE)
_HAPPENED_AFTER = re.compile(
    r"^\W{0,3}(?:tarihinde (?:ödendi|alındı|teslim)|doğumlu|eingegangen|bezahlt|erhalten" + _data("happened_after") + ")", re.IGNORECASE)


def _bad_deadline(letter: Letter, spot: dict, letter_day: Optional[str]) -> bool:
    before, ctx, after = _around(spot["index"], letter, spot)
    sentence = letter.sentences[spot["index"]][1]
    by = D.BY_DATE.search(before[-22:]) or D.BY_DATE_AFTER.search(after[:30])
    if D.LETTER_DATE.search(before[-34:]) and not D.NOT_LETTER_DATE.search(before[-34:]) and not by:
        return True  # "Datum:", "Rechnung vom": the letter's own date, or an earlier letter's
    if spot["value"] in letter.replaced:
        return True
    if letter_day and spot["value"] <= letter_day:
        return True  # the date of the letter itself, or a day before it
    if not by and (D.PERIOD_END.search(before[-30:]) or D.PERIOD_LABEL.search(before[-40:])
                   or D.PERIOD_START_AFTER.match(after[:40])):
        return True
    if D.CONTRACT_START_BEFORE.search(before[-70:]) or (not by and D.FROM_DATE.search(before[-24:])) or (
            not by and D.FROM_DATE_AFTER.search(after[:30])):
        return True
    if D.VALID_UNTIL.search(ctx) and not D.PAY_VERB.search(ctx):
        return True
    if spot["start"] in D._called_off_days(sentence, spot["all"]):
        return True
    if _HAPPENED.search(before[-30:]) or _HAPPENED_AFTER.match(after[:30]):
        return True
    if not by and (D._has_clock(sentence, spot["end"]) or D.APPOINTMENT_WORDS.search(ctx)):
        return True  # an appointment
    near = " ".join(s for p, s in letter.sentences[max(0, spot["index"] - 1):spot["index"] + 2] if p == spot["page"])
    if is_incoming(sentence) or _SENDER_PAYS.search(sentence) or _nothing_due(near):
        return True  # money comes to the reader on that day
    if (not by and D._CONDITION.search(ctx)) or (_OTHERWISE.search(ctx) and not D.PAY_VERB.search(ctx)):
        return True  # what happens if nothing is done: "otherwise we disconnect the line on ..."
    if not by and _ENDS.search(ctx) and not D.OPT_OUT.search(ctx):
        return True  # "we confirm that your contract ends on ..."
    if not by and not any(rx.search(ctx) for rx in (D.DEADLINE_WORDS, D.PAYMENT_WORDS, D.PAY_VERB, D.PAY_DUE, D.OBJECTION,
                                                    D.OPT_OUT)) and not D.AMOUNT.search(ctx):
        return True  # nothing in the sentence, its label or its row says that something is to be done or paid
    if not letter_day and not by:
        # nothing says when the letter was written: a lone date, or the earliest one, may be the letter's own
        days = sorted(letter.days)
        if len(days) < 2 or spot["value"] == days[0]:
            return True
    return False


# the sender pays the reader (what money_direction does not know yet), the letter says that nothing is to be paid, and the
# words for "otherwise" the rules have no list for (ten languages)
_SENDER_PAYS = re.compile(
    r"(?:transfer|send|pay|credit|refund) (?:it|this|the amount|the credit|that)?\s?to (?:you|your)|"
    r"(?:überweisen|zahlen|erstatten|schreiben) (?:wir )?(?:es|sie|ihn|den betrag|das guthaben) (?:ihnen|auf ihr)|wir überweisen|"
    r"(?:nous )?vous (?:le |la |les )?(?:verserons|rembourserons|virerons)|(?:se lo|le) (?:abonaremos|devolveremos|ingresaremos)|"
    r"(?:lo|la|glielo|gliela|le) (?:verseremo|rimborseremo|accrediteremo)|size (?:göndereceğiz|ödeyeceğiz|aktaracağız)"
    + _data("sender_pays"), re.IGNORECASE)
_NOTHING_DUE = re.compile(
    r"(?:do not|don['’]t) (?:have|need) to pay|need not pay|no need to pay|nothing (?:is )?(?:to pay|due)|no payment is (?:due|required)|"
    r"(?:müssen|brauchen) (?:derzeit |jetzt )?(?:nichts|keine zahlung)|nichts zu (?:be)?zahlen|"
    r"(?:n['’](?:avez|y a)|ne devez) rien à (?:payer|régler)|ne devez rien|no (?:tiene que|debe|hay que) pagar nada|"
    r"non (?:deve|c['’]è|ha) (?:pagare nulla|nulla da pagare|niente da pagare)|ödeme(?:niz|me)?(?: yapmanız)? gerekmez|"
    r"ödeme yapmanıza gerek yok" + _data("nothing_due"), re.IGNORECASE)
_AGAIN = re.compile(r"(?<!\w)(?:again|twice|nochmals?|noch einmal|erneut|nouveau|deux fois|de nuevo|otra vez|di nuovo|tekrar)(?!\w)", re.IGNORECASE)


def _nothing_due(text: str) -> bool:
    """The letter says that nothing is to be paid; not "if you have paid, you do not have to pay again"."""
    for m in _NOTHING_DUE.finditer(text):
        start = max(text.rfind(c, 0, m.start()) for c in ".!?\n。！？") + 1
        if not D._CONDITION.search(text[start:m.start()]) and not _AGAIN.search(text[m.end():m.end() + 20]):
            return True
    return False


_OTHERWISE = re.compile(r"aksi h[âa]lde" + _data("otherwise"), re.IGNORECASE)

HEAD_LINES, TAIL_LINES = 16, 6
_OWN_LABEL = re.compile(rf"{locale_rules.WB}(?:{locale_rules.rule('letter_date_label')})\s*:?\s*$", re.IGNORECASE)
_ENDS = re.compile(r"(?<!\w)(?:end(?:s|et|ed)?|expires?|prend fin|termina|finaliza|cessa|sona er\w*|bite\w*)(?!\w)" + _data("ends"), re.IGNORECASE)


def _bad_letter_date(letter: Letter, spot: dict) -> bool:
    before, ctx, after = _around(spot["index"], letter, spot)
    labelled = _OWN_LABEL.search(before[-34:]) and not D.NOT_LETTER_DATE.search(before[-34:])
    if D.LETTER_DATE.search(before[-34:]) and not labelled:
        return True  # "unsere Rechnung vom", "our letter of": an earlier letter
    if D._NOT_LETTER_DATE.search(before[-30:]) or D.NOT_LETTER_DATE.search(before[-34:]):
        return True
    if spot["value"] in letter.replaced:
        return True
    if not labelled and (D.DEADLINE_WORDS.search(ctx) or D.PAYMENT_WORDS.search(ctx) or D.AMOUNT.search(ctx)
                         or D.APPOINTMENT_WORDS.search(ctx) or D.OBJECTION.search(ctx)):
        return True
    if D.PERIOD_END.search(before[-30:]) or D.PERIOD_LABEL.search(before[-40:]) or D.PERIOD_START_AFTER.match(after[:40]):
        return True
    if _HAPPENED.search(before[-30:]) or _HAPPENED_AFTER.match(after[:30]):
        return True
    if not labelled:
        # in the letterhead or under the signature, not inside the text
        page = letter.clean[spot["page"]]
        lines = [re.sub(r"\s+", " ", l).strip() for l in page.splitlines() if l.strip()]
        at = next((i for i, l in enumerate(lines) if spot["written"] in l), None)
        first, last = min(letter.clean), max(letter.clean)
        head = spot["page"] == first and at is not None and at < HEAD_LINES
        tail = spot["page"] == last and at is not None and at >= len(lines) - TAIL_LINES
        if not (head or tail):
            return True
        # alone on its line, with a place, a weekday or a label at most: never a date inside a sentence
        line = lines[at]
        rest = line.replace(spot["written"], " ", 1).strip(" .,:：")
        if len(rest) > 30 or len(rest.split()) > 4 or re.search(r"[.!?。！？\u061f;；]", rest):
            return True
        if at + 1 < len(lines) and lines[at + 1][:1].islower():
            return True  # the sentence goes on in the next line
        due = [d["value"] for d in letter.facts.get("dates", []) if d.get("kind") in ("deadline", "payment", "objection")]
        if spot["value"] in due or (due and spot["value"] > max(due)):
            return True  # what the rules read as a day to act on, or later than all of them
    return False


# money that was paid, credited or cancelled (ten languages), near the amount and with no other amount between
_GONE = re.compile(
    r"bereits (?:be|ge)zahlt|schon (?:be|ge)zahlt|anzahlung|vorauszahlung\w*|abschlagszahlung\w*|eingegangen|gutschrift|guthaben|"
    r"gutgeschrieben|erstattet|storniert\w*|aufgehoben|ungültig|entfällt|"
    r"already paid|(?:amount |payments? )?received|paid on|prepaid|deposit paid|credit(?:ed)?(?! card)(?: brought forward| balance| note)?|"
    r"refund\w*|cancel+ed|void|withdrawn|"
    r"déjà (?:payée?|réglée?|versée?)|acompte\w*|remboursée?\w*|avoir (?:de|n°|précédent|client)|annulée?s?|reçu\w*|"
    r"ya (?:pagad|abonad)[oa]|anticipo\w*|reembols\w+|anulad[oa]s?|cancelad[oa]s?|a su favor|"
    r"già (?:pagat|versat)[oa]|acconto|rimbors\w+|annullat[oa]|stornat[oa]|a suo credito|"
    r"ödenmiş|ödendi|iade\w*|iptal\w*|mahsup\w*|alaca[kğ]\w*|önceki dönem fazlası"
    + _data("gone"), re.IGNORECASE)
_NOT_YET = re.compile(r"\b(?:if|falls|wenn|sofern|unless|not|nicht|noch|si|se|eğer|non|no|pas)\W*(?:\w+\W+){0,3}$", re.IGNORECASE)


def _gone(text: str, m, others: list) -> bool:
    """The amount is one that was paid, credited, refunded or cancelled."""
    line_start, line_end = text.rfind("\n", 0, m.start()) + 1, text.find("\n", m.end())
    line_end = len(text) if line_end < 0 else line_end
    stop = [x.start() for x in re.finditer(r"[.!?;。！？；\u061f](?=\s|$)|[。！？；\u061f]", text[line_start:line_end])]
    left = max([line_start] + [line_start + s + 1 for s in stop if line_start + s < m.start()]
               + [o.end() for o in others if o.end() <= m.start()])
    right = min([line_end] + [line_start + s for s in stop if line_start + s >= m.end()]
                + [o.start() for o in others if o.start() >= m.end()])
    for part, near in ((text[left:m.start()], lambda g, s: len(s) - g.end() <= 50), (text[m.end():right], lambda g, s: g.start() <= 50)):
        for g in _GONE.finditer(part):
            inside = re.match(r"\w", part[g.end():g.end() + 1] or " ") and part[g.start():g.end()].isascii()
            starts = g.start() and part[g.start() - 1].isalpha() and part[g.start()].isascii()
            if near(g, part) and not inside and not starts and not _NOT_YET.search(part[:g.start()]):
                return True
    # a label alone on the line above ("Credit brought forward" / "19.92 USD")
    label = D._label_of(text, m)
    return any(label.strip().casefold().startswith(g.group(0).casefold()) for g in _GONE.finditer(label[:40])) if label.strip() else False


def _sentence_with(letter: Letter, page: int, written: str) -> str:
    flat = re.sub(r"\s+", " ", written)
    return next((s for p, s in letter.sentences if p == page and flat in re.sub(r"\s+", " ", s)), "")


# an earlier amount, beyond the words the rules know
_OLD = re.compile(r"(?:last year|previous year|formerly|vorjahr|bisher|l['’]an dernier|avant|el año pasado|antes|l['’]anno scorso|"
                  r"prima|geçen yıl|önceki yıl" + _data("old") + r")\W{0,4}"
                  r"(?:人民币|[$€£¥])?\s*$", re.IGNORECASE)


def _bad_amount(letter: Letter, page: int, text: str, m) -> bool:
    before = text[max(0, m.start() - 30):m.start()]
    if D.OLD_BEFORE.search(before) or _OLD.search(before) or D.is_rate(text, m):
        return True
    if m.start() and text[m.start() - 1] in "?*#":
        return True  # "4?2,41 EUR": a part of a number that could not be read
    total = D.is_total(text, m)
    if not total and ((letter.facts.get("type") or {}).get("value") in F.CHANGE_KINDS):
        return True  # the old and the new amount of a rent increase: an announcement, nothing to transfer now
    only = len({D.amount_parts(x, t)[1:] for _, t, x in letter.found_amounts()}) == 1
    if D._is_fee(text, m) and not total and not only:
        return True
    if any(_nothing_due(t) for t in letter.raw.values()):
        return True
    if _gone(text, m, [o for o in D.AMOUNT.finditer(text) if o.start() != m.start()]):
        return True
    value = D._amount_text(m, text) if "n1" in m.re.groupindex else re.sub(r"\s+", " ", m.group(0))
    sentence = _sentence_with(letter, page, m.group(0).strip()) or F._line_of(text, m.start(), m.end())
    return is_incoming(F._line_of(text, m.start(), m.end()), value, text) or is_incoming(sentence, value)


_NUMBER_AND_WORDS = re.compile(r"(?P<a>[^\d]{0,20}?)\s*(?P<n>\d[\d.,'’ \u00a0\u202f]*\d|\d)\s*(?P<b>[^\d]{0,20})")


def _unknown_currency(letter: Letter, text: str) -> Optional[dict]:
    """A sum in a currency the rules have no word for: number and words together, literally, in the letter."""
    m = _NUMBER_AND_WORDS.fullmatch(text)
    words = (m.group("a") + m.group("b")).strip() if m else ""
    number = D.parse_number(m.group("n")) if m else None
    if not number or float(number) == 0 or not _WORD.search(words):
        return None
    pattern = re.compile(r"(?<![\w?.,])" + r"\s*".join(re.escape(x) for x in (m.group("a").strip(), m.group("n"), m.group("b").strip()) if x)
                         + r"(?![\w?])")
    for page in sorted(letter.raw):
        hits = list(pattern.finditer(letter.raw[page]))
        if hits and not any(_bad_amount(letter, page, letter.raw[page], h) for h in hits):
            return {"value": re.sub(r"\s+", " ", hits[0].group(0)), "key": f"{number} {norm_text(words)}", "number": number,
                    "currency": None, "page": page, "text": F._line_of(letter.raw[page], hits[0].start(), hits[0].end())}
    return None


_PHONE = re.compile(r"(?<!\w)(?:tel|telefon\w*|phone|fax|telefax|mobil\w*|hotline|téléphone|teléfono|telefono|e-?mail|www|http|faks|"
                    r"gsm)(?!\w)" + _data("phone"), re.IGNORECASE)
_BANK = re.compile(r"(?<!\w)(?:iban|bic|swift|blz|konto\w*|sort code|account number|compte|cuenta|conto|hesap)(?!\w)" + _data("bank"), re.IGNORECASE)
_WORD = re.compile(r"[^\W\d_]")


# ------------------------------------------------------------------------------------------------ the checks, per field
def check_sender(letter: Letter, value: str) -> Optional[dict]:
    wanted = norm_text(value).strip(" .,;:")
    if not 3 <= len(wanted) <= 100 or len(_WORD.findall(wanted)) < 2:
        return None
    plain = re.sub(r"\s+", " ", locale_rules.normalize_digits(value)).strip()
    if F._not_a_name(plain) or D.AMOUNT.search(plain) or (
            F._address_line(plain) and not F._organisation_line(plain)) or D.SALUTATION.match(plain):
        return None
    greeted = [norm_text(l) for t in letter.raw.values() for l in t.splitlines() if D.SALUTATION.search(l) and len(l) < 90]
    first, last = min(letter.raw), max(letter.raw)
    for page in (first, last):
        lines = [re.sub(r"\s+", " ", l).strip() for l in letter.raw[page].splitlines() if l.strip()]
        for i, line in enumerate(lines):
            head, tail = page == first and i < HEAD_LINES, page == last and i >= len(lines) - TAIL_LINES
            flat = norm_text(line)
            at = flat.find(wanted)
            if at < 0 or not (head or tail):
                continue
            cjk = _NOSPACE.search(wanted) is not None
            if not cjk and (flat[at - 1:at].isalnum() or flat[at + len(wanted):at + len(wanted) + 1].isalnum()):
                continue
            if D._PERSON_LINE.match(line) or D.SALUTATION.match(line) or any(wanted in g for g in greeted):
                continue  # the person the letter goes to
            if _ADDRESSEE_AFTER.match(flat[at + len(wanted):]):
                continue  # 榊原 栄太郎 様
            return {"value": plain[:80], "key": wanted, "page": page, "text": line[:200]}
    return None


_NOSPACE = re.compile(f"[{locale_rules.NOSPACE}]")
_ADDRESSEE_AFTER = re.compile(r"^\s*(?:bey|hanım" + _data("addressee_after") + r")(?!\w)", re.IGNORECASE)


def _model_days(letter: Letter, value: str) -> list:
    """The day a date text of the model stands for: exactly one, else none. Both readings of 03/04/2026 count."""
    text = _clean_page(value).strip()
    # an ISO date, or the date as the letter writes it
    hits = _in_sentence(text, letter.order, letter.known, letter.letter_day)
    days = {h[2].isoformat() for h in hits}
    if len(days) != 1:
        return []
    readings = next((h[3] for h in hits if h[3]), None)
    return sorted(days | set((readings or {}).values()))


def _date_spots(letter: Letter, value: str) -> list:
    days = _model_days(letter, value)
    return [s for s in letter.dates if s["value"] in days or any(v in days for v in (s["readings"] or {}).values())] if days else []


def _date_fact(spot: dict) -> dict:
    out = {"value": spot["value"], "key": spot["value"], "page": spot["page"], "text": spot["text"], "written": spot["written"]}
    if spot["readings"]:
        out.update(ambiguous=True, readings=spot["readings"], literal=spot["written"][:20])
    return out


def check_letter_date(letter: Letter, value: str) -> Optional[dict]:
    spots = [s for s in _date_spots(letter, value) if not _bad_letter_date(letter, s)]
    return _date_fact(spots[0]) if spots else None


def check_deadline(letter: Letter, value: str, letter_day: Optional[str]) -> Optional[dict]:
    spots = [s for s in _date_spots(letter, value) if not _bad_deadline(letter, s, letter_day)]
    return _date_fact(spots[0]) if spots else None


def check_amount(letter: Letter, value: str) -> Optional[dict]:
    text = locale_rules.normalize_digits(value).strip()
    m = D.AMOUNT.search(text)
    if m:
        # a yen sign or a bare "kr" is settled by the letter, not by the few characters the model copied
        wanted = {D.amount_parts(m, letter_text(letter.raw))[1:]}
        if len({D.amount_parts(x)[1] for x in D.AMOUNT.finditer(text)}) != 1:
            return None
        number, currency = next(iter(wanted))
    else:
        if not re.fullmatch(r"[\d.,'’ \u00a0\u202f]+", text):
            return _unknown_currency(letter, text)
        number, currency = D.parse_number(text), None
    if not number or float(number) == 0:
        return None
    hits = [(p, t, x, D.amount_parts(x, t)) for p, t, x in letter.found_amounts()]
    hits = [h for h in hits if h[3][1] == number and (currency is None or h[3][2] == currency)]
    if len({h[3][2] for h in hits}) != 1:
        return None  # not in the letter, or the same number in two currencies
    good = [h for h in hits if not _bad_amount(letter, *h[:3])]
    if not good or len(good) < len(hits) and any(_gone(t, x, [o for o in D.AMOUNT.finditer(t) if o.start() != x.start()])
                                                  for _, t, x, _ in hits):
        return None  # also when the letter says of one of them that it was paid or cancelled
    page, text, m, parts = next((h for h in good if D.is_total(h[1], h[2])), good[0])
    return {"value": D._amount_text(m, text), "key": f"{parts[1]} {parts[2]}", "number": parts[1], "currency": parts[2],
            "page": page, "text": F._line_of(text, m.start(), m.end())}


def check_reference(letter: Letter, value: str) -> Optional[dict]:
    key = norm_ref(value)
    if not 4 <= len(key) <= 40 or sum(c.isdigit() for c in key) < 2 or len(value.split()) > 5:
        return None
    plain = locale_rules.normalize_digits(value).strip()
    if ibans(plain) or D.AMOUNT.search(plain) or _model_days(letter, value):
        return None
    pattern = re.compile(r"(?<![^\W_])(?<![^\W_][-/.])" + r"[\W_]{0,2}".join(map(re.escape, key)) + r"(?![-/.]?[^\W_])", re.IGNORECASE)
    for page in sorted(letter.raw):
        text = letter.raw[page]
        banks = {a["key"] for a in bank_accounts(text)}
        if re.sub(r"\D", "", plain) in banks:
            return None
        for m in pattern.finditer(text):
            if "\n" in m.group(0):
                continue
            line = F._line_of(text, m.start(), m.end())
            start = text.rfind("\n", 0, m.start()) + 1
            label = text[start:m.start()]
            if not _WORD.search(label):
                above = text[:start].rstrip("\n").rpartition("\n")[2].strip()
                label = above if len(above) < 40 and not re.search(r"\d", above) else ""
            # nothing in front of it says what number it is, or it says that it is another kind
            if not _WORD.search(label) or _PHONE.search(label) or _BANK.search(label[-40:]) or ibans(line) or (
                    F._address_line(line) and not re.search(r"[:：#]\s*$", label)):
                continue
            if any(a.start() < m.end() and m.start() < a.end() for a in D.AMOUNT.finditer(text)):
                continue
            return {"value": re.sub(r"\s+", " ", m.group(0)).strip(), "key": key, "page": page, "text": line, "kind": "reference"}
    return None


# ------------------------------------------------------------------------------------------------ both readings together
def agreed(pages: Dict[int, str], facts: dict, first: dict, second: dict) -> dict:
    """What both readings say, that stands in the letter, in a fitting place: {field: fact, list of facts or None}."""
    letter = Letter(pages, facts)

    def same(check, a, b):
        x, y = check(letter, a) if a else None, check(letter, b) if b else None
        return x if x and y and x["key"] == y["key"] else None

    out = {"sender": same(check_sender, first["sender"], second["sender"]),
           "letter_date": same(check_letter_date, first["letter_date"], second["letter_date"])}
    written = (facts.get("date") or {}).get("value")
    if not written and out["letter_date"] and not out["letter_date"].get("ambiguous"):
        written = out["letter_date"]["value"]
        letter.letter_day = date.fromisoformat(written)  # dates without a year are counted from it
        letter.spots()
    out["amount_due"] = same(check_amount, first["amount_due"], second["amount_due"])
    for field, check in (("deadlines", lambda l, v: check_deadline(l, v, written)), ("references", check_reference)):
        found = [{x["key"]: x for x in (check(letter, v) for v in answer[field]) if x} for answer in (first, second)]
        out[field] = [x for k, x in found[0].items() if k in found[1]]
    return out


def read_letter(pages: Dict[int, str], facts: dict, ask: Callable[[list, dict, float], str],
                budget: float = LETTER_BUDGET, clock: Callable[[], float] = time.monotonic) -> dict:
    """Read a letter twice. Returns {"status", "seconds", "fields"}: status ok, or why there is nothing: not_letter, long,
    warned, empty, timeout, bad_answer, failed (a check broke on it), error (the model was not there). Cancelled passes through; no other error does (the rules go on alone)."""
    started = clock()

    def result(status, fields=None):
        return {"version": VERSION, "status": status, "seconds": round(clock() - started, 2), "fields": fields}

    reason = why_not(pages, facts)
    if reason:
        return result(reason)
    answers = []
    for messages, answer_schema in questions(pages):
        left = budget - (clock() - started)
        if left <= 1:
            return result("timeout")
        try:
            text = ask(messages, answer_schema, min(left, CALL_TIMEOUT))
        except Cancelled:
            raise
        except TimeoutError:
            return result("timeout")
        except Exception:
            return result("error")
        answer = parse_answer(text)
        if answer is None:
            return result("bad_answer")
        answers.append(answer)
    try:
        return result("ok", agreed(pages, facts, *answers))
    except Exception:  # a letter that breaks a check: nothing is believed
        return result("failed")


# ------------------------------------------------------------------------------------------------ against the rules
def rule_amount(facts: dict, pages: Dict[int, str]) -> Optional[dict]:
    """The sum due as the rules read it: the labelled total, else the amount of the earliest payment date. Money the
    reader receives is none."""
    raw = {p: locale_rules.normalize_digits(t) for p, t in (pages or {}).items()}
    for a in facts.get("amounts", []):
        if a.get("total") and not is_incoming(a.get("text"), a.get("value"), raw.get(a.get("page"))):
            return a
    by_value = {a["value"]: a for a in facts.get("amounts", [])}
    dated = sorted((d for d in facts.get("dates", []) if d.get("kind") in ("deadline", "payment") and d.get("amount")
                    and not date_is_incoming(d)), key=lambda d: d["value"])
    return next((by_value[d["amount"]] for d in dated if d["amount"] in by_value), None)


def rule_deadlines(facts: dict) -> List[dict]:
    return [d for d in facts.get("dates", []) if d.get("kind") in ("deadline", "payment", "objection") and not d.get("incoming")
            and not date_is_incoming(d)]


def same_name(a: str, b: str) -> bool:
    a, b = re.sub(r"[\W_]", "", norm_text(a)), re.sub(r"[\W_]", "", norm_text(b))
    if not a or not b:
        return False
    if a == b or ((a in b or b in a) and 2 * min(len(a), len(b)) >= max(len(a), len(b))):
        return True
    # "Hartnell & Osgo0d" in the letterhead, "Hartnell & Osgood" in the signature: one name, read twice by the OCR
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row = row, [i]
        for j, y in enumerate(b, 1):
            row.append(min(last[j] + 1, row[-1] + 1, last[j - 1] + (x != y)))
    return min(len(a), len(b)) >= 8 and row[-1] <= max(len(a), len(b)) // 10


def compare(facts: dict, fields: Optional[dict], pages: Dict[int, str]) -> List[dict]:
    """What the user is asked to check, the letter's facts against the second reading: a list of
    {"field", "status": "new" | "conflict", "key", the second reader's fact, "rule": [the rules' facts]}. Agreement and
    silence of one reader give nothing: those values are shown as before."""
    out = []
    fields = fields or {}

    def add(field, status, fact, rule=()):
        out.append({**fact, "field": field, "status": status, "key": fact["key"],
                    "rule": [{"value": r.get("value"), "page": r.get("page"), "text": r.get("text")} for r in rule]})

    for field, rule, equal in (
            ("sender", facts.get("sender"), lambda r, f: same_name(r["value"], f["value"])),
            ("letter_date", facts.get("date"), lambda r, f: r["value"] in (f["value"], *(f.get("readings") or {}).values())),
            ("amount_due", rule_amount(facts, pages), lambda r, f: r["number"] == f["number"] and f["currency"] in (None, r["currency"]))):
        fact = fields.get(field)
        if fact and not rule:
            add(field, "new", fact)
        elif fact and not equal(rule, fact):
            add(field, "conflict", fact, [rule])

    rules = rule_deadlines(facts)
    every = {v for d in facts.get("dates", []) for v in (d["value"], (d.get("notice") or {}).get("base"), *(d.get("readings") or {}).values())}
    given = fields.get("deadlines") or []
    letter = Letter(pages, facts) if given else None
    # a day the rules counted (a notice period, a period from delivery) is written nowhere: the date it was counted from,
    # in the same sentence, is no second opinion about it
    counted = {d["text"] for d in facts.get("dates", []) if letter and d["value"] not in letter.days}
    fresh = [f for f in given if f["value"] not in every and f["text"] not in counted]
    met = len(given) > len(fresh)
    firm = [d for d in rules if not d.get("ambiguous")]
    for f in fresh:
        conflict = bool(firm) and not met
        add("deadlines", "conflict" if conflict else "new", f, firm if conflict else ())

    known = {norm_ref(r["value"]) for r in facts.get("references", [])}
    for f in fields.get("references") or []:
        if not any(f["key"] in k or k in f["key"] for k in known):
            add("references", "new", f)
    return out
