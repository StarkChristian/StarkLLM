"""Which answers give figures that were read from a picture: the app then asks the user to check them, in one line.

How a picture reaches an answer (December 2026):
* added to a question with the image button: only the vision model sees it (image_question.py), no OCR, in any language;
* a photo or scan among the documents, also one sent by a phone: Tesseract's text in the languages that are read here,
  and the vision model only for a page Tesseract cannot read (ocr_service._text_of_frame). The answer is written from
  that text, its label ends with "(OCR)" or "(Vision)".

Either reader can take an amount or a date wrongly, and the answer says it with full confidence (measured with gemma4 on
drawn bills: German and English right, one of nine Persian ones). So the answer keeps "photo_check": the pictures its
figures may come from. The app shows its line at the first answer of a chat that names a picture
(frontend/src/utils/photoCheck.js), not under every answer about the same one. Numbers that were hard to
read are named under every answer that gives them ("photo_unsure"). Rules only, no model call.
"""
import hashlib
import itertools
import re
from datetime import date
from typing import Dict, Iterable, List

from app.services.answer_sources import NUMBER
from app.services.locale_rules import (
    gregorian_to_jalali, jalali_month_number, jalali_to_gregorian, month_number, normalize_digits,
)
from app.services.ocr_numbers import MANY
from app.services.payment_check import gives_short_money

PICTURE_LABEL = re.compile(r"\((?:OCR|Vision)\)\)?$")
PICTURE_FILE = re.compile(r"\.(?:png|jpe?g|webp|tiff?|bmp|gif|heic)$", re.IGNORECASE)
# not figures of the answer: the number of a list item, and the place of a source ("Page 2", "Chunk 3 (OCR)")
_LIST_NUMBER = re.compile(r"^\s*\d{1,3}[.)]\s", re.MULTILINE)
_PLACE = re.compile(r"\((?:Page|Chunk|Image|Time|Sheet|Section)\b[^()]*(?:\([^()]*\)[^()]*)*\)")


def _figures(text: str) -> set:
    """The numbers in a text as plain digits, whatever the script and the separators."""
    return {str(int(re.sub(r"\D", "", m))) for m in NUMBER.findall(text or "")}


def _without(answer: str, files: Iterable[str]) -> str:
    """The answer without the names of its documents and the places of its sources."""
    text = answer or ""
    for name in sorted({f for f in files if f}, key=len, reverse=True):
        text = text.replace(name, " ")
    return _PLACE.sub(" ", text)


def _own_text(answer: str, files: Iterable[str]) -> str:
    """The same without the numbers of its lists."""
    return _LIST_NUMBER.sub(" ", _without(answer, files))


def answer_figures(answer: str, files: Iterable[str] = ()) -> set:
    """The amounts, dates and numbers an answer gives; digits in the names of its documents are none."""
    return _figures(_own_text(answer, files))


def _label(e: Dict) -> str:
    return e.get("ui") or e.get("label") or ""


def of_documents(answer: str, evidence: List[Dict], used: Iterable[str]) -> List[str]:
    """The photos and scans among the sources of an answer that gives figures; none when all its figures stand in a
    source that is no picture. used: the labels of the sources line."""
    used = list(dict.fromkeys(used or []))
    by_label = {_label(e): e for e in evidence or []}
    scans = {e.get("file") for e in evidence or [] if PICTURE_LABEL.search(_label(e))}
    pictures, clear = [], set()
    for label in used:
        e = by_label.get(label)
        # a summary of a whole document has no passages of its own here: its file says whether it is a picture
        file = (e or {}).get("file") or label.split(" (")[0]
        if PICTURE_LABEL.search(label) or PICTURE_FILE.search(file) or (e is None and file in scans):
            key = f"{(e or {}).get('scope') or 'ws'}:{(e or {}).get('document_id') or file}"
            if key not in pictures:
                pictures.append(key)
        else:
            clear |= _figures("\n".join((e or {}).get("passages") or []))
    if not pictures:
        return []
    files = [e.get("file") for e in evidence or []] + [label.split(" (")[0] for label in used]
    return pictures if answer_figures(answer, files) - clear else []


# a number as it stands in a text: "1.200,00", "5 123", "26.01.2027"
_WRITTEN = re.compile(r"(?<!\d)(?:\d{1,3}(?:[ \u00a0\u202f'\u2019]\d{3})+(?:[.,]\d{1,2})?(?![\d.,]\d|\d)|\d+(?:[.,'\u2019/-]\d+)*)")
# what may stand between two digits of a longer number, written in any way
_BETWEEN = r"[\s.,'\u2019/()\u2010-\u2013\u200e\u200f\u2066-\u2069-]{0,3}"


def _value(written: str) -> tuple:
    """(1200, "") for "1.200,00", "1 200" and "1200", (12, "5") for "12.50"."""
    m = re.fullmatch(r"([^/-]*\d)[.,](\d{1,2})", written)
    whole, cents = m.groups() if m else (written, "")
    return int(re.sub(r"\D", "", whole)), cents.rstrip("0")


def _stands(digits: str, text: str, before: str = r"(?<!\d)") -> bool:
    return bool(re.search(before + _BETWEEN.join(digits) + r"(?!\d)", text))


