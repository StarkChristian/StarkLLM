"""Solar Hijri (Jalali) dates in the text a language model reads: converted here, never by the model.

In a test with 34 invented letters (2.7.1 test build, a 27B model) the date of a Persian letter was right in 5 of 21 chat
answers: the passages held only "19 Azar 1405", and the model converted it itself, a day off and with a wrong weekday.
The rules (dates_service) convert with the algorithm in locale_rules, but the model never saw that. So the passages now
carry the conversion behind each date, "19 Azar 1405 (= Thursday, 10 December 2026)", and the model copies it.

  * Only in Persian text (its letters or digits; not Arabic, not Urdu), or for a month in Latin letters with a year of
    that calendar ("27 Aban 1405"). German, English and other letters stay as they are, character for character.
  * A date without a year takes its year from the date of its letter, never from today: the nearest such day, at most NEAR
    days away, and on the weekday the letter names. Without a letter date, or with none so near, the year stays open
    and the note says so.
  * What is no day of that calendar (31 Mehr) stays as it is written.

The words come from locale_data/fa.json (docs/adding-a-language.md).
"""
import re
from datetime import date, timedelta
from typing import Optional

from app.services.language_detect import _ARABIC, _PERSIAN, _URDU
from app.services.locale_rules import (
    JALALI_LATIN_PATTERN, JALALI_MONTH_PATTERN, JALALI_MONTH_WORD, JALALI_WEEKDAY_PATTERN, JALALI_YEAR_WORD,
    gregorian_to_jalali, jalali_month_number, jalali_to_gregorian, jalali_weekday, normalize_digits,
)

NEAR = 150  # days between a letter and a date without a year in it; further away, two years are about equally likely
_GAP = "[ \\t\u00a0\u200c]{0,3}"
_LETTER = "\u0621-\u064a\u066e-\u06d3\u06d5\u06fa-\u06fc\u06ff"
_YEAR = r"(?P<y>1[34]\d\d)(?!\d)"
_END = r"(?![\d/\-]|\.\d)"
# 1405/08/27, 1405-8-27 (not a part of a number like 1405/7/77104)
_NUMBERS = re.compile(rf"(?<![\d/.\-])(?P<y>1[34]\d\d)(?P<sep>[/\-.])(?P<m>\d{{1,2}})(?P=sep)(?P<d>\d{{1,2}}){_END}")
# 27/08/1405
_NUMBERS_DAY = re.compile(rf"(?<![\d/.\-])(?P<d>\d{{1,2}})(?P<sep>[/\-.])(?P<m>\d{{1,2}})(?P=sep){_YEAR}{_END}")
# the day, the month in Persian letters, perhaps the words for month and year, the year; without a year the word ends there
_NAMED = re.compile(rf"(?<![\d.,/\-])(?P<d>\d{{1,2}}){_GAP}(?P<jmn>{JALALI_MONTH_PATTERN})(?:{_GAP}(?:{JALALI_MONTH_WORD}))?"
                    rf"(?:{_GAP}[,\u060c]?{_GAP}(?:(?:{JALALI_YEAR_WORD}){_GAP})?{_YEAR}|(?![{_LETTER}]))")
_LATIN = re.compile(rf"(?<![\d.,/\-])(?P<d>\d{{1,2}})(?:st|nd|rd|th|\.)?[ \t]+(?P<jmn>{JALALI_LATIN_PATTERN})(?![^\W\d_])"
                    rf"(?:,?[ \t]+{_YEAR})?", re.IGNORECASE)
_WEEKDAY = re.compile(rf"(?<![{_LETTER}])(?P<wd>{JALALI_WEEKDAY_PATTERN}){_GAP}[,\u060c]?{_GAP}$")
# our own note; one that stands in a document already is no conversion of ours and is taken out
_NOTE = re.compile(r" ?\(= (?:[A-Z][a-z]+day, \d{1,2} [A-Z][a-z]+ \d{4}(?:; the letter names another weekday)?"
                   r"|year not stated, not converted)\)")
_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
           "December")
_PERSIAN_DIGITS = re.compile("[\u06f0-\u06f9]")
_ARABIC_DIGITS = re.compile("[\u0660-\u0669]")

