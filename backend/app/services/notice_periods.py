"""Notice periods in Arabic, Persian, Chinese and Japanese contracts: "\u0642\u0628\u0644 30 \u064a\u0648\u0645\u064b\u0627 \u0645\u0646 \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f" (30 days
before the end of the contract), "\u06f3\u06f0 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f", "应于2027年3月31日前30日书面通知", "2027年3月31日の1か月前までに".

dates_service.notice_deadline reads the period in the languages written in Latin letters (NOTICE_BEFORE, NOTICE_AFTER);
before 2.8.1 a contract in these four languages showed the end of the contract as the deadline, a month too late. The
words are data (locale_data/<code>.json, "notice_period"): the words that make a sentence about giving notice, the units of a
period, number words, and the forms of the period in front of the date ("before") and behind it ("after"), where {N}
stands for the number and {U} for the unit. A number can be left out (one month); an Arabic dual is two. A period in
months before a Solar Hijri date is counted in that calendar. Arabic script stays in the data files
(scripts/check-languages.py).
"""
import re
from datetime import date
from typing import Dict, List, Optional, Tuple

from app.services import locale_rules
from app.services.cjk_dates import small_number
from app.services.locale_rules import gregorian_to_jalali, jalali_month_length, jalali_to_gregorian

_UNITS = ("days", "weeks", "months")
# between the period in front and the date: no figure (another date or amount would stand between them)
_GAP_BEFORE = r"[^\d]{0,60}$"


class _Language:
    def __init__(self, code: str, data: Dict):
        frag = lambda f: locale_rules._frag(code, f) if f else ""
        self.words = re.compile(frag(data["words"]), re.IGNORECASE)
        self.units = {u: re.compile(rf"(?:{frag(data['units'][u])})\Z", re.IGNORECASE) for u in _UNITS}
        self.dual = {u: re.compile(rf"(?:{frag(w)})\Z", re.IGNORECASE) for u, w in (data.get("dual") or {}).items()}
        self.numbers = {locale_rules._ar_key(k) if data.get("arabic") else k: v for k, v in (data.get("numbers") or {}).items()}
        self.arabic = bool(data.get("arabic"))
        words = sorted(self.numbers, key=len, reverse=True)
        cjk = "[〇零一二两三四五六七八九十]{1,3}"
        number = r"\d{1,3}|" + cjk + "".join("|" + frag(w) for w in words)
        # the dual first: "shahrayn" (two months) is no "shahr" (month) with letters after it
        unit = "|".join([frag(w) for w in (data.get("dual") or {}).values()] + [frag(data["units"][u]) for u in _UNITS])
        build = lambda t: frag(t).replace("{N}", rf"(?P<n>{number})?\s*").replace("{U}", rf"(?P<unit>{unit})")
        self.before = [re.compile(build(t) + _GAP_BEFORE, re.IGNORECASE) for t in data.get("before") or []]
        self.after = [re.compile(r"^" + build(t), re.IGNORECASE) for t in data.get("after") or []]

    def period(self, hit) -> Optional[Tuple[int, str]]:
        word = hit.group("unit")
        for unit, rx in self.dual.items():
            if rx.match(word):
                return 2, unit
        unit = next((u for u, rx in self.units.items() if rx.match(word)), None)
        n = (hit.group("n") or "").strip()
        if not n:
            count = 1
        elif n.isdigit():
            count = int(n)
        else:
            count = self.numbers.get(locale_rules._ar_key(n) if self.arabic else n) or small_number(n)
        return (count, unit) if count and unit else None


def _languages() -> List[_Language]:
    out = []
    for code, data in locale_rules.DATA.items():
        if data.get("notice_period"):
            out.append(_Language(code, {**data["notice_period"], "arabic": data.get("script") == "arabic"}))
    return out


LANGUAGES = _languages()
_SOLAR_YEAR = re.compile(r"(?<!\d)1[34]\d\d(?!\d)")


def _back(when: date, count: int, unit: str, written: str) -> date:
    """when minus the period; months of the Solar Hijri calendar when the date is written in it."""
    from app.services.dates_service import minus_period
    if unit != "months" or not _SOLAR_YEAR.search(written):
        return minus_period(when, count, unit)
    year, month, day = gregorian_to_jalali(when)
    year, month = divmod(year * 12 + month - 1 - count, 12)
    return jalali_to_gregorian(year, month + 1, min(day, jalali_month_length(year, month + 1)))


def deadline(sentence: str, start: int, end: int, when: date) -> Optional[dict]:
    """Like dates_service.notice_deadline, for the languages of locale_data: {"date", "base", "count", "unit"} when the
    sentence is about giving notice and says that this has to happen a period before the date at sentence[start:end]
    (the end of the contract), else None. The text has Latin digits already (normalize_digits)."""
    for language in LANGUAGES:
        if not language.words.search(sentence):
            continue
        hits = [rx.search(sentence[max(0, start - 110):start]) for rx in language.before]
        hits += [rx.match(sentence[end:end + 40]) for rx in language.after]
        for hit in filter(None, hits):
            found = language.period(hit)
            if found:
                count, unit = found
                return {"date": _back(when, count, unit, sentence[start:end]).isoformat(), "base": when.isoformat(),
                        "count": count, "unit": unit}
    return None
