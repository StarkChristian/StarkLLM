"""The dates of earlier letters a letter says it replaces ("This corrected invoice replaces our invoice of 20 October
2026"), for the second reader (second_reader.py): a date there is the old letter's, not one to act on.

dates_service.REPLACES reads the languages written in Latin letters, where the word of replacing comes first and the
date follows a word for "of" ("ersetzt die Abrechnung vom 20.10.2026"). Arabic and Persian say it the same way with
their own words ("dated"); Chinese names the date right behind the verb, Japanese names it first and the verb behind
it ("2026年10月20日付の請求書に代わるもの"). Before 2.8.1 only the Latin languages were read. The words are data
(locale_data/<code>.json, "replaced_letter"): "verb" and "of" for a date behind them, "after_date" for one in front.
"""
import re
from typing import Callable, List, Optional

from app.services import locale_rules

_GAP = r"[^.\n\u3002\uff01\uff1f!?]{0,80}?"
_AHEAD, _BEHIND = 40, 40


def _rules():
    behind, ahead = [], []
    for code, data in locale_rules.DATA.items():
        words = data.get("replaced_letter") or {}
        frag = lambda f: locale_rules._frag(code, f)
        if words.get("verb"):
            of = rf"(?:{frag(words['of'])})\s*" if words.get("of") else ""
            behind.append(re.compile(rf"(?:{frag(words['verb'])}){_GAP}{of}", re.IGNORECASE))
        if words.get("after_date"):
            ahead.append(re.compile(rf"(?:{frag(words['after_date'])})", re.IGNORECASE))
    return behind, ahead


BEHIND, AHEAD = _rules()


def found(text: str, latin: "re.Pattern", first_date: Callable[[str], Optional[object]]) -> List[str]:
    """ISO dates of the letters this one replaces: a date behind the words of `latin` (dates_service.REPLACES) and of
    the data languages, or in front of the words that close the sentence in Japanese and Chinese."""
    out: List[str] = []

    def take(part: str):
        d = first_date(part)
        if d and d.isoformat() not in out:
            out.append(d.isoformat())

    for rx in [latin, *BEHIND]:
        for m in rx.finditer(text):
            take(text[m.end():m.end() + (30 if rx is latin else _AHEAD)])
    for rx in AHEAD:
        for m in rx.finditer(text):
            start = max(text.rfind("\n", 0, m.start()) + 1, m.start() - _BEHIND)
            take(text[start:m.start()])
    return out
