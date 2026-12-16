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
RULES.setdefault("contract_term", {}).update({
    # and "the contract ends before ...": the condition of an early-termination fee ("Se il contratto cessa prima del
    # 31 luglio 2027, ... si applicano i costi")
    "de": r"(?:mindest)?(?:vertrags)?laufzeit|befristet|probezeit|vertragsdauer|vertrag endet|vorzeitige kündigung",
    "en": r"minimum term|contract term|fixed term|initial term|term of (?:the|this) (?:contract|agreement)|"
          r"probation(?:ary)? period|trial period|(?:contract|agreement) ends?|end (?:the|your) contract early",
    "fr": r"durée d['’]engagement|durée (?:minimale|du contrat)|période d['’]essai|le contrat (?:prend fin|cesse)|"
          r"résiliation anticipée",
    "es": r"permanencia|duración (?:mínima|del contrato)|per[íi]odo de prueba|el contrato (?:termina|finaliza)|"
          r"baja anticipada",
    "it": r"vincolo|durata (?:minima|del contratto)|periodo di prova|il contratto cessa|recesso anticipato",
    "tr": r"taahhüt süresi|sözleşme süresi|deneme süresi|sözleşme sona erer|erken fesih",
})
SIGNED = compiled("signed")
TERM = compiled("contract_term")
# the end of a range in Chinese and Japanese: "自2026年3月1日起至2026年8月31日止", "2026年12月2日から2026年12月6日までの5日間"
# (a contract term, a sick note); "...から12月15日までに" is a day to act by and stays
RANGE_END = re.compile(r"\d\s*日\s*(?:起\s*)?(?:至|到|から|より)\s*$")
# Persian and Arabic: "\u0627\u0632 1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u062a\u0627 29 \u0627\u0633\u0641\u0646\u062f" (from ... to ..., the leave year of a contract), "\u0645\u0646 ... \u0625\u0644\u0649 ..."; a lone "\u062a\u0627" is "by"
RANGE_END_ARABIC = re.compile("(?:^|\\s)(?:\u0627\u0632|\u0645\u0646)\\s+\\d{1,2}\\s*[\u0600-\u06ff\u200c ]{2,24}?(?:\\s+1[34]\\d\\d|\\s+20\\d\\d)?\\s+"
                              "(?:\u062a\u0627|\u0625\u0644\u0649|\u0627\u0644\u0649)\\s*$")
RANGE_BY = re.compile(r"^\s*(?:まで(?:に|には)|前|以前|之前)")
# the header of an e-mail: "差出人：…" / "宛先：…" / "日時：2026年12月6日 6:12", "From: … / To: … / Date: …": its date is
# the day the mail was sent
HEADER_LINE = re.compile(r"^[ \t]*(?:from|to|sent|date|subject|von|an|gesendet|datum|betreff|de|à|envoyé|objet|para|"
                         r"enviado|fecha|asunto|da|inviato|oggetto|kimden|kime|tarih|konu|差出人|宛先|送信日時|日時|件名|"
                         r"发件人|收件人|发送时间|日期|主题|寄件者|收件者|"
                         "\u0627\u0644\u0645\u0631\u0633\u0644|\u0625\u0644\u0649|\u0627\u0644\u062a\u0627\u0631\u064a\u062e|"
                         "\u0627\u0644\u0645\u0648\u0636\u0648\u0639|\u0641\u0631\u0633\u062a\u0646\u062f\u0647|"
                         "\u06af\u06cc\u0631\u0646\u062f\u0647|\u062a\u0627\u0631\u06cc\u062e|\u0645\u0648\u0636\u0648\u0639)"
                         r"\s*[:：]", re.IGNORECASE)
_SENDER_LINE = re.compile(r"^[ \t]*(?:from|von|de|kimden|差出人|发件人|寄件者|\u0627\u0644\u0645\u0631\u0633\u0644|"
                          r"\u0641\u0631\u0633\u062a\u0646\u062f\u0647)\s*[:：]", re.IGNORECASE)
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


def header_dates(text: str) -> list:
    """[(start, end)] of the dates in the header block of an e-mail (the first lines, up to the first empty one, when
    there are at least two header lines and one of them names the sender): the day the mail was sent, nothing to do."""
    from app.services.dates_service import DATE_PATTERNS
    head = text.lstrip("\n").split("\n\n")[0]
    lines = head.split("\n")
    if len(lines) > 8 or sum(bool(HEADER_LINE.match(x)) for x in lines) < 2 or not any(_SENDER_LINE.match(x) for x in lines):
        return []
    at = text.index(head)
    return [(at + m.start(), at + m.end()) for p in DATE_PATTERNS for m in p.finditer(head)]


def records(text: str, reference: date, order: str, written: Optional[str]) -> Tuple[str, Optional[str]]:
    """(text, record day). The text with the booking dates of statement rows up to the reference day and the date of an
    e-mail header blanked out (the same length, so places and lines stay); the record day is the ISO day a past date is measured against in a record
    without a date of its own (it names a period at the start of a line), else None."""
    from app.services.letter_periods import _repair  # a scan: "Péri0de : 0ctobre 2026"
    spans = [(s, e) for s, e, when in statement_rows(text, order) if when and when <= reference] + header_dates(text)
    for start, end in spans:
        text = text[:start] + " " * (end - start) + text[end:]
    return text, (reference.isoformat() if not written and PERIOD_LINE.search(_repair(text)) else None)


def not_to_act(kind: str, when: date, reference: date, record: Optional[str], by, notice, before: str, sentence: str,
               m) -> bool:
    """True for a date found in a letter that asks nothing of the user:
    * the end of a Chinese, Japanese, Persian or Arabic range ("自…起至2026年8月31日止", "…から2026年12月6日までの5日間",
      "from 1 Farvardin to 29 Esfand");
    * the end of a contract term ("Minimum term: 24 months (until 31 July 2027)"), unless it is the day to give notice
      or to opt out;
    * the day a document was signed: before the reference day (the letter's date, else the day it was added) even with
      a "by" ("tarihinde" reads as one: "16 Şubat 2026 tarihinde ... imzalanmıştır"; a day to sign by is never in the
      past of the letter that asks for it);
    * without a "by", a booking or value date by its label, or, in a record (record: its day), a past payment or
      deadline date no due word marks.
    by: the date has a "by" or a day of receipt; notice: it is the last day to give notice; before: the words in front
    of the date, with the label on the line above it."""
    from app.services.dates_service import _DUE_BESIDE, OPT_OUT
    after = sentence[m.end():m.end() + 60]
    if (RANGE_END.search(before[-12:]) and not RANGE_BY.match(after)) or RANGE_END_ARABIC.search(before[-48:]):
        return True
    if TERM.search(before[-80:]) and not notice and kind in ("deadline", "payment") and not OPT_OUT.search(
            f"{before[-60:]} {after}"):
        return True
    if SIGNED.search(f"{before[-60:]} {after}") and (not (by or notice) or when < reference):
        return True
    if by or notice:
        return False
    if BOOKING_LABEL.search(before[-34:]):
        return True
    return bool(record and kind in ("deadline", "payment") and when.isoformat() < record
                and not _DUE_BESIDE.search(f"{before[-40:]} {sentence[m.end():m.end() + 22]}"))
