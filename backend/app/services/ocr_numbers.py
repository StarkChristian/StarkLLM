"""The numbers of a page Tesseract read: which of them were hard to read, or may stand in the wrong order.

The text is never changed by guessing. Measured on 20 Dec 2026 with invented letters in 27 states of damage
(eval/reading-numbers); two reviews showed that rules which turn or mend a number by its looks also spoil right amounts and
references. So a number is marked instead, and the person compares it with the original:

* Order. Tesseract gives the words of an Arabic or Persian line from right to left, so a phone number in groups comes out
  backwards when it was printed from left to right, and right when a program printed its groups from right to left. The
  page does not say which. One thing proves an order: the check digits of an account number. When the groups of an IBAN
  give a right one from one side only, they are put in that order (in_reading_order); nothing else is moved.
* Digits. The confidence Tesseract gives each word is the cheapest sign of a wrong one, and the best one measured (below
  UNSURE). Two kinds of digits in one number, a month 36 and wrong check digits are signs too. The Arabic reading file
  knows no Arabic-Indic digits and the Persian one takes 4, 5 and 6 for others: on an Arabic page they are all unsure.

The doubted numbers go with the passage ("unsure_numbers"): the model is told (note), and the app names them under an
answer that uses them (photo_check.py).
"""
import itertools
import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.services.document_checks import IBAN_LENGTH, iban_valid
from app.services.locale_rules import normalize_digits

logger = logging.getLogger(__name__)

# a number word below this confidence (0-100) was read unsurely
UNSURE = 80.0
MIN_DIGITS = 3             # shorter numbers (a house number, a list) are not looked at
MANY_NUMBERS = 30          # more doubted numbers on one page: the page itself is named too (MANY)
WIDE_GAP = 1.5             # in heights of the words: farther apart they are columns, not groups of one number

