"""Rows of a table that are named by a key printed in its header.

Some forms list one person per block of rows and mark the rows only with a letter: the header says once what each
letter means ("a) Familienname", "c) Vorname/n") and a title printed sideways at the left names the block ("2.
Haushaltsmitglied"). A box on such a row is labelled with the meaning of its letter and the block's title:
"2. Haushaltsmitglied: Vorname/n (Rufnamen)". The title matters: it tells whose box this is.
"""
import re
from typing import List, Optional, Tuple

Box = Tuple[float, float, float, float]
Line = Tuple[str, Box]

_MARKER = re.compile(r"^\W*([A-Za-z]|\d{1,2})[.)]\W*$")    # "c)", "3."
_SAME_X = 3.0         # the letters of one table stand in one column
_TITLE_LEFT = 40.0    # a block's title stands this close left of the row letters
_WORDS = re.compile(r"[^\W\d_]{3,}")
_STARTS = re.compile(r"^\s*([A-Za-z]|\d{1,2})[.)](\s|$)")   # a line that starts the next entry
_NEXT_TO = 15.0       # the words of an entry stand this close right of its letter
MAX_MORE = 3          # lines that carry an entry on


def _entry(letter: str, line: Line, lines: List[Line]) -> Optional[Tuple[str, Box]]:
    """The words of one entry of the key and where they stand: "c) Vorname/n" on one line, or the letter alone with
    its words just right of it on the same row."""
    text, (left, b, r, t) = line
    m = re.match(r"^\s*" + re.escape(letter) + r"[.)]\s*(.*)$", text)
    if not m:
        return None
    if m.group(1).strip():
        width = (r - left) / max(len(text), 1)
        return m.group(1).strip(), (left + width * (len(text) - len(m.group(1))), b, r, t)
    right = [(l2 - r, t2_text, (l2, b2, r2, t2)) for t2_text, (l2, b2, r2, t2) in lines
             if 0 <= l2 - r <= _NEXT_TO and min(t, t2) - max(b, b2) > 0.5 * (t - b)]
    return (min(right)[1], min(right)[2]) if right else None


def _more(start: Box, lines: List[Line]) -> str:
    """The lines that carry an entry of the key on below it, indented as its words, up to the next entry."""
    words, (left, b, _r, _t) = [], start
    for _ in range(MAX_MORE):
        below = [(b - t2, text, (l2, b2, r2, t2)) for text, (l2, b2, r2, t2) in lines
                 if abs(l2 - left) <= _SAME_X and -_SAME_X <= b - t2 <= _SAME_X]
        if not below or _STARTS.match(min(below)[1]):
            break
        words.append(min(below)[1])
        b = min(below)[2][1]
    return " ".join(words)


def _key(letter: str, rect: Box, marker: Box, lines: List[Line]) -> str:
    """The meaning of `letter` from the header: an entry of the key above the box that stands over the box (a key
    over another column belongs to that column)."""
    x0, _y0, x1, y1 = rect
    found = []
    for line in lines:
        text, (left, b, r, t) = line
        if b < y1 - 1 or (left, b, r, t) == marker:
            continue
        entry = _entry(letter, line, lines)
        if not entry or not _WORDS.search(entry[0]):
            continue
        right = max(r, entry[1][2])
        if min(right, x1) - max(left, x0) >= 0.5 * max(min(right - left, x1 - x0), 1.0):
            more = _more(entry[1], lines)
            found.append(f"{entry[0]} {more}".strip())
    return found[0] if len(found) == 1 else ""


def _title(marker: Box, lines: List[Line], first: str) -> str:
    """The title of the block of rows the marker belongs to: the lines printed sideways left of the row letters,
    between the block's first letter and the first letter of the next block."""
    left, _b, _r, top = marker
    starts = sorted((t for text, (x0, _b2, _r2, t) in lines
                     if abs(x0 - left) <= _SAME_X and _MARKER.match(text) and _MARKER.match(text).group(1) == first),
                    reverse=True)
    above = [t for t in starts if t >= top - 1]
    below = [t for t in starts if t < top - 1]
    upper = min(above) + 1 if above else float("inf")
    lower = max(below) if below else float("-inf")
    titles = [(x0, text) for text, (x0, b, r, t) in lines
              if (t - b) > 2 * (r - x0) and r <= left + 1 and left - r <= _TITLE_LEFT
              and min(t, upper) - max(b, lower) > 0.5 * (t - b) and _WORDS.search(text)]
    return " ".join(text for _l, text in sorted(titles))


def label(rect: Box, marker_text: str, marker: Box, lines: List[Line]) -> Optional[str]:
    """The label of a box whose row is marked only by a letter, from the table's key; None when there is no key."""
    m = _MARKER.match(marker_text)
    if not m:
        return None
    letter = m.group(1)
    meaning = _key(letter, rect, marker, lines)
    if not meaning:
        return None
    first = "a" if letter.isalpha() and letter.islower() else ("A" if letter.isalpha() else "1")
    title = _title(marker, lines, first)
    return f"{title}: {meaning}" if title else meaning
