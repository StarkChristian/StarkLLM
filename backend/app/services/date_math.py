"""Date arithmetic in one place: counted by the program, never by a language model.

Test laptop, 21 Dec 2026 (20 questions per language, temperature 0): the best model had 11 of 20 Persian (Solar Hijri)
date questions right; a period of working days was almost always wrong, Esfand got 30 days in a common year, a Solar
Hijri date came out a day off in the Gregorian calendar, and smaller models missed "Monday + 10 days" in six languages.

Pure functions on datetime.date, no text of any language and no state: the chat tool (date_tool.py), the DATE FACTS
of the prompt (date_facts.py) and the dates of letters (dates_service.py) count with them. The Solar Hijri calendar is
the one of locale_rules (the jalaali algorithm), not a second copy.

Working days: a weekend per language, Monday = 0. Persian: Friday. Arabic: Friday and Saturday. Every other language of
the app: Saturday and Sunday. PUBLIC HOLIDAYS ARE NOT COUNTED: whoever shows a result with working days says so.
"""
import calendar as _calendar
import re
from datetime import date, timedelta
from typing import NamedTuple, Optional, Tuple

from app.services.locale_rules import gregorian_to_jalali, jalali_month_length, jalali_to_gregorian

GREGORIAN, SOLAR = "gregorian", "solar"
WEEKENDS = {"fa": (4,), "ar": (4, 5)}
USUAL_WEEKEND = (5, 6)
MAX_DAYS = 36600  # a hundred years: more is a typing slip, and a loop over working days stays short

_ISO = re.compile(r"\s*(\d{3,4})[-/.](\d{1,2})[-/.](\d{1,2})\s*$")


def weekend(locale) -> Tuple[int, ...]:
    """The weekdays off (Monday = 0) for a language code like "fa", "ar-EG" or "de"; a tuple of weekdays is the weekend
    itself (one the question names: "only Fridays are off")."""
    if isinstance(locale, tuple):
        return locale
    return WEEKENDS.get(str(locale or "").lower().replace("_", "-").split("-")[0], USUAL_WEEKEND)


def is_working_day(day: date, locale: Optional[str] = None) -> bool:
    return day.weekday() not in weekend(locale)


def days_between(first: date, second: date) -> int:
    """The days from first to second: 0 for the same day, negative when second is the earlier one."""
    return (second - first).days


def add_days(day: date, days: int) -> date:
    """Monday + 10 days is a Thursday."""
    return day + timedelta(days=_bounded(days))


def add_working_days(day: date, days: int, locale: Optional[str] = None) -> date:
    """The working day number `days` after day (before it for a negative number); the day itself is never counted.
    0 gives the day itself."""
    step, left = (1 if days > 0 else -1), abs(_bounded(days))
    while left:
        day += timedelta(days=step)
        left -= is_working_day(day, locale)
    return day


def working_days_between(first: date, second: date, locale: Optional[str] = None) -> int:
    """The working days after first up to and including second (negative when second is the earlier one)."""
    if second < first:
        return -working_days_between(second, first, locale)
    off = weekend(locale)
    weeks, rest = divmod(_bounded((second - first).days), 7)
    return weeks * (7 - len(off)) + sum((first + timedelta(days=i)).weekday() not in off for i in range(1, rest + 1))


def next_working_day(day: date, locale: Optional[str] = None) -> date:
    """The day itself when it is a working day, else the first working day after it."""
    while not is_working_day(day, locale):
        day += timedelta(days=1)
    return day


class Deadline(NamedTuple):
    last_day: date          # the day of receipt not counted
    counting_first: date    # the day of receipt counted as day 1
    working: bool           # counted in working days
    on_weekend: bool        # the last day is no working day
    next_working: date      # the last day, or the first working day after it


def deadline(received: date, days: int, locale: Optional[str] = None, working: bool = False) -> Deadline:
    """"Within 30 days of receipt": the last day, both ways of counting. Which one applies, and whether a last day on
    a weekend moves to the next working day, is said by the letter, the contract or the law, not here."""
    if working:
        last = add_working_days(received, days, locale)
        first = add_working_days(received - timedelta(days=1), days, locale)
    else:
        last, first = add_days(received, days), add_days(received, days - 1)
    return Deadline(last, first, working, not is_working_day(last, locale), next_working_day(last, locale))


def add_months(day: date, months: int, cal: str = GREGORIAN) -> date:
    """The same day of the month `months` later (earlier for a negative number), or the last day that month has:
    31 January + 1 month is 28 February, 31 Shahrivar + 1 month is 30 Mehr."""
    if cal == SOLAR:
        jy, jm, jd = gregorian_to_jalali(day)
        jy, jm = divmod(jy * 12 + jm - 1 + months, 12)
        return jalali_to_gregorian(jy, jm + 1, min(jd, jalali_month_length(jy, jm + 1)))
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, _calendar.monthrange(year, month + 1)[1]))


def is_leap(year: int, cal: str = GREGORIAN) -> bool:
    return jalali_month_length(year, 12) == 30 if cal == SOLAR else _calendar.isleap(year)


def month_length(year: int, month: int, cal: str = GREGORIAN) -> int:
    """Esfand has 29 days, 30 in a leap year (1403, 1408); February 28 or 29."""
    if not 1 <= month <= 12:
        raise ValueError(f"no such month: {month}")
    return jalali_month_length(year, month) if cal == SOLAR else _calendar.monthrange(year, month)[1]


def to_solar(day: date) -> Tuple[int, int, int]:
    """date(2026, 12, 18) -> (1405, 9, 27)."""
    return gregorian_to_jalali(day)


def from_solar(year: int, month: int, day: int) -> date:
    """(1405, 1, 1) -> date(2026, 3, 21). ValueError for a day that does not exist (30 Esfand 1405)."""
    return jalali_to_gregorian(year, month, day)


def weekday(day: date) -> int:
    """Monday = 0 ... Sunday = 6."""
    return day.weekday()


def iso(day: date, cal: str = GREGORIAN) -> str:
    """"2026-12-18", in the Solar Hijri calendar "1405-09-27"."""
    return "%04d-%02d-%02d" % to_solar(day) if cal == SOLAR else day.isoformat()


def parse_iso(text: str) -> Optional[Tuple[date, str]]:
    """(the day, its calendar) for "2026-12-18", "1405-09-27" or "1405/9/27": a year below 1700 is a Solar Hijri year.
    None for anything else and for a day that does not exist."""
    m = _ISO.match(str(text or ""))
    if not m:
        return None
    y, mo, d = (int(g) for g in m.groups())
    try:
        return (from_solar(y, mo, d), SOLAR) if y < 1700 else (date(y, mo, d), GREGORIAN)
    except ValueError:
        return None


def _bounded(days: int) -> int:
    if isinstance(days, bool) or not isinstance(days, int) or abs(days) > MAX_DAYS:
        raise ValueError(f"not a number of days this calendar counts: {days!r}")
    return days