RULE = (
    "- Solar Hijri dates (the calendar of Iran): StarkLLM has written the Gregorian date and the weekday in brackets behind\n"
    "  each of them, \"(= Thursday, 10 December 2026)\". Copy that date and weekday, in the language of the answer (in\n"
    "  a Persian answer the Solar Hijri date stays the main date, the Gregorian one only in brackets behind it). Never\n"
    "  convert such a date and never work out its weekday yourself. Behind \"(= year not stated, not converted)\" give the\n"
    "  date as it is written and say that the letter does not name the year. A date without brackets is given as it is\n"
    "  written. The brackets are not part of the letter: leave them out of a quotation.\n"
)


def say(when: date) -> str:
    """Thursday, 10 December 2026 (in English whatever the language of the PC)."""
    return f"{_DAYS[when.weekday()]}, {when.day} {_MONTHS[when.month - 1]} {when.year}"


def is_persian(text: str) -> bool:
    """Persian letters and digits outnumber Arabic ones (1448/06/08 in an Arabic letter is a lunar date), and no Urdu."""
    persian = len(_PERSIAN.findall(text)) + len(_PERSIAN_DIGITS.findall(text))
    arabic = len(_ARABIC.findall(text)) + len(_ARABIC_DIGITS.findall(text))
    urdu = len(_URDU.findall(text))
    return persian > arabic and not (urdu >= 2 and urdu > persian / 2)


def year_from(month: int, day: int, written: Optional[date], weekday: Optional[int] = None) -> Optional[date]:
    """The day of that calendar nearest to the date of the letter, None when nothing settles the year."""
    if written is None:
        return None
    near = []
    jy = gregorian_to_jalali(written)[0]
    for year in (jy - 1, jy, jy + 1):
        try:
            when = jalali_to_gregorian(year, month, day)
        except ValueError:  # 30 Esfand outside a leap year
            continue
        if abs(when - written) <= timedelta(days=NEAR) and weekday in (None, when.weekday()):
            near.append(when)
    return min(near, key=lambda d: abs(d - written)) if near else None


def weekday_before(text: str, start: int) -> Optional[int]:
    """The Persian weekday right before a place in the text, 0 for Monday."""
    m = _WEEKDAY.search(text[max(0, start - 24):start])
    return jalali_weekday(m.group("wd")) if m else None


def _matches(text: str, persian: bool) -> list:
    hits = list(_LATIN.finditer(text))
    if not persian and not any(m.group("y") for m in hits):
        return []  # "10 Mehr" alone is no date
    if persian:
        for pattern in (_NAMED, _NUMBERS, _NUMBERS_DAY):
            hits += pattern.finditer(text)
    out = []
    for m in sorted(hits, key=lambda m: (m.start(), -m.end())):
        if not out or m.start() >= out[-1].end():
            out.append(m)
    return out


def has_open_year(text: str) -> bool:
    """A date without a year is in the text: the caller then looks up when the letter was written."""
    return any(not m.group("y") for m in _matches(normalize_digits(text), is_persian(text or "")))


def annotate(text: str, written: Optional[str] = None) -> str:
    """The text with the Gregorian date and weekday behind each Solar Hijri date (see the module text). written: the date
    of the letter (ISO), for dates without a year. Text without such a date is returned unchanged."""
    if not text:
        return text
    text = strip(text)
    plain = normalize_digits(text)  # character for character, so the places are those of the text
    letter = date.fromisoformat(written) if written else None
    out, at = [], 0
    for m in _matches(plain, is_persian(text)):
        g = m.groupdict()
        month = int(g["m"]) if g.get("m") else jalali_month_number(g["jmn"])
        weekday = weekday_before(plain, m.start())
        try:
            if g["y"]:
                when = jalali_to_gregorian(int(g["y"]), month, int(g["d"]))
                note = say(when)
                if weekday not in (None, when.weekday()):
                    note += "; the letter names another weekday"
            else:
                jalali_to_gregorian(1403, month, int(g["d"]))  # a leap year: a day that can exist
                when = year_from(month, int(g["d"]), letter, weekday)
                note = say(when) if when else "year not stated, not converted"
        except ValueError:
            continue
        out.append(text[at:m.end()] + f" (= {note})")
        at = m.end()
    return "".join(out) + text[at:]


def strip(text: str) -> str:
    """The text without the notes of annotate() (an answer, before its quotations are compared with the letter)."""
    return _NOTE.sub("", text or "")


def annotated(text: str) -> bool:
    """annotate() wrote a note into it."""
    return bool(_NOTE.search(text or ""))
