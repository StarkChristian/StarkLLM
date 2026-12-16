"""Dates in a document that are no day to act on, whatever words stand around them (#676).

Tablet round of 16 Dec 2026 (everyday kit, workspace with the Chinese and Turkish letters): the overdue list showed the
booking dates of a bank statement (2026-11-01, -03, -05, -10: the first rows of 03_bank_statement_2026-11.txt, whose
lines read "2026-11-01  自动转账 ... 4,200.00") and the day a contract was signed ("İşbu sözleşme 16 Şubat 2026
tarihinde ... imzalanmıştır"), and the payslips' pay dates stood there as well. None of these asks the user to do
anything. Real due dates (pay by, answer by, cancel by, an appointment, a hearing) stay; these do not become deadlines:

* the rows of an account statement: a line that starts with a date and carries an amount, when the document has three
  such lines or more and the line names no deadline; only a row date up to the day the document is read from (the date
  of the letter, else the day it was added): a plan of future instalments is a list of real due dates;
* a booking, value or transaction date by its label ("Buchungstag", "Valuta", "value date", "交易日期", ...);
* the day a document was signed ("signed on", "unterzeichnet am", "imzalanmıştır", "签订于", ...), unless the date is a
  day to sign by ("Bitte unterschrieben bis zum 18.12. zurücksenden");
* in a record without a date of its own (a payslip, a statement: it names a period at the start of a line, "Pay
  period: November 2026"), a past payment or deadline date that no "by" and no due word marks: the day the salary was
  paid, not a bill.

The words of Arabic, Persian, Chinese and Japanese are in locale_data/<code>.json (rules "signed" and "booking_date").
"""
import re
from datetime import date
from typing import Optional, Tuple

from app.services.locale_rules import RULES, compiled, rule

RULES.setdefault("signed", {}).update({
    "de": r"unterzeichne\w*|unterschrieben|unterschrift\w*|ausgefertigt",
    "en": r"signed|signature\w*|executed on",
    "fr": r"sign[ée]e?s?|signature\w*",
    "es": r"firmad[oa]s?|firmó|firma\w*|suscrit[oa]s?",
    "it": r"firmat[oa]|firmati|firmate|sottoscritt[oa]|firma\w*",
    "tr": r"imzala\w*|imza\w*",
})
RULES.setdefault("booking_date", {}).update({
    "de": r"buchungs(?:tag|datum)|valuta(?:datum)?|wertstellung|umsatztag|belastungsdatum|gutschriftsdatum",
    "en": r"value date|posting date|transaction date|booking date|posted on|date posted",
    "fr": r"date de valeur|date (?:d['’]|de l['’])op[ée]ration|date comptable|valeur",
    "es": r"fecha (?:de )?valor|fecha (?:de (?:la )?)?operaci[óo]n|fecha contable",
    "it": r"data (?:di )?valuta|valuta|data (?:dell['’])?operazione|data contabile",
    "tr": r"val[öo]r|i[şs]lem tarihi",
})
SIGNED = compiled("signed")
BOOKING_LABEL = re.compile(rf"(?:{rule('booking_date')})\s*[:：]?\s*$", re.IGNORECASE)
# a period at the start of a line (one word may stand before it): "Pay period: November 2026", "Ekstre dönemi: 01.11.2026 - 30.11.2026", "查询期间："
PERIOD_LINE = re.compile(rf"^[ \t]*(?:[^\W\d_]+[ \t]+)?(?:{rule('period_label')})[^\n:：]{{0,24}}[:：]", re.IGNORECASE | re.MULTILINE)
# an amount of a statement row, with or without a currency: "4,200.00", "17.500,00", "6,840", "150,000,000"
_MONEY = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:[.,'’ ]\d{3})+(?:[.,]\d{1,2})?|\d+[.,]\d{2})(?!\d)")
MIN_ROWS = 3  # rows that make a table of bookings


def statement_rows(text: str, order: str) -> list:
    """[(start, end, date or None)] of the dates that start a row of a statement table: a line that starts with a date
    and carries an amount behind it, and names no deadline. Empty when the text has fewer than MIN_ROWS such rows."""
    from app.services.dates_service import DATE_PATTERNS, DEADLINE_WORDS, _parse
    rows, offset = [], 0
    for line in text.split("\n"):
        lead = len(line) - len(line.lstrip())
        hit = next((m for p in DATE_PATTERNS for m in [p.match(line, lead)] if m), None)
        if hit and _MONEY.search(line, hit.end()) and not DEADLINE_WORDS.search(line):
            rows.append((offset + hit.start(), offset + hit.end(), _parse(hit, order)))
        offset += len(line) + 1
    return rows if len(rows) >= MIN_ROWS else []


def records(text: str, reference: date, order: str, written: Optional[str]) -> Tuple[str, Optional[str]]:
    """(text, record day). The text with the booking dates of statement rows up to the reference day blanked out (the
    same length, so places and lines stay); the record day is the ISO day a past date is measured against in a record
    without a date of its own (it names a period at the start of a line), else None."""
    for start, end, when in statement_rows(text, order):
        if when and when <= reference:
            text = text[:start] + " " * (end - start) + text[end:]
    return text, (reference.isoformat() if not written and PERIOD_LINE.search(text) else None)


def not_to_act(kind: str, when: date, reference: date, record: Optional[str], marked: bool, before: str, sentence: str,
               m) -> bool:
    """True for a date found in a letter that asks nothing of the user: a booking or value date by its label, the day a
    document was signed, or, in a record (record: its day), a past payment or deadline date no due word marks. marked:
    the date has a "by", a notice period or a day of receipt. before: the words in front of the date, with the label on
    the line above it. A signing date before the reference day (the letter's date, else the day it was added) goes
    even with a "by": "tarihinde" reads as one ("16 Şubat 2026 tarihinde ... imzalanmıştır"), and a day to sign by is
    never in the past of the letter that asks for it."""
    from app.services.dates_service import _DUE_BESIDE
    if SIGNED.search(f"{before[-60:]} {sentence[m.end():m.end() + 60]}") and (not marked or when < reference):
        return True
    if marked:
        return False
    if BOOKING_LABEL.search(before[-34:]):
        return True
    return bool(record and kind in ("deadline", "payment") and when.isoformat() < record
                and not _DUE_BESIDE.search(f"{before[-40:]} {sentence[m.end():m.end() + 22]}"))
