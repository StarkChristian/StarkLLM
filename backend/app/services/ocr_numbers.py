"""The numbers of a page Tesseract read: their order in a right-to-left line, and which of them were hard to read.

Measured on 20 Dec 2026 with invented letters in 27 states of damage (eval/reading-numbers). Three things went wrong:

* Order. Tesseract gives the words of an Arabic or Persian line from right to left, so a phone number in groups came out
  backwards. A printed number runs from left to right, but a word processor that does not know better prints its groups
  from right to left, so only a number that shows where it begins is turned (number_order). Columns never join, and
  turning a number changes the order of its words only.
* Digits. On such a page the letters in front of an account number are taken for digits ("EG38" for another number). An
  account number is never corrected: with two or three wrong digits a second reading or a guess can end at another number
  whose check digits are right. It stays as it was read and is named as hard to read when its check digits are wrong.
  A full stop in front of a phone number is taken for a digit too: that one is read once more (_repair_begin).
  The Arabic reading file knows no Arabic-Indic digits at all, and the Persian one knows them in the Persian shapes of
  4, 5 and 6 only: on an Arabic page they stay unsure (reading the page again at other sizes gained eleven facts of 1152
  for a second a page, so it is not done).
* A changed digit that looks normal. The confidence Tesseract gives each word is the cheapest sign of it, and the best one
  measured: below UNSURE it caught three of four wrong numbers and doubted one right number in twenty. A second reading
  of the number alone doubted three times as many right ones. The doubted numbers go with the passage ("unsure_numbers"):
  the model is told (note), and the app names them under an answer that uses them (photo_check.py).
"""
import itertools
import logging
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from app.services.document_checks import IBAN_LENGTH, iban_valid
from app.services.locale_rules import normalize_digits

logger = logging.getLogger(__name__)

# a number word below this confidence (0-100) was read unsurely
UNSURE = 80.0
MIN_DIGITS = 3             # shorter numbers (a house number, a list) are not looked at
MAX_LISTED = 30            # of one page
REREAD_LINES = 4           # numbers read once more per page, at most
WIDE_GAP = 1.5             # in heights of the words: farther apart they are columns, not groups of one number

