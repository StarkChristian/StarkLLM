"""A wrong weekday beside its date is put right in the answer itself, as it is written (#633).

MSI 15 Dec 2026 (qwen3.8:27b), everyday kit: the note after the answer was right, the answer above it was not: "the trip
is on **Tuesday**, 21 January 2027." and then "Correction: 21 January 2027 is a Thursday." (en Q11); "12 January 2027.
... this is a **Thursday**." and "12 January 2027 is a Tuesday." (en Q15); the Persian "Thursday 18 Dey 1405" and the
note "Friday" (fa Q07). A wrong sentence followed by its correction confuses the reader. The weekday the answer writes
for a date (date_check.wrong_weekday_words: in front of it, behind it, in the next sentence pointing back to it, or the
one weekday of an answer to "which day of the week") is the calendar's matter, so the word is replaced by the right
one, in the language and the case it is written in. The date_check note then has nothing left to say about it.

The answer streams: Stream holds the text of a paragraph until it ends (or until a sentence ends after HOLD
characters), puts its weekdays right and lets it go. Never raises: when something fails, the text goes on unchanged.
"""
import re
from datetime import date
from typing import Optional

from app.services import date_check, date_facts
from app.services.locale_rules import normalize_digits

HOLD = 1200  # characters without the end of a paragraph: let go up to the last sentence end
_PREFIX = re.compile("^(?:\u064a\u0648\u0645|\u0631\u0648\u0632)\\s+")  # "day" in front of an Arabic or Persian weekday
_EN = [d.lower() for d in date_check._EN_DAYS]


def _right_word(written: str, right: int, language: Optional[str]) -> str:
    prefix = _PREFIX.match(written)
    base = written[prefix.end():] if prefix else written
    if len(base) == 1 and base in date_check._JA_DAYS:  # "(木)"
        new = date_check._JA_DAYS[right]
    elif base.lower() in _EN:
        new = date_check._EN_DAYS[right]
    else:
        new = date_check.weekday_name(right, language)
    if base[:1].isupper():
        new = new[:1].upper() + new[1:]
    elif base[:1].islower() and date_check._code(language) != "de":
        new = new[:1].lower() + new[1:]
    return (prefix.group(0) if prefix else "") + new


def fix(text: str, today: date, language: Optional[str], question: str = "") -> str:
    """The text with every wrong weekday beside its date replaced by the right one."""
    try:
        if not text or len(normalize_digits(text)) != len(text):
            return text
        day = date_facts.stated_today(question or "") or today
        out = text
        for _, right, (s, e) in sorted(date_check.wrong_weekday_words(text, day, question), key=lambda w: -w[2][0]):
            out = out[:s] + _right_word(out[s:e], right, language) + out[e:]
        return out
    except Exception:  # a check of its own may never cost the answer
        return text


class Stream:
    """Around a sanitizer of the answer stream (feed/finish): the same text, paragraph by paragraph, with its
    weekdays put right."""

    def __init__(self, inner, today: date, language: Optional[str], question: str = ""):
        self.inner, self.today, self.language, self.question = inner, today, language, question
        self.held = ""

    def __getattr__(self, name):  # copied, ... of the sanitizer
        return getattr(self.inner, name)

    def _let_go(self, upto: int) -> str:
        part, self.held = self.held[:upto], self.held[upto:]
        return fix(part, self.today, self.language, self.question)

    def feed(self, chunk: str) -> str:
        self.held += self.inner.feed(chunk)
        end = self.held.rfind("\n\n")
        if end >= 0:
            return self._let_go(end + 2)
        if len(self.held) > HOLD:
            stops = [m.end() for m in date_check._SENTENCE_STOP.finditer(self.held)]
            return self._let_go(stops[-1] if stops else len(self.held))
        return ""

    def finish(self) -> str:
        self.held += self.inner.finish()
        return self._let_go(len(self.held))


def wrap(sanitizer, today: date, language: Optional[str], question: str = ""):
    return Stream(sanitizer, today, language, question)
