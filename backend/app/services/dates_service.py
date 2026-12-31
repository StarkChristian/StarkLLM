"""Dates in letters: deadlines and payments, found by rules (German and English), never by the language model.

Every date returned is in the text, with the sentence it stands in, so the UI can show and link it. This is the
first part of "understanding" documents (docs/document-inbox-design.md, B3).
"""
import calendar
import re
from dataclasses import dataclass, asdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import List, Optional, Tuple

from app.services.locale_rules import (
    CONTRACT_START, CURRENCY, CURRENCY_WORDS, ERAS, JALALI_LATIN_PATTERN, JALALI_MONTH_PATTERN, JALALI_MONTH_WORD,
    JALALI_YEAR_WORD, MONTH_PATTERN, NOSPACE, NOTICE_WORDS, NUMBER_WORDS, SCALE_WORDS,
    PERIOD_BEFORE, PERIOD_UNITS, SHORT_MONTH_PATTERN, SHORT_MONTH_PATTERN_EN, SHORT_MONTH_PATTERN_SAFE, THREE_DECIMALS, WB,
    bounded, compiled, currency_code, jalali_month_length, jalali_month_number, jalali_to_gregorian, month_number, not_zloty,
    normalize_digits, rule, type_patterns,
)
from app.services import (
    cancel_day, cjk_dates, cyrillic_digits, date_math, date_roles, hijri_dates, letter_periods, locale_hi, locale_ru, locale_uk, notice_periods, replaced_dates,
)

_MONTH_NAMES = MONTH_PATTERN
_UPPER = "A-ZÀ-ÖØ-ÞİŞĞА-ЯЁ"  # a letter that can start a sentence, in the languages above
# a word ends here: not followed by a letter, or the word is of a script without spaces (Chinese, Japanese, Arabic)
_END = rf"(?:(?![^\W\d_])|(?<=[{NOSPACE}]))"
_START = rf"(?:(?<![\w\-])|(?=[{NOSPACE}]))"
_NOT_WORD = rf"(?:(?!\w)|(?<=[{NOSPACE}]))"
# a day, its ending ("1er", "15th", "15.") and the month name with the little words of the language ("15 de diciembre de 2026")
_DAY = r"(?<!\d)(?P<d>\d{1,2})(?:\.|er|º|°|st|nd|rd|th|[»”\"](?=\s+[а-яё]))?"  # «12» января 2027 г.
_OF = r"(?:de\s+|of\s+|d['’]\s?)?"
_ANY_MONTH = f"{MONTH_PATTERN}|{SHORT_MONTH_PATTERN}"

DATE_PATTERNS = [
    # 15.12.2026, 1.1.27 (Germany, Austria, Switzerland, Turkey, Russia ...)
    re.compile(r"(?<![\d.])(?P<d>\d{1,2})\.\s?(?P<m>\d{1,2})\.\s?(?P<y>\d{4}|\d{2})(?![\d.]*\d)"),
    # 2026-12-15, 2026/12/15, 2026.12.15
    re.compile(r"(?<!\d)(?P<y>\d{4})[-/.](?P<m>\d{1,2})[-/.](?P<d>\d{1,2})(?!\d)"),
    # 15/12/2026, 12/15/2026, 15-12-2026: day first or month first, see date_order()
    re.compile(r"(?<![\d/.\-])(?P<a>\d{1,2})(?P<sep>[/\-])(?P<b>\d{1,2})(?P=sep)(?P<y>\d{4}|(?<=/)\d{2})(?![\d/])"),
    # 15. Dezember 2026, 15 December 2026, 1er décembre 2026, 15 de diciembre de 2026, 15 Aralık 2026
    re.compile(rf"{_DAY}\s+{_OF}(?P<mn>{_MONTH_NAMES})\.?\s+(?:de\s+)?(?P<y>\d{{4}})", re.IGNORECASE),
    # the short names (locale_rules.SHORT_MONTH_NAMES): 5 Dec 2026, 15. Dez. 2026, 1er déc. 2026, 15 de dic. de 2026,
    # 5-Dec-2026, 05/Dec/2026, 5.Dez.2026; "Dec 5, 2026". Always with the day and a year of four digits beside them, so
    # "3 set 2" and "you may 5" are none
    re.compile(rf"{_DAY}(?:\s+{_OF}|(?<=\.)|[-/])(?P<mn>{SHORT_MONTH_PATTERN})(?:\.?,?\s+(?:de\s+)?|\.|[-/])(?P<y>20\d\d)(?!\d)",
               re.IGNORECASE),
    re.compile(rf"(?<![\w])(?P<mn>{SHORT_MONTH_PATTERN_EN})\.?\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<y>20\d\d)(?!\d)",
               re.IGNORECASE),
    # a year of two digits: 5-Dec-26; 15. Dez. 26 and 15 December '26 only where the date ends the line or the sentence:
    # "am 15. Dez. 26 Personen" is no year
    re.compile(rf"{_DAY}[-/](?P<mn>{_ANY_MONTH})[-/](?P<y>[2-4]\d)(?![\w]|[.,]\d)", re.IGNORECASE),
    re.compile(rf"{_DAY}(?:\s+{_OF}|(?<=\.))(?P<mn>{_ANY_MONTH})\.?\s+['’]?(?P<y>[2-4]\d)(?=\s*(?:$|[;:)\n]|[.,](?!\d)))",
               re.IGNORECASE),
    # December 15, 2026 / Dec 15th, 2026
    re.compile(rf"(?<![\w])(?P<mn>{_MONTH_NAMES})\.?\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<y>\d{{4}})", re.IGNORECASE),
    # Chinese and Japanese: 2026年12月14日, 2026年12月14号, 令和8年12月25日 (an era year, 令和元年 is its first), also with the
    # Gregorian year behind it, 令和8年（2026年）11月20日 (#589: the dates of a Japanese tax notice were not read); in words: cjk_dates
    re.compile(rf"(?:(?P<era>{'|'.join(ERAS)})\s*(?P<ey>元|\d{{1,2}})\s*年(?:\s*[（(]\s*\d{{4}}\s*年?\s*[)）])?|(?<!\d)(?P<y>\d{{4}})\s*年)\s*(?P<m>\d{{1,2}})\s*月\s*"
               rf"(?P<d>\d{{1,2}})\s*[日号]"), cjk_dates.WORD_DATE, hijri_dates.WORD_DATE,  # 15 Rajab 1448: hijri_dates
    # Persian, Solar Hijri: \u06f2\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 (the digits are Latin by then: 23 \u0622\u0630\u0631 1405); 1405/09/23 is the second pattern
    re.compile(rf"(?<!\d)(?P<d>\d{{1,2}})\s*(?P<jmn>{JALALI_MONTH_PATTERN})(?:[\s\u200c]*(?:{JALALI_MONTH_WORD}))?\s*"
               rf"(?:(?:{JALALI_YEAR_WORD})\s*)?(?P<y>1[34]\d\d)(?!\d)"),
    # the same in Latin letters: "27 Aban 1405"
    re.compile(rf"{_DAY}\s+(?P<jmn>{JALALI_LATIN_PATTERN}),?\s+(?P<y>1[34]\d\d)(?!\d)", re.IGNORECASE),
]
SLASH_DATE = DATE_PATTERNS[2]
# a date may run over a line break ("15.\n12.2026", "15. Dezember\n2026", "5 Dec\n2026"); see _sentences
_BROKEN_DATE = [(re.compile(a, re.IGNORECASE), re.compile(b, re.IGNORECASE)) for a, b in (
    (r"\S.*(?<![\d.,])\d{1,2}\.$", rf"(?:\d{{1,2}}\.\s?20\d\d(?!\d)|(?:{_ANY_MONTH})\.?\s+20\d\d(?!\d))"),
    (r"(?<![\d.,])\d{1,2}\.\s?\d{1,2}\.$", rf"20\d\d(?!\d|[.,]\d|\s?(?:{CURRENCY}))"),
    (r"(?<![\d.,/-])\d{1,2}[/-]\d{1,2}[/-]$", r"20\d\d(?!\d)"),
    (r"(?<![\d.,/-])\d{1,2}[/-]$", r"\d{1,2}[/-]20\d\d(?!\d)"),
    (r"(?<!\d)20\d\d-$", r"\d{1,2}-\d{1,2}(?!\d)"),
    (r"(?<!\d)20\d\d-\d{1,2}-$", r"\d{1,2}(?!\d)"),
    (rf"(?<![\d.,])\d{{1,2}}(?:\.|er|º|°|st|nd|rd|th)?\s+(?:de\s+|d['’]\s?)?(?:{_ANY_MONTH})\.?(?:\s+de)?$",
     rf"(?:de\s+)?20\d\d(?!\d|[.,]\d|\s?(?:{CURRENCY}))"),
    (rf"(?<!\w)(?:{MONTH_PATTERN}|{SHORT_MONTH_PATTERN_EN})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?$",
     rf"20\d\d(?!\d|[.,]\d|\s?(?:{CURRENCY}))"),
)]
# a year of the Solar Hijri calendar in a date in figures ("1405/09/23"): no letter of today speaks of 1300-1500 AD
JALALI_YEARS = range(1300, 1500)

DEADLINE_WORDS = compiled("deadline")
PAYMENT_WORDS = compiled("payment")
BY_DATE = compiled("by_date", WB + r"(?:{})\s*$")
# Turkish, Chinese and Japanese put the word behind the date: "15.12.2026 tarihine kadar", "2026年12月31日前",
# "2026年12月25日までに"
BY_DATE_AFTER = re.compile(rf"^\s*(?:{rule('by_date_after')}){_END}", re.IGNORECASE)
_DAY_NAMES = (r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag|lundi|"
              r"mardi|mercredi|jeudi|vendredi|samedi|dimanche|lunes|martes|miércoles|jueves|viernes|sábado|domingo|lunedì|"
              r"martedì|mercoledì|giovedì|venerdì|sabato|domenica|" + locale_ru.WEEKDAYS + "|" + locale_uk.WEEKDAYS + "|" + locale_hi.WEEKDAYS + r"|(?:hari\s+)?(?:senin|selasa|rabu|kamis|jum['’]?at|sabtu|ahad|minggu(?=,))")
# a weekday between the word of a deadline (or of a new day) and its date: "by Friday, ", "bis Freitag, den ", "avant le vendredi ",
# "\u0642\u0628\u0644 \u064a\u0648\u0645 \u0627\u0644\u062c\u0645\u0639\u0629 ", "\u062a\u0627 \u062c\u0645\u0639\u0647 "; behind a date: "（金）", " Cuma"
_WEEKDAY_BEFORE = re.compile(rf"(?:(?<!\w)(?:the )?(?:{_DAY_NAMES}),?\s+(?:den |dem |le |the )?|"
                             r"(?:\u064a\u0648\u0645 )?(?:\u0627\u0644\u0633\u0628\u062a|\u0627\u0644\u0623\u062d\u062f|\u0627\u0644\u0627\u062b\u0646\u064a\u0646|\u0627\u0644\u0625\u062b\u0646\u064a\u0646|\u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621|\u0627\u0644\u0623\u0631\u0628\u0639\u0627\u0621|\u0627\u0644\u062e\u0645\u064a\u0633|\u0627\u0644\u062c\u0645\u0639\u0629)\u060c?\s+|"
                             r"(?:\u0631\u0648\u0632 )?(?:\u0634\u0646\u0628\u0647|\u06cc\u06a9[\s\u200c]?\u0634\u0646\u0628\u0647|\u062f\u0648\u0634\u0646\u0628\u0647|\u0633\u0647[\s\u200c]?\u0634\u0646\u0628\u0647|\u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647|\u067e\u0646\u062c[\s\u200c]?\u0634\u0646\u0628\u0647|\u062c\u0645\u0639\u0647)\u060c?\s+)$", re.IGNORECASE)
_WEEKDAY_BEHIND = re.compile(r"^\s*(?:[(（](?:[月火水木金土日](?:曜日?)?|(?:星期|周)[一二三四五六日])[)）]|"
                             r"(?:pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar)(?=\s+g[üu]n))", re.IGNORECASE)
_RANGE_START = re.compile(r"(?<!\w)(?:vom|von|from|between|du|de|del|desde|dal|\u0627\u0632|自|从)\s[^.;]{0,24}\d{1,2}[^;]{0,36}$", re.IGNORECASE)
_ELISION = re.compile(r"(?<!\w)l['’]\s?$", re.IGNORECASE)  # "entro l'11 dicembre"


def _lead(sentence: str, at: int, size: int = 22) -> str:
    """The words right in front of a date, without its weekday."""
    return _WEEKDAY_BEFORE.sub("", sentence[max(0, at - size - 24):at])[-size:]


def _by_before(text: str, at: int):
    """The word of a deadline in front of the date at `at` ("by Friday, 11 December", "entro l'11 dicembre"), or None."""
    near = BY_DATE.search(text[max(0, at - 22):at])
    if near:
        return near
    lead = _lead(text, at)
    by = BY_DATE.search(lead) or BY_DATE.search(_ELISION.sub("", lead))
    # "von Mittwoch, dem 21. bis Freitag, dem 23. April 2027" is a period, not a deadline
    return by if by and not _RANGE_START.search(text[max(0, at - 70):at]) else None


def _by_behind(sentence: str, end: int):
    """The same behind a date that ends at `end` ("11 Aralık 2026 Cuma gününe kadar", "2026年12月11日（金）までに"), or None."""
    return BY_DATE_AFTER.search(_WEEKDAY_BEHIND.sub("", sentence[end:end + 42])[:30])


SHORT_LINE = 60  # shorter lines without an end mark are headings, address lines or "label: value" rows
# "bitte kommen Sie am 18.11.2026 um 10:30 Uhr": an appointment needs a time of day or a word that names one
APPOINTMENT_WORDS = compiled("appointment")
# 10:30, 10.30 Uhr, 3:30 pm, 9 am, 14h30, "a las 10:30", "alle ore 9", "saat 10:30"
TIME_OF_DAY = re.compile(
    rf"(?:\b|(?<=[{NOSPACE}]))(?<!\d)(?P<h>[01]?\d|2[0-3]):(?P<min>[0-5]\d)(?:\s?(?P<ap>am|pm|a\.m\.|p\.m\.))?(?![\d:])"
    r"|\b(?P<h1>[01]?\d|2[0-3])\.(?P<min1>[0-5]\d)\s?(?:uhr|h\b|(?P<ap1>am|pm)\b)"
    r"|\b(?P<h2>[01]?\d|2[0-3]) uhr\b"
    r"|\b(?P<h3>1[0-2]|0?[1-9])\s?(?P<ap3>am|pm)\b"
    r"|\b(?P<h4>[01]?\d|2[0-3])\s?h\s?(?P<min4>[0-5]\d)?\b"
    r"|\b(?:a las|a la|alle ore|alle|ore|saat)\s+(?P<h5>[01]?\d|2[0-3])(?:[:.](?P<min5>[0-5]\d))?\b"
    r"|(?<!\d)(?P<h6>[01]?\d|2[0-3])\s?[时時点點](?:\s?(?P<min6>[0-5]?\d)\s?分)?",
    re.IGNORECASE,
)
# between a date and its time of day: "on 9 December 2026 at 10:30", "am 18.11.2026 um 10:30 Uhr", "le 9 décembre 2026 à
# 10h30", "10 Aralık 2026 Perşembe günü saat 14:45", "12月10日（木）14時45分", "4 December 2026, between 9:00 and 11:00"
CLOCK_JOIN = re.compile(
    r"^[\s\u200c]*(?:[,\u060c(（]\s*)?(?:(?:pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar)\s+)?(?:günü,?\s+)?"
    r"(?:[月火水木金土日](?:曜日)?|(?:星期|周)[一二三四五六日])?[)）]?\s*"
    r"(?:(?:at|um|gegen|à|a|alle|between|zwischen|entre|tra le|fra le|entre las|\u0627\u0644\u0633\u0627\u0639\u0629|\u0633\u0627\u0639\u062a)\s*)?"
    r"(?:下午|上午|午后|午後|午前)?", re.IGNORECASE)
