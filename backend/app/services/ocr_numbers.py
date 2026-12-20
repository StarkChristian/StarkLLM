"""The numbers of a page Tesseract read: their order in a right-to-left line, what a second look repairs, and which of
them were hard to read.

Measured on 20 Dec 2026 with invented letters in 27 states of damage (eval/reading-numbers). Three things went wrong:

* Order. Tesseract gives the words of an Arabic or Persian line from right to left, so a phone number in groups came out
  backwards. A printed number runs from left to right, but a word processor that does not know better prints its groups
  from right to left, so only a number that shows where it begins is turned (number_order).
* Digits. On such a page the letters in front of an account number are taken for digits ("EG38" for another number), and
  a full stop in front of a phone number too. The account number is read once more with the Latin file and taken when its
  check digits are right. The Arabic reading file knows no Arabic-Indic digits at all, and the Persian one knows them in
  the Persian shapes of 4, 5 and 6 only: on an Arabic page they stay unsure (reading the page again at other sizes gained
  eleven facts of 1152 for a second a page, so it is not done).
* A changed digit that looks normal. The confidence Tesseract gives each word is the cheapest sign of it, and the best one
  measured: below UNSURE it caught three of four wrong numbers and doubted one right number in twenty. A second reading
  of the number alone doubted three times as many right ones. The doubted numbers go with the passage ("unsure_numbers"):
  the model is told (note), and the app names them under an answer that uses them (photo_check.py).
"""
import logging
import re
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from app.services.document_checks import iban_valid
from app.services.locale_rules import normalize_digits

logger = logging.getLogger(__name__)

# a number word below this confidence (0-100) was read unsurely
UNSURE = 80.0
MIN_DIGITS = 3             # shorter numbers (a house number, a list) are not looked at
MAX_LISTED = 30            # of one page
REREAD_LINES = 4           # numbers read once more per page, at most (of each kind)

