"""Named days that fall on the same date every year, found with their year in a text ("Weihnachten 2026").

Faults of a 32-turn German chat (20 Dec 2026, gemma4:12b and qwen3.8:27b): "Weihnachten 2026 ist ein Donnerstag" (a
Friday) got no correction, because the weekday check (date_check.py) looks for a written date and this sentence has
none. Here the holidays that need no calendar rule beyond month and day are turned into dates, in the ten languages:
Christmas Eve, Christmas Day, the second Christmas day (26 December), New Year's Eve, New Year's Day, Valentine's Day,
Halloween and the German Unity Day. Movable feasts (Easter and what hangs on it) are not computed anywhere in StarkLLM
and are not guessed here. A name without a year is left alone: which year is meant is not known.

find(text) -> [(start, end, [day], False)], the shape of date_check._all_dates. Arabic and Persian are escaped
(scripts/check-languages.py)."""
import re
from datetime import date
from typing import List, Optional, Tuple

_AP = "['\u2019]"
# (month, day, the names in the ten languages; the longest is tried first)
_HOLIDAYS = (
    (12, 24, ["Christmas Eve", "Heiligabend", "Heiliger Abend", "Weihnachtsabend", "Réveillon de Noël", "veille de Noël",
              "Nochebuena", "Vigilia di Natale", "Noel arifesi", "平安夜", "圣诞夜", "聖誕夜", "クリスマスイブ", "クリスマス・イブ",
              "\u0644\u064a\u0644\u0629 \u0639\u064a\u062f \u0627\u0644\u0645\u064a\u0644\u0627\u062f", "\u0639\u0634\u064a\u0629 \u0639\u064a\u062f \u0627\u0644\u0645\u064a\u0644\u0627\u062f",
              "\u0634\u0628 \u06a9\u0631\u06cc\u0633\u0645\u0633"]),
    (12, 25, ["Christmas Day", "Christmas", "Weihnachten", "erster Weihnachtstag", "erste Weihnachtstag", "1. Weihnachtstag", "Weihnachtstag", "Weihnachtsfeiertag", "Noël",
              "Navidad", "Natale", "Noel", "圣诞节", "聖誕節", "クリスマス", "\u0639\u064a\u062f \u0627\u0644\u0645\u064a\u0644\u0627\u062f", "\u0627\u0644\u0643\u0631\u064a\u0633\u0645\u0627\u0633",
              "\u06a9\u0631\u06cc\u0633\u0645\u0633", "\u0639\u06cc\u062f \u0645\u06cc\u0644\u0627\u062f"]),
    (12, 26, ["Boxing Day", "zweiter Weihnachtstag", "zweite Weihnachtstag", "zweiten Weihnachtstag", "2. Weihnachtstag",
              "zweiter Weihnachtsfeiertag", "zweiten Weihnachtsfeiertag", "2. Weihnachtsfeiertag", "Stephanstag",
              "Saint-Étienne", "San Esteban", "Santo Stefano", "Aziz Stefanos"]),
    (12, 31, ["New Year" + _AP + "s Eve", "Silvester", "Saint-Sylvestre", "Réveillon du Nouvel An", "Nochevieja", "San Silvestro",
              "Yılbaşı gecesi", "跨年夜", "大晦日", "\u0644\u064a\u0644\u0629 \u0631\u0623\u0633 \u0627\u0644\u0633\u0646\u0629", "\u0634\u0628 \u0633\u0627\u0644 \u0646\u0648"]),
    (1, 1, ["New Year" + _AP + "s Day", "New Year", "Neujahrstag", "Neujahr", "Jour de l" + _AP + "An", "Nouvel An", "Año Nuevo",
            "Capodanno", "Yılbaşı", "元旦", "元日", "\u0631\u0623\u0633 \u0627\u0644\u0633\u0646\u0629", "\u0633\u0627\u0644 \u0646\u0648 \u0645\u06cc\u0644\u0627\u062f\u06cc"]),
    (2, 14, ["Valentine" + _AP + "s Day", "Valentinstag", "Saint-Valentin", "San Valentín", "San Valentino", "Sevgililer Günü",
             "情人节", "バレンタインデー", "\u0639\u064a\u062f \u0627\u0644\u062d\u0628", "\u0631\u0648\u0632 \u0648\u0644\u0646\u062a\u0627\u06cc\u0646"]),
    (10, 3, ["Tag der Deutschen Einheit", "German Unity Day"]),
    (10, 31, ["Halloween", "ハロウィン", "万圣节", "\u0647\u0627\u0644\u0648\u064a\u0646", "\u0647\u0627\u0644\u0648\u06cc\u0646"]),
)
_NUMBER = r"(?<![\d.,])(\d{4})(?![\d]|[.,]\d)"
_LINK = r"(?:(?:in|of|de|del|im|im\s+Jahr|im\s+Jahre|en|nel|en\s+el\s+año|\u0644\u0639\u0627\u0645|\u0641\u064a\s+\u0639\u0627\u0645|\u0641\u064a|\u0639\u0627\u0645|\u0633\u0627\u0644)\s+)?"


def _compile():
    out = []
    for month, day, names in _HOLIDAYS:
        alt = "|".join(re.escape(n).replace(r"\ ", r"\s+").replace(re.escape(_AP), _AP)
                       for n in sorted(names, key=len, reverse=True))
        # "Weihnachten 2026", "Christmas in 2026", "圣诞节2026年", and in front: "2026年圣诞节", "2026年のクリスマス"
        after = re.compile(rf"(?<![\w])(?:{alt})(?![\w])\s*{_LINK}{_NUMBER}", re.IGNORECASE)
        before = re.compile(rf"{_NUMBER}\s*年\s*(?:の|的)?\s*(?:{alt})", re.IGNORECASE)
        out.append((month, day, after, before))
    return out


_RULES = _compile()


def _day(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def find(text: str) -> List[Tuple[int, int, List[date], bool]]:
    """(start, end, [the day], False) for every named day with its year; of two finds one inside the other, the longer."""
    found = []
    for month, day, after, before in _RULES:
        for rx in (after, before):
            for m in rx.finditer(text or ""):
                d = _day(int(m.group(1)), month, day)
                if d and 1900 <= d.year <= 2200:
                    found.append((m.start(), m.end(), [d], False))
    found.sort(key=lambda f: f[0])
    return [f for f in found if not any(o is not f and o[0] <= f[0] and f[1] <= o[1] and (o[1] - o[0]) > (f[1] - f[0])
                                        for o in found)]
