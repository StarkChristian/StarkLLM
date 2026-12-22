"""The text of a question or answer made comparable for about_question.py and about_languages.py: small letters without
accents, names written in another script as their Latin name."""
import re
import unicodedata
from functools import lru_cache
from typing import List, Tuple

from app.services.about_facts import DATA

# a word that gives the sentence to something else of the user: a document, a letter
QUOTED = re.compile("[\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d\u300e\u300f][^\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d\u300e\u300f]*"
                     "[\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d\u300e\u300f]")
SENTENCE = re.compile("(?<=[.!?\u061f\u0964])\\s+|(?<=[\u3002\uff01\uff1f])\\s*|\\n+")
_FOLD = {0x064a: "\u06cc", 0x0649: "\u06cc", 0x0643: "\u06a9", 0x0623: "\u0627", 0x0625: "\u0627", 0x0622: "\u0627",
         0x0671: "\u0627", 0x0629: "\u0647", 0x06c0: "\u0647", 0x0640: "", 0x200c: "", 0x200d: "", 0x200e: "", 0x200f: "",
         0x0131: "i", 0xdf: "ss", 0x2019: "", 0x2018: "", 0x27: "", 0x60: "", 0xb4: "", 0x2bc: ""}
# a name in Arabic script as a word of its own, or behind "and", "by", "to", which are written together with it
_WORD = "(?:(?<![\u0600-\u06ff])|(?<=[\u0648\u0628\u0644]))(?:{})(?![\u0600-\u06ff])"
_MARKS = re.compile("[\u0300-\u036f\u064b-\u0655\u0670]")


def letters(text: str) -> str:
    """Small letters without accents, apostrophes and joiners; Arabic letters that are typed in two ways made one."""
    text = unicodedata.normalize("NFKC", text or "").lower().translate(_FOLD)
    return unicodedata.normalize("NFC", _MARKS.sub("", unicodedata.normalize("NFD", text)).translate(_FOLD))


@lru_cache(maxsize=1)
def _aliases() -> List[Tuple[re.Pattern, str]]:
    out = [(re.compile(r"\bstark[ -]?l[ .]?l[ .]?m\b\.?"), "starkllm")]
    for data in DATA.values():
        for name, written in data["aliases"].items():
            out += [(re.compile(_WORD.format(letters(w)) if "\u0600" <= w[0] <= "\u06ff" else letters(w)), name)
                    for w in written]
    return out


def fold(text: str) -> str:
    text = re.sub("[-_/,:()\xa1\xbf\u060c\u3001\uff0c\uff1a*\u2026\u2013\u2014]+", " ", letters(text))
    # the Persian verb prefix typed apart ("mi tooni") joined to its verb
    text = re.sub("(?<!\\S)(\u0646?\u0645\u06cc) (?=[\u0600-\u06ff])", "\\1", text)
    for pattern, name in _aliases():
        text = pattern.sub(name, text)
    return re.sub(r"\s+", " ", text).strip()
