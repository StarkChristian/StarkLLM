"""The question of a box to tick whose label is only an answer.

Many forms put "[ ] Ja  [ ] Nein" after a question, and their help text or printed label says only "Ja" or "Nein".
Shown alone, such a label does not say what is asked. The question is the nearest line before the boxes on their row,
else the nearest one above them: "Haben Sie einen Zweitwohnsitz?: Ja".
"""
import re
from typing import List, Optional, Set, Tuple

Box = Tuple[float, float, float, float]
Line = Tuple[str, Box]

# yes and no in the app's languages and in Czech, which some German forms print next to German (lower case, without
# the punctuation around them)
ANSWERS = {
    "ja", "nein", "yes", "no", "oui", "non", "s\u00ed", "si", "s\u00ec", "evet", "hay\u0131r", "sim", "n\u00e3o",
    "\u306f\u3044", "\u3044\u3044\u3048", "\u662f", "\u5426", "\u0628\u0644\u0647", "\u062e\u06cc\u0631",
    "\u0646\u0639\u0645", "\u0644\u0627", "ano", "ne",
}
_WORD = re.compile(r"[^\W\d_]{4,}")
ROWS_ABOVE = 3.0      # a question above the boxes counts up to this many box heights away
MAX_LINES = 4         # lines of one question
_SAME_LEFT = 14.0     # the lines of one question start about here (the first may carry its number further left)
_ENDS = ("?", ":")
_UNITS = {"euro", "eur", "betrag"}
_BULLET = re.compile(r"^\s*(\u2022|\u00b7|-|\u2013|[a-z]\)|\d{1,2}[.)])\s")   # a line that starts one item of a list
_NUMBER = re.compile(r"^[\d.*\s]+$")   # the number of a question before its first word ("5", "16 *")


def is_answer(text: str) -> bool:
    return (text or "").strip(" \t.:,;()[]").lower() in ANSWERS


def question(rect: Box, lines: List[Line], right_to_left: bool = False, taken: Set[str] = frozenset()) -> Optional[str]:
    """The question before a box to tick, or None. taken: the printed labels of the boxes to write in; such a line
    above names that box ("Name, Vorname" over a table row), not the question."""
    x0, y0, x1, y1 = rect
    height = max(y1 - y0, 8.0)
    middle = (y0 + y1) / 2
    row, above = [], []
    for text, (left, b, r, t) in lines:
        if _not_a_question(text):
            continue
        before = (left >= x1 - 2) if right_to_left else (r <= x0 + 2)
        gap = (left - x1) if right_to_left else (x0 - r)
        if abs((b + t) / 2 - middle) <= 0.6 * max(height, t - b):
            if before:
                row.append((gap, text))
        elif y1 - 1 <= b <= y1 + ROWS_ABOVE * height and text not in taken:
            above.append((b - y1, text))
    # on the row, then above: the nearest line that asks something ("?"), else the nearest
    for texts in (_texts(row, lines), _texts(above, lines)):
        asking = [text for text in texts if "?" in text] or texts
        if asking:
            return asking[0]
    return None


def _texts(group, lines: List[Line]) -> List[str]:
    return [_whole(next(item for item in lines if item[0] == text), lines) for _gap, text in sorted(group)]


def _not_a_question(text: str) -> bool:
    words = text.strip().split()
    return (is_answer(text) or not _WORD.search(text) or not words or is_answer(words[0].strip(","))
            or text.strip(" .:").lower() in _UNITS)


def _next(line: Line, lines: List[Line], up: bool) -> Optional[Line]:
    """The line of the same question just above (or below) the given one."""
    _text, (left, b, _r, t) = line
    height = max(t - b, 4.0)
    near = []
    for other in lines:
        _o_text, (o_left, o_b, _o_r, o_t) = other
        gap = (o_b - t) if up else (b - o_t)
        if -0.4 * height <= gap <= 0.9 * height and abs(o_left - left) <= _SAME_LEFT and other != line:
            near.append((gap, other))
    return min(near, key=lambda n: n[0])[1] if near else None


def _row(line: Line, lines: List[Line]) -> Line:
    """The whole row of words that `line` stands in, as a line that starts where its first word starts. Text set
    justified comes from the page as one line per word ("Hat" / "das" / ... / "bezogen?"); its box stays that of the
    first word, so that the rows of one question still line up at their left edge."""
    _text, (_l, b, _r, t) = line
    height = max(t - b, 4.0)
    same = sorted((other for other in lines if abs((other[1][1] + other[1][3]) / 2 - (b + t) / 2) <= 0.3 * height
                   and not is_answer(other[0])), key=lambda other: other[1][0])
    if line not in same:
        return line
    def close(a: Line, b: Line) -> bool:   # b just after a; the same text again is the next column of a table
        return -1.0 <= b[1][0] - a[1][2] <= 0.8 * height and a[0].strip() != b[0].strip()
    at = same.index(line)
    first, last = at, at
    while first > 0 and close(same[first - 1], same[first]):
        first -= 1
    while last + 1 < len(same) and close(same[last], same[last + 1]):
        last += 1
    while first < at and _NUMBER.match(same[first][0].strip()):
        first += 1
    if first == last:
        return same[first]
    return " ".join(word.strip() for word, _box in same[first:last + 1]), same[first][1]


def _whole(line: Line, lines: List[Line]) -> str:
    """A question printed over several lines, from its first line to the one that ends it."""
    parts = [_row(line, lines)]
    while len(parts) < MAX_LINES and not _BULLET.match(parts[0][0]):
        up = _next(parts[0], lines, up=True)
        up = up and _row(up, lines)
        if not up or up[0].rstrip().endswith(_ENDS) or _not_a_question(up[0]) or up in parts:
            break
        parts.insert(0, up)
    while len(parts) < MAX_LINES and not parts[-1][0].rstrip().endswith(_ENDS):
        down = _next(parts[-1], lines, up=False)
        down = down and _row(down, lines)
        if not down or _not_a_question(down[0]) or down in parts or _BULLET.match(down[0]):
            break
        parts.append(down)
    out = ""
    for text, _box in parts:
        text = text.strip()
        if out.endswith(("-", "­")) and text[:1].islower():   # a word broken at the end of a line: "Kranken-" / "geld"
            out = out[:-1] + text
        else:
            out = f"{out} {text}".strip()
    return out
