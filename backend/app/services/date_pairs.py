"""One day written in two calendars, "29 Azar 1405 (20 December 2026)": when the two are not the same day, one is wrong, and
the program can say so without a model (summary_check.py).

Read in a recorded Persian chat (qwen3.8:27b): an answer wrote today's date as "20 Dey 1405 (20 December 2026)", and three
summaries carried the wrong half on. mend() keeps the half that something else confirms: the user, a document, the day of
the chat itself, or the same pair written rightly elsewhere. With nothing to go by, both halves are marked "(?)"."""
import re
from datetime import date
from typing import List

from app.services import chat_values as cv
from app.services.locale_rules import gregorian_to_jalali, normalize_digits

UNSURE = "(?)"
# between the two halves: a bracket or "=", perhaps the Persian or Arabic "equal to", a weekday
_BETWEEN = re.compile(r"\s*(?:\(\?\)\s*)?[(=\uff08]\s*=?\s*(?:\u0645\u0639\u0627\u062f\u0644|\u0628\u0631\u0627\u0628\u0631 \u0628\u0627|\u0627\u0644\u0645\u0648\u0627\u0641\u0642)?\s*(?:[^\W\d_]+[,\u060c]\s*)?")
_SOLAR_YEAR = re.compile(r"(?<!\d)1[34]\d\d(?!\d)")


def _is_solar(v) -> bool:
    return bool(_SOLAR_YEAR.search(normalize_digits(v.text)))


def pairs(text: str) -> list:
    """(the first half, the second half) of every day written in both calendars, as chat_values.Value."""
    days = [v for v in cv.values(text) if v.kind == "date" and v.key[0] == "day"]
    return [(a, b) for a, b in zip(days, days[1:]) if _BETWEEN.fullmatch(text[a.end:b.start]) and _is_solar(a) != _is_solar(b)]


def _solar(day: date, like: str) -> str:
    """The day as "29 Azar 1405" with the Persian name of the month, in the digits of `like`."""
    from app.services.date_facts import PERSIAN_MONTHS
    y, m, d = gregorian_to_jalali(day)
    out = f"{d} {PERSIAN_MONTHS[m - 1]} {y}"
    zero = next((z for z in ("\u06f0", "\u0660") if any(ord(z) <= ord(c) <= ord(z) + 9 for c in like)), None)
    return out.translate({ord("0") + i: chr(ord(zero) + i) for i in range(10)}) if zero else out


def mend(line: str, known: List[date], texts: List[str] = ()) -> str:
    """The line with its pairs of dates put right. known: days something else than an answer gave (the user, a document,
    the day of a message); texts: the messages, where the same day may stand in a right pair."""
    for a, b in reversed(pairs(line)):
        if a.key == b.key:
            continue
        sure = [v for v in (a, b) if v.key[1] in known]
        if len(sure) != 1:
            right = {x.key[1] for t in texts for x, y in pairs(t) if x.key == y.key}
            sure = [v for v in (a, b) if v.key[1] in right]
        if len(sure) != 1:
            for v in (b, a):
                if not line[v.end:].lstrip().startswith(UNSURE):
                    line = f"{line[:v.end]} {UNSURE}{line[v.end:]}"
            continue
        good = sure[0]
        bad = b if good is a else a
        if _is_solar(bad):
            line = line[:bad.start] + _solar(good.key[1], bad.text) + line[bad.end:]
        else:       # the Gregorian date is written in many ways; the solar one is enough
            close = re.match(r"\s*(?:\(\?\)\s*)?[)\uff09]", line[b.end:])
            line = (line[:a.end] + line[b.end + (close.end() if close else 0):]) if bad is b else line[:a.start] + line[b.start:b.end] + line[b.end + (close.end() if close else 0):]
    return line
