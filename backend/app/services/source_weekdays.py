"""The weekdays of the web results in the language of the answer: "closed on <Monday in Persian>" in the prompt of a
Persian answer, where the page says "closed on Mondays".

qwen3:8b, 20 December 2026: "closed on Mondays" became Sunday, Saturday, Wednesday or Thursday in Persian answers, while
the price and the hours of the same line were right: the model read the right line and translated the day wrongly. What
did not help: a list of the names in the rules, and the name in brackets behind or in front of the day (the model copied
the brackets and wrote a wrong second day into them). The name instead of the day: the day asked for
was right in 25 answers of 27, before in 1 of 21.
Only for NAMED: Arabic, Turkish and Japanese answers had the right day without it, nine times of nine each. Only full
names and clear short forms; titles and addresses stay as they are, the answer names them.
"""
import re
from typing import Optional

from app.services.date_check import weekday_name

NAMED = ("fa",)  # the languages of an answer that get the names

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


# names of feasts and sales days stay as they are: "Good Friday", "Mardi Gras"
_NO_NAME = "".join(f"(?<!{word} )" for word in ("Black", "Good", "Cyber", "Ash", "Palm", "Easter", "Holy", "Maundy", "Shrove", "Whit"))
_PLAIN = [(re.compile(rf"(?<![\w/]){_NO_NAME}(?:{day})(?!\w| [Gg]ras\b)"), number) for days in _FULL.values() for number, day in enumerate(days)]
# a short form counts only in a range of days ("Mon-Fri", "Di - So") or in front of a time ("Sat 10:00", "Sa. 10 Uhr")
_RANGES, _TIMED = [], []
for _days in _SHORT.values():
    _any = "|".join(_days)
    _RANGES.append((re.compile(rf"(?<![\w/-])({_any})\.?\s?(?:-|\u2013|to|bis)\s?({_any})(?!\w)"), [re.compile(d) for d in _days]))
    _TIMED.append((re.compile(rf"(?<![\w/])({_any})(?=\.?:?\s\d{{1,2}}(?::\d\d|\s?Uhr|\s?[ap]m))"), [re.compile(d) for d in _days]))
_ADDRESS = re.compile(r"https?://\S+|^\[Source .*$", re.M)  # and the titles: the answer names them as they are


def _places(text: str) -> dict:
    """Where a weekday stands in the text, (start, end): its number (Monday 0)."""
    found = {m.span(): number for pattern, number in _PLAIN for m in pattern.finditer(text)}
    for pattern, days in _RANGES + _TIMED:
        for m in pattern.finditer(text):
            for group in range(1, pattern.groups + 1):
                found[m.span(group)] = next(i for i, d in enumerate(days) if d.fullmatch(m.group(group)))
    addresses = [m.span() for m in _ADDRESS.finditer(text)]
    return {place: number for place, number in found.items() if not any(a < place[1] <= b for a, b in addresses)}


def named(text: str, language: Optional[str]) -> str:
    """The text with every weekday in the language of the answer; unchanged for the other languages."""
    if not text or language not in NAMED:
        return text
    try:
        for (start, end), number in sorted(_places(text).items(), reverse=True):
            text = f"{text[:start]}{weekday_name(number, language)}{text[end:]}"
        return text
    except Exception:  # a help for the model may never cost the answer
        return text
