"""One day written in two calendars, "29 Azar 1405 (20 December 2026)": when the two are not the same day, one is wrong, and
the program can say so without a model (summary_check.py).

Read in a recorded Persian chat (qwen3.8:27b): an answer wrote today's date as "20 Dey 1405 (20 December 2026)", and three
summaries carried the wrong half on. mend() asks which half something else confirms: the user, a document, the day of the
chat itself, or the same pair written rightly elsewhere. A wrong Gregorian half beside a known Persian date goes. A wrong
Persian half beside a known Gregorian date is worked out by the calendar of the app: marked "(?)" only, it was still
printed on an invoice as the day of issue (MSI, 20 December 2026, the third summary in a row). With nothing to go by,
both halves are marked.

Only a date with a Persian month name beside a Gregorian one counts. The lunar Hijri year is written 14xx too, and its
months begin a day earlier or later from country to country, so "13 Rajab 1448 (21 December 2026)" is no mistake; and
"5/9/1405" may be either calendar. Such lines stay as they are."""
import re
from datetime import date
from typing import List

from app.services import chat_values as cv
from app.services.locale_rules import gregorian_to_jalali, jalali_month_number, normalize_digits

UNSURE = "(?)"
# between the two halves: the end of bold text, a bracket or "=", perhaps the Persian or Arabic "equal to", a weekday
_BETWEEN = re.compile(r"(\**)\s*(?:\(\?\)\s*)?[(=\uff08]\s*=?\s*(?:\u0645\u0639\u0627\u062f\u0644|\u0628\u0631\u0627\u0628\u0631 \u0628\u0627|\u0627\u0644\u0645\u0648\u0627\u0641\u0642)?\s*(?:[^\W\d_]+[,\u060c]\s*)?")
_SOLAR_YEAR, _GREGORIAN_YEAR = re.compile(r"(?<!\d)1[34]\d\d(?!\d)"), re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_NAME = re.compile(r"[^\W\d_]+")
_LATIN_MONTHS = "Farvardin Ordibehesht Khordad Tir Mordad Shahrivar Mehr Aban Azar Dey Bahman Esfand".split()


def _is_solar(v) -> bool:
    """Surely a Persian date: the year and the name of a Persian month."""
    return bool(_SOLAR_YEAR.search(normalize_digits(v.text))) and any(jalali_month_number(w) for w in _NAME.findall(v.text))


def _is_gregorian(v) -> bool:
    return bool(_GREGORIAN_YEAR.search(normalize_digits(v.text)))


def pairs(text: str) -> list:
    """(the first half, the second half) of every day written in both calendars, as chat_values.Value."""
    days = [v for v in cv.values(text) if v.kind == "date" and v.key[0] == "day"]
    return [(a, b) for a, b in zip(days, days[1:]) if _BETWEEN.fullmatch(text[a.end:b.start])
            and (_is_solar(a) and _is_gregorian(b) or _is_gregorian(a) and _is_solar(b))]


def solar(day: date, written: str) -> str:
    """The day as a Persian date, in the figures and the script of the one that is written there ("20 Dey 1405")."""
    from app.services.date_facts import PERSIAN_MONTHS
    year, month, number = gregorian_to_jalali(day)
    latin = any(c.isascii() and c.isalpha() for c in written)
    zero = next((ord(c) - int(c) for c in written if c.isdecimal()), ord("0"))
    figures = str.maketrans({str(i): chr(zero + i) for i in range(10)})
    return f"{number} {(_LATIN_MONTHS if latin else PERSIAN_MONTHS)[month - 1]} {year}".translate(figures)


def mend(line: str, known: List[date], texts: List[str] = (), answer: bool = False, worked=()) -> str:
    """The line without a Gregorian half that is another day than the known Persian date beside it, and with the right
    Persian half beside a known Gregorian date, also in an answer: the Gregorian date stays as it is (Mac, 2.9.0-beta.1:
    "15 January 2027 (15 Bahman 1405)" for a payment deadline of an invoice, the last day 20 days late). In every other
    case the halves that nothing confirms are marked "(?)"; in an answer (user_dates.py) that is not done. known: days
    something else than an answer gave (the user, a document, the day of a message); texts: the messages, where the same
    day may stand in a right pair; worked: days the program worked out for this turn (DATE FACTS), taken when known
    decides nothing; in an answer they only ever put a Persian half right."""
    for a, b in reversed(pairs(line)):
        if a.key == b.key:
            continue
        sure = [v for v in (a, b) if v.key[1] in known]
        if len(sure) != 1:
            right = {x.key[1] for t in texts for x, y in pairs(t) if x.key == y.key}
            sure = [v for v in (a, b) if v.key[1] in right | set(worked)]
            if answer and sure and _is_solar(sure[0]):  # in an answer the Gregorian date is never taken away by these
                sure = []
        if len(sure) == 1 and not _is_solar(sure[0]):
            wrong = b if sure[0] is a else a
            rest = re.sub(r"^\s*\(\?\)", "", line[wrong.end:])
            line = line[:wrong.start] + solar(sure[0].key[1], wrong.text) + rest
            continue
        if len(sure) != 1 or not _is_solar(sure[0]):
            for v in () if answer else [x for x in (b, a) if len(sure) != 1 or x is not sure[0]]:
                if not line[v.end:].lstrip().startswith(UNSURE):
                    line = f"{line[:v.end]} {UNSURE}{line[v.end:]}"
            continue
        close = re.match(r"\s*(?:\(\?\)\s*)?[)\uff09]", line[b.end:])
        rest, bold = line[b.end + (close.end() if close else 0):], _BETWEEN.match(line[a.end:b.start]).group(1)
        line = (line[:a.end] if sure[0] is a else line[:a.start] + line[b.start:b.end]) + bold + rest
    return line
