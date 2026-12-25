"""Chinese and Japanese dates written with numerals in words: "二〇二七年一月十五日", "令和九年一月十五日", "2027年1月15号".

Formal Chinese papers (court decisions, contracts, official notices) and Japanese papers written vertically write the
date in words; before 2.8.1 only figures were read ("2027年1月15日"), so such a date was no deadline at all. The colloquial
Chinese day mark "号" ("1月15号") is read in dates_service's own pattern. dates_service.DATE_PATTERNS holds WORD_DATE and
_parse hands its groups (and those of an era year in figures) to date_of.
"""
import re
from datetime import date
from typing import Dict, Optional

from app.services.locale_rules import ERAS

_DIGITS = {"〇": 0, "零": 0, "○": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_YEAR = "[〇零○一二三四五六七八九]{4}"  # 二〇二七: one numeral per figure
_SMALL = "[一二三四五六七八九十]{1,3}"  # 一 to 三十一: with the numeral for ten
_ERA = "|".join(ERAS)

WORD_DATE = re.compile(rf"(?:(?P<wera>{_ERA})\s*(?P<wey>元|{_SMALL})|(?P<wy>{_YEAR}))\s*年\s*(?P<wm>{_SMALL})\s*月\s*"
                       rf"(?P<wd>{_SMALL})\s*[日号]")


def small_number(word: str) -> Optional[int]:
    """"十五" -> 15, "二十一" -> 21, "三十" -> 30, "九" -> 9, "12" -> 12; None for anything else."""
    word = (word or "").strip()
    if word.isdigit():
        return int(word)
    if not word or any(c not in _DIGITS and c != "十" for c in word):
        return None
    if "十" not in word:
        return _DIGITS[word] if len(word) == 1 else None
    tens, _, ones = word.partition("十")
    if len(tens) > 1 or len(ones) > 1 or "十" in ones:
        return None
    return (_DIGITS[tens] if tens else 1) * 10 + (_DIGITS[ones] if ones else 0)


def _year(word: str) -> Optional[int]:
    if len(word) != 4 or any(c not in _DIGITS for c in word):
        return None
    return int("".join(str(_DIGITS[c]) for c in word))


def date_of(groups: Dict[str, Optional[str]]) -> Optional[date]:
    """The date of a WORD_DATE match, or of a Japanese era year in figures ("令和8年12月25日", groups era/ey/m/d of the
    pattern in dates_service); None when it is no date ("二〇二七年二月三十日")."""
    try:
        if groups.get("era"):
            first = 1 if groups["ey"] == "元" else int(groups["ey"])
            return date(ERAS[groups["era"]] + first, int(groups["m"]), int(groups["d"]))
        if groups.get("wera"):
            first = 1 if groups["wey"] == "元" else small_number(groups["wey"])
            year = ERAS[groups["wera"]] + first if first else None
        else:
            year = _year(groups.get("wy") or "")
        month, day = small_number(groups.get("wm") or ""), small_number(groups.get("wd") or "")
        if not year or not month or not day:
            return None
        return date(year, month, day)
    except (ValueError, KeyError, TypeError):
        return None