_RTL_LETTER = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LATIN_LETTER = re.compile(r"[^\W\d_\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LATIN_WORD = re.compile(r"[A-Za-z\u00c0-\u024f0-9]")
_NATIVE_DIGIT = re.compile("[\u0660-\u0669\u06f0-\u06f9]")
_MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_GROUP = re.compile(r"[(+./-]{0,2}\d[\d()-]*[.,:;)/-]?")
_BETWEEN_GROUPS = re.compile("[-/\u2010-\u2013]")      # "0912 - 345 - 6789"
_DATE = re.compile(r"(?<!\d)(?:(\d{4})[./-](\d{1,2})[./-](\d{1,2})|(\d{1,2})([./-])(\d{1,2})\5(\d{4}))(?!\d)")
# the first group of an account number, also glued to its label ("IBAN:DE89"), also with letters that a digit was taken for
# ("DEB9"); the bank code in the second one ("GB29 NWBK"), and a later one of which only such letters are left ("OOGS")
_IBAN_START = re.compile(r"(?:.*\W)?((?:%s)[0-9OoQDIi\u0131lSsBZzGg]{2}\w*)" % "|".join(sorted(IBAN_LENGTH)))
_BANK_CODE = re.compile(r"[A-Za-z]{4}")
_LETTERS_FOR_DIGITS = re.compile(r"[OoQDIi\u0131lSBZGU]{4}")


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


def _digits(text: str) -> str:
    """The digits of a text as 0-9, in any script."""
    return re.sub(r"\D", "", normalize_digits(text or ""))


def _bare(text: str) -> str:
    return _MARKS.sub("", text).strip("():;,. \u060c\u061b\u00ab\u00bb\"'")


# ---------------------------------------------------------------- numbers that stand beside each other

def _runs(words: Line) -> List[Line]:
    """Words of a line that belong to numbers and stand beside each other, each run from the left edge."""
    seen = words if any(w.left is None for w in words) else sorted(words, key=lambda w: w.left)
    starts = [bool(_IBAN_START.fullmatch(_bare(w.text))) for w in seen]
    runs, run = [], []
    for i, word in enumerate(seen):
        inside = bool(starts[i] or _digits(word.text) or _BETWEEN_GROUPS.fullmatch(word.text)
                      or (_BANK_CODE.fullmatch(word.text) and any(starts[max(0, i - 1):i + 2]))
                      or (_LETTERS_FOR_DIGITS.fullmatch(word.text) and any(starts[i - len(run):i])))
        if run and (not inside or (word.left is not None and word.left - run[-1].right > WIDE_GAP * max(word.height, run[-1].height, 12))):
            runs.append(run)
            run = []
        if inside:
            run.append(word)
    return runs + [run] if run else runs


def _account_at(words: Line, right: bool) -> Line:
    """The words of the IBAN that begins with the first of these. right: only with right check digits; otherwise as many
    groups as come nearest to the length of its country."""
    start = _IBAN_START.fullmatch(normalize_digits(_bare(words[0].text)))
    code, sizes = "", []
    for word in words if start else ():
        code += re.sub(r"\W", "", normalize_digits(word.text)) if code else start.group(1)
        sizes.append(len(code))
        if right and iban_valid(code):
            return words[:len(sizes)]
        if len(code) > IBAN_LENGTH[code[:2]] + 4:
            break
    if right or not sizes:
        return []
    length = IBAN_LENGTH[code[:2]]
    best = min(sizes, key=lambda size: abs(size - length))
    return words[:sizes.index(best) + 1] if best > 0.6 * length else []


def _off(part: Line) -> int:
    """How far the words of an IBAN are from the length of its country."""
    code = re.sub(r"\W", "", _IBAN_START.fullmatch(normalize_digits(_bare(part[0].text))).group(1) + "".join(w.text for w in part[1:]))
    return abs(len(code) - IBAN_LENGTH[code[:2]])


def _accounts(run: Line, right: bool) -> List[Line]:
    """The IBANs of a run, read from its left or its right edge. Two right ones that share a word prove nothing: none of
    them; of two wrong ones the one whose length comes nearer."""
    found = {}
    for way in (run, run[::-1]):
        i = 0
        while i < len(way):
            part = _account_at(way[i:], right)
            if part:
                found[tuple(map(id, part))] = part
            i += len(part) or 1
    if right:
        return [part for ids, part in found.items() if not any(set(ids) & set(other) for other in found if other != ids)]
    out, taken = [], set()
    for ids, part in sorted(found.items(), key=lambda f: _off(f[1])):
        if not taken.intersection(ids):
            out.append(part)
            taken.update(ids)
    return out


# ---------------------------------------------------------------- order

def _line_order(words: Line) -> Line:
    """The words of a line as they are read. Tesseract gives the words of an Arabic or Persian line from right to left, also
    the Latin ones in it. Words that begin with a Latin one are read from left to right there; groups of digits alone
    are not, and an amount with its currency stays as it is."""
    if any(w.left is None for w in words) or not any(_RTL_LETTER.search(w.text) for w in words):
        return list(words)
    out, run = [], []

    def close():
        seen = sorted(run, key=lambda w: w.left)
        money = len(seen) == 2 and sum(w.text.isalpha() for w in seen) == 1 and any(c.isdigit() for w in seen for c in w.text)
        out.extend(seen if len(seen) > 1 and _LATIN_LETTER.search(seen[0].text) and not money else run)
        run.clear()
    for word in words:
        if _LATIN_WORD.search(word.text) and not _RTL_LETTER.search(word.text):
            run.append(word)
        else:
            close()
            out.append(word)
    close()
    return out


def _in_fours(part: Line) -> bool:
    """Groups as an account number has them; a date or an amount among them is right by chance only."""
    groups = [normalize_digits(_bare(w.text)) for w in part]
    return all(re.fullmatch("[A-Za-z0-9]{4}", g) for g in groups[1:-1]) and bool(re.fullmatch("[A-Za-z0-9]{1,4}", groups[-1]))


def _place(part: Line, read: Line) -> Optional[int]:
    """Where these words stand together in a line, in any order; None: others stand between them."""
    ids = {id(w) for w in part}
    at = [i for i, w in enumerate(read) if id(w) in ids]
    return at[0] if at[-1] - at[0] == len(at) - 1 else None


def in_reading_order(words: Line) -> Line:
    """The words of a line as they are read, and the groups of an account number in the one order its check digits prove."""
    read = _line_order(words)
    try:
        for run in _runs(words):
            for part in _accounts(run, right=True):
                at = _place(part, read)
                if at is not None and _in_fours(part):
                    read[at:at + len(part)] = part
    except Exception as e:
        logger.warning(f"OCR: the account numbers of a line were not looked at ({e})")
        return _line_order(words)
    return read


def text_of(lines: Lines) -> str:
    parts, last = [], None
    for paragraph, words in lines:
        if last is not None and paragraph != last:
            parts.append("")
        parts.append(" ".join(w.text for w in in_reading_order(words)))
        last = paragraph
    return "\n".join(parts).strip()


# ---------------------------------------------------------------- unsure numbers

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


def _doubted(word: Word, arabic: bool) -> bool:
    return bool(_digits(word.text)) and (word.conf < UNSURE or _two_kinds_of_digits(word.text) or _impossible_date(word.text)
                                         or (arabic and bool(_NATIVE_DIGIT.search(word.text))))


def _is_group(word: Word) -> bool:
    plain = normalize_digits(_MARKS.sub("", word.text))
    return bool(_GROUP.fullmatch(plain)) and not _DATE.search(plain)


def _unknown_account(run: Line, label: bool) -> bool:
    """Groups of an account number whose first one, the country, was not read as such: at least three of four digits, and
    something a list of amounts or years does not have."""
    texts = [t for w in run for t in re.split("[:\u00b0*]", _bare(w.text)) if _digits(t)]      # "0068:2018"
    if sum(len(_digits(t)) == 4 for t in texts) < 3 or any(len(t) > 8 for t in texts):
        return False
    if label or any(_two_kinds_of_digits(t) for t in texts) or (len(texts[0]) == 4 and _LATIN_LETTER.search(texts[0])):
        return True
    zero = any(len(_digits(t)) == 4 and _digits(t)[0] == "0" for t in texts[1:])
    # a card has 16 to 19 digits, and no last group of one or two
    return zero and (len(_digits(texts[0])) != 4 or len(_digits(texts[-1])) < 3 or len(_digits("".join(texts))) > 19)


def _as_read(read: Line, part: Line) -> List[str]:
    """The words of a number as they stand in the text of their line; words that another one parts there stand alone."""
    ids = {id(w) for w in part}
    return [" ".join(w.text for w in words) for inside, words in itertools.groupby(read, key=lambda w: id(w) in ids) if inside]


def _doubted_of(run: Line, read: Line, rtl: bool, label: bool, arabic: bool) -> List[str]:
    """The doubted numbers among words that stand beside each other, without an account number between them."""
    if _unknown_account(run, label):
        return _as_read(read, run)
    out = []
    for groups, part in itertools.groupby(run, key=lambda w: _is_group(w) or (rtl and not _digits(w.text))):
        part = list(part)
        held = [i for i, w in enumerate(part) if _digits(w.text)]
        if not held:
            continue
        part = part[held[0]:held[-1] + 1]
        plain = [_digits(w.text) for w in part if _digits(w.text)]
        whole = "".join(plain)
        if groups and rtl and plain != plain[::-1]:      # nothing says from which side these groups are read
            row = len(plain) > 4 and min(map(len, plain)) >= MIN_DIGITS       # numbers of a list, each for itself
            out += [w.text for w in part] if row else _as_read(read, part)
            continue
        # a phone number, an amount or a card in groups is named whole, of a list of numbers only the doubted ones
        one = groups and len(part) > 1 and (
            len(part) == 2 or set(map(len, plain[1:])) == {3} or [len(p) for p in plain] == [4] * 4
            or (("+" in part[0].text or whole[0] == "0") and 7 <= len(whole) <= 15))
        doubted = [w for w in part if _doubted(w, arabic)]
        out += _as_read(read, part) if one and doubted else [w.text for w in doubted]
    return out


def unsure_numbers(lines: Lines) -> List[str]:
    """The numbers of the page that were hard to read or may stand in the wrong order, as they stand in its text."""
    out = []
    texts = [w.text for _, words in lines for w in words]
    arabic = arabic_page(" ".join(texts))
    rtl_page = sum(bool(_RTL_LETTER.search(t)) for t in texts) > sum(bool(_LATIN_LETTER.search(t)) for t in texts)
    for _, words in lines:
        read = in_reading_order(words)
        rtl = any(_RTL_LETTER.search(w.text) for w in words) or (rtl_page and not any(_LATIN_LETTER.search(w.text) for w in words))
        label = any("IBAN" in w.text.upper() for w in words)
        for run in _runs(words):
            right = _accounts(run, right=True)
            known = {id(w) for part in right for w in part}
            for part in right:
                if _as_read(read, part) != [" ".join(w.text for w in part)]:
                    out += _as_read(read, part)
            for is_known, rest in itertools.groupby(run, key=lambda w: id(w) in known):
                rest = [] if is_known else list(rest)
                wrong = {id(w): n for n, part in enumerate(_accounts(rest, right=False)) for w in part}
                for n, part in itertools.groupby(rest, key=lambda w: wrong.get(id(w))):
                    out += _as_read(read, list(part)) if n is not None else _doubted_of(
                        list(part), read, rtl, label and not known and not wrong, arabic)
    return list(dict.fromkeys(n for n in map(_bare, out) if len(_digits(n)) >= MIN_DIGITS))


def check(lines: Lines) -> List[str]:
    """unsure_numbers; an error in it never stops the reading of the page, then every number of the page counts as unsure."""
    try:
        return unsure_numbers(lines)
    except Exception as e:
        logger.warning(f"OCR: the numbers of a page were not looked at, all of them are named ({e})")
        return list(dict.fromkeys(_bare(w.text) for _, words in lines for w in words if sum(c.isdigit() for c in w.text) >= MIN_DIGITS))


# ---------------------------------------------------------------- with the passages

KEY = "unsure_numbers"
MANY = "*"      # beside the numbers: many numbers of this page are uncertain


def meta(unsure: Optional[List[str]], passage: str) -> Dict[str, str]:
    """The metadata of a passage: the unsure numbers that stand in it, not those that are a part of another number."""
    flat = _MARKS.sub("", " ".join((passage or "").split()))
    inside = [n for n in unsure or [] if re.search(rf"(?<!\w)(?<!\d[^\w\s]){re.escape(n)}(?!\w)(?![^\w\s]\d)", flat)]
    return {KEY: " | ".join(inside + [MANY] * (len(unsure) > MANY_NUMBERS))} if inside else {}


def of_meta(metadata: Optional[Dict]) -> List[str]:
    return [n for n in str((metadata or {}).get(KEY) or "").split(" | ") if n]


def note(metadata: Optional[Dict]) -> str:
    """In front of such a passage in the chat's prompt; "" when every number was read surely."""
    numbers = of_meta(metadata)
    if not numbers:
        return ""
    if MANY in numbers:
        return ("(MANY NUMBERS on this page of the scan or photo are HARD TO READ: digits or the order of their groups may be wrong. If "
                "your answer gives a number of this page, say in the answer that it has to be compared with the original.)\n")
    return ("(HARD TO READ on the scan or photo, a digit or the order of the groups may be wrong: " + "; ".join(numbers) + ". If your "
            "answer gives one of these numbers, say in the answer that it was hard to read and has to be compared with the "
            "original.)\n")
