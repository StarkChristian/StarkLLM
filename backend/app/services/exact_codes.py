"""Exact codes, reference numbers and numbers in a question ("ZK-4117", "FB-2611-30482", "4100 2233 91").

A code is not a word: the search cut it at the hyphen into "zk" (in every letter of a series) and "4117", and fused with
the similarity search a letter that has only "zk" and stands in both lists came before the one letter that has the code.
A passage that holds the code as a whole now comes first. Written differently it is still the same code: capitals, spaces
instead of hyphens, digits of other scripts.

No codes: dates, amounts, times, years, page and file sizes, numbers of fewer than five digits without letters.
"""
import re
import unicodedata
from typing import List, Pattern

MAX_CODES = 4
_SEP = r"[-/._‐-―]"
# a letter or digit; Chinese and Japanese text has no spaces, so its letters may touch a code and are no part of it
_AN = r"[^\W_\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]"
_TOKEN = re.compile(rf"{_AN}+(?:{_SEP}{_AN}+)*")
# "ZK 4100": capitals and a number, with a space; "4100 2233 91" and an IBAN: groups of digits
_SPACED = re.compile(_AN.join([r"(?<!", ")"]) + r"(?:[A-Z]{1,5}[ ]\d{3,}(?:[ ]\d{2,})*|[A-Z]{2}\d{2}(?:[ ][A-Z0-9]{2,4}){2,}|\d{3,4}(?:[ ]\d{2,4}){2,})" + _AN.join([r"(?!", ")"]))
_DATE = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")
_MONEY = re.compile(r"\d{1,3}(?:[.,]\d{3})*[.,]\d{1,2}|\d{1,3}(?:[.,]\d{3})+")
_ORDINARY = re.compile(r"(?:19|20)\d{2}|\d+(?:st|nd|rd|th|er|kb|mb|gb|eur|euro|usd|km|kg|kwh|min|h)", re.IGNORECASE)
# a word and a year or a page: "november-2026", "seite-120"
_WORD_AND_YEAR = re.compile(r"[^\W\d_]{3,}[-/._]?(?:19|20)\d{2}")


# a file name is found by services/named_files.py
_FILE = re.compile(r".+\.[a-z]{2,5}", re.IGNORECASE)


def plain(text: str) -> str:
    """The text with one form per digit and width, so the same code is the same letters."""
    text = unicodedata.normalize("NFKC", text or "")
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in text)


def _is_code(token: str) -> bool:
    digits = sum(c.isdigit() for c in token)
    if digits < 3 or _DATE.fullmatch(token) or _MONEY.fullmatch(token) or _ORDINARY.fullmatch(token) or _WORD_AND_YEAR.fullmatch(token) or _FILE.fullmatch(token):
        return False
    if any(c.isalpha() for c in token):
        return True
    return digits >= 5


def spans(text: str) -> List[tuple]:
    """Where the codes of a text stand, (start, end) in order (the text with its digits in one form already)."""
    spaced = [(m.start(), m.end()) for m in _SPACED.finditer(text)]
    found = [(a, b) for a, b in spaced if not _MONEY.fullmatch(text[a:b])]
    found += [(m.start(), m.end()) for m in _TOKEN.finditer(text)
              if _is_code(m.group(0)) and not any(a <= m.start() and m.end() <= b for a, b in spaced)]
    return sorted(found)


def codes(question: str) -> List[str]:
    """The codes of a question as written (digits in one form), at most MAX_CODES."""
    text = plain(question)
    return list(dict.fromkeys(text[a:b] for a, b in spans(text)))[:MAX_CODES]


def pattern(code: str) -> Pattern:
    """Finds the code as a whole in a plain() text: not inside a longer number, not "FB-2611-30482" in "FB-2611-30482-R"."""
    parts = re.findall(r"\d+|[^\W\d_]+", code)
    body = r"[\s\-/._‐-―]{0,2}".join(re.escape(p) for p in parts)
    return re.compile(rf"(?<!{_AN})(?<!{_AN}[-/_]){body}(?!{_SEP}?{_AN})", re.IGNORECASE)
