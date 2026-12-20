"""The weekdays of the web results, with their names in the language of the answer beside them: "closed on Mondays
(<Monday in Persian>)".

qwen3:8b, 20 December 2026: "closed on Mondays" of a web page became Sunday, Saturday, Wednesday or Thursday in eleven of
eleven Persian answers, while the price and the hours of the same line were right: the model read the right line and
translated the day wrongly. A list of the names in the rules did not help. So the program writes the name where the day
stands, and the model only copies it. Only for the languages of NAMED, and only full names or clear short forms.
"""
import re
from typing import Optional

from app.services.date_check import weekday_name

NAMED = ("fa", "ar", "tr", "ja", "zh")  # the languages of an answer that get the names

_FULL = {
    "en": ["Mondays?", "Tuesdays?", "Wednesdays?", "Thursdays?", "Fridays?", "Saturdays?", "Sundays?"],
    "de": ["[Mm]ontags?", "[Dd]ienstags?", "[Mm]ittwochs?", "[Dd]onnerstags?", "[Ff]reitags?", "[Ss]amstags?|[Ss]onnabends?", "[Ss]onntags?"],
    "fr": ["[Ll]undis?", "[Mm]ardis?", "[Mm]ercredis?", "[Jj]eudis?", "[Vv]endredis?", "[Ss]amedis?", "[Dd]imanches?"],
    # "Domingo" and "Sabato" are names of people too: only written small
    "es": ["[Ll]unes", "[Mm]artes", "[Mm]i\u00e9rcoles", "[Jj]ueves", "[Vv]iernes", "s\u00e1bados?", "domingos?"],
    "it": ["[Ll]uned\u00ec", "[Mm]arted\u00ec", "[Mm]ercoled\u00ec", "[Gg]ioved\u00ec", "[Vv]enerd\u00ec", "sabato", "domenica"],
}
_SHORT = {
    "en": ["Mon", "Tues?", "Wed", "Thu(?:rs?)?", "Fri", "Sat", "Sun"],
    "de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
}


_PLAIN = [(re.compile(rf"(?<![\w/(])(?:{day})(?!\w| \()"), number) for days in _FULL.values() for number, day in enumerate(days)]
# a short form counts only in a range of days ("Mon-Fri", "Di - So") or in front of a time ("Sat 10:00", "Sa. 10 Uhr")
_RANGES, _TIMED = [], []
for _days in _SHORT.values():
    _any = "|".join(_days)
    _RANGES.append((re.compile(rf"(?<![\w/-])({_any})\.?\s?(?:-|\u2013|to|bis)\s?({_any})(?!\w)"), [re.compile(d) for d in _days]))
    _TIMED.append((re.compile(rf"(?<![\w/])({_any})(?=\.?:?\s\d{{1,2}}(?::\d\d|\s?Uhr|\s?[ap]m))"), [re.compile(d) for d in _days]))
_ADDRESS = re.compile(r"https?://\S+|^\[Source .*$", re.M)  # and the titles: the answer names them as they are


def _places(text: str) -> dict:
    """Where a weekday ends in the text: its number (Monday 0)."""
    found = {m.end(): number for pattern, number in _PLAIN for m in pattern.finditer(text)}
    for pattern, days in _RANGES + _TIMED:
        for m in pattern.finditer(text):
            for group in range(1, pattern.groups + 1):
                found[m.end(group)] = next(i for i, d in enumerate(days) if d.fullmatch(m.group(group)))
    addresses = [m.span() for m in _ADDRESS.finditer(text)]
    return {end: number for end, number in found.items() if not any(a < end <= b for a, b in addresses)}


def named(text: str, language: Optional[str]) -> str:
    """The text with the name of every weekday in the language of the answer in brackets behind it; unchanged for the
    other languages and for a text without weekdays."""
    if not text or language not in NAMED:
        return text
    try:
        for end, number in sorted(_places(text).items(), reverse=True):
            text = f"{text[:end]} ({weekday_name(number, language)}){text[end:]}"
        return text
    except Exception:  # a help for the model may never cost the answer
        return text