_NATIVE = "\u0660-\u0669\u06f0-\u06f9"
_RTL_LETTER = re.compile(r"[\u0590-\u05ff\u0620-\u065f\u066e-\u06d3\u06fa-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LATIN_LETTER = re.compile(r"[^\W\d_\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LATIN_WORD = re.compile(r"[A-Za-z\u00c0-\u024f0-9]")
_MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_LABEL = re.compile(r"\W*\([A-Za-z .]+\)\W*")     # "(IBAN):" in front of a number is no part of it
_DIGIT_GROUP = re.compile(r"[(+]{0,2}\d[\d()-]*[.,:;)]?")
_N = f"[{_NATIVE}]"
_DATE = re.compile(r"(?<!\d)(?:(\d{4})[./-](\d{1,2})[./-](\d{1,2})|(\d{1,2})([./-])(\d{1,2})\5(\d{4}))(?!\d)")
_GROUP = re.compile(r"[A-Za-z0-9]{1,5}")
_LOOKS_LIKE = str.maketrans("OoQDIlSBZ", "000011582")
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


def in_reading_order(words: List[tuple]) -> List[str]:
    """The words of a line [(word, left edge)] as they are read. Tesseract gives the words of an Arabic or Persian line from
    right to left, also the Latin ones in it, so an account number in groups came out backwards ("3 8900 4567 ... IR58" for
    "IR58 ... 4567 8900 3"): in all 28 drawn pages of the test of 20 Dec 2026. Words that begin with a Latin one are read
    from left to right there, and groups of digits that say where their number begins (number_order); an amount with its
    currency stays as it is."""
    texts = [w for w, _ in words]
    if any(left is None for _, left in words) or not any(_RTL_LETTER.search(w) for w in texts):
        return texts
    out, run = [], []

    def close():
        seen = sorted(run, key=lambda w: w[1])
        money = len(seen) == 2 and sum(w.isalpha() for w, _ in seen) == 1 and any(c.isdigit() for w, _ in seen for c in w)
        latin = len(seen) > 1 and _LATIN_LETTER.search(seen[0][0]) and not money
        out.extend(w for w, _ in (seen if latin or number_order([w for w, _ in seen]) else run))
        run.clear()
    for word in words:
        own_digits = not _LATIN_WORD.search(word[0]) and bool(_digits(word[0]))     # digits of the script
        if (_LATIN_WORD.search(word[0]) or own_digits) and not _RTL_LETTER.search(word[0]):
            if any(_LATIN_LETTER.search(w) for w, _ in run) if own_digits else (
                    _LATIN_LETTER.search(word[0]) and run and not any(_LATIN_WORD.search(w) for w, _ in run)):
                close()     # they belong to no Latin name beside them
            run.append(word)
            if _LABEL.fullmatch(word[0]):
                label = run.pop()
                close()
                out.append(label[0])
        else:
            close()
            out.append(word[0])
    close()
    return out


def text_of(lines: Lines) -> str:
    parts, last = [], None
    for paragraph, words in lines:
        if last is not None and paragraph != last:
            parts.append("")
        parts.append(" ".join(in_reading_order([(w.text, w.left) for w in words])))
        last = paragraph
    return "\n".join(parts).strip()


# ---------------------------------------------------------------- account numbers

def _number_runs(words: Line) -> List[Line]:
    """Words of a line that hold a digit and stand beside each other, each run from the left edge."""
    runs, run = [], []
    for word in sorted(words, key=lambda w: w.left):
        # the bank code of a British or Dutch account number ("GB29 NWBK 6016") is letters only
        inside = bool(_digits(word.text) or (len(run) == 1 and re.fullmatch(r"[A-Z]{4}", word.text)
                                             and re.fullmatch(r"[A-Z]{2}\w{2}", run[0].text)))
        if not inside or (run and word.left - run[-1].right > 3 * max(word.height, 12)):
            runs.append(run)
            run = []
        if inside:
            run.append(word)
    return [r for r in runs + [run] if r]


def _account_run(run: Line) -> bool:
    """Groups as an account number has them: at least three of four digits, side by side."""
    return sum(len(_digits(w.text)) == 4 for w in run) >= 3 and all(len(w.text) <= 8 for w in run)


def _as_account(texts: Iterable[str]) -> Optional[str]:
    """The IBAN that groups stand for, when its check digits are right: as read, or with letters that look like a digit
    ("IRO5") taken for it. Never guessed beyond that."""
    groups = [g for t in texts for g in _GROUP.findall(_MARKS.sub("", t))]
    for start in range(len(groups)):
        if not re.match(r"[A-Z]{2}", groups[start]):
            continue
        whole = "".join(groups[start:])
        for code in (whole, whole[:2] + whole[2:].translate(_LOOKS_LIKE)):
            for cut in (code, code[:-len(groups[-1])]):
                if iban_valid(cut):
                    return cut
    return None


def _repair_accounts(lines: Lines, reread: Callable) -> None:
    """An account number whose check digits are wrong is read once more, its line alone and with the Latin file only. It is
    taken when its check digits are right then, and stands in one order."""
    left = REREAD_LINES
    for _, words in lines:
        if any(w.left is None for w in words):
            return
        for run in _number_runs(words):
            if not _account_run(run):
                continue
            code = _as_account(w.text for w in run)
            if code and code == "".join(_MARKS.sub("", w.text) for w in run):
                continue
            box = (run[0].left, min(w.top for w in run), run[-1].right, max(w.bottom for w in run))
            wide = box[3] - box[1]
            for scale in () if code or not left else (1.0, 0.67):
                left -= scale == 1.0
                seen = reread((box[0] - 3 * wide, box[1], box[2] + wide, box[3]), ["eng"], scale)
                code = _as_account(w.text for _, line in seen for w in sorted(line, key=lambda w: w.left))
                if code:
                    break
            if code:
                _replace(words, run, [code[i:i + 4] for i in range(0, len(code), 4)], 100.0)


def _repair_begin(lines: Lines, reread: Callable) -> None:
    """A phone number at the end of a right-to-left sentence has the full stop in front of its first group, which is then
    read as a digit (".02" as "102"). When that group was read unsurely, the number is read once more alone; its begin is
    taken when all the other groups are the same and it begins as a phone number does."""
    left = REREAD_LINES
    for _, words in lines:
        if not left or any(w.left is None for w in words) or not any(_RTL_LETTER.search(w.text) for w in words):
            continue
        for run in _number_runs(words):
            first = run[0]
            if len(run) < 2 or first.conf >= UNSURE or not left or number_order([w.text for w in run]) or not all(
                    _DIGIT_GROUP.fullmatch(normalize_digits(_MARKS.sub("", w.text))) for w in run):
                continue
            left -= 1
            high = max(w.height for w in run)
            box = (first.left - high, min(w.top for w in run), run[-1].right + high, max(w.bottom for w in run))
            seen = reread(box, ["fas"] if re.search(_N, first.text) else ["eng"], 1.0)
            again = [w for _, line in seen for w in sorted(line, key=lambda w: w.left) if _digits(w.text)]
            if [_digits(w.text) for w in again[1:]] == [_digits(w.text) for w in run[1:]] and _digits(
                    again[0].text) == _digits(first.text)[1:] and number_order([_bare(w.text) for w in again]):
                first.text = _bare(again[0].text)


def _replace(words: Line, old: Line, texts: List[str], conf: float) -> None:
    """Puts texts (from the left edge) in the place of old words; the line keeps its direction."""
    old = sorted(old, key=lambda w: w.left)
    step = max(1, (old[-1].right - old[0].left) // len(texts))
    new = [Word(t, conf, old[0].left + i * step, old[0].top, step, old[0].height) for i, t in enumerate(texts)]
    at = min(i for i, w in enumerate(words) if any(w is o for o in old))
    if len(words) > 1 and words[0].left > words[-1].left:
        new.reverse()
    words[:] = [w for w in words[:at]] + new + [w for w in words[at:] if not any(w is o for o in old)]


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
        if any(w.left is None for w in words):
            out += [_bare(w.text) for w in words if doubted(w)]
            continue
        for run in _number_runs(words):
            whole = [w.text for w in run]
            if _account_run(run):
                code = _as_account(whole)
                # four clean groups without a country in front may be a card or a reference: their confidence says it;
                # more digits than a card has, or a first group that is no four digits: an account number read wrongly
                clean = re.fullmatch(r"\W?\d{4}\W?", whole[0]) and len(_digits("".join(whole))) <= 19
                if not code and (not clean or any(doubted(w) for w in run)):
                    out.append(_order(words, run))
            elif len(run) > 1 and all(_DIGIT_GROUP.fullmatch(normalize_digits(_MARKS.sub("", t))) for t in whole):
                if any(doubted(w, 1) for w in run) and len(_digits("".join(whole))) >= MIN_DIGITS:     # a phone number in groups: named whole
                    out.append(_order(words, run))
            else:
                out += [_bare(w.text) for w in run if doubted(w)]
    return list(dict.fromkeys(n for n in out if n))[:MAX_LISTED]


def _order(words: Line, run: Line) -> str:
    """The words of a run as they stand in the text of their line."""
    inside = [w for w in words if any(w is r for r in run)]
    rtl = any(_RTL_LETTER.search(w.text) for w in words)
    seen = [("\u0627\u0644", 10 ** 6)] * rtl + [(w.text, w.left) for w in inside]
    return _bare(" ".join(in_reading_order(seen)[rtl:]))


def check(lines: Lines, reread: Optional[Callable] = None) -> List[str]:
    """Repairs the numbers of a page in place and says which of them were hard to read. reread(box, languages, scale) ->
    lines: reads a part of the page once more. It never stops the reading of the page."""
    if reread:
        try:
            _repair_accounts(lines, reread)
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
    """The metadata of a passage: the unsure numbers that stand in it."""
    flat = " ".join((passage or "").split())
    inside = [n for n in unsure or [] if n in flat]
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