# the label of the date of the letter ("Datum:"), or of an earlier document ("Rechnung vom"): not something to do
LETTER_DATE = re.compile(rf"{WB}(?:{rule('letter_date_label')}|{rule('document_date_ref')})\s*:?\s*$", re.IGNORECASE)
# "Due date: 15.12.2026" and "Zahlungsziel" are deadlines even though they end in "date"
NOT_LETTER_DATE = re.compile(r"\b(?:due|payment|pay|expiry|expiration|deadline|cancellation|renewal|effective|delivery|"
                             r"appointment|closing|start|end|termination)\s+date\s*:?\s*$", re.IGNORECASE)


def _numbers():
    # amounts: 1.234,56 (point thousands, comma decimals), 1,234.56, 1 234,56 (spaces), 1'234.56 (Swiss), 412,- , 500
    sep = "[.,'’   ]"
    # India, Pakistan, Nepal: 1,23,456.00 (lakh and crore: two digits between the commas, three at the end); and three
    # decimals of a number without separators, only beside a currency that has them (1250.500 KWD)
    three = "|".join(THREE_DECIMALS)
    # not behind another mark ("1\u3001200\u5186", "2\uff0c300\u5143", "125/000"): part of a number, or two numbers; and never a
    # number a scan cut ("101.O1", "96.2O", "1,O88.50"): it is not read at all
    doubt = r"(?<!\d[/\u3001\uff0c\u060c])(?<![\u4e07\u842c\u4ebf\u5104\u5343\u767e\u5341])"
    cut = r"(?![.,]?\d{0,2}[OoIl|][\dOoIl|.,]*(?![^\W\d_]))"
    return (doubt + rf"(?<![\d.,'’  ])(?:\d{{1,2}}(?:,\d{{2}})+,\d{{3}}|\d{{1,3}}(?:{sep}\d{{3}})+"
            rf"|\d{{4,}}[.,]\d{{3}}(?=\s?(?:{three}))|(?:(?<=(?:{three}))|(?<=(?:{three})\s))\d{{4,}}[.,]\d{{3}}|\d+)"
            r"(?:[.,]\d{1,2}(?!\d)|[.,][-–—]{1,2}(?!\w))?(?!\d|[.,]\d)" + cut)


NUMBER = _numbers()
# Chinese and Japanese count large sums in ten thousands: "200\u4e07\u5143" is 2,000,000 CNY, "70\u4e07\u5186" 700,000 JPY (and
# \u4ebf/\u5104, a hundred million). The sign stands between the number and the currency (release test \u00a755, zh/03, ja/03).
CJK_MULTIPLIERS = {"\u4e07": 10_000, "\u842c": 10_000, "\u4ebf": 100_000_000, "\u5104": 100_000_000, "\u5343": 1000, "\u767e": 100}
CJK_MULTIPLIERS.update({a + b: CJK_MULTIPLIERS[a] * CJK_MULTIPLIERS[b] for a in "\u5343\u767e" for b in "\u4e07\u842c\u4ebf\u5104"})
_MULTIPLIER = "(?:" + "|".join(sorted(CJK_MULTIPLIERS, key=len, reverse=True)) + ")"
# Persian says thousand, million and billion as words: "\u06f2\u06f5\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646" is 250,000, "\u06f2 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 \u06f5\u06f0\u06f0 \u0647\u0632\u0627\u0631" 2,500,000
PERSIAN_SCALES = {"\u0647\u0632\u0627\u0631": 1000, "\u0645\u06cc\u0644\u06cc\u0648\u0646": 10**6, "\u0645\u06cc\u0644\u06cc\u0627\u0631\u062f": 10**9}
_PERSIAN_SCALE = "(?:" + "|".join(w.replace("\u06cc", "[\u06cc\u064a]") for w in PERSIAN_SCALES) + ")"
_PART = r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d{1,2})?"
_JOIN = r"[\s\u200c]{0,2}"
# a number of several parts: "1\u4e072,340\u5186", "3\u4e075\u5343\u5186", and the Persian ones above
_MIXED = (rf"(?:{_PART}){_MULTIPLIER}(?:(?:{_PART}){_MULTIPLIER})*(?:{_PART})(?:{_MULTIPLIER})?|"
          rf"(?:{_PART}){_JOIN}{_PERSIAN_SCALE}(?:{_JOIN}\u0648{_JOIN}(?:{_PART}){_JOIN}{_PERSIAN_SCALE})*(?:{_JOIN}\u0648{_JOIN}(?:{_PART}))?|"  rf"(?:{_PART}){_JOIN}{locale_hi.SCALE}(?:{_JOIN}(?:{_PART}){_JOIN}{locale_hi.SCALE})*(?:{_JOIN}(?:{_PART}))?")
_MIXED_PART = re.compile(rf"(?P<n>{_PART}){_JOIN}(?P<x>{_MULTIPLIER}|{_PERSIAN_SCALE}|{locale_hi.SCALE})?", re.IGNORECASE)
# a currency and its number stand on one line: "\u5143\n200" is the end of one table cell and the start of the next
# (with a half-space or a direction mark: "\u06f1\u06f2\u06f5\u066c\u06f0\u06f0\u06f0\u200c\u062a\u0648\u0645\u0627\u0646")
_GAP = r"[\u200c\u200e\u200f]?[^\S\n]?[\u200c\u200e\u200f]?"
# "€1.2m", "$5k", "EUR 1.5 million": right behind the number ("€5 m" and "£3.00/m³" are none)
_SCALE = r"(?:m|mn|bn|k)(?![\w³²/])|[^\S\n]?(?:mio\.?|mrd\.?|millions?|millionen|billions?|milliarden|" + "|".join([*locale_hi.SCALES, *SCALE_WORDS]) + r")(?!\w)"
_SCALES = {"m": 10**6, "mn": 10**6, "mio": 10**6, "million": 10**6, "millions": 10**6, "millionen": 10**6, "k": 1000,
           "bn": 10**9, "mrd": 10**9, "billion": 10**9, "billions": 10**9, "milliarden": 10**9, **locale_hi.SCALES, **SCALE_WORDS}
_AMOUNT_PATTERN = re.compile(rf"(?:(?P<c1>{CURRENCY}){_GAP}(?P<n1>{NUMBER})(?P<x1>{_MULTIPLIER}|{_SCALE})?)|"
                             rf"(?:(?P<n2>(?<![\d.,/\u3001\uff0c\u060c\u4e07\u842c\u4ebf\u5104\u5343\u767e\u5341])(?:{_MIXED})|{NUMBER}){_GAP}(?P<x2>{_MULTIPLIER}|(?:{'|'.join(SCALE_WORDS)})(?!\w))?{_GAP}(?P<c2>{CURRENCY}))",
                             re.IGNORECASE)

# "Electricity October 2026 GBP 129.40", "Water Q3 2026 CHF 64.70", "Abschlag November 2026 EUR 58,10": the year of the
# period stands right before the currency code, and the pattern above alone reads "2026 GBP" and loses the 129.40.
# The rule: a plain year (1900-2099, four digits, no separator, no cents) directly before a currency is not the amount
# when the currency itself starts an amount ("GBP 129.40") and either
#   * that amount has cents ("129.40", "58,10"): a price is written with cents, a year never is, or
#   * the year follows a month, a quarter or the word for year ("October 2026", "Q3 2026", "Jahr 2026"),
# and the currency then belongs to the number after it. In every other case the year stays the amount, so a real
# amount of 2026 still counts: "Total 2026 EUR" (no number follows), "Bitte zahlen Sie 1950 EUR 14 Tage nach Erhalt"
# (no cents, and nothing before 1950 makes it a year).
_PLAIN_YEAR = re.compile(r"(?:19|20)\d{2}")
_CENTS = re.compile(r"[.,]\d{1,2}$")
_YEAR_CONTEXT = re.compile(
    rf"(?:\b(?:{MONTH_PATTERN}|jan|feb|mar|apr|jun|jul|aug|sep|oct|okt|nov|dec|dez)\.?"
    r"|\b[QH][1-4]|\b[1-4]\.?\s?(?:quartal|quarter|trimestre|çeyrek)|\bFY"
    r"|\b(?:year|jahr|año|ano|année|annee|anno|yıl|yil|ejercicio|exercice|geschäftsjahr|steuerjahr|tax year))"
    r"\W{0,3}$", re.IGNORECASE)


def mixed_number(written: str) -> Optional[Decimal]:
    """The value of a number of several parts ("1\u4e072,340", "3\u4e075\u5343", "2 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 500 \u0647\u0632\u0627\u0631"); None for any other, and
    when the parts do not get smaller, each less than the scale before it."""
    total, before, scaled = Decimal(0), None, False
    for m in _MIXED_PART.finditer(written):
        word = (m.group("x") or "").replace("\u064a", "\u06cc")
        scale = CJK_MULTIPLIERS.get(word) or PERSIAN_SCALES.get(word) or locale_hi.SCALES.get(word.lower()) or 1
        value = Decimal(m.group("n").replace(",", "")) * scale
        if before is not None and (scale >= before or value >= before):
            return None
        total, before, scaled = total + value, scale, scaled or scale > 1
    return total if scaled else None


# a number in words goes on in figures: "\u067e\u0627\u0646\u0635\u062f \u0648 \u06f2\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", "\u06cc\u06a9 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 \u06f5\u06f0\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646"
_WORDS_BEFORE = re.compile(rf"(?:{_PERSIAN_SCALE}|\u0635\u062f|\u062f\u0648[\u06cc\u064a]\u0633\u062a|\u0633[\u06cc\u064a]\u0635\u062f|\u067e\u0627\u0646\u0635\u062f|\u0628[\u06cc\u064a]\u0633\u062a|\u0633[\u06cc\u064a]|\u0686\u0647\u0644|\u067e\u0646\u062c\u0627\u0647|\u0634\u0635\u062a|\u0647\u0641\u062a\u0627\u062f|\u0647\u0634\u062a\u0627\u062f|"
                           r"\u0646\u0648\u062f|\u062f\u0647)\s+\u0648\s+$")


def _doubtful(text: str, m) -> bool:
    """No amount: zeros only ("000"), a number in words that goes on in figures, parts that make no number."""
    number = m.group("n1") or m.group("n2")
    if re.fullmatch(r"0{2,}", number) or _WORDS_BEFORE.search(text[max(0, m.start() - 24):m.start()]) or not_zloty(text[max(0, m.start() - 24):m.start()], m.group("c1")):
        return True
    return bool(m.group("n2") and re.search(rf"\d{_JOIN}(?:{_MULTIPLIER}|{_PERSIAN_SCALE}|{locale_hi.SCALE})", number, re.IGNORECASE) and mixed_number(number) is None)


def _year_before_amount(text: str, m) -> bool:
    """m is "<number> <currency>": True when the number is the year of a period and the currency starts the real
    amount (the rule above)."""
    if not m.group("n2") or not _PLAIN_YEAR.fullmatch(m.group("n2")):
        return False
    after = _AMOUNT_PATTERN.match(text, m.start("c2"))
    if not after or not after.group("n1"):
        return False
    return bool(_CENTS.search(after.group("n1")) or _YEAR_CONTEXT.search(text[max(0, m.start() - 40):m.start()]))


def _unit_before_amount(text: str, m) -> bool:
    """"15 m3 £3.00": the 3 of a unit (m³ read as m3) right before a currency sign is no amount. In Chinese, Japanese,
    Arabic and Persian a word stands right before a number ("保费815.00元", "保険料58,960円")."""
    if not m.group("n2") or m.start("n2") == 0:
        return False
    before = text[m.start("n2") - 1]
    return before.isalpha() and not _NOSPACE_CHAR.match(before)


_NOSPACE_CHAR = re.compile(f"[{NOSPACE}]")
_DATED_END = re.compile(r"(?:\d{4}|日)\s*[)）]?\s*$")


# "2 150,00 EUR": a thousand space, or a quantity in front of 150,00? A no-break space is always a thousand space. With a
# plain space the rest of the line decides, and where nothing does, the number is not read at all: never a guess.
_PLAIN_GROUP = re.compile(r"(?P<head>\d{1,3}) (?P<tail>\d{3}(?:[.,]\d{1,3}|[.,][-–—]{1,2})?)")
_NO_BREAK_GROUP = re.compile("\\d[\u00a0\u202f]\\d{3}(?!\\d)")
_SPACE_CURRENCIES = re.compile("|".join(CURRENCY_WORDS[c] for c in ("PLN", "CZK", "SEK", "NOK", "HUF")), re.IGNORECASE)
_FRENCH = re.compile(r"\b(?:vous|votre|vos|nous|avant|montant|facture|factures|payer|le|les|des|du|une|est|et)\b", re.IGNORECASE)
_GERMAN = re.compile(r"\b(?:der|die|das|und|bitte|sie|ihre?|betrag)\b", re.IGNORECASE)
# the column of a quantity or a position right in front: "Pos. 2 150,00 EUR", "Menge 2 150,00 EUR", "Qty 2 150.00"
_QUANTITY_BEFORE = re.compile(r"(?<!\w)(?:pos(?:ition)?|menge|anzahl|stück|stk|qty|quantity|qté|quantité|cantidad|cant|"
                              r"quantità|qtà|adet|miktar)\.?[ \t]*:?[ \t]*$", re.IGNORECASE)
# the number of a paper right in front: "Nr. 12 345,00 EUR"; "Rechnung 12 345,00 EUR" (bill 12 over 345,00, or a bill over
# 12 345,00)
_NUMBER_SURE = re.compile(r"(?<!\w)(?:nr|no|nº|n°|number|nummer|num|numéro|número|numero)\.?[ \t]*$|[#№][ \t]*$", re.IGNORECASE)
_NUMBER_BEFORE = re.compile(r"(?<!\w)(?:rechnung|invoice|bill|facture|factura|fattura|fatura|item|art(?:ikel)?|artículo|"
                            r"articolo)\.?[ \t]*$", re.IGNORECASE)
