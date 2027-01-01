"""The letter's own date behind its title on one line: "Beitragsrechnung 2. Januar 2027", "Invoice dated 2027-01-02",
"02.01.2027 tarihli fatura" (2.10.1).

2.10 on the Mac: such a date was not read as the letter's date, and the next line ("Zahlung: 84,20 EUR") made it a
"payment" beside the real deadline. dates_service.letter_date_line reads it as the letter's date (after the labelled
and the standing ones), and find_dates never lists it as a day to act on. Arabic and Persian in escapes
(docs/RULES.md, R2).
"""
import re
from datetime import date
from typing import Optional, Tuple

# "dated" between the title and the date (Arabic, Persian): no label of another day; Turkish puts it before the title
_DATED_AFTER = re.compile(r"\s*(?:\u0628\u062a\u0627\u0631\u064a\u062e|\u0627\u0644\u0645\u0624\u0631\u062e[\u0629\u0647]?|"
                          r"\u0645\u0648\u0631\u062e|\u0628\u0647 \u062a\u0627\u0631\u06cc\u062e)$")
_DATED_BEFORE = re.compile(r"tarihli\s+", re.IGNORECASE)


def titled(line: str, start: int, end: int) -> bool:
    """The date at line[start:end] stands behind the letter's title, and nothing else is on the line."""
    from app.services.dates_service import _is_letter_title
    title, rest = line[:start].strip(" \t-\u2013\u2014,:|"), line[end:].strip(" \t.,;)")
    if not title:  # "02.01.2027 tarihli fatura": the date first, then the title
        behind = _DATED_BEFORE.match(rest)
        title, rest = (rest[behind.end():], "") if behind else ("", rest)
    title = _DATED_AFTER.sub("", title)
    return bool(title) and not re.search(r"\d", title) and len(title) < 60 and not rest and _is_letter_title(title)


def _line_at(text: str, at: int) -> Tuple[str, int]:
    """The line of the text that holds position at, and where it starts."""
    start = text.rfind("\n", 0, at) + 1
    stop = text.find("\n", at)
    return text[start:stop if stop >= 0 else len(text)], start


def in_head(head: str, order: str) -> Optional[Tuple[str, str]]:
    """(ISO, line) of the first date behind the letter's title in the head of the letter, or None."""
    from app.services.dates_service import DATE_PATTERNS, _parse
    for m in sorted((m for p in DATE_PATTERNS for m in p.finditer(head)), key=lambda m: m.start()):
        line, start = _line_at(head, m.start())
        d = titled(line, m.start() - start, m.end() - start) and _parse(m, order)
        if d:
            return d.isoformat(), line.strip()
    return None


def own(letter_day: Optional[date], when: date, sentence: str, m) -> bool:
    """The letter's own date behind its title, whatever the next line says ("Zahlung: 84,20 EUR")."""
    line, start = _line_at(sentence, m.start())
    return bool(letter_day and when == letter_day and titled(line, m.start() - start, m.end() - start))
