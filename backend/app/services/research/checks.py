"""What the program checks in the model's notes and sentences (rules only, no model).

* A note's quote must stand in its source. Compared without case, spaces, punctuation and invisible characters, with all
  digits as Latin digits and compatibility forms folded (full-width letters and digits), so a Persian, Arabic-Indic or
  full-width number is the same as its Latin form, and Chinese and Japanese, written without spaces, are compared as
  they are.
* Every date, amount and other number of a sentence must stand in one of the sources it names: dates are compared as
  days (dates_service reads all scripts and calendars, so "13.02.2027", "13 February 2027" and the Solar Hijri or
  Japanese-era date of that day are one value), amounts by their value, other numbers by their digits; a period written
  in words in the source ("drei Monate") counts as its number (date_facts.periods).
* A link in a sentence must stand in its sources too.
"""
import re
import unicodedata
from datetime import date
from typing import Iterable, List, Set

from app.services import date_facts, untrusted
from app.services.dates_service import AMOUNT, DATE_PATTERNS, amount_parts
from app.services.locale_rules import normalize_digits

MIN_QUOTE_CHARS = 8           # of the compared form: a shorter "quote" is a word, not evidence
CITATION = re.compile(r"\s*\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]")
_NUMBER = re.compile(r"\d+(?:[.,'\u2019\u00a0\u202f]\d{3})*(?:[.,]\d+)?")
_DIGIT_RUN = re.compile(r"\d+")
_LINK = re.compile(r"https?://[^\s)\]>\"']+|www\.[^\s)\]>\"']+", re.I)


def compared(text: str) -> str:
    """The form quotes are compared in: NFKC, Latin digits, no invisible characters, casefolded, only letters and digits."""
    text, _ = untrusted.strip_invisible(text or "")
    text = normalize_digits(unicodedata.normalize("NFKC", text)).casefold()
    return "".join(c for c in text if c.isalnum())


def quote_in(quote: str, source: str) -> bool:
    q = compared(quote)
    return len(q) >= MIN_QUOTE_CHARS and q in compared(source)


def without_citations(text: str) -> str:
    return CITATION.sub("", text or "")


def _dates(text: str) -> Set[date]:
    try:
        return set(date_facts.dates_in(text))
    except Exception:   # a reader that fails on odd text must not let a sentence through: the caller sees "no dates"
        return set()


def _amount_spans(text: str) -> List[tuple]:
    try:
        return [(m.start(), m.end(), amount_parts(m)[1]) for m in AMOUNT.finditer(text)]
    except Exception:
        return []


def _digits(token: str) -> str:
    return re.sub(r"\D", "", token).lstrip("0") or "0"


def _rest_numbers(text: str) -> Set[str]:
    """The numbers of a text that are neither part of a date nor of an amount, by their digits."""
    for pattern in DATE_PATTERNS:
        text = pattern.sub(" ", text)
    spans = _amount_spans(text)
    for start, end, _ in reversed(spans):
        text = text[:start] + " " + text[end:]
    return {_digits(t) for t in _NUMBER.findall(text)}


def _source_numbers(text: str) -> Set[str]:
    numbers = {_digits(t) for t in _NUMBER.findall(text)} | {_digits(t) for t in _DIGIT_RUN.findall(text)}
    try:
        numbers |= {str(n) for n, _ in date_facts.periods(text)}
    except Exception:
        pass
    return numbers


def unsupported(sentence: str, sources: Iterable[str]) -> List[str]:
    """The dates, amounts, numbers and links of the sentence that none of the sources has ([] when all are there)."""
    text = normalize_digits(without_citations(sentence))
    texts = [normalize_digits(s or "") for s in sources]
    joined = "\n".join(texts)
    missing: List[str] = []
    their_dates = set().union(*(_dates(t) for t in texts)) if texts else set()
    missing += [d.isoformat() for d in sorted(_dates(text)) if d not in their_dates]
    their_amounts = {v for t in texts for _, _, v in _amount_spans(t) if v}
    missing += [v for _, _, v in _amount_spans(text) if v and v not in their_amounts]
    their_numbers = _source_numbers(joined) | {_digits(v) for v in their_amounts}
    missing += sorted(n for n in _rest_numbers(text) if n not in their_numbers)
    links = compared(joined)
    missing += [u for u in _LINK.findall(text) if compared(u) not in links]
    return missing