# a row of a table: it starts with its position or quantity and a name, or an amount stands right in front
_ROW_BEFORE = re.compile(r"^[ \t|]*\d{1,3}[.)]?[ \t]+(?:\S[^\n]{0,40}[ \t])?[A-ZÄÖÜÀ-Þ0-9][^\s]*[ \t|]*$|\d[.,]\d{2}[ \t|]+$")
_LINE_AMOUNT = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:[.,'’ \u00a0\u202f]\d{3})+|\d+)[.,]\d{2}(?!\d)")


def _grouped(text: str, m):
    """True when the plain spaces inside number n2 of match m are thousand spaces, None when the text does not say, and
    where the number starts when its first figures are a quantity of their own ("Pos. 2 150,00 EUR": at 150,00)."""
    group = _PLAIN_GROUP.fullmatch(m.group("n2") or "")
    if not group:
        return True  # no plain space, or several ("1 234 567,00")
    start, stop = text.rfind("\n", 0, m.start("n2")) + 1, text.find("\n", m.end())
    before, after = text[start:m.start("n2")], text[m.end():stop if stop >= 0 else len(text)]
    tail = m.start("n2") + group.start("tail")
    if _QUANTITY_BEFORE.search(before):
        return tail
    if re.search(r"[:=(]\s*$", before) or TOTAL_BEFORE.search(before):
        return True
    rest = _LINE_AMOUNT.match(after.lstrip(" \t|"))
    if rest:  # quantity times price is the sum behind it: "2 150,00 EUR 300,00 EUR"
        one, both = parse_number(group.group("tail")), parse_number(rest.group(0))
        if one and both and Decimal(one) * int(group.group("head")) == Decimal(both):
            return tail
    if _NUMBER_SURE.search(before):
        return None
    if _NO_BREAK_GROUP.search(text) or _SPACE_CURRENCIES.fullmatch(m.group("c2")) or (
            len({w.lower() for w in _FRENCH.findall(text)}) >= 2 and not _GERMAN.search(text)):
        return True  # a letter that writes its numbers with spaces
    if _NUMBER_BEFORE.search(before) or _ROW_BEFORE.search(before):
        return None
    if not before.strip() and rest and " " not in rest.group(0):
        return None  # the first column of a row with more amounts
    return True


class _AmountPattern:
    """The amount pattern plus the year rule above, which a regular expression alone cannot say: finditer and search
    skip a year before a currency and find the amount that starts at the currency instead. Everything else is the
    compiled pattern's."""

    def __init__(self, pattern):
        self._pattern = pattern

    def finditer(self, text: str, pos: int = 0, endpos: Optional[int] = None):
        end = len(text) if endpos is None else min(endpos, len(text))
        while pos <= end:
            m = self._pattern.search(text, pos, end)
            if not m:
                return
            if _year_before_amount(text[:end], m) or _unit_before_amount(text, m):
                pos = m.start("c2")  # the next match starts at the currency
                continue
            if _doubtful(text[:end], m):
                pos = m.end()
                continue
            whole = _grouped(text[:endpos], m)
            if whole is None:
                pos = m.end()
                continue
            if whole is not True:
                m = self._pattern.match(text, whole, end) or m
            yield m
            pos = max(m.end(), m.start() + 1)

    def search(self, text: str, pos: int = 0, endpos: Optional[int] = None):
        return next(self.finditer(text, pos, endpos), None)

    def __getattr__(self, name):
        return getattr(self._pattern, name)


AMOUNT = _AmountPattern(_AMOUNT_PATTERN)
# "eine Mahngebühr von 10,00 EUR. Bitte überweisen Sie den offenen Betrag bis …": the fee is not what is due
FEE_BEFORE = re.compile(rf"(?:{rule('fee')})(?:\s+(?:de|d['’]|di|del|por)\s+\w+)?\W{{0,3}}(?:von|in höhe von|of|de|d['’]|di|por|:)?\s*$",
                        re.IGNORECASE)
# "687,12 EUR (bisher 598,40 EUR)", "6,90 EUR statt bisher 4,90 EUR": the old amount is not what is due
OLD_BEFORE = re.compile(rf"{WB}(?:{rule('old_amount')})\W{{0,3}}(?:bisher\W{{0,2}})?$", re.IGNORECASE)
# "£3.00/m³" (as the OCR reads it also "/m3", "/m?"), "0,32 €/kWh", "0,32 EUR pro kWh", "12,00 € par mois": a price per
# unit, not an amount to pay. After the amount: a slash and a letter, or a word like "per" and a unit.
RATE_AFTER = re.compile(rf"[ \t]?/[ \t]?[^\W\d_]\S*|[ \t]*(?:{rule('rate_per')})[ \t]+(?:{rule('rate_unit')})(?!\w)",
                        re.IGNORECASE)
# in front of it: "Preis pro kWh: 0,32 €", "Rate per m³ £3.00", "kWh başına 0,32 TL"
RATE_BEFORE = re.compile(rf"(?<!\w)(?:{rule('rate_per')})[ \t]+(?:{rule('rate_unit')})[ \t]*(?:\([^)\n]{{0,20}}\))?[ \t]*[:=]?[ \t]*$|"
                         rf"(?<!\w)(?:{rule('rate_unit')})[ \t]+başına[ \t]*:?[ \t]*$", re.IGNORECASE)
# the label of the sum to pay right in front of it: "Total due £63.40", "Gesamtbetrag: 84,20 EUR", "Montant à payer : 112,30
# EUR", "the total due of 63.40 GBP", "Total (incl. VAT): £63.40"; not "Subtotal £63.40" or "Ara toplam"
TOTAL_BEFORE = re.compile(rf"{_START}(?<!ara )(?:{rule('total')}){_NOT_WORD}[ \t]*(?:[(（][^)）\n]{{0,30}}[)）])?[ \t]*"
                          r"(?:of|von|de|di|du|:|=)?[ \t]*:?[ \t]*$", re.IGNORECASE)
# a sentence about paying or a due day ("Due by: 12 December 2026"); see find_dates
PAY_DUE = compiled("pay_due")
# a sentence that asks for an answer, a consent, a reading or a paper, not for money
ASKS_ANSWER = compiled("asks_answer")
# "you can appeal by 20 December 2026", "Einspruch bis", "recours avant", "ricorso entro": an objection deadline
OBJECTION = compiled("objection")
# "if you do not want to renew, tell us by 31 December 2026", "Kündigung bis", "disdetta entro": the last day to opt out
OPT_OUT = compiled("opt_out")
PAY_VERB = compiled("pay_verb")
# "le prix est fixe jusqu'au 31/12/2027", "prezzo bloccato fino al 30/06/2027": how long a price runs, nothing to do
VALID_UNTIL = compiled("valid_until")
SET_FOR, SET_YOUR, COMES_ON = compiled("set_for"), compiled("set_your"), compiled("comes_on")
CALLED_OFF, MOVED = compiled("called_off"), compiled("moved")
OFF_FIRST, OFF_AROUND, OFF_NOT, OFF_IF = (compiled(name) for name in ("off_first", "off_around", "off_not", "off_if"))
OLD_DAY, NEW_DAY = compiled("old_day", WB + r"(?:{})\s*$"), compiled("new_day", WB + r"(?:{})\s*$")
OLD_AFTER, NEW_AFTER = compiled("old_after", r"\s*(?:{})"), compiled("new_after", r"\s*(?:{})")
ORGANISATION, ADDRESSEE = compiled("organisation"), compiled("addressee")
SALUTATION = compiled("salutation", WB + r"(?:{})")
# "ab dem 01.02.2027 beträgt Ihr Beitrag …": the day something changes, not something to do or pay
FROM_DATE = compiled("from_date", WB + r"(?:{})\s*$")
FROM_DATE_AFTER = re.compile(rf"^\s*(?:{rule('from_date_after')}){_END}", re.IGNORECASE)
# "bis zum 15.12." without a year, after a word that makes it a deadline; the letter's year is meant
NO_YEAR = re.compile(r"(?<![\d.])(?P<d>\d{1,2})\.(?P<m>\d{1,2})\.(?!\s?\d)")
# "bis zum 15. Dezember", "avant le 15 décembre", "hasta el 15 de diciembre"
NO_YEAR_NAMED = re.compile(rf"{_DAY}\s+{_OF}(?P<mn>{_MONTH_NAMES}|{SHORT_MONTH_PATTERN_SAFE})(?![\w])"
                           rf"(?!\.?,?\s*(?:de\s+)?\d{{4}})(?!\.?\s+['’]?[2-4]\d\s*(?:$|[;:)\n]|[.,](?!\d)))", re.IGNORECASE)
# a Solar Hijri day and month in Persian letters with no year behind ("19 Azar"); see find_dates
SOLAR_NO_YEAR = re.compile(rf"(?<![\d.,/])(?P<d>\d{{1,2}})[ \u200c]*(?P<jmn>{JALALI_MONTH_PATTERN})(?:[ \u200c]*(?:{JALALI_MONTH_WORD}))?"
                           rf"(?![\u0621-\u064a\u066e-\u06d3])(?!\s*[,\u060c]?\s*(?:(?:{JALALI_YEAR_WORD})\s*)?\d{{4}})")
# "Zeitraum 01.01.2025 bis 31.12.2025", "du 01/01/2026 au 31/12/2026": the end of a period, not a deadline; a year or a
# whole date before the word, not the cents of an amount ("CHF 1234.50 bis 15.01.2027") nor an amount ("CHF 1234 bis")
PERIOD_END = re.compile(rf"(?:(?<!\d)(?:1[34]|19|20)\d\d|\d{{4}}[./-]\d{{1,2}}[./-]\d{{1,2}}|(?<![\d.,])\d{{1,2}}[./-]\d{{1,2}}[./-]\d\d|"
                        rf"\d{{1,2}}\s*日)\s*(?:{rule('period_join')})\s*$", re.IGNORECASE)
# "Fatura Dönemi 15.10.2026 - 14.11.2026", "Abrechnungszeitraum: 01.11.2025 bis 31.10.2026": the start of a period (a
# date right before the word that joins it to another date) and any date under the label of a period or a meter
# reading are what the bill is about, never a day to pay (§51 tr-01). A due date never stands there.
PERIOD_START_AFTER = re.compile(rf"^\s*(?:{rule('period_join')})\s*(?:\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{2,4}}|"
                                rf"\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}\.?[\s/-]+(?:{_ANY_MONTH})(?!\w)|"
                                rf"(?:\d{{4}}|{'|'.join(ERAS)})\s*年)", re.IGNORECASE)
PERIOD_LABEL = re.compile(rf"{_START}(?:{rule('period_label')}){_NOT_WORD}[^\d\n]{{0,12}}$", re.IGNORECASE)
# the line "Rheinstadt, 03.11.2026", "Paris, le 3 novembre 2026", "Madrid, 3 de noviembre de 2026"
PLACE_DATE = re.compile(rf"^\s*(?:(?:[гм]\.\s?)?[{_UPPER}][\w .\-]{{1,40}}|[\u0900-\u097f][\u0900-\u097f .\-]{{1,40}}),\s*(?:den\s+|le\s+|el\s+|il\s+|the\s+|l[iì]\s+)?(?P<rest>[«“\"]?\d.{{5,30}})$", re.MULTILINE)


# Notice periods: "give notice at least 30 days before 31 March 2027" -> the last day to give notice is 1 March 2027.
_COUNT = r"(?P<n>\d{1,3}|" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")"
_UNIT = r"(?P<unit>" + "|".join(PERIOD_UNITS.values()) + r")\b"
NOTICE_SENTENCE = re.compile(r"\b(?:" + "|".join(NOTICE_WORDS.values()) + r")", re.IGNORECASE)
NOTICE_BEFORE = re.compile(_COUNT + r"[\s-]*" + _UNIT + r"(?:['’]s?)?\s+(?:(?:written\s+)?notice\s+)?(?:" + "|".join(PERIOD_BEFORE.values())
                           + r")\b(?P<tail>[^\d]{0,50})$", re.IGNORECASE)
# "ein Monat vor Ablauf, also bis 30.11.2026": the letter already names the last day, nothing is counted back
EXPLICIT_DAY = re.compile(r"\b(?:bis|sp[äa]testens|also|d\.\s?h\.|by|until|i\.e\.|namely|jusqu\w*|hasta|es decir|entro|cio[èe]|yani|" + locale_ru.EXPLICIT_DAY + "|" + locale_uk.EXPLICIT_DAY + r")\b|c.est-[àa]-dire",
                          re.IGNORECASE)
# Turkish puts it behind the date: "31 Mart 2027 tarihinden en az 30 gün önce"
NOTICE_AFTER = re.compile(r"^\s*(?:tarihinden\s+|tarihine\s+)?(?:en az\s+)?" + _COUNT + r"\s*" + _UNIT + r"\s+önce", re.IGNORECASE)
CONTRACT_START_BEFORE = re.compile(r"(?:" + CONTRACT_START + r")[^\d]{0,25}$", re.IGNORECASE)
CONTRACT_START_SENTENCE = re.compile(CONTRACT_START, re.IGNORECASE)


def _count(word: str) -> Optional[int]:
    return int(word) if word.isdigit() else NUMBER_WORDS.get(word.lower())


# Chinese and Japanese numbers in words: \u516d\u5341 (60), \u5341\u4e94 (15), \u4e09 (3), \u4e00\u767e\u4e8c\u5341 (120)
_CJK_DIGITS = {"\u3007": 0, "\u96f6": 0, "\u4e00": 1, "\u4e8c": 2, "\u4e24": 2, "\u5169": 2, "\u4e09": 3, "\u56db": 4,
               "\u4e94": 5, "\u516d": 6, "\u4e03": 7, "\u516b": 8, "\u4e5d": 9}
_CJK_TENS = {"\u5341": 10, "\u767e": 100}


def cjk_number(word: str) -> Optional[int]:
    """"60", "\u516d\u5341" -> 60; None when the word is no number."""
    word = (word or "").strip()
    if word.isdigit():
        return int(word)
    total, digit = 0, None
    for ch in word:
        if ch in _CJK_DIGITS:
            digit = _CJK_DIGITS[ch]
        elif ch in _CJK_TENS:
            total += (1 if digit is None else digit) * _CJK_TENS[ch]
            digit = None
        else:
            return None
    return (total + (digit or 0)) or None


def _receipt_period():
    """"\u81ea\u6536\u5230\u672c\u901a\u77e5\u4e66\u4e4b\u65e5\u8d77\u516d\u5341\u65e5\u5185" (within sixty days from the day this notice was received), and in Japanese
    "\u3053\u306e\u901a\u77e5\u3092\u53d7\u3051\u305f\u65e5\u306e\u7fcc\u65e5\u304b\u3089\u8d77\u7b97\u3057\u3066\u0033\u304b\u6708\u4ee5\u5185": a period counted from the day of receipt (locale_data rules
    receipt_from, period_days/weeks/months). None when no language has these words."""
    parts = [rule(name) for name in ("receipt_from", "period_days", "period_weeks", "period_months")]
    if not all(parts):
        return None
    start, days, weeks, months = parts
    number = "\\d{1,3}|[" + "".join(_CJK_DIGITS) + "".join(_CJK_TENS) + "]{1,5}"
    return re.compile(rf"(?:{start})\s*(?P<n>{number})\s*(?:(?P<months>{months})|(?P<weeks>{weeks})|(?P<days>{days}))",
                      re.IGNORECASE)


RECEIPT_PERIOD = _receipt_period()
# right after the date: the day the notice counts as received ("\uff08\u672c\u901a\u77e5\u4ee52026\u5e7411\u670820\u65e5\u9001\u8fbe\u8ba1\uff09", zh/04 of the 2.6.1 kit)
SERVED_AFTER = re.compile(rf"^\s*(?:{rule('served_after')})", re.IGNORECASE) if rule("served_after") else None


def plus_period(day: date, count: int, unit: str) -> date:
    """day plus count days, weeks or months (31 January plus one month is 28 February)."""
    if unit == "days":
        return day + timedelta(days=count)
    if unit == "weeks":
        return day + timedelta(weeks=count)
    return date_math.add_months(day, count)


def receipt_deadline(sentence: str, end: int, when: date) -> Optional[date]:
    """When the date at sentence[:end] is the day a notice counts as received and the sentence gives a period from
    that day ("\u81ea\u6536\u5230\u672c\u901a\u77e5\u4e66\u4e4b\u65e5\u8d77\u516d\u5341\u65e5\u5185 \u2026 \uff08\u672c\u901a\u77e5\u4ee52026\u5e7411\u670820\u65e5\u9001\u8fbe\u8ba1\uff09"), the last day of the period (the day of
    receipt not counted: 20 November + 60 days = 19 January); else None."""
    if not RECEIPT_PERIOD or not SERVED_AFTER or not SERVED_AFTER.match(sentence[end:end + 10]):
        return None
    hit = RECEIPT_PERIOD.search(sentence)
    count = cjk_number(hit.group("n")) if hit else None
    if not count:
        return None
    unit = "months" if hit.group("months") else ("weeks" if hit.group("weeks") else "days")
    return plus_period(when, count, unit)


def _unit(word: str) -> Optional[str]:
    return next((k for k, rx in PERIOD_UNITS.items() if re.fullmatch(rx, word, re.IGNORECASE)), None)


def minus_period(day: date, count: int, unit: str) -> date:
    """day minus count days, weeks or months (31 March minus one month is 28 February, the last day that exists)."""
    if unit == "days":
        return day - timedelta(days=count)
    if unit == "weeks":
        return day - timedelta(weeks=count)
    return date_math.add_months(day, -count)


def notice_deadline(sentence: str, start: int, end: int, when: date) -> Optional[dict]:
    """When the sentence is about giving notice of a contract and says that this has to happen N days, weeks or months
    before the date at sentence[start:end], {"date", "base", "count", "unit"}: the last day to give notice, counted back
    from the date, which is the end of the contract and is not the deadline itself."""
    if not cancel_day.counted(sentence):
        return None
    if not NOTICE_SENTENCE.search(sentence):  # Arabic, Persian, Chinese, Japanese: notice_periods
        return notice_periods.deadline(sentence, start, end, when)
    hit = NOTICE_BEFORE.search(sentence[max(0, start - 110):start]) or NOTICE_AFTER.search(sentence[end:end + 70])
    if hit and "tail" in hit.groupdict() and EXPLICIT_DAY.search(hit.group("tail")):
        return None
    count, unit = (_count(hit.group("n")), _unit(hit.group("unit"))) if hit else (None, None)
    if not count or not unit:
        return None
    return {"date": minus_period(when, count, unit).isoformat(), "base": when.isoformat(), "count": count, "unit": unit}


def parse_number(text: str, currency: Optional[str] = None) -> Optional[str]:
    """The value of an amount as written ("1.234,56", "1,234.56", "1 234,56", "1'234.50", "412,-") as "1234.56". A currency
    with three decimals (KWD, BHD, OMR, JOD, TND, LYD) has its own rule: "12.500" is 12.500 there, not 12500; None when
    the text does not say ("KWD 12,500")."""
    if currency in THREE_DECIMALS:
        return _three_decimals(text)
    s = re.sub(r"[.,][-–—]+$", ",00", (text or "").strip())  # 412,- and CHF 148.-
    s = re.sub(r"[\s  '’]", "", s)
    if "," in s and "." in s:
        decimal = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("," if decimal == "." else ".", "").replace(decimal, ".")
    elif "," in s or "." in s:
        sep = "," if "," in s else "."
        parts = s.split(sep)
        if len(parts) > 2 or (len(parts[-1]) == 3 and parts[0] not in ("0", "00")):
            s = "".join(parts)  # 1.234 / 1,234,567: thousands
        else:
            s = ".".join(parts)
    try:
        return f"{Decimal(s):.2f}"
    except InvalidOperation:
        return None


def _three_decimals(text: str) -> Optional[str]:
    s = re.sub(r"[.,][-–—]+$", "", (text or "").strip())
    s = re.sub(r"[\s\u00a0\u202f'’]", "", s)
    seps = [c for c in s if c in ".,"]
    if len(set(seps)) == 2:  # 1,250.500: the last one is the decimal sign
        decimal = seps[-1]
        s = s.replace("," if decimal == "." else ".", "").replace(decimal, ".")
    elif len(seps) > 1:
        s = re.sub(r"[.,]", "", s)  # 1,250,500: thousands
    elif seps:
        whole, part = re.split(r"[.,]", s)
        if len(part) == 3 and seps[0] == "," and len(whole) <= 3 and whole.strip("0"):
            return None  # "12,500": twelve and a half, or twelve thousand five hundred
        s = f"{whole}.{part}"
    try:
        return f"{Decimal(s):.3f}"
    except InvalidOperation:
        return None


# "\u00a5" and "\uffe5" are the sign of the Japanese yen and of the Chinese yuan alike: a Japanese text has kana, a Chinese
# one only Han characters (release test \u00a755, zh/01: "\u00a5142.45" was read as 142.45 JPY)
_YEN_SIGNS = ("\u00a5", "\uffe5")
_KANA = re.compile("[\u3040-\u30ff\u31f0-\u31ff\uff66-\uff9f]")
_HAN = re.compile("[\u4e00-\u9fff]")


def yen_currency(text: str) -> str:
    """The currency of a bare yen sign in this text: CNY for Chinese text (Han characters, no kana), JPY otherwise."""
    return "CNY" if text and _HAN.search(text) and not _KANA.search(text) else "JPY"


def amount_parts(a, text: Optional[str] = None) -> Tuple[str, Optional[str], str]:
    """(the number as written, its value "1234.56", the ISO currency code) of an AMOUNT match. text is the document
    the match was found in (default: the string searched), which decides what a bare yen sign stands for."""
    written = (a.group("n1") or a.group("n2") or "").replace("\u00a0", " ").replace("\u202f", " ").strip()
    sign = (a.group("c1") or a.group("c2") or "").strip()
    code = yen_currency(text if text is not None else a.string) if sign in _YEN_SIGNS else currency_code(sign)
    mixed = mixed_number(written)
    if mixed is not None:  # "1\u4e072,340" -> 12340.00, written out as "12,340"
        return f"{mixed:,.2f}".removesuffix(".00"), f"{mixed:.2f}", code
    value = parse_number(written, code)
    scale = (a.group("x1") or a.group("x2") or "").strip()
    factor = CJK_MULTIPLIERS.get(scale) or _SCALES.get(scale.lower().rstrip("."))
    if factor and value is not None:  # "200\u4e07" -> 2000000.00, written out as "2,000,000"
        full = Decimal(value) * factor
        value = f"{full:.2f}"
        written = f"{full:,.2f}".removesuffix(".00")
    return written, value, code


# "2026-11-14 08:00:01 INFO started", "[2026-11-14T08:00:01Z] ERROR ...", "2026-11-14 WARN ...": a log line starts with a
# bare timestamp. Its date is when something happened, never a deadline, unless a deadline word stands in the line.
LOG_LINE = re.compile(
    r"^\s*[\[(]?\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?[\])]?|[\])]?\s+"
    r"(?:trace|debug|info|notice|warn|warning|error|err|fatal|critical|severe)\b)", re.IGNORECASE)
LOG_DEADLINE_WORDS = re.compile(
    r"\b(frist|fällig|fälligkeit|zahlungsziel|bis zum|bis spätestens|spätestens|gültig bis|"
    r"deadline|due|no later than|expires|expiry|valid until)\b", re.IGNORECASE)


def is_log_line(line: str) -> bool:
    """A log line: a bare ISO timestamp (or date and log level) at the start, and no deadline word in the line."""
    return bool(LOG_LINE.match(line)) and not LOG_DEADLINE_WORDS.search(line)


def without_log_lines(text: str) -> str:
    """The text with its log lines emptied, so a timestamp is not read as a date to act on."""
    return "\n".join("" if is_log_line(line) else line for line in (text or "").split("\n"))


def _amount_text(a, text: Optional[str] = None) -> str:
    written, _, code = amount_parts(a, text)
    return f"{written} {code}"


def amount_value(amount: Optional[str]) -> str:
    """An amount of a date as found ("1.234,56 EUR", "1,234.56 EUR") as "1234.56EUR", so that two ways to write it are the
    same; "" for none. Without a value that can be read: the text itself, without spaces."""
    number, _, code = (amount or "").rpartition(" ")
    if not number:
        return re.sub(r"\s+", "", amount or "")
    return (parse_number(number, code) or re.sub(r"[^\w.,]", "", number)) + code


@dataclass
class FoundDate:
    date: str  # ISO yyyy-mm-dd
    kind: str  # "deadline", "payment", "appointment", "change" or "objection" (an appeal or objection deadline)
    text: str  # the sentence or line it stands in
    amount: Optional[str] = None
    time: Optional[str] = None  # hh:mm, for appointments
    line: Optional[int] = None  # number of the line on the page (empty lines not counted) the date is written on
    # "03/04/2026" without anything in the letter that says which comes first: the date above is only the default
    # reading, both are given and the user chooses (see ambiguous_readings). literal is the date as written.
    ambiguous: bool = False
    readings: Optional[dict] = None  # {"dmy": "2026-04-03", "mdy": "2026-03-04"}
    literal: Optional[str] = None
    # "at least 30 days before 31 March 2027": date is the last day to give notice (1 March 2027), counted back from
    # notice["base"], the end of the contract; the sentence with its page and line says so
    notice: Optional[dict] = None
    # "If you do not want to renew, tell us by 31 December 2026": the last day to opt out of a contract (no amount)
    cancel: bool = False
    # "31.6.2026": no such day. Never dropped and never guessed: ambiguous, with the last day of the month and the first of
    # the next one as the two readings, for the user to choose
    impossible: bool = False
    # the amount stands in the date's own sentence or row (not two sentences before, nor the letter's total)
    own_amount: bool = False


def _parse(m, order: str = "dmy") -> Optional[date]:
    """The date of a DATE_PATTERNS match; order ("dmy"/"mdy") only matters for 03/04/2026 (15/12/2026 has one reading)."""
    g = m.groupdict()
    try:
        if g.get("era") or g.get("wy") or g.get("wera") or g.get("hmn"):  # 令和8年 = 2026, 二〇二七年一月十五日 (cjk_dates)
            return hijri_dates.date_of(g) if g.get("hmn") else cjk_dates.date_of(g)
        y = int(g["y"])
        if y < 100:
            y += 2000
        if g.get("jmn"):  # 23 \u0622\u0630\u0631 1405
            return jalali_to_gregorian(y, jalali_month_number(g["jmn"]), int(g["d"]))
        if y in JALALI_YEARS and g.get("m"):  # 1405/09/23; 1448/07/15 AH (hijri_dates)
            return hijri_dates.figures(m, y, int(g["m"]), int(g["d"]))
        if g.get("mn"):
            return date(y, month_number(g["mn"]), int(g["d"]))
        if g.get("a") is not None:
            a, b = int(g["a"]), int(g["b"])
            if y in JALALI_YEARS:  # 27/08/1405; 15/07/1448 AH
                return hijri_dates.figures(m, y, b, a)
            d, mo = (a, b) if order == "dmy" else (b, a)
            if mo > 12 >= d:
                d, mo = mo, d
            return date(y, mo, d)
        return date(y, int(g["m"]), int(g["d"]))
    except (ValueError, KeyError, TypeError):
        return None


def date_order_evidence(text: str) -> Optional[str]:
    """"dmy" or "mdy" when a date in the document proves how its slash dates are written (15/12/2026 can only be day
    first, 12/15/2026 only month first), else None."""
    day_first = month_first = False
    for m in SLASH_DATE.finditer(text or ""):
        a, b = int(m.group("a")), int(m.group("b"))
        if a > 12 >= b:
            day_first = True
        elif b > 12 >= a:
            month_first = True
    if day_first != month_first:
        return "dmy" if day_first else "mdy"
    return None


# languages whose countries write the day first. English is written both ways; Chinese and Japanese write the year first.
_DAY_FIRST = ("German", "Turkish", "French", "Spanish", "Italian", "Portuguese", "Indonesian", "Arabic", "Persian", "Russian", "Hindi", "Ukrainian")
_ENGLISH = re.compile(r"(?<!\w)(?:the|and|your|please|dear|you|is)(?!\w)", re.IGNORECASE)


def language_order(text: str) -> Optional[str]:
    """"dmy" when the letter is written in a language that writes the day first and names no dollar (a Spanish letter from the
    US or a French one from Canada may put the month first), else None: both readings are shown and the user chooses."""
    if not text or re.search(r"(?<!R)\$|\bUSD\b|\bCAD\b", text) or len(_ENGLISH.findall(text)) >= 2:
        return None
    from app.services.language_detect import language_of
    return "dmy" if language_of(text) in _DAY_FIRST or re.search(r"\bRp\.? ?\d", text) else None  # rupiah: Indonesia writes the day first


def ambiguous_readings(m, order_known: bool) -> Optional[dict]:
    """The two readings of a slash date like 03/04/2026 when nothing in the letter says which is meant, else None:
    {"dmy": "2026-04-03", "mdy": "2026-03-04"}. Never a guess: the caller shows both and the user chooses."""
    if order_known or m.re is not SLASH_DATE:
        return None
    a, b = int(m.group("a")), int(m.group("b"))
    if a > 12 or b > 12 or a == b:
        return None
    y = int(m.group("y"))
    y += 2000 if y < 100 else 0
    try:
        return {"dmy": date(y, b, a).isoformat(), "mdy": date(y, a, b).isoformat()}
    except ValueError:
        return None


def date_order(text: str) -> str:
    """"dmy" or "mdy": how 03/04/2026 is read by default in this document. Another date in it can tell (15/12/2026 is
    day first, 12/15/2026 month first); else a US-looking letter ($, no euro or pound) is month first, and everything
    else day first, as in most of the world. Such a guess is only a default: find_dates marks the date ambiguous."""
    evidence = date_order_evidence(text)
    if evidence:
        return evidence
    if re.search(r"\$|\bUSD\b", text or "") and not re.search(r"[€£]|\b(?:EUR|GBP|CHF)\b", text or "") \
            and re.search(r"\b(?:the|your|and)\b", text or "", re.IGNORECASE):
        return "mdy"
    return "dmy"


def _clock(m) -> str:
    """hh:mm of a TIME_OF_DAY match."""
    g = m.groupdict()
    hour = int(g["h"] or g["h1"] or g["h2"] or g["h3"] or g["h4"] or g["h5"] or g["h6"] or 0)
    minute = (g["min"] or g["min1"] or g["min4"] or g["min5"] or g["min6"] or "00").zfill(2)
    ampm = (g["ap"] or g["ap1"] or g["ap3"] or "").lower().replace(".", "")
    if m.string[max(0, m.start() - 2):m.start()] in ("\u4e0b\u5348", "\u5348\u540e", "\u5348\u5f8c"):  # in the afternoon
        ampm = "pm"
    if ampm == "pm" and hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    return f"{hour:02d}:{minute}"


_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
_TABLE_ROW = re.compile(r"^\s*\|(?P<cells>.*)\|\s*$")
_EMPHASIS = re.compile(r"\*{1,3}(?=\S)|(?<=\S)\*{1,3}|(?<!\w)_{2,3}(?=\S)|(?<=\S)_{2,3}(?!\w)")


def plain_markup(text: str) -> str:
    """The text without the Markdown a vision model writes when it describes a photo of a letter, line for line:
    "- **\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629:** 18/11/2026" -> "- \u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629: 18/11/2026", a table row "| Invoice date | 18/11/2026 |" ->
    "Invoice date: 18/11/2026", its rule line "|---|---|" empty. With the stars or bars, the label of a date was not
    seen and the invoice date of a photographed bill became a payment, shown as overdue (release test \u00a755, ar/01)."""
    out = []
    for line in (text or "").split("\n"):
        if "|" in line and _TABLE_RULE.match(line):
            line = ""
        else:
            row = _TABLE_ROW.match(line)
            if row:
                cells = [c.strip() for c in row.group("cells").split("|")]
                line = f"{cells[0].rstrip(':')}: {cells[1]}" if len(cells) == 2 and cells[0] else "   ".join(cells)
            if "*" in line or "__" in line:
                line = _EMPHASIS.sub("", line)
        out.append(line)
    return "\n".join(out)


_CLOCK_WORD = r"(?:at|um|gegen|à|alle(?: ore)?|ore|a las|saat|\u0627\u0644\u0633\u0627\u0639\u0629|\u0633\u0627\u0639\u062a)"
_CLOCK_LINE_END = re.compile(rf"(?:(?<!\d)(?:20\d\d|1[34]\d\d)|\u65e5)[,\u060c]?(?:\s+{_CLOCK_WORD})?$", re.IGNORECASE)
_CLOCK_LINE_START = re.compile(rf"(?:{_CLOCK_WORD}\s+)?(?:[01]?\d|2[0-3])(?:[:.h][0-5]\d|\s?uhr|\s?[ap]m\b)", re.IGNORECASE)


def _sentences(text: str) -> List[str]:
    """Lines, and sentences within long lines; a sentence may run over a line break ("… bis zum\\n15.12.2026").
    Short lines without an end mark (letterhead, address, "Nachzahlung: 268,40 EUR") stand alone: in a PDF every
    line ends with a plain line break, and joining them made the whole letterhead one "sentence"."""
    flat = re.sub(r"[ \t]+", " ", text)
    lines = flat.split("\n")
    # narrow columns (a phone photo, a scan) have short prose lines: "short" is measured against this text's lines
    prose = sorted(len(l.strip()) for l in lines if len(l.strip()) > 20)
    short = min(SHORT_LINE, int(prose[len(prose) // 2] * 0.6)) if prose else SHORT_LINE
    joined = ""
    for i, line in enumerate(lines):
        joined += line
        if i == len(lines) - 1:
            break
        stripped = line.strip()
        following = lines[i + 1].strip()
        if following[:1].isalnum() and any(a.search(stripped) and b.match(following) for a, b in _BROKEN_DATE):
            # a date goes on in the next line
            joined = joined.rstrip() + ("" if stripped.endswith(("/", "-")) else " ")
            lines[i + 1] = following
            continue
        if len(stripped) > 25 and _CLOCK_LINE_END.search(stripped) and _CLOCK_LINE_START.match(following):
            # "... für Donnerstag, den 10. Dezember 2026, um" / "14:45 Uhr in Raum 2": its time goes on in the next line
            joined = joined.rstrip() + " "
            lines[i + 1] = following
            continue
        label_value = re.match(r"^[\w .()/-]{2,45}:\s+\S", stripped) and not stripped.endswith((".", ","))
        # "Paris, le 3 novembre 2026" under the letterhead is a line of its own, however long it is
        placed = bool(PLACE_DATE.match(stripped)) and not re.search(r"[.!?]$", stripped)
        # a label with its date in Arabic, Persian, Chinese or Japanese, glued and with no colon ("\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a10 \u062f\u06cc
        # 1405 (31 \u062f\u0633\u0627\u0645\u0628\u0631 2026)", "納期限 令和8年12月25日（2026年12月25日）"): a row of its own
        dated = bool(_NOSPACE_CHAR.search(stripped) and _DATED_END.search(stripped))
        short_line = (label_value or placed or dated or 0 < len(stripped) < short) and not re.search(
            r"[,;:\-–(]$|\b(bis|zum|zur|am|vom|den|der|die|das|und|oder|von|für|by|on|the|to|of|and|"
            r"le|la|du|de|au|avant|et|ou|pour|par|el|del|hasta|antes|y|para|por|il|di|entro|al|dal|per|ve|ile)$",
            stripped, re.I)
        joined += "\n\n" if short_line else "\n"
    # also after a full date or number at a line end ("… bis zum 20.11.2026.\nDanach …"), but not inside "15. Dezember"
    # Arabic, Persian, Chinese and Japanese have no capital letters: any of their letters can start a sentence, and a
    # Chinese or Japanese sentence ends at 。！？ with no space after it
    up = f"[{_UPPER}{NOSPACE}]"
    parts = re.split(rf"(?<=[^\d\s][.!?])\s+(?={up})|(?<=\d{{4}}[.!?])\s+(?={up})|(?<=\d[.!?])[ \t]*\n\s*(?={up})|\n{{2,}}"
                     r"|(?<=[。！？\u0964])\s*(?=\S)", joined)  # and the Hindi danda
    return [p.replace("\n", " ").strip() for p in parts if p.strip()]


def _amount_candidates(sentence: str, at: int):
    """Amounts before the date (closest first), then after it."""
    hits = list(AMOUNT.finditer(sentence))
    before = [a for a in hits if a.end() <= at]
    return list(reversed(before)) + [a for a in hits if a.end() > at]


def _is_fee(text: str, a) -> bool:
    before = text[max(0, a.start() - 30):a.start()]
    return bool(FEE_BEFORE.search(before) or OLD_BEFORE.search(before))


def _before_on_line(text: str, a) -> str:
    """The text in front of amount a on its line, after any amount before it on that line (and that amount's "/m³" or
    "per kWh"): in "Water used  15 m³  £3.00/m³  £45.00" the 45.00 has nothing in front of it."""
    start = text.rfind("\n", 0, a.start()) + 1
    for prev in AMOUNT.finditer(text, start, a.start()):
        if prev.end() <= a.start():
            per = RATE_AFTER.match(text, prev.end())
            start = max(prev.end(), per.end() if per else 0)
    return text[start:a.start()] if start <= a.start() else ""


def is_rate(text: str, a) -> bool:
    """Amount a is a price per unit ("£3.00/m³", "0,32 €/kWh", "Preis pro kWh: 0,32 €"), no amount to pay."""
    return bool(RATE_AFTER.match(text, a.end()) or RATE_BEFORE.search(_before_on_line(text, a)))


def _label_of(text: str, a) -> str:
    """The label of amount a: the text in front of it on its line, or, when the amount stands alone on its line (a
    table printed as one cell per line: "Total due" / "£306.00"), the short line above it."""
    before = _before_on_line(text, a)
    if before.strip():
        return before
    start = text.rfind("\n", 0, a.start())
    if start <= 0:
        return before
    above = text[text.rfind("\n", 0, start) + 1:start].strip()
    return above + " " if 0 < len(above) < SHORT_LINE and not AMOUNT.search(above) else before


def is_total(text: str, a) -> bool:
    """Amount a stands under the label of the sum to pay ("Total due", "Gesamtbetrag", "Montant à payer")."""
    return bool(TOTAL_BEFORE.search(_label_of(text, a)))


# a total label that asks for the money ("Totale da pagare", "Total due", "Ödenecek tutar"), not a sum of services
_ASKS = re.compile(bounded(rf"{rule('pay_due')}|{rule('pay_verb')}|outstanding|offen\w*|[öo]denecek|bor[çc]|adeudado|dovuto|dû"),
                   re.IGNORECASE)


def letter_total(text: str):
    """The one sum to pay the text names under a total label (an AMOUNT match), or None when there is none or the
    labelled sums differ. When they differ ("Totale prestazioni € 310,00", "Totale da pagare € 312,00"), the sum under
    a label that asks for payment counts, if those agree."""
    totals = [a for a in AMOUNT.finditer(text or "") if is_total(text, a) and not is_rate(text, a) and not _is_fee(text, a)]
    values = {amount_parts(a)[1:] for a in totals}
    if len(values) == 1:
        return totals[0]
    asking = [a for a in totals if _ASKS.search(_label_of(text, a))]
    return asking[0] if asking and len({amount_parts(a)[1:] for a in asking}) == 1 else None


# a day that is past when the letter is written is a due day by these words right beside it ("war am 01.11.2026 fällig",
# "due on 1 November 2026"); anything else before the letter is an earlier paper
_DUE_BESIDE = re.compile(r"(?<!\w)(?:due|overdue|payable|f[äa]llig\w*|zahlbar|zahlungsziel|frist|[ée]ch[ée]ance|[ée]chu\w*|exigible|limite|límite|venc\w+|vence\w*|scad\w+|"
                         r"vade\w*|son [öo]deme|срок\w*|к оплате|оплатить до|истека\w+)|期限|到期|期日|\u0645\u0647\u0644\u062a|\u0633\u0631\u0631\u0633\u06cc\u062f|\u0627\u0633\u062a\u062d\u0642\u0627\u0642|\u0645\u0633\u062a\u062d\u0642|\u064a\u0633\u062a\u062d\u0642|\u062a\u0633\u062a\u062d\u0642", re.IGNORECASE)
_TITLE_KINDS = ("debt_collection", "reminder", "tax_notice", "payment_notice", "invoice", "insurance", "statement")
_TITLE = re.compile(rf"{WB}(?:" + "|".join(p for k, p in type_patterns() if k in _TITLE_KINDS) + r"|avis|aviso|avviso|notice|reminder|sollecito|rappel)",
                    re.IGNORECASE)
_TITLE_START = re.compile(r"(?:avis d|aviso d|avviso d|notice of)", re.IGNORECASE)  # "Aviso de vencimiento" names a letter, "Vencimiento" a day
_DAY_LABEL = re.compile(r"(?<!\w)(?:due|date|datum|fecha|data|f[äa]llig\w*|zahlbar|bis|am|payable|дата|срок|до)(?!\w)|tarihi|期|日|\u062a\u0627\u0631\u06cc\u062e|\u062a\u0627\u0631\u064a\u062e|\u0645\u0647\u0644\u062a|\u0645\u0648\u0639\u062f", re.IGNORECASE)


def _is_letter_title(line: str) -> bool:
    """A short line that names what the letter is ("Zahlungserinnerung", "Avis d'échéance", "Payment reminder"): the date
    below it is the letter's own. "Scadenza", "Due date", "Zahlbar bis" are labels of a day."""
    if line.rstrip().endswith((":", "：")) or _DAY_LABEL.search(line):
        return False
    return bool(_TITLE_START.match(line)) or (bool(_TITLE.search(line)) and not BY_DATE.search(line))


def _alone(sentence: str, m) -> bool:
    """The date is all the sentence holds: a table printed as one cell per line ("Son ödeme tarihi" / "4 Aralık 2026"),
    also with the same day in another calendar in brackets behind it ("令和8年12月25日（2026年12月25日）")."""
    rest = sentence[:m.start()] + sentence[m.end():]
    rest = _BRACKETS.sub(lambda b: "" if any(p.search(b.group(0)) for p in DATE_PATTERNS) else b.group(0), rest)
    return not rest.strip(" \t·:;,.-–()（）")


_BRACKETS = re.compile(r"[(（][^()（）\n]{4,40}[)）]")


def _continues_objection(sentences: List[str], index: int) -> bool:
    """"Ricorso: contro il presente avviso può presentare ricorso … di Esempiopoli" / "entro 60 giorni …, cioè entro il
    19/01/2027": the sentence goes on from a long line about an objection that has no end mark."""
    if index == 0 or not sentences[index][:1].islower():
        return False
    prev = sentences[index - 1]
    return len(prev) >= SHORT_LINE and not re.search(r"[.!?]$", prev) and bool(OBJECTION.search(prev))


def _window(sentence: str, start: int, end: int, size: int = 240) -> str:
    """The sentence, or the part of a long one around the date."""
    if len(sentence) <= size:
        return sentence
    left = max(0, start - size // 2)
    cut = sentence.rfind(" ", 0, left + 1)
    left = cut + 1 if cut > 0 else left
    text = sentence[left:left + size]
    text = text[: text.rfind(" ")] if len(sentence) > left + size and " " in text else text
    return ("… " if left else "") + text + (" …" if len(sentence) > left + size else "")


def _line_number(text: str, literal: str, sentence: str) -> Optional[int]:
    """Which line of the page (1-based, empty lines not counted) a date is written on. When the same date text is on
    several lines, the line that is part of the date's sentence wins."""
    squash = lambda value: re.sub(r"\s+", " ", value).strip()
    wanted, flat = squash(literal), squash(sentence)
    hits = [(number, squash(line)) for number, line in enumerate((l for l in text.split("\n") if l.strip()), 1)
            if wanted in squash(line)]
    if not hits:  # a date over a line break: the line it starts on
        rows = [squash(line) for line in text.split("\n") if line.strip()]
        return next((n for n, (a, b) in enumerate(zip(rows, rows[1:]), 1) if wanted in f"{a} {b}" or wanted in a + b), None)
    return next((number for number, line in hits if line in flat), hits[0][0])


# words OCR glues together in front of a due date: "Please payby 11 December 2026" (§50, photo of en-01)
OCR_GLUED = re.compile(r"\b(pay|payable|due)(by|on|before|until)\b", re.IGNORECASE)


def _has_clock(sentence: str, end: int) -> bool:
    """A time of day right after a date that ends at `end`: "9 December 2026 at 10:30"."""
    rest = sentence[end:end + 60]
    return bool(TIME_OF_DAY.match(rest[CLOCK_JOIN.match(rest).end():]) or TIME_OF_DAY.match(rest.lstrip(" ,(\uff08")))


def _set_for(sentence: str) -> bool:
    """Something is set for the reader ("we have booked your eye check for ...") or somebody comes: with a day and a time
    of day, an appointment. A concert, an opening time or a power cut is none."""
    return bool(COMES_ON.search(sentence) or (SET_YOUR.search(sentence) and (
        SET_FOR.search(sentence) or MOVED.search(sentence))))


# an article between a date and the words behind it starts a subject of its own ("... takes place, the course is cancelled")
_OWN_SUBJECT = re.compile(r"(?<!\w)(?:the|a|an|our|der|die|das|ein|eine|unser\w*|le|la|les|un|une|notre|el|los|las|una|il|lo|i|gli)(?!\w)",
                          re.IGNORECASE)
# what parts the cancelling words from a date: another clause or sentence, "and", "but"
_CLAUSE_END = re.compile(r"[,;:\u060c，；、。()（）]|[.!?](?:\s|$)|(?<!\w)(?:and|but|while|und|aber|sondern|although|because|obwohl|weil|da|et|mais|y|pero|e|ma|ve|ama|"
                         r"ancak|\u0648|\u0627\u0645\u0627|\u0648\u0644\u06cc)(?!\w)", re.IGNORECASE)
_CLOCK_TAIL = re.compile(r"(?:\s*(?:uhr|h)(?!\w))?(?:\s*(?:and|und|et|y|e|bis|to|[-–])\s*\d{1,2}[:.h]\d{2}(?:\s*uhr)?)?", re.IGNORECASE)


def _with_clock(sentence: str, end: int) -> int:
    """Where a date that ends at `end` ends with its time of day ("4 December 2026, between 9:00 and 11:00")."""
    if not _has_clock(sentence, end):
        return end
    clock = TIME_OF_DAY.search(sentence, end, end + 60)
    return _CLOCK_TAIL.match(sentence, clock.end()).end() if clock else end


def _called_off_days(sentence: str, spans: list) -> set:
    """The starts of the dates (spans: (start, end) of every date in the sentence) whose appointment does not take place. A
    lost appointment is worse than a cancelled one that is shown, so only when the words are sure: the cancelling words
    stand with that date in one clause, not negated and not conditional; of a moved appointment the day after "from",
    "instead of" or "previously" goes, and the other, with "to" or "new" in front of it, stays. When unsure, all stay."""
    spans = sorted((start, _with_clock(sentence, end)) for start, end in spans)
    off = set()
    moved = MOVED.search(sentence)
    if moved and len(spans) > 1 and not OFF_NOT.search(sentence[max(0, moved.start() - 14):moved.start()]) \
            and not OFF_IF.search(sentence[:moved.start()]):
        old, new = [], []
        for start, end in spans:
            lead, behind = _lead(sentence, start, 34), sentence[end:end + 12]
            if OLD_DAY.search(lead) or OLD_AFTER.match(behind):
                old.append(start)
            elif NEW_DAY.search(lead) or NEW_AFTER.match(behind):
                new.append(start)
        if new and not old:  # "your appointment on the 4th has been rescheduled to the 8th"
            old = [start for start, _ in spans if start < new[0] and start not in new]
        if len(old) < len(spans):
            off.update(old)
    for m in [*CALLED_OFF.finditer(sentence), *OFF_FIRST.finditer(sentence), *OFF_AROUND.finditer(sentence)]:
        words, around = m.group(0), m.re is OFF_AROUND
        held = re.search(r"(?:not|nicht|pas|no|non) (?:take|statt|stattfinden|lieu|tendr|avr)", words, re.IGNORECASE)
        if not held and (OFF_NOT.search(words) or OFF_NOT.search(sentence[max(0, m.start() - 14):m.start()])
                         or OFF_NOT.match(sentence, m.end())):
            continue
        clause = sentence[:m.start()]
        for stop in re.finditer(r"[;。]|[.!?]\s", sentence[:m.start()]):
            clause = sentence[stop.end():m.start()]
        if OFF_IF.search(clause) or re.match(r"[^。]{0,4}(?:場合|なら)", sentence[m.end():]):
            continue
        for start, end in spans:
            if end <= m.start():
                between = sentence[end:m.start()]
                if _OWN_SUBJECT.search(between):
                    continue
            elif m.end() <= start and OFF_FIRST.search(words):
                between = sentence[m.end():start]
            elif around and m.start() < start and end < m.end():
                between = sentence[m.start():start]
            else:
                continue
            if len(between) <= 60 and not _CLAUSE_END.search(between) and not any(
                    start < other < m.start() or m.end() <= other < start for other, _ in spans):
                off.add(start)
    return off


def find_dates(text: str, reference: Optional[date] = None, order_hint: Optional[str] = None,
               written: Optional[str] = None) -> List[FoundDate]:
    """Deadlines, payments, appointments, objection deadlines and changes in a document's text, in the order they
    appear. written is the date the letter was written (ISO), when the caller read it from the whole letter; else it is
    read from text. reference is the day a date without a year ("bis zum 15.12.") is counted from: the day the letter was
    written, and for a letter without a date the day the document was added (see letter_dates), which does not move; today
    only when the caller knows neither. A date without a year is the next such day from there; from a day that is not the
    letter's own, one that passed up to UNDATED_GRACE days before it counts too (a letter is often added after its due day).

    Realistic test round §49 (2.6.1, six languages): a date on its own line under its label ("Son Ödeme Tarihi" /
    "4 Aralık 2026", "Scadenza" / "16/12/2026") takes that label, so these bills have their due date and amount; an
    appeal or objection date has the kind "objection" and never an amount; the last day to opt out of a renewal has no
    amount; how long a price runs ("fixe jusqu'au 31/12/2027") is no date to act on; and the dates of what happened
    before the letter (the treatment, the offence, the earlier invoice, a council resolution) are left out when the
    letter has a date to act on, so they never become "overdue" items."""
    found, positions, history = [], {}, set()
    text = plain_markup(cyrillic_digits.ze_as_three(normalize_digits(text)))  # Persian, Arabic-Indic, full-width digits, a 3 read as З; no Markdown
    written = written or letter_date(text or "")
    letter_day = date.fromisoformat(written) if written else None  # (of the whole letter, also on its second page)
    text = without_log_lines(text or "")  # a timestamp in a log is no date to act on
    text = OCR_GLUED.sub(r"\1 \2", text)  # "Please payby 11 December 2026" (OCR of a photo, §50 en-01)
    from app.services.solar_hijri import weekday_before, year_from
    # order_hint: what the whole document says about slash dates, when text is only one page of it
    order_hint = order_hint or date_order_evidence(text)
    order = order_hint or date_order(text)
    order_known = order_hint is not None
    by_language = not order_known and order == language_order(text)
    reference = reference or letter_day or date.today()
    back = 0 if letter_day else UNDATED_GRACE
    text, record = date_roles.records(text, reference, order, written)  # no booking dates of a statement (#676)
    sentences = _sentences(text)
    total = False  # the letter's total, looked up once when needed
    for index, sentence in enumerate(sentences):
        matches = [(m, _parse(m, order) or _impossible_day(m)) for pattern in DATE_PATTERNS for m in pattern.finditer(sentence)]
        for m in [*NO_YEAR.finditer(sentence), *NO_YEAR_NAMED.finditer(sentence)]:
            lead = sentence[max(0, m.start() - 22):m.start()]
            # "bis zum 15.12.", or "am 15.12." in a sentence about a payment ("Die Abbuchung … erfolgt am 15.12.")
            if BY_DATE.search(lead) or BY_DATE_AFTER.search(sentence[m.end():m.end() + 30]) or (
                    re.search(r"\b(am|on|le|el|il)\s*$", lead, re.IGNORECASE) and PAYMENT_WORDS.search(sentence)):
                month = int(m.group("m")) if "m" in m.re.groupindex else month_number(m.group("mn"))
                when = (_without_year(int(m.group("d")), month, reference, back)
                        or _no_such_day(int(m.group("d")), month, reference, back)) if month else None
                if when:
                    matches.append((m, when))
        # "19 Azar" in Persian letters, without a year: the next such day after the date of the letter. A letter without
        # a date names no year at all, and today's is never taken for it.
        for m in SOLAR_NO_YEAR.finditer(sentence) if letter_day else ():
            meeting = APPOINTMENT_WORDS.search(sentence) and TIME_OF_DAY.search(sentence[m.end():m.end() + 40])
            if meeting or BY_DATE.search(sentence[max(0, m.start() - 22):m.start()]):
                when = year_from(jalali_month_number(m.group("jmn")), int(m.group("d")), letter_day,
                                 weekday_before(sentence, m.start()))
                if when and when >= letter_day:
                    matches.append((m, when))
        off = _called_off_days(sentence, [x[0].span() for x in matches if x[1]])
        # "Ihre Kündigung zum 31.12.2026 muss uns bis zum 30.11.2026 vorliegen": with several dates, the one right after
        # "bis zum" / "by" is the deadline, the others only describe it
        marked = [x for x in matches if _by_before(sentence, x[0].start()) or _by_behind(sentence, x[0].end())]
        if marked and len(matches) > 1:
            # a date with a time of day is a date of its own: "booked for 9 December 2026 at 10:30. If you cannot
            # attend, please cancel by 7 December 2026"
            matches = marked + [x for x in matches if x not in marked and _has_clock(sentence, x[0].end())]
        for m, when in sorted(matches, key=lambda x: x[0].start()):
            if not when or not (2000 <= when.year <= 2100):
                continue
            nearest = getattr(when, "readings", None)  # "31.6.2026": no such day (_NoSuchDay)
            lead = ""
            if index > 0 and _alone(sentence, m):
                prev = sentences[index - 1]
                if len(prev) < SHORT_LINE and not any(p.search(prev) for p in DATE_PATTERNS) and not _is_letter_title(prev):
                    lead = prev  # the label of the date, on the line above
            ctx = f"{lead} {sentence}" if lead else sentence  # the words that say what the date is
            before = (f"{lead} " if lead else "") + sentence[: m.start()]
            # "Datum: 03.11.2026" is the date of the letter, not something to do
            # ("缴费截止日期" / "2026年12月14日" ends in the word for date, and is a due date all the same)
            if LETTER_DATE.search(before[-34:]) and not NOT_LETTER_DATE.search(before[-34:]) \
                    and not BY_DATE.search(before[-34:].rstrip(": \t")):
                continue
            clock = TIME_OF_DAY.search(sentence, m.end(), m.end() + 40)
            time_of_day = _clock(clock) if clock else None
            # "Zeitraum 01.01.2025 bis 31.12.2025": the end of a period, not a deadline; its start and a meter reading date
            # neither ("Fatura Dönemi 15.10.2026 - 14.11.2026", "Okuma tarihi 14.11.2026")
            new_day = off and m.start() not in off and MOVED.search(sentence) or date_roles.acts(before, sentence, m)
            if (PERIOD_END.search(before[-30:]) and not new_day) or (not BY_DATE.search(before[-22:]) and (
                    PERIOD_LABEL.search(before[-40:]) or PERIOD_START_AFTER.match(sentence[m.end():m.end() + 40]))):
                continue
            by = _by_before(before, len(before)) or _by_behind(sentence, m.end())
            # the start of a contract is not something to do: "The contract starts on 1 April 2026"
            if CONTRACT_START_BEFORE.search(before[-70:]) or (
                    CONTRACT_START_SENTENCE.search(ctx) and not by and not DEADLINE_WORDS.search(ctx)):
                continue
            notice = notice_deadline(sentence, m.start(), m.end(), when)
            if notice:
                when = date.fromisoformat(notice["date"])
            # "\u2026\u81ea\u6536\u5230\u672c\u901a\u77e5\u4e66\u4e4b\u65e5\u8d77\u516d\u5341\u65e5\u5185\u2026\u7533\u8bf7\u884c\u653f\u590d\u8bae\uff08\u672c\u901a\u77e5\u4ee52026\u5e7411\u670820\u65e5\u9001\u8fbe\u8ba1\uff09": the date written is the
            # day of receipt, the deadline is 60 days later (release test \u00a755, zh/04: shown as 20 November)
            received = None if notice else receipt_deadline(sentence, m.end(), when)
            if received:
                when = received
            pays = bool(PAY_VERB.search(ctx))
            if notice:
                kind = "deadline"
            elif (OBJECTION.search(ctx) or _continues_objection(sentences, index)) and not (
                    pays and AMOUNT.search(sentence)):
                kind = "objection"
            elif APPOINTMENT_WORDS.search(ctx) and (clock or not (DEADLINE_WORDS.search(ctx) or (by and _ANSWER.search(ctx)))):
                kind = "appointment"
            elif not by and _has_clock(sentence, m.end()) and when > reference and when.isoformat() > (written or "") \
                    and _set_for(sentence):
                kind = "appointment"  # a day with a time of day, after the letter was written, set for the reader
            elif not by and _NOSPACE_CHAR.match(sentence[m.end():m.end() + 1] or " ") \
                    and FROM_DATE_AFTER.search(sentence[m.end():m.end() + 30]):
                kind = "change"  # "2026年12月8日よりサービスを一時停止", "自2026年12月8日起暂停": from that day on
            elif by or DEADLINE_WORDS.search(ctx):
                kind = "deadline"
            elif FROM_DATE.search(before[-24:]) or FROM_DATE_AFTER.search(sentence[m.end():m.end() + 30]):
                kind = "change"
            elif PAYMENT_WORDS.search(ctx):
                kind = "payment"
            else:
                continue
            if date_roles.not_to_act(kind, when, reference, record, by or received, notice, before, sentence, m):
                continue  # a booking or value date, the day of signing, a past day in a payslip (#676)
            if kind == "appointment" and m.start() in off:
                continue  # cancelled, or moved to another day
            if kind in ("deadline", "payment") and not notice and not pays and VALID_UNTIL.search(ctx):
                continue  # "le prix est fixe jusqu'au 31/12/2027": how long the price runs
            # the label above a sentence that starts with the date says what it is for: "継続されない場合" /
            # "2026年12月15日までに…ご連絡ください" (the last day to opt out, not the premium's day)
            above = sentences[index - 1] if index and len(sentences[index - 1]) < SHORT_LINE else ""
            opt_out = OPT_OUT.search(ctx) or (above and not sentence[:m.start()].strip() and OPT_OUT.search(above))
            cancel = kind in ("deadline", "payment") and not notice and not pays and bool(opt_out)
            if cancel:
                kind = "deadline"
            # "If you cannot attend, please cancel by 7 December": the appointment is cancelled, no contract ends, so
            # the date is not called the last day to give notice (no amount either); nor is the end of the contract (cancel_day)
            call_off = cancel and (bool(APPOINTMENT_WORDS.search(ctx)) or not cancel_day.stated(before, sentence[m.end():], bool(by), OPT_OUT))
            key = (when.isoformat(), kind)
            if nearest:
                key = (key[0], f"{kind}?")  # never one entry with a date that exists
            # two payments on one day ("Einkommensteuer 500,00 EUR bis zum 10.12.2026 / Kirchensteuer 45,00 EUR bis zum
            # 10.12.2026") are both kept; see _one_per_payment
            several = kind in ("deadline", "payment") and not notice and not cancel and not nearest
            if key in positions and found[positions[key]].amount and not several:
                continue
            if written and kind in ("deadline", "payment", "appointment") and not notice and key[0] <= written:
                if kind != "appointment" and key[0] < written and not (by or received or lead) and not _DUE_BESIDE.search(" ".join((
                        sentences[index - 1] if index and not sentence[:m.start()].strip() and len(sentences[index - 1]) < SHORT_LINE else "",
                        sentence[max(0, m.start() - 28):m.start()], sentence[m.end():m.end() + 22]))):
                    continue  # "our invoice of 2 November is cancelled", "2026年11月2日付の請求書": an earlier paper, no day to act on
                history.add(key)  # before the letter was written: the treatment, the offence, the earlier invoice
            # the amount is often named just before: "Die Nachzahlung beträgt 1.234,56 EUR. Bitte zahlen Sie bis …";
            # a fee ("Mahngebühr von 10,00 EUR") only when no other amount is there
            candidates = [(sentence, a) for a in _amount_candidates(sentence, m.start())]
            # a Chinese, Japanese, Arabic or Persian sentence (it ends with its end mark; a row of a table does not)
            # that says nothing about money takes no amount of the sentences before it: "请于2026年12月31日前告知是否续租。"
            # after "押金不变（4,200.00元）" (2.6.1 kit, zh/05)
            # in the other languages when it asks for an answer: "Ihre Kaltmiete beträgt 780,00 EUR. Bitte senden Sie uns
            # Ihre Zustimmung bis zum 18.12.2026." (n8n trial, 2.7.0: 780,00 EUR stood beside the consent)
            about_money = not (re.search(r"[.!?。！？\u0964]$", sentence) and (
                _NOSPACE_CHAR.search(sentence) or kind == "deadline" and ASKS_ANSWER.search(sentence))) or bool(
                PAYMENT_WORDS.search(ctx) or PAY_DUE.search(ctx) or PAY_VERB.search(ctx))
            for back in (1, 2) if about_money else ():  # "beträgt 687,12 EUR. … Der Betrag wird am 01.01.2027 eingezogen."
                if index >= back:
                    prev = sentences[index - back]
                    candidates += [(prev, a) for a in reversed(list(AMOUNT.finditer(prev)))]
            if not candidates and index + 1 < len(sentences) and len(sentences[index + 1]) < SHORT_LINE:
                candidates = [(sentences[index + 1], a) for a in AMOUNT.finditer(sentences[index + 1])]
            chosen = _row_amount(sentence, m) or _choose_amount(candidates)
            # "Due by: 12 December 2026" on a line of its own, far from the amounts: a sentence about paying with no
            # amount of its own is about the letter's total ("Total due £63.40"), when the letter names one
            label_above = sentences[index - 1] if index and len(sentences[index - 1]) < SHORT_LINE else ""
            if chosen is None and kind in ("deadline", "payment") and not notice and not cancel and (
                    PAY_DUE.search(ctx) or PAY_DUE.search(label_above)):  # "Pagamento" / "Entro 30 giorni, cioè entro il …"
                if total is False:
                    total = letter_total(text)
                chosen = total
            amount = _amount_text(chosen, text) if chosen else None
            own = _is_own(sentences, index, m, chosen, candidates)
            if kind in ("appointment", "objection") or notice or cancel:
                amount = None  # an appeal date or the last day to opt out is never the day an amount is due
            elif kind == "change":
                # "ab dem 01.02.2027 beträgt der Beitrag 6,90 EUR": the new amount follows the date
                after = [a for a in AMOUNT.finditer(sentence) if a.start() > m.end() and not is_rate(sentence, a)]
                amount = _amount_text(after[0], text) if after else None
            item = FoundDate(date=when.isoformat(), kind=kind, text=_window(sentence, m.start(), m.end()),
                             amount=amount, time=time_of_day if kind == "appointment" else None,
                             line=_line_number(text or "", m.group(0), sentence), cancel=cancel and not call_off)
            if key in positions:
                if not amount:
                    continue
                # "scade il 31 dicembre 2026" first, "Da pagare entro 31/12/2026 … € 713,94" later: the reading with
                # the amount stands for the date
                if not found[positions[key]].amount:
                    found[positions[key]] = item
                else:
                    beside = f"{sentences[index - 1][-60:] if index else ''} {sentence}"
                    if not own or _CONDITION.search(sentence) or _ALTERNATIVE.search(beside) or any(
                            (f.date, f.kind) == key and amount_value(f.amount) == amount_value(amount) for f in found):
                        continue
                    found.append(item)
            else:
                positions[key] = len(found)
                found.append(item)
            item.own_amount = own and bool(amount)
            if nearest:
                item.impossible, item.ambiguous, item.literal = True, True, _literal(m)
                item.readings = {k: minus_period(date.fromisoformat(v), notice["count"], notice["unit"]).isoformat()
                                 for k, v in nearest.items()} if notice else dict(nearest)
            if notice:
                item.notice = notice
            # the language settles the order of a day the letter calls a deadline or an appointment; a day that stands there as a
            # payment only because the sentence speaks of one ("remplace la facture du 12/11/2026") stays open
            readings = ambiguous_readings(m, order_known or (by_language and (bool(by) or kind != "payment")))
            if readings and notice:  # both readings of the contract end, each counted back
                readings = {k: minus_period(date.fromisoformat(v), notice["count"], notice["unit"]).isoformat()
                            for k, v in readings.items()}
            if readings:
                item.ambiguous, item.readings, item.literal = True, readings, m.group(0)
    # what happened before the letter is no date to act on when the letter names one (a reminder's new due date, a
    # bill's payment date); a letter that only names an earlier date keeps it
    if any((f.date, f.kind) not in history and f.kind in ("deadline", "payment", "objection", "appointment") for f in found):
        found = [f for f in found if (f.date, f.kind) not in history]
    return _one_per_payment(found, text)


# an answer is asked for by the day: "please confirm your appointment before 4 December" is no appointment on that day
_ANSWER = re.compile(r"(?<!\w)(?:bestätig\w*|absag\w*|confirm\w*|conferm\w*|avis(?:e|ar|er)\w*|disdi\w*|onay\w*|teyit)|\u062a\u0623\u0643\u064a\u062f|\u062a\u0627\u06cc\u06cc\u062f|\u062a\u0623\u06cc\u06cc\u062f|确认|確認", re.IGNORECASE)

# "if you do not pay by 15 December 2026, we charge €40.00": what happens then is no second payment
_CONDITION = re.compile(bounded(
    r"wenn|falls|sollten?|andernfalls|ansonsten|bei nichtzahlung|if|unless|otherwise|failing|si vous|si nous|sinon|faute de|"
    r"à défaut|si no|si usted|en caso|de lo contrario|se non|altrimenti|in caso|eğer|aksi|halde|takdirde|ödenmez\w*|"
    r"如果|若|逾期|場合"), re.IGNORECASE)


# another way to pay the same money: "1ª rata € 183,75 entro il 16/12/2026 … Unica soluzione € 367,49 entro il 16/12/2026",
# "minimum payment", "with 2 % discount"
_ALTERNATIVE = re.compile(bounded(
    r"oder|alternativ\w*|wahlweise|einmalzahlung|jahreszahlung|in einer summe|in einem betrag|mindest\w*|skonto|"
    r"or|alternatively|one payment|single payment|in full|full balance|lump sum|minimum|discount|"
    r"ou|en une (?:seule )?fois|paiement unique|comptant|escompte|"
    r"pago único|un solo pago|descuento|mínimo|oppure|unica soluzione|soluzione unica|sconto|minimo|"
    r"veya|tek seferde|peşin|asgari|indirim\w*"), re.IGNORECASE)


def _is_own(sentences: List[str], index: int, m, chosen, candidates) -> bool:
    """The chosen amount is written with this date: in the same sentence in front of the date, anywhere in the same short
    row, or on the row right above ("Rechnung 2: 250,00 EUR" / "zahlbar bis 15.12.2026")."""
    sentence = sentences[index]
    where = next((t for t, a in candidates if a is chosen), None) if chosen else None
    if where is None:
        return False
    if where is sentence:
        return chosen.end() <= m.start() or len(sentence) < SHORT_LINE
    return bool(index) and where is sentences[index - 1] and len(where) < SHORT_LINE and len(sentence) < SHORT_LINE


def _one_per_payment(found: list, text: str, get=lambda item: item) -> list:
    """Found dates with several amounts on one day and of one kind: another amount than the first stays only when both are
    written with the date itself (own_amount). A sum of the others, or the letter's labelled total, stands for its parts:
    "Einkommensteuer 500,00 EUR / Kirchensteuer 45,00 EUR / Summe 545,00 EUR", each with the due day, is one payment of
    545,00. get(item) is the FoundDate of an item of the list."""
    groups = {}
    for item in found:
        f = get(item)
        if f.kind in ("deadline", "payment") and f.amount and not (f.notice or f.cancel or f.ambiguous):
            groups.setdefault((f.date, f.kind), []).append(item)
    out = set()
    total = False
    # what is due on each day, to see a sum that only says the instalments again
    days = {}
    for (day, _), items in groups.items():
        for item in items:
            value = amount_value(get(item).amount)
            if re.fullmatch(r"\d+(?:\.\d+)?[A-Z]{3}", value):
                days.setdefault(value[-3:], {}).setdefault(day, set()).add(Decimal(value[:-3]))
    for (day, _), items in groups.items():
        first = get(items[0])
        values = {}
        for item in items:
            f = get(item)
            value = amount_value(f.amount)
            if value != amount_value(first.amount) and not (f.own_amount and first.own_amount):
                out.add(id(item))
            elif re.fullmatch(r"\d+(?:\.\d+)?[A-Z]{3}", value):
                values.setdefault(value[-3:], {}).setdefault(Decimal(value[:-3]), []).append(item)
        for code, by in values.items():
            # "1st instalment 183,75 by 16/12, 2nd 183,74 by 16/02, or 367,49 by 16/12": the instalments are listed
            later = sum((max(v) for d, v in days[code].items() if d != day), Decimal(0))
            for value in sorted(by, reverse=True)[:-1]:
                if later and any(part + later == value for part in by if part < value):
                    out.update(id(item) for item in by.pop(value))
            if len(by) < 2:
                continue
            if total is False:
                hit = letter_total(text)
                total = amount_parts(hit, text)[1:] if hit else None
            biggest = max(by)
            whole = biggest if sum(by) == 2 * biggest else None
            if total and total[1] == code and total[0] and Decimal(total[0]) in by:
                whole = Decimal(total[0])
            if whole is not None:
                out.update(id(item) for value, parts in by.items() if value < whole for item in parts)
    return [item for item in found if id(item) not in out]


def letter_dates(pages: dict, added=None, find=None) -> list:
    """The dates of a whole letter, as (page, FoundDate): the one way the home page, the chat and the inbox read them. pages
    is {page number: text}. added is the day the document was added (a date or an ISO text): what a date without a year is
    counted from when the letter has no date of its own, so the due day stays the same on every day it is looked at. find:
    find_dates, or a cached one with the same arguments."""
    full = "\n".join(pages[p] or "" for p in sorted(pages))
    written = letter_date(full)
    hint = date_order_evidence(normalize_digits(full))  # a date on another page can show how slash dates are written
    reference = date.fromisoformat(written) if written else day_of(added)
    out = [(page, f) for page in sorted(pages)
           for f in (find or find_dates)(pages[page] or "", reference=reference, order_hint=hint, written=written)]
    out += [(min(pages), f) for f in letter_periods.deadlines(full, [f for _, f in out])] if pages else []  # #676
    return _one_per_payment(out, full, get=lambda item: item[1])


def day_of(added) -> Optional[date]:
    """The day of a time stamp of the database ("2026-12-01T09:30:00", datetime or date), or None."""
    if not added:
        return None
    try:
        return date.fromisoformat((added if isinstance(added, str) else added.isoformat())[:10])
    except ValueError:
        return None


# what may stand between the date of a row and its amount: "15.12.2026: 300,00 EUR", "15/12/2026 | 300 EUR", "15/12/2026 \u0645\u0628\u0644\u063a 300"
_ROW_GAP = re.compile(r"[\s|:：\t]*(?:(?:betrag|amount|montant|importe|importo|tutar|\u0645\u0628\u0644\u063a|\u0628\u0645\u0628\u0644\u063a|\u0628\u0647 \u0645\u0628\u0644\u063a|金额|金額)[\s:：]+)?", re.IGNORECASE)


def _row_amount(sentence: str, m):
    """The amount a row of a plan writes right behind its date ("1. Rate 15.12.2026 1.530,00 EUR"), when none stands right
    in front of it; else None. The total in the line above is not what is due on that day."""
    start = _ROW_GAP.match(sentence, m.end()).end()
    after = AMOUNT.search(sentence, start)
    if not after or after.start() != start or is_rate(sentence, after):
        return None
    if any(not sentence[a.end():m.start()].strip(" |\t") for a in AMOUNT.finditer(sentence[:m.start()])):
        return None
    return after


def _in_brackets(text: str, a) -> bool:
    """Amount a stands inside brackets: "(last year £55.00)", "(davon 5,00 EUR Verzugszinsen)"."""
    opened = max(text.rfind(c, max(0, a.start() - 60), a.start()) for c in "(（")
    return opened >= 0 and not re.search("[)）]", text[opened:a.start()]) and bool(re.search("[)）]", text[a.end():a.end() + 60]))


def _choose_amount(candidates):
    """The amount a date is about, from (text, AMOUNT match) candidates, closest first: never a price per unit, a fee
    only when nothing else is there, and in the text of the closest amount a labelled total before the others
    ("Standing charge £18.40 … Total due £63.40, payable by …")."""
    usable = [(t, a) for t, a in candidates if not is_rate(t, a)]
    # what stands in brackets explains an amount outside them: in the sentence of the closest amount it never comes first
    plain = [(t, a) for t, a in usable if not _in_brackets(t, a)]
    if any(t == usable[0][0] and not _is_fee(t, a) for t, a in plain):
        usable = plain
    first = next(((t, a) for t, a in usable if not _is_fee(t, a)), None)
    if first is None:
        kept = [(t, a) for t, a in usable if not OLD_BEFORE.search(t[max(0, a.start() - 30):a.start()])]  # never what it replaced
        return (kept or usable)[0][1] if usable else None
    total = next((a for t, a in usable if t == first[0] and not _is_fee(t, a) and is_total(t, a)), None)
    return total or first[1]


# how long before the day a letter was added its due day can lie, when the letter has no date (a payment term is two weeks
# to a month): "bis zum 15.12." added on 20 December is five days overdue, not due in a year
UNDATED_GRACE = 30


def _without_year(day: int, month: int, reference: date, back: int = 0) -> Optional[date]:
    """15.12. in a letter written on 03.11.2026 is 15.12.2026; 10.01. is 10.01.2027; 29.02. in a letter of 01.03.2027 is
    29.02.2028. back: so many days before the reference count too. None for a day that does not exist then."""
    first = reference - timedelta(days=back)
    for year in (first.year, first.year + 1):
        try:
            # the year in which that day would come next: a day missing in it (29.02.2027) is not looked for later
            if date(year, month, min(day, calendar.monthrange(year, month)[1])) >= first:
                return date(year, month, day)
        except ValueError:
            return None
    return None


class _NoSuchDay(date):
    """The nearest day before a day that does not exist, with the two days around it (readings)."""


def _around(last: date) -> date:
    out = _NoSuchDay(last.year, last.month, last.day)
    out.readings = {"dmy": last.isoformat(), "mdy": (last + timedelta(days=1)).isoformat()}
    return out


def _nearest(year: int, month: int, day: int) -> Optional[date]:
    """For 31.06.2026: the 30th, with the readings 30 June and 1 July; None when the day exists or is no day at all."""
    if not (1 <= month <= 12 and 2000 <= year <= 2100):
        return None
    length = calendar.monthrange(year, month)[1]
    return _around(date(year, month, length)) if length < day <= 31 else None


def _impossible_day(m) -> Optional[date]:
    """For a DATE_PATTERNS match that is no date: see _nearest; None for anything else (a version number, "32.12.2026")."""
    g = m.groupdict()
    try:
        if not g.get("y"):
            return None
        y = int(g["y"]) + (2000 if len(g["y"]) == 2 else 0)
        if y in JALALI_YEARS:
            jm, jd = jalali_month_number(g["jmn"]) if g.get("jmn") else int(g.get("m") or 0), int(g.get("d") or 0)
            if not 1 <= jm <= 12 or not jalali_month_length(y, jm) < jd <= 31:
                return None
            return _around(jalali_to_gregorian(y, jm, jalali_month_length(y, jm)))
        if g.get("a") is not None:
            a, b = int(g["a"]), int(g["b"])
            return _nearest(y, b, a) if a > 12 else _nearest(y, a, b)
        return _nearest(y, month_number(g["mn"]) if g.get("mn") else int(g["m"]), int(g["d"]))
    except (ValueError, KeyError, TypeError):
        return None


def _no_such_day(day: int, month: int, reference: date, back: int) -> Optional[date]:
    """"bis zum 31.6.": the same for a date without a year."""
    if not 1 <= month <= 12 or not 29 <= day <= 31:
        return None
    last = _without_year(28, month, reference, back)
    return _nearest(last.year, month, day) if last else None


def _literal(m) -> str:
    """The date as written, for the choice of the user (at most 20 characters, as the API stores it)."""
    text = re.sub(r"\s+", " ", m.group(0)).strip()
    if len(text) <= 20:
        return text
    g = m.groupdict()
    return ".".join(str(v) for v in (g.get("d"), month_number(g["mn"]) if g.get("mn") else g.get("m"), g.get("y")) if v)[:20]


# "Diese korrigierte Abrechnung ersetzt die Abrechnung vom 20.10.2026", "replaces our letter of 20 October 2026",
# "remplace la facture du 20/10/2026", "sustituye a la factura del 20/10/2026", "sostituisce la fattura del 20/10/2026"
REPLACES = re.compile(rf"\b(?:{rule('replaces')})\b[^.]{{0,80}}?\b(?:{rule('replaces_of')})\s+", re.IGNORECASE)
# (a list mark in front: "- Invoice date: 18/11/2026" in a vision model's description of a photo)
LETTER_DATE_LINE = re.compile(rf"^[ \t]*(?:[-*\u2022][ \t]+)?(?:{rule('letter_date_label')})[ \t]*:?\s*(?P<rest>[^\n]*\d[^\n]*)$",
                              re.IGNORECASE | re.MULTILINE)


# OCR of a photo reads two columns as one line: "Flat 3, 27 Mill Road Bill date 20 November 2026" (§50, en-01). Only
# labels that name the letter's own date are read inside a line ("Due date" never is one).
LETTER_DATE_INLINE = re.compile(
    r"(?<!\w)(?:bill date|invoice date|statement date|date of issue|issue date|date of notice|rechnungsdatum|"
    r"ausstellungsdatum|date de (?:la )?facture|date d['’]émission|fecha de (?:emisión|factura)|data (?:di )?emissione|"
    r"data fattura|fatura tarihi|düzenleme tarihi)[ \t]*:?[ \t]*(?P<rest>\d[^\n]{4,30})", re.IGNORECASE)


# between the word "date" and the date: the label names another day than the letter's own
_OTHER_DAY = re.compile(r"(?<!\w)(?:limite|límite|paiement|pago|pagamento|payment|[ée]ch\w+|venc\w+|scad\w+|due|f[äa]llig\w*|liefer\w*|livraison|"
                        r"entrega|consegna|delivery|geburt\w*|naissance|nacimiento|nascita|birth|d[ée]but|inicio|inizio|start|end|fin|fine|"
                        r"effet|expir\w+|appointment|rendez-vous|cita|appuntamento|оплаты|плат[её]жа|доставки|рождения|начала|окончания|при[её]ма)(?!\w)", re.IGNORECASE)


def _first_date(text: str, order: str = "dmy") -> Optional[date]:
    hits = [(m.start(), _parse(m, order)) for p in DATE_PATTERNS for m in p.finditer(text)]
    hits = [h for h in hits if h[1]]
    return min(hits)[1] if hits else None


# The plain label ("Datum", "Date", "Fecha") and the date at the end of a line that holds another column too: OCR of a
# photo reads the address block and the reference column side by side ("12345 Musterstadt Datum 18.11.2026"; scenario
# round 50: the photo letters were dated by the day they were added). LETTER_DATE_INLINE above knows only the labels
# that never name another date; this one takes any label of the letter's date, so only in the letterhead, only a date
# in figures at the end of the line, and not after a word of a due, payment or other date.
LETTER_DATE_LINE_END = re.compile(rf"(?<=[ \t])(?:{rule('letter_date_label')})[ \t]*:?[ \t]*"
                                rf"(?P<rest>\d{{1,2}}[./]\d{{1,2}}[./]\d{{2,4}})[ \t]*$", re.IGNORECASE | re.MULTILINE)
_NOT_LETTER_DATE = re.compile(r"(?:due|payment|delivery|service|start|end|expiry|birth|f[äa]llig\w*|zahlungs\w*|liefer\w*|"
                              r"leistungs\w*|geburts\w*|[ée]ch[ée]ance|livraison|paiement|vencimiento|pago|entrega|scadenza|"
                              r"pagamento|consegna|vade|[öo]deme|teslim|оплаты|плат[её]жа|доставки|рождения|срок\w*)\W*$", re.IGNORECASE)
INLINE_DATE_LINES = 30


def letter_date_line(text: str) -> Optional[Tuple[str, str]]:
    """(the date the letter was written, ISO; the line it was read from): "Datum: 05.11.2026", "Date: 11/05/2026",
    or the place and date under the letterhead ("Rheinstadt, 03.11.2026", "Paris, le 3 novembre 2026", "м. Київ, 3 лютого 2027 р.")."""
    text = plain_markup(cyrillic_digits.ze_as_three(normalize_digits(text)))
    order = date_order(text)
    for m in LETTER_DATE_LINE.finditer(text):
        d = _first_date(m.group("rest"), order)
        if d and _OTHER_DAY.search(re.split(r"\d", m.group("rest"), maxsplit=1)[0]):
            continue  # "Date limite de paiement : 10 décembre 2026" is no letter date
        if d:
            return d.isoformat(), m.group(0).strip()
    for m in PLACE_DATE.finditer(text):
        d = _first_date(rest := m.group("rest").lstrip('«“"'), order)  # "Екатеринбург, «12» января 2027 г."
        place = text[m.start():m.start("rest")].strip()
        # "Bitte zahlen Sie 50,00 EUR bis Freitag, 11.12.2026" is a sentence, not a place
        if d and (BY_DATE.search(_lead(place + " ", len(place) + 1)) or re.search(rf"\s(?:{_DAY_NAMES}),$", place, re.IGNORECASE)
                  or AMOUNT.search(place) or not any(p.match(rest) for p in DATE_PATTERNS)):
            continue
        if d:
            return d.isoformat(), m.group(0).strip()
    for m in LETTER_DATE_INLINE.finditer(text):
        d = _first_date(m.group("rest"), order)
        if d:
            return d.isoformat(), m.group(0).strip()
    head = "\n".join(text.splitlines()[:INLINE_DATE_LINES])
    standing = _standing_date(text, order)
    for m in LETTER_DATE_LINE_END.finditer(head):
        if _NOT_LETTER_DATE.search(head[max(0, m.start() - 30):m.start()]):
            continue
        d = _first_date(m.group("rest"), order)
        if d:
            return d.isoformat(), m.group(0).strip()
    return standing


_WEEKDAY = (r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|lundi|mardi|"
            r"mercredi|jeudi|vendredi|samedi|dimanche|lunes|martes|miércoles|jueves|viernes|sábado|domingo|lunedì|martedì|"
            r"mercoledì|giovedì|venerdì|sabato|domenica")
# what may stand in front of a date that is alone on its line: a weekday, or a place and a comma
_ALONE_LEAD = re.compile(rf"^(?:(?:{_WEEKDAY})[,\s]\s*|[^\W\d_][^\d,\u060c\uff0c:]{{1,40}}[,\u060c\uff0c]\s*)?(?:den |le |the |on |il |el )?",
                         re.IGNORECASE)
_PERSON_LINE = re.compile(r"^(?:{0})(?!\w)".format(rule("addressee")), re.IGNORECASE)
_CONTACT_LINE = re.compile(r"@|\+\d|\d{4,}|(?:tel|fax|www)\b|\d\s*[a-z]?$|^\d+\s", re.IGNORECASE)
STANDING_LINES, STANDING_HEAD = 40, 12


def _date_alone(line: str, order: str) -> Optional[date]:
    """The date a line consists of ("23 November 2026", "Montag, 23. November 2026", "Fernley, 23 November 2026")."""
    body = re.sub(r"^[«“\"](?=\d)|(?<=\d{4})\s*(?:г(?:ода)?|р(?:оку)?)$", "", line[_ALONE_LEAD.match(line).end():].strip(" ."))  # «12» января 2027 г.
    for p in DATE_PATTERNS:
        m = p.fullmatch(body) or p.fullmatch(line.strip(" ."))
        when = _parse(m, order) if m else None
        if when and 2000 <= when.year <= 2100:
            return when
    return None


def _standing_date(text: str, order: str) -> Optional[Tuple[str, str]]:
    """The date that stands alone between the address block and the salutation, when the letter has no labelled one:
    (ISO, line) or None. Precision first. The line above is the sender (an organisation by its name), an address or the
    person the letter goes to, never a label or a title ("Delivery", "Summer party"); a salutation or a subject follows;
    no other line of the head is a date, a price or a sentence; and no day to answer by lies before it (an event)."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()][:STANDING_LINES]
    alone = [(i, when) for i, when in ((i, _date_alone(l, order)) for i, l in enumerate(lines)) if when]
    if len({when for _, when in alone}) != 1 or not 1 <= alone[0][0] <= STANDING_HEAD:
        return None
    at, when = alone[0]
    head, above = lines[:at], lines[at - 1]
    for line in head:
        if len(line) > 90 or AMOUNT.search(line) or any(p.search(line) for p in DATE_PATTERNS) \
                or (len(line.split()) >= 6 and line.endswith((".", "!", "?"))):
            return None
    from app.services.facts_service import LEGAL_FORM, _address_line
    organisation = bool(ORGANISATION.search(lines[0]) or LEGAL_FORM.search(lines[0]))
    by = BY_DATE.search(above)  # as a word: the Arabic word for "before" also ends the word for "future" (a school's name)
    if above.endswith(":") or (by and not above[:by.start()][-1:].isalpha()) or DEADLINE_WORDS.search(above) or _NOT_LETTER_DATE.search(above):
        return None
    if not (at == 1 and organisation) and not (at > 1 and (_address_line(above) or _CONTACT_LINE.search(above)
                                                          or _PERSON_LINE.match(above))):
        return None
    after = lines[at + 1:at + 5]
    if not after or not any(SALUTATION.match(l) or (len(l) < 60 and _NOSPACE_CHAR.search(l) and SALUTATION.search(l)) for l in after):
        return None
    if any(AMOUNT.search(l) for l in after[:1]):
        return None
    for p in DATE_PATTERNS:  # "Summer party / 12 June 2027 ... tell us by 1 June 2027": an event, not the letter's day
        for m in p.finditer(text):
            other = _parse(m, order)
            if other and other < when and BY_DATE.search(text[max(0, m.start() - 22):m.start()]):
                return None
    return when.isoformat(), lines[at]


def letter_date(text: str) -> Optional[str]:
    """The date the letter was written ("Datum: 05.11.2026"), ISO, or None."""
    found = letter_date_line(text)
    return found[0] if found else None


def replaced_letters(text: str) -> List[str]:
    """Dates of earlier letters this one says it replaces, ISO (in Arabic, Persian, Chinese, Japanese: replaced_dates)."""
    return replaced_dates.found(text or "", REPLACES, lambda part: _first_date(part, date_order(text or "")))


def choose_reading(item: dict, reading: Optional[str]) -> dict:
    """A date (as a dict: "date" or "value", "readings", ...) with the user's choice applied: the chosen reading becomes
    its date and it is no longer ambiguous. A date that is not ambiguous, or an unknown choice, is returned as it is."""
    if not item.get("ambiguous") or reading not in ("dmy", "mdy") or not (item.get("readings") or {}).get(reading):
        return item
    chosen = item["readings"][reading]
    out = {**item, "ambiguous": False, "chosen": reading}
    out["value" if "value" in item else "date"] = chosen
    return out


def sender(text: str) -> str:
    """The first line of the letter, normally the sender's name; used to match a letter with its correction."""
    for line in (text or "").splitlines():
        if line.strip():
            return re.sub(r"\s+", " ", line.strip().lower())
    return ""


def as_dicts(items: List[FoundDate]) -> List[dict]:
    return [asdict(i) for i in items]