def _date_in(number: str, answer: str) -> bool:
    """A date also in other words: "26 January 2027", "2027-01-26", "26.1." or "6 Bahman 1405" for "26.01.2027"."""
    parts = re.findall(r"\d+", number)
    if sorted(map(len, parts)) not in ([1, 1, 4], [1, 2, 4], [2, 2, 4]) or len(parts[1]) == 4:
        return False
    year, month, day = map(int, parts if len(parts[0]) == 4 else parts[::-1])
    solar = 1300 <= year < 1500
    try:        # the same day in the other calendar
        other = jalali_to_gregorian(year, month, day) if solar else gregorian_to_jalali(date(year, month, day))
    except ValueError:
        other = None
    if solar and other:
        other = (other.year, other.month, other.day)
    return any(_day_in(*day_of, answer) for day_of in ((year, month, day), other) if day_of)


def _day_in(year: int, month: int, day: int, answer: str) -> bool:
    d, m = (rf"(?<!\d)0?{p}(?!\d)" for p in (day, month))
    if any(re.search(form, answer) for form in (
            rf"{d}[^\d\n]{{1,30}}(?<!\d){year}(?!\d)",
            rf"(?<!\d){year}\D{{1,3}}{m}\D{{1,3}}{d}",
            rf"{d}\D{{1,3}}{m}\D{{1,3}}{year}(?!\d)", rf"{m}\D{{1,3}}{d}\D{{1,3}}{year}(?!\d)",
            rf"{d}[./-]{m}(?![./-]?\d)", rf"{d}[./-]{m}[./-]{year % 100:02d}(?!\d)")):
        return True
    for found in itertools.chain(re.finditer(rf"([^\W\d_]+)\.?\s+{d}", answer), re.finditer(
            rf"{d}(?:st|nd|rd|th|er|[.\u00ba])?\s+(?:(?:de|of)\s+)?([^\W\d_]+)", answer)):
        if (jalali_month_number if 1300 <= year < 1500 else month_number)(found.group(1)) == month and not re.match(
                r"\D{0,6}\d{4}(?!\d)", answer[found.end():]):        # without a year; with one it was looked for above
            return True
    return False


def _phone_in(number: str, answer: str) -> bool:
    """A phone number with or without the code of its country: "0170 1234567" for "+49 170 1234567" and the other way."""
    digits = re.sub(r"\D", "", number.replace("(0)", ""))
    if not 7 <= len(digits) <= 15:
        return False
    abroad = "+" in number[:2] or digits.startswith("00")
    if abroad:
        digits = digits.lstrip("0")
        own = [digits[n:].lstrip("0") for n in (1, 2, 3)]
        return any(len(n) >= 6 and _stands(n, answer, r"(?<!\d)0?" + _BETWEEN) for n in own)
    return digits[0] == "0" and _stands(digits[1:], answer, r"(?:(?:\+|(?<!\d)00)\d{1,3}" + _BETWEEN + r"(?:\(0\))?|(?<!\d))" + _BETWEEN)


def _is_in(number: str, answer: str) -> bool:
    """Whether an answer gives this number, written in its way or another, also with its groups in the other order (a
    right-to-left page does not say which is right). Not a number that only has it inside."""
    number, answer = normalize_digits(number), normalize_digits(answer)
    groups = _WRITTEN.findall(number)
    values = {_value(g) for g in _WRITTEN.findall(answer)}
    # up to four groups may also be numbers of a list, or the end of a card: one of them is enough, but not of a phone number
    some = groups if len(groups) == 1 else [g for g in groups if len(re.sub(r"\D", "", g)) >= 3] if (
        len(number.split()) <= 4 and not re.match(r"\(?[+0]", number)) else []
    return any(_value(g) in values for g in some) or any(
        _whole_in(n, answer) for n in {number, " ".join(number.split()[::-1])})


def _whole_in(number: str, answer: str) -> bool:
    """Whether an answer gives all groups of a number in this order, however it parts them, or the end of a long one."""
    digits = re.sub(r"\D", "", number)
    if len(_WRITTEN.findall(number)) > 1 or len(digits) >= 7:
        if _stands(digits, answer) or _stands(re.sub(r"[\W_]", "", number).upper(), answer.upper(), r"(?<!\w)"):
            return True
        # a long number of the answer that is a part of it (an account number with other groups beside it), or its end
        if any((len(n) >= 8 and n in digits) or (len(digits) >= 12 and digits.endswith(n))
               for n in (re.sub(r"\D", "", m) for m in re.findall(r"\d[\d \u00a0\u202f-]{2,}\d", answer))):
            return True
    return _phone_in(number, answer)


def unsure(answer: str, evidence: List[Dict]) -> List[str]:
    """The numbers of an answer that were hard to read on the scan or photo (ocr_numbers.py), as the letter's text has
    them, and MANY when the answer gives figures from a page with many such numbers. The app names them under the answer,
    every time. An answer that gives an amount of money of one or two digits ("0", "70") gets them all: a wrong one is
    none of the doubted numbers, which have three or more digits. A longer amount is named itself when it is doubted."""
    doubted = list(dict.fromkeys(n for e in evidence or [] for n in e.get("unsure") or []))
    files = [e.get("file") for e in evidence or []] if doubted else []
    text = _own_text(answer, files)
    dates = normalize_digits(_without(answer, files))       # "26. Januar" at the begin of a line is no item of a list
    named = [n for n in doubted if (_figures(text) if n == MANY else _is_in(n, text) or _date_in(normalize_digits(n), dates))]
    return named or (doubted if gives_short_money(text) else [])


def of_image(answer: str, image_b64: str, name: str = "") -> List[str]:
    """The image of an image question, when the answer gives figures. Named by its contents: every pasted screenshot is
    called "image.png"."""
    return [f"image:{hashlib.sha256(image_b64.encode('ascii')).hexdigest()[:12]}"] if answer_figures(answer, [name]) else []
