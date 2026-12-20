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
import re
from typing import Dict, Iterable, List

from app.services.answer_sources import NUMBER
from app.services.locale_rules import normalize_digits

PICTURE_LABEL = re.compile(r"\((?:OCR|Vision)\)\)?$")
PICTURE_FILE = re.compile(r"\.(?:png|jpe?g|webp|tiff?|bmp|gif|heic)$", re.IGNORECASE)
# not figures of the answer: the number of a list item, and the place of a source ("Page 2", "Chunk 3 (OCR)")
_LIST_NUMBER = re.compile(r"^\s*\d{1,3}[.)]\s", re.MULTILINE)
_PLACE = re.compile(r"\((?:Page|Chunk|Image|Time|Sheet|Section)\b[^()]*(?:\([^()]*\)[^()]*)*\)")


def _figures(text: str) -> set:
    """The numbers in a text as plain digits, whatever the script and the separators."""
    return {str(int(re.sub(r"\D", "", m))) for m in NUMBER.findall(text or "")}


def answer_figures(answer: str, files: Iterable[str] = ()) -> set:
    """The amounts, dates and numbers an answer gives; digits in the names of its documents are none."""
    text = answer or ""
    for name in sorted({f for f in files if f}, key=len, reverse=True):
        text = text.replace(name, " ")
    return _figures(_LIST_NUMBER.sub(" ", _PLACE.sub(" ", text)))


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


def _is_in(number: str, answer: str, figures: set) -> bool:
    """Whether an answer gives this number, also a date in its own words ("26 January 2027" for "26.01.2027")."""
    if _figures(re.sub(r"[\s/-]", "", number)) & (figures | _figures(re.sub(r"(?<=\d)[\s/-]+(?=\d)", "", answer))):
        return True
    parts = re.findall(r"\d+", normalize_digits(number))
    if len(parts) != 3 or not any(len(p) == 4 for p in parts) or not all(len(p) in (1, 2, 4) for p in parts):
        return False
    year = next(p for p in parts if len(p) == 4)
    plain = {str(int(n)) for n in re.findall(r"\d+", normalize_digits(answer))}
    day = parts[0] if parts[2] == year else parts[2]
    return year in plain and str(int(day)) in plain


def unsure(answer: str, evidence: List[Dict]) -> List[str]:
    """The numbers of an answer that were hard to read on the scan or photo (ocr_numbers.py), as the letter's text has
    them. The app names them under the answer, every time."""
    doubted = list(dict.fromkeys(n for e in evidence or [] for n in e.get("unsure") or []))
    if not doubted:
        return []
    files = [e.get("file") for e in evidence]
    figures = answer_figures(answer, files)
    text = answer or ""
    for name in files:
        text = text.replace(name or "\0", " ")
    return [n for n in doubted if _is_in(n, text, figures)]


def of_image(answer: str, image_b64: str, name: str = "") -> List[str]:
    """The image of an image question, when the answer gives figures. Named by its contents: every pasted screenshot is
    called "image.png"."""
    return [f"image:{hashlib.sha256(image_b64.encode('ascii')).hexdigest()[:12]}"] if answer_figures(answer, [name]) else []