_NATIVE = "\u0660-\u0669\u06f0-\u06f9"
_RTL_LETTER = re.compile(r"[\u0590-\u05ff\u0620-\u065f\u066e-\u06d3\u06fa-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LATIN_LETTER = re.compile(r"[^\W\d_\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LATIN_WORD = re.compile(r"[A-Za-z\u00c0-\u024f0-9]")
_MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_LABEL = re.compile(r"\W*\([A-Za-z .]+\)\W*")     # "(IBAN):" in front of a number is no part of it
_DIGIT_GROUP = re.compile(r"[(+]{0,2}\d[\d()-]*[.,:;)]?")
_N = f"[{_NATIVE}]"
_DATE = re.compile(r"(?<!\d)(?:(\d{4})[./-](\d{1,2})[./-](\d{1,2})|(\d{1,2})([./-])(\d{1,2})\5(\d{4}))(?!\d)")
# the first group of an account number, also glued to its label ("IBAN:DE89"), also with letters that a digit was taken for
# ("DEB9"), and a later group of which only such letters are left ("OOGS" for "0065")
_IBAN_START = re.compile(r"(?:.*\W)?((?:%s)[0-9OoQDIi\u0131lSsBZzGg]{2}\w*)" % "|".join(sorted(IBAN_LENGTH)))
_LETTERS_FOR_DIGITS = re.compile(r"[OoQDIi\u0131lSBZGU]{4}")
_PERSIAN_TO_ARABIC = str.maketrans("\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
                                   "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")


@dataclass
class Word:
    text: str
    conf: float
    left: Optional[int] = None  # None: the reader gave no places
    top: int = 0
    width: int = 0
    height: int = 0

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height


Line = List[Word]
Lines = List[Tuple[tuple, Line]]      # ((block, paragraph), words as Tesseract gives them)


def _digits(text: str) -> str:
    """The digits of a text as 0-9, in any script."""
    return re.sub(r"\D", "", normalize_digits(text or ""))


def lines_of(data: Dict) -> Lines:
    """The words of Tesseract's table (image_to_data) by line."""
    lines: Dict[tuple, Line] = {}
    places = "left" in data
    for i, text in enumerate(data["text"]):
        text = (text or "").strip()
        if text:
            at = [data[k][i] for k in ("left", "top", "width", "height")] if places else []
            lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(
                Word(text, float(data["conf"][i]), *at))
    return [(key[:2], words) for key, words in lines.items()]


# ---------------------------------------------------------------- order

def number_order(groups: List[str]) -> bool:
    """Whether groups of digits that stand beside each other in a right-to-left line [from the left edge] are one number
    that is read from left to right: it begins on the left with + or 0 (a phone number), or its short group is where a
    number in groups has it (first in "12 400 000", last in "0170 ... 7890 12"). Otherwise nothing says it."""
    plain = [_digits(g) for g in groups]
    if len(groups) < 2 or not all(_DIGIT_GROUP.fullmatch(normalize_digits(_MARKS.sub("", g))) for g in groups):
        return False
    first, last, sizes = plain[0], plain[-1], [len(p) for p in plain]
    if "+" in groups[0]:
        return True
    if len(groups) > 3 and set(sizes[:-1]) == {4} and sizes[-1] < 4:
        return True
    if set(sizes[1:]) == {3} and (sizes[0] < 3 or last == "000") and not first.startswith("0"):
        return True
    if not 7 <= sum(sizes) <= 15 or not first.strip("0") or not first.startswith("0"):
        return False
    return not last.startswith("0") or sizes[0] < sizes[-1]


def _gap(a: Word, b: Word) -> bool:
    """Whether two words stand as far apart as columns do."""
    a, b = sorted((a, b), key=lambda w: w.left)
    return b.left - a.right > WIDE_GAP * max(a.height, b.height, 12)


def _is_group(word: Word) -> bool:
    plain = normalize_digits(_MARKS.sub("", word.text))
    return bool(_DIGIT_GROUP.fullmatch(plain)) and not _DATE.search(plain)


def _turn(line: Line, part: Line) -> None:
    """Puts these words of a line from left to right, in the places they have in it."""
    at = [i for i, w in enumerate(line) if any(w is p for p in part)]
    for i, word in zip(at, sorted(part, key=lambda w: w.left)):
        line[i] = word


def _ordered(words: Line) -> Line:
    out, run, done = [], [], set()     # done: words that stand beside a Latin name and are in order

    def close():
        seen = sorted(run, key=lambda w: w.left)
        money = len(seen) == 2 and sum(w.text.isalpha() for w in seen) == 1 and any(c.isdigit() for w in seen for c in w.text)
        if len(seen) > 1 and _LATIN_LETTER.search(seen[0].text) and not money:
            done.update(map(id, seen))
            run[:] = seen
        else:     # an account number behind another number ("500 DE89 ..."): only its own groups
            for _, part in _accounts(seen):
                _turn(run, part)
                done.update(map(id, part))
        out.extend(run)
        run.clear()
    for i, word in enumerate(words):
        if not _LATIN_WORD.search(word.text) or _RTL_LETTER.search(word.text):
            close()
            out.append(word)
        elif _LABEL.fullmatch(word.text) and i + 1 < len(words) and not _gap(word, words[i + 1]):
            close()     # the label of what follows stays in front of it
            out.append(word)
        else:
            run.append(word)
    close()
    groups = []
    for word in out + [None]:
        if groups and (word is None or id(word) in done or not _is_group(word) or _gap(groups[-1], word)):
            if number_order([w.text for w in sorted(groups, key=lambda w: w.left)]):
                _turn(out, groups)
            groups = []
        if word is not None and id(word) not in done and _is_group(word):
            groups.append(word)
    return out


def _letters(words: Line) -> List[str]:
    return sorted(c for w in words for c in w.text if not c.isspace())


def _reading_order(words: Line) -> Tuple[Line, bool]:
    """The words as they are read, and whether that worked: an order that loses or adds a letter is not taken."""
    if any(w.left is None for w in words) or not any(_RTL_LETTER.search(w.text) for w in words):
        return list(words), True
    out = _ordered(words)
    return (out, True) if _letters(out) == _letters(words) else (list(words), False)


def in_reading_order(words: Line) -> Line:
    """The words of a line as they are read. Tesseract gives the words of an Arabic or Persian line from
    right to left, also the Latin ones in it, so an account number in groups came out backwards ("3 8900 4567 ... IR58" for
    "IR58 ... 4567 8900 3"): in all 28 drawn pages of the test of 20 Dec 2026. Words that begin with a Latin one are read
    from left to right there, and groups of digits beside each other that say where their number begins (number_order);
    columns and an amount with its currency stay as they are. Only the order changes, never a word."""
    return _reading_order(words)[0]


def text_of(lines: Lines) -> str:
    parts, last = [], None
    for paragraph, words in lines:
        if last is not None and paragraph != last:
            parts.append("")
        parts.append(" ".join(w.text for w in in_reading_order(words)))
        last = paragraph
    return "\n".join(parts).strip()


# ---------------------------------------------------------------- account numbers

def _number_runs(words: Line) -> List[Line]:
    """Words of a line that hold a digit and stand beside each other, each run from the left edge."""
    runs, run = [], []
    for word in sorted(words, key=lambda w: w.left):
        # the bank code of a British or Dutch account number ("GB29 NWBK 6016") is letters only
        start = bool(run) and _IBAN_START.fullmatch(_bare(run[0].text))
        inside = bool(_digits(word.text) or _IBAN_START.fullmatch(_bare(word.text)) or start and (
            _LETTERS_FOR_DIGITS.fullmatch(word.text) or len(run) == 1 and re.fullmatch(r"[A-Z]{4}", word.text)))
        if not inside or (run and _gap(run[-1], word)):
            runs.append(run)
            run = []
        if inside:
            run.append(word)
    return [r for r in runs + [run] if r]


def _accounts(run: Line) -> List[Tuple[bool, Line]]:
    """The IBANs among words that stand beside each other: (its check digits are right, its words). What stands beside
    one is not part of it."""
    found, i = [], 0
    while i < len(run):
        start = _IBAN_START.fullmatch(_bare(run[i].text))
        code, sizes, right = "", [], False
        for word in run[i:] if start else ():
            code += re.sub(r"\W", "", word.text) if code else start.group(1)
            sizes.append(len(code))
            right = iban_valid(code)
            if right or len(code) > IBAN_LENGTH[code[:2]] + 4:
                break
        if not right and sizes:     # check digits are wrong: as many groups as come nearest to its country's length
            length = IBAN_LENGTH[code[:2]]
            best = min(sizes, key=lambda size: abs(size - length))
            sizes = sizes[:sizes.index(best) + 1] if best > 0.6 * length else []
        if sizes:
            found.append((right, run[i:i + len(sizes)]))
        i += len(sizes) or 1
    return found


def _unknown_account(run: Line, label: bool) -> bool:
    """Groups of an account number whose first one, the country, was not read as such: at least three of four digits, and
    something a list of amounts or years does not have."""
    texts = [t for w in run for t in re.split("[:\u00b0*]", _bare(w.text)) if t]      # "0068:2018"
    if sum(len(_digits(t)) == 4 for t in texts) < 3 or any(len(t) > 8 for t in texts):
        return False
    if label or any(_two_kinds_of_digits(t) for t in texts) or (len(texts[0]) == 4 and _LATIN_LETTER.search(texts[0])):
        return True
    zero = any(len(_digits(t)) == 4 and _digits(t)[0] == "0" for t in texts[1:])
    # a card has 16 to 19 digits, and no last group of one or two
    return zero and (len(_digits(texts[0])) != 4 or len(_digits(texts[-1])) < 3 or len(_digits("".join(texts))) > 19)


def _repair_begin(lines: Lines, reread: Callable) -> None:
    """A phone number at the end of a right-to-left sentence has the full stop in front of its first group, which is then
    read as a digit (".02" as "102"). When that group was read unsurely, the number is read once more alone; its begin is
    taken when all the other groups are the same and it begins as a phone number does. It is still named as hard to read."""
    left = REREAD_LINES
    for _, words in lines:
        if not left or any(w.left is None for w in words) or not any(_RTL_LETTER.search(w.text) for w in words):
            continue
        for run in _number_runs(words):
            first = run[0]
            if len(run) < 2 or first.conf >= UNSURE or not left or number_order([w.text for w in run]) or not all(
                    map(_is_group, run)):
                continue
            left -= 1
            high = max(w.height for w in run)
            box = (first.left - high, min(w.top for w in run), run[-1].right + high, max(w.bottom for w in run))
            seen = reread(box, ["fas"] if re.search(_N, first.text) else ["eng"], 1.0)
            again = [w for _, line in seen for w in sorted(line, key=lambda w: w.left) if _digits(w.text)]
            if [_digits(w.text) for w in again[1:]] == [_digits(w.text) for w in run[1:]] and _digits(
                    again[0].text) == _digits(first.text)[1:] and number_order([_bare(w.text) for w in again]):
                first.text = _bare(again[0].text)


# ---------------------------------------------------------------- unsure numbers

def _bare(text: str) -> str:
    return _MARKS.sub("", text).strip("():;,. \u060c\u061b\u00ab\u00bb\"'")


def arabic_page(text: str) -> bool:
    """Arabic, not Persian: many words begin with the article, which Persian has in a few borrowed names only."""
    words = re.findall(r"[\u0620-\u06d3]{3,}", text or "")
    return len(words) >= 5 and sum(w.startswith("\u0627\u0644") for w in words) >= 0.15 * len(words)


def _impossible_date(text: str) -> bool:
    m = _DATE.search(normalize_digits(text))
    if not m:
        return False
    a, b = (int(m.group(2)), int(m.group(3))) if m.group(1) else (int(m.group(4)), int(m.group(6)))
    return not (1 <= a <= 31 and 1 <= b <= 31 and min(a, b) <= 12)


def _two_kinds_of_digits(text: str) -> bool:
    return sum(bool(re.search(kind, text)) for kind in ("[0-9]", "[\u0660-\u0669]", "[\u06f0-\u06f9]")) > 1


def unsure_numbers(lines: Lines, arabic: bool = False) -> List[str]:
    """The numbers of the page that were hard to read, as they stand in its text. arabic: an Arabic page, whose
    Arabic-Indic digits no installed file reads reliably (4, 5 and 6): all of them count."""
    out = []

    def doubted(word: Word, least: int = MIN_DIGITS) -> bool:
        return len(_digits(word.text)) >= least and (
            word.conf < UNSURE or _two_kinds_of_digits(word.text) or _impossible_date(word.text)
            or (arabic and bool(re.search(_N, word.text))))
    for _, words in lines:
        read, kept = _reading_order(words)
        if not kept or any(w.left is None for w in words):
            out += [_bare(w.text) for w in words if len(_digits(w.text)) >= MIN_DIGITS and (not kept or doubted(w))]
            continue
        label = any("IBAN" in w.text.upper() for w in words)
        for run in _number_runs(words):
            # printed from right to left by a program that does not know better: its first group is the last one seen
            accounts = [a for a in _accounts(run[::-1]) if a[0]] or _accounts(run)
            of = {id(w): n for n, (_, part) in enumerate(accounts) for w in part}
            for n, part in itertools.groupby(run, key=lambda w: of.get(id(w))):
                if n is None:
                    out += _doubted_of(list(part), read, doubted, label and not accounts)
                elif not accounts[n][0]:
                    out += _as_read(read, accounts[n][1])
    return list(dict.fromkeys(n for n in out if n))[:MAX_LISTED]


def _doubted_of(run: Line, read: Line, doubted: Callable, label: bool) -> List[str]:
    """The doubted numbers among words that stand beside each other, without an account number between them."""
    if _unknown_account(run, label):
        return _as_read(read, run)
    out = []
    for groups, part in itertools.groupby(run, key=_is_group):
        part = list(part)
        plain = [_digits(w.text) for w in part]
        whole = "".join(plain)
        # a phone number, an amount or a card in groups is named whole, of a list of numbers only the doubted ones
        one = groups and (len(part) == 2 or set(map(len, plain[1:])) == {3} or [len(p) for p in plain] == [4] * 4
                          or ("+" in part[0].text or whole[0] == "0") and 7 <= len(whole) <= 15)
        if len(part) > 1 and one:
            if len(whole) >= MIN_DIGITS and any(doubted(w, 1) for w in part):
                out += _as_read(read, part)
        else:
            out += [_bare(w.text) for w in part if doubted(w)]
    return out


def _as_read(read: Line, part: Line) -> List[str]:
    """The words of a number as they stand in the text of their line; words that another one parts there stand alone."""
    out = []
    for inside, words in itertools.groupby(read, key=lambda w: any(w is p for p in part)):
        text = _bare(" ".join(w.text for w in words)) if inside else ""
        if len(_digits(text)) >= MIN_DIGITS:
            out.append(text)
    return out


def check(lines: Lines, reread: Optional[Callable] = None) -> List[str]:
    """Says which numbers of a page were hard to read, and repairs the begin of a phone number in place. reread(box,
    languages, scale) -> lines: reads a part of the page once more. It never stops the reading of the page."""
    if reread:
        try:
            _repair_begin(lines, reread)
        except Exception as e:
            logger.warning(f"OCR: the numbers of a page were not read once more ({e})")
    arabic = arabic_page(" ".join(w.text for _, words in lines for w in words))
    if arabic:     # the Persian file writes Persian digits; the letter has Arabic-Indic ones
        for _, words in lines:
            for word in words:
                word.text = word.text.translate(_PERSIAN_TO_ARABIC)
    return unsure_numbers(lines, arabic)


# ---------------------------------------------------------------- with the passages

KEY = "unsure_numbers"


def meta(unsure: Optional[List[str]], passage: str) -> Dict[str, str]:
    """The metadata of a passage: the unsure numbers that stand in it, not those that are a part of another number."""
    flat = _MARKS.sub("", " ".join((passage or "").split()))
    inside = [n for n in unsure or [] if re.search(rf"(?<!\w)(?<!\d[^\w\s]){re.escape(n)}(?!\w)(?![^\w\s]\d)", flat)]
    return {KEY: " | ".join(inside)} if inside else {}


def of_meta(metadata: Optional[Dict]) -> List[str]:
    return [n for n in str((metadata or {}).get(KEY) or "").split(" | ") if n]


def note(metadata: Optional[Dict]) -> str:
    """In front of such a passage in the chat's prompt; "" when every number was read surely."""
    numbers = of_meta(metadata)
    if not numbers:
        return ""
    return ("(HARD TO READ on the scan or photo, a digit may be wrong: " + "; ".join(numbers) + ". If your answer gives one of "
            "these numbers, say in the answer that it was hard to read and has to be compared with the original.)\n")
