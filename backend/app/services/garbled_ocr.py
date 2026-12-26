"""Whether what OCR gave for a picture is text, or Latin letters made of a script that is not read here.

Tesseract always answers in the languages it was given: of an Arabic, Persian or Japanese letter read as English and
German it makes "dla) 5,501 Uda! aS pis", often sure enough to count as read. The document was "Indexed", had no card
and answers used the nonsense. Two signs together tell it from a bad scan of a Latin letter, whose words are still words:

* the script Tesseract names for the picture (osd), looked at again on the part with the words when the first look is
  unsure (ocr_service._script_again), and
* the shape of the words: clean_share, the share of the characters in clean words (four letters or more, no digits or
  signs inside, no capital in the middle), and mixed_share, the share of the words with a capital in the middle.

Measured with rendered letters and simulated photos, faxes and blurred copies (eng+deu): the thresholds are below.
"""
import re
from typing import Iterable, List, Optional

from app.services import picture_text

_EDGE = ".,;:!?()[]{}\"'„“”»«/|‚‘’-–—*_=©§"
_WORD = re.compile(r"[^\W\d_]{4,}")
# nonsense of these two looks like words, with capitals in the middle ("KOMMYHasIbHbIX"): 0.15-0.57 of them, bad copies
# of Latin letters 0.12 at most
WORDLIKE = ("Cyrillic", "Greek")
MIXED_SHARE = 0.14
MIXED_WORDS = 8             # so many words at least, where the script is not known
FOREIGN_SHARE = 0.50        # nonsense of the other scripts: 0.06-0.57; Latin letters taken for one of them 0.60 and more
# without a script: 0.07-0.27 of Arabic and Hebrew; the worst Latin fax of more than a few words had 0.30
ALONE_SHARE = 0.30
ALONE_CONFIDENCE = 60.0
ALONE_WORDS = 25
MIN_CHARS = 30              # less than this says nothing about the script
# Latin letters that were read have 87 and more, unless the copy is bad; nonsense never had more than 70
MAX_CONFIDENCE = 75.0


class UnreadPicture(ValueError):
    """The reason of a picture nobody could read, with the languages whose reading file would help."""

    def __init__(self, codes: Iterable[str] = ()):
        codes = list(codes)
        if codes:
            super().__init__("The writing on this picture is in a language StarkLLM does not read here yet "
                             f"[{','.join(codes)}]. Add the right one in Settings > Reading photos and scans, then re-index "
                             "the document.")
        else:
            super().__init__("The writing on this picture could not be read. Check the reading languages in Settings > "
                             "Reading photos and scans, or add a clearer photo.")


class WeakPictureModel(UnreadPicture):
    """The reason of a picture that only a model could read which hardly reads writing (picture_model.py), with the one
    that is recommended for this PC."""

    def __init__(self, model: str, better: str):
        ValueError.__init__(self, f"The picture model {model} can hardly read writing, so this picture was not read. Install "
                                  f"{better} in the Model Hub (recommended for this computer), then re-index the document.")


def _uncased(word: str) -> bool:
    """A word of a script without capitals (Arabic, Persian, Chinese, Japanese): its shape says nothing of nonsense."""
    return word.lower() == word.upper()


def clean_share(text: str) -> float:
    """The share of the characters that stand in clean words (0-1)."""
    total = clean = 0
    for raw in (text or "").split():
        total += len(raw)
        word = raw.strip(_EDGE)
        if _WORD.fullmatch(word) and (_uncased(word) or word.islower() or word.isupper() or word.istitle()):
            clean += len(word)
    return clean / total if total else 0.0


def _long_words(text: str) -> List[str]:
    return [w for w in (raw.strip(_EDGE) for raw in (text or "").split()) if _WORD.fullmatch(w)]


def mixed_share(text: str) -> float:
    """The share of the longer words that have a capital in the middle (0-1); words of a script without capitals do not
    count (a Persian page read with the Persian reading file is made of them)."""
    words = [w for w in _long_words(text) if not _uncased(w)]
    return sum(not (w.islower() or w.isupper() or w.istitle()) for w in words) / len(words) if words else 0.0


def foreign_script(text: str, confidence: float, script: Optional[str], reading: Iterable[str]) -> Optional[str]:
    """The script of the picture when no language that is read here is written in it and the text does not look as if it
    were in one of them; else None."""
    if confidence >= MAX_CONFIDENCE or len("".join((text or "").split())) < MIN_CHARS:
        return None
    missing = picture_text.uncovered_script(script, reading)
    if missing in WORDLIKE:
        return missing if mixed_share(text) >= MIXED_SHARE else None
    return missing if missing and clean_share(text) < FOREIGN_SHARE else None


def hardly_a_word(text: str, confidence: float) -> bool:
    """No script is known, but there is hardly a word in the text, or words no one writes, and OCR was not sure of it."""
    if len((text or "").split()) >= ALONE_WORDS and confidence < ALONE_CONFIDENCE and clean_share(text) < ALONE_SHARE:
        return True
    cased = [w for w in _long_words(text) if not _uncased(w)]
    return confidence < MAX_CONFIDENCE and len(cased) >= MIXED_WORDS and mixed_share(text) >= MIXED_SHARE
