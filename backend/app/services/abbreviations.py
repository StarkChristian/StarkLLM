"""Short names of offices and their full names, both ways (D66).

StarkEval-1 R1 (28 Dec 2026, en-self-assessment on q4b, q8b and q14b): "How much do I have to pay HMRC, and by when?"
The letter writes "HM Revenue and Customs" and never "HMRC". The search did not bring it, the letter checks matched
only the four letters "hmrc", and a word of four letters is no subject word of source_quality, so nothing told the
answer that the question's subject was missing: it gave the energy bill's amount as the tax bill. The long question,
which says "Self Assessment statement from HMRC", found the letter.

The table (abbreviations.json, per country, kept as data) holds the short name as written and its full names. A
question that uses one form:

* is searched with the other forms too (expanded(), retrieval_plan.retrieve);
* matches a letter that writes another form (in_text(), letter_checks._matched);
* names a subject that source_quality.absent_topic looks up in all forms (groups()): when no document holds any of
  them, the answer gets the "no good source" note and says that it did not find it.

A short name counts only as a whole word, as written or in capitals ("HMRC", "BZSt", "BZST"; "Ade" is no "ADE"); in a
file name, where words are joined by "_" and "-", in any case. A full name counts in any case, with any spaces.
"""
import json
import os
import re
from functools import lru_cache
from typing import Dict, List, Tuple

_PATH = os.path.join(os.path.dirname(__file__), "abbreviations.json")


def _fold(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("\u2019", "'").replace("İ", "i").lower()).strip()


@lru_cache(maxsize=1)
def table() -> Tuple[Tuple[str, Tuple[str, ...]], ...]:
    """(short name, full names) of every country, in the order of the file."""
    with open(_PATH, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for country, rows in data.items():
        if country.startswith("_"):
            continue
        for short, *full in rows:
            out.append((short, tuple(full)))
    return tuple(out)


_CJK = re.compile(r"[\u3040-\u9fff]")


def _short_in(short: str, text: str, loose: bool = False) -> bool:
    """The short name as a whole word: as written or in capitals; loose (a file name): in any case. Chinese and
    Japanese have no spaces between words: there it counts anywhere."""
    if _CJK.search(short):
        return short in (text or "")
    pattern = rf"(?<![^\W_]){re.escape(short)}(?![^\W_])"
    if loose:
        return bool(re.search(pattern, text or "", re.IGNORECASE))
    return any(re.search(rf"(?<![^\W_]){re.escape(form)}(?![^\W_])", text or "")
               for form in dict.fromkeys((short, short.upper())))


def _full_in(full: str, text: str) -> bool:
    folded = _fold(full)
    if _CJK.search(folded):        # Japanese and Chinese: no spaces between words
        return folded in _fold(text)
    return bool(re.search(rf"(?<!\w){re.escape(folded)}(?!\w)", _fold(text)))


def groups(text: str) -> List[Tuple[str, Tuple[str, ...]]]:
    """The entries of the table that the text names, in either form."""
    return [(short, full) for short, full in table() if _short_in(short, text) or any(_full_in(f, text) for f in full)]


def in_text(group: Tuple[str, Tuple[str, ...]], text: str, file: str = "") -> bool:
    """Does the text (or the file name) name the entry in any of its forms?"""
    short, full = group
    name = re.sub(r"[_\-.]+", " ", file or "")
    return (_short_in(short, text) or _short_in(short, name, loose=True)
            or any(_full_in(f, text) or _full_in(f, name) for f in full))


def expanded(query: str) -> str:
    """The query with the forms of each named entry it does not have yet (the short name and the first full name):
    "How much do I have to pay HMRC?" -> "How much do I have to pay HMRC? (HM Revenue and Customs)"."""
    extra: Dict[str, None] = {}
    for short, full in groups(query):
        for form in (short,) + full[:1]:
            if not (_short_in(form, query) if form == short else _full_in(form, query)):
                extra[form] = None
    return f"{query} ({'; '.join(extra)})" if extra else query
