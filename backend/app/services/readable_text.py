"""Whether a text can be read by a person.

A PDF that is cut off, or whose font has no table from glyphs to letters, gives text made of control characters, private
use characters or glyph numbers. It was put into the search and announced as ready (test of 1 December). Such a page is
read with OCR; what stays unreadable is left out, and a document with nothing else is failed, with a reason.
"""
import re
import unicodedata

UNREADABLE = ("The text in this file cannot be read: the file is damaged or incomplete, or uses a font without readable "
              "letters. Please save or download it again, or scan it.")
BAD_SHARE = 0.08            # from here the text is unreadable
WORD_SHARE = 0.25           # less letters and digits than this in a text of MIN_CHARS: glyph numbers shown as signs
MIN_CHARS = 60
_GLYPH = re.compile(r"\(cid:\d+\)|/g\d{1,5}\b|/(?:uni|glyph)[0-9A-Fa-f]{2,6}\b")
_FILL = re.compile(r"([^\w\s\x00-\x1f\ue000-\uf8ff\ufffd]|_)(?:\s*\1){2,}")       # dots and lines of a form or a table of contents
_HIDDEN_MARKER = re.compile(r"<<<[A-Z_]+[^>]*>>>")


class UnreadableText(ValueError):
    def __init__(self):
        super().__init__(UNREADABLE)


def _bad(c: str) -> bool:
    if c in "\n\r\t\f\x0b\u00ad":
        return False
    return c == "\ufffd" or unicodedata.category(c) in ("Cc", "Co", "Cn", "Cs")


def unreadable(text: str) -> bool:
    """Control and private use characters, replacement signs and glyph numbers in place of letters; or hardly a letter."""
    text = _HIDDEN_MARKER.sub("", text or "")
    glyphs = sum(len(m.group(0)) for m in _GLYPH.finditer(text))
    body = _FILL.sub(" ", _GLYPH.sub("", text))
    chars = [c for c in body if not c.isspace()]
    total = len(chars) + glyphs
    if not total:
        return False
    bad = sum(1 for c in chars if _bad(c)) + glyphs
    if bad > 2 and bad / total > BAD_SHARE:
        return True
    if len(chars) < MIN_CHARS:
        return False
    # letters with their vowel signs (Arabic, Hindi, ...) and digits
    words = sum(1 for c in chars if unicodedata.category(c)[0] in "LMN")
    return words / len(chars) < WORD_SHARE


def cleaned(text: str) -> str:
    """A readable text without the few control characters in it (a NUL in the search index breaks searching)."""
    return "".join(c for c in text if not (unicodedata.category(c) == "Cc" and c not in "\n\r\t\f\x0b"))
