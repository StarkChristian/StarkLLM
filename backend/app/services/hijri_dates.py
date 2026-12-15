"""Dates of the Islamic (Hijri) calendar in Arabic and Persian letters: "15 Rajab 1448 AH" in words, and "1448/07/15"
or "15/07/1448" in figures with the mark of the Hijri year behind them.

Saudi papers (government, banks, rent contracts) still date by the Umm al-Qura calendar, often next to the Gregorian
date and sometimes alone; before 2.8.1 such a date was no date at all, and one in figures was taken for a Solar Hijri
(Iranian) date, about 43 years late. The conversion is that of hijridate (Umm al-Qura, the official calendar of Saudi
Arabia, years 1343 to 1500 AH); without it such a date stays unread, as before. The month names and the marks of the
year are data (locale_data/<code>.json, "hijri"), so Arabic script stays in the data files (scripts/check-languages.py).

In figures, a year of 1300 to 1499 is Solar Hijri unless the mark of the Islamic year stands behind it (Arabic "AH",
Persian "Lunar Hijri"); a year from 1420 on is Islamic without a mark too: 1420 in the Solar calendar is 2041 AD, in the
Islamic one 1999.
"""
import logging
import re
from datetime import date
from typing import Dict, Optional

from app.services import locale_rules
from app.services.locale_rules import jalali_to_gregorian

logger = logging.getLogger(__name__)

ISLAMIC_FROM = 1420


def _data(key: str) -> list:
    return [d["hijri"][key] for d in locale_rules.DATA.values() if (d.get("hijri") or {}).get(key)]


MONTHS: Dict[str, int] = {}
for _code, _d in locale_rules.DATA.items():
    for _name, _number in ((_d.get("hijri") or {}).get("months") or {}).items():
        MONTHS[locale_rules._ar_key(_name)] = _number
_NAMES = "|".join(locale_rules.loose(n) for months in _data("months") for n in sorted(months, key=len, reverse=True))
_ISLAMIC_MARK = "|".join(_data("islamic_mark")) or r"(?!)"
_SOLAR_MARK = "|".join(_data("solar_mark")) or r"(?!)"
_YEAR_WORD = "|".join(locale_rules.loose(w) for words in _data("year_word") for w in words) or r"(?!)"
_OF = "|".join(locale_rules.loose(w) for words in _data("of") for w in words) or r"(?!)"
_ISLAMIC = re.compile(rf"\s*(?:{_ISLAMIC_MARK})")
_SOLAR = re.compile(rf"\s*(?:{_SOLAR_MARK})")

# 15 Rajab 1448, 15 of Rajab of the year 1448 AH; the digits are Latin by then (normalize_digits)
WORD_DATE = re.compile(rf"(?<!\d)(?P<hd>\d{{1,2}})\s*(?:(?:{_OF})\s*)?(?P<hmn>{_NAMES or '(?!)'})\s*[,\u060c]?\s*"
                       rf"(?:(?:{_YEAR_WORD})\s*)?(?P<hy>1[34]\d\d)(?!\d)")


def to_gregorian(year: int, month: int, day: int) -> Optional[date]:
    """The Gregorian day of an Umm al-Qura date; None when there is no such day or hijridate is not installed."""
    try:
        from hijridate import Hijri
    except ImportError:  # pragma: no cover - the engine ships it (requirements.txt)
        logger.warning("hijridate is not installed: Hijri dates are not read")
        return None
    try:
        g = Hijri(year, month, day).to_gregorian()
    except (ValueError, OverflowError):
        return None
    return date(g.year, g.month, g.day)


def date_of(groups: Dict[str, Optional[str]]) -> Optional[date]:
    """The date of a WORD_DATE match."""
    month = MONTHS.get(locale_rules._ar_key(groups.get("hmn") or ""))
    if not month:
        return None
    return to_gregorian(int(groups["hy"]), month, int(groups["hd"]))


def figures(m, year: int, month: int, day: int) -> Optional[date]:
    """A date in figures with a year of 1300 to 1499 (match m of dates_service): Solar Hijri, or Islamic when the mark
    of the Islamic year stands behind it, or the year is 1420 or later and no mark of the Solar year does."""
    tail = m.string[m.end():m.end() + 16]
    if not _SOLAR.match(tail) and (_ISLAMIC.match(tail) or year >= ISLAMIC_FROM):
        return to_gregorian(year, month, day)
    return jalali_to_gregorian(year, month, day)
