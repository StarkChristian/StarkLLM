"""A wrong weekday beside its date is put right in the answer itself, as it is written (#633).

MSI 15 Dec 2026 (qwen3.8:27b), everyday kit: the note after the answer was right, the answer above it was not: "the trip
is on **Tuesday**, 21 January 2027." and then "Correction: 21 January 2027 is a Thursday." (en Q11); "12 January 2027.
... this is a **Thursday**." and "12 January 2027 is a Tuesday." (en Q15); the Persian "Thursday 18 Dey 1405" and the
note "Friday" (fa Q07). A wrong sentence followed by its correction confuses the reader. The weekday the answer writes
for a date (date_check.wrong_weekday_words: in front of it, behind it, in the next sentence pointing back to it, or the
one weekday of an answer to "which day of the week") is the calendar's matter, so the word is replaced by the right
one, in the language and the case it is written in. The date_check note then has nothing left to say about it.

The answer streams: Stream gives it out sentence by sentence, read with the text before it, and holds a sentence only
while its weekday may belong to a date still to come (see Stream). Never raises: when something fails, the text goes on unchanged.
"""
import re
from datetime import date
from typing import Optional

from app.services import harness_switches
from app.services import asked_weekday, date_check, date_facts, day_count_fix, relative_weekday
from app.services.locale_rules import normalize_digits

HOLD = 1200  # characters without the end of a paragraph: let go up to the last sentence end
CONTEXT = 300  # characters given out before, read with the next sentence
_PREFIX = re.compile("^(?:\u064a\u0648\u0645|\u0631\u0648\u0632)\\s+")  # "day" in front of an Arabic or Persian weekday
# "today is 20 December 2026 and is which-day": the Persian question word given back as if it were the weekday (qwen3:8b,
# 20 Dec 2026). Only in a sentence that begins with "today" and asks nothing.
_WHICH_DAY = re.compile("((?:^|[.!\\n])\\s*\u0627\u0645\u0631\u0648\u0632\\b[^.!?\\n\u061f]*?)\u0686\u0646\u062f[\\s\u200c]?\u0634\u0646\u0628\u0647(?=\\s+\u0627\u0633\u062a\\s*(?:[.!\\n]|$))")
# "today is 20 Dey 2026": a month of the Persian calendar beside the year of the other one; the day of the month and the
# year are today's, so the month is meant as today's too. A real Persian date has another year (1405).
_FA_MONTHS = ("\u0698\u0627\u0646\u0648\u06cc\u0647", "\u0641\u0648\u0631\u06cc\u0647", "\u0645\u0627\u0631\u0633", "\u0622\u0648\u0631\u06cc\u0644", "\u0645\u0647", "\u0698\u0648\u0626\u0646", "\u0698\u0648\u0626\u06cc\u0647", "\u0627\u0648\u062a", "\u0633\u067e\u062a\u0627\u0645\u0628\u0631", "\u0627\u06a9\u062a\u0628\u0631", "\u0646\u0648\u0627\u0645\u0628\u0631", "\u062f\u0633\u0627\u0645\u0628\u0631")
_MIXED_MONTH = re.compile("((?:^|[.!\\n])\\s*\u0627\u0645\u0631\u0648\u0632\\b[^.!?\\n\u061f]{0,40}?([0-9\u06f0-\u06f9]{1,2})\\s+)(?:\u0641\u0631\u0648\u0631\u062f\u06cc\u0646|\u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a|\u062e\u0631\u062f\u0627\u062f|\u062a\u06cc\u0631|\u0645\u0631\u062f\u0627\u062f|\u0634\u0647\u0631\u06cc\u0648\u0631|\u0645\u0647\u0631|\u0622\u0628\u0627\u0646|\u0622\u0630\u0631|\u062f\u06cc|\u0628\u0647\u0645\u0646|\u0627\u0633\u0641\u0646\u062f)(?=\\s+([0-9\u06f0-\u06f9]{4})\\b)")
_EN = [d.lower() for d in date_check._EN_DAYS]


def _language_of_word(word: str, language: Optional[str]) -> Optional[str]:
    """The language the wrong weekday is written in: a Persian answer taken for an Arabic one got an Arabic weekday
    (qwen3:8b, 20 Dec 2026). language when the word is one of its own, or of none."""
    def has(code):
        return any(fold(word) == fold(date_check.weekday_name(i, code)) for i in range(7))
    return language if has(language) else next((c for c in date_check.TEXTS if has(c)), language)


def fold(word: str) -> str:
    return re.sub("[\u200c\\s]+", "", word).lower()


def _right_word(written: str, right: int, language: Optional[str]) -> str:
    prefix = _PREFIX.match(written)
    base = written[prefix.end():] if prefix else written
    if len(base) == 1 and base in date_check._JA_DAYS:  # "(木)"
        new = date_check._JA_DAYS[right]
    elif base.lower() in _EN:
        new = date_check._EN_DAYS[right]
    else:
        new = date_check.weekday_name(right, _language_of_word(base, language))
    if base[:1].isupper():
        new = new[:1].upper() + new[1:]
    elif base[:1].islower() and date_check._code(language) != "de":
        new = new[:1].lower() + new[1:]
    return (prefix.group(0) if prefix else "") + new


def fix(text: str, today: date, language: Optional[str], question: str = "", start: int = 0,
        passages: str = "", mine=None, meant: Optional[date] = None) -> str:
    """The text with every wrong weekday beside its date, or beside "tomorrow", replaced by the right one,
    and a miscounted number of days left; only from start on (the text before it was given out already and is there to
    be read with it). mine: the dates of the user (user_dates.py); one given back with another month comes first.
    meant: the day a question for a weekday means without naming it (asked_weekday.py)."""
    if not harness_switches.on("weekday_fix"):
        return text
    if mine:
        text = mine.fix(text)
    try:
        if not text or len(normalize_digits(text)) != len(text):
            return text
        day = date_facts.stated_today(question or "") or today
        out = text
        mixed = _MIXED_MONTH.search(text)
        if mixed and mixed.start(1) >= start and (int(mixed.group(2)), int(mixed.group(3))) == (day.day, day.year):
            return fix(text[:mixed.end(1)] + _FA_MONTHS[day.month - 1] + text[mixed.end():], today, language, question, start, passages)
        which = _WHICH_DAY.search(text)
        if which and which.start(1) >= start and all(day in d[2] for d in date_check._all_dates(which.group(1), day)):
            return fix(text[:which.end(1)] + date_check.weekday_name(day.weekday(), "fa") + text[which.end():], today, language, question, start, passages)
        wrong = {place: right for _, right, place in date_check.wrong_weekday_words(text, day, question)}
        for right, s, e in relative_weekday.wrong(text, day, language, question, passages):
            wrong.setdefault((s, e), right)
        wrong.update({place: meant.weekday() for place in asked_weekday.wrong(text, meant, day)})
        for (s, e), right in sorted(wrong.items(), reverse=True):
            if s < start:
                continue
            out = out[:s] + _right_word(out[s:e], right, language) + out[e:]
        return day_count_fix.fix(out, today, question, start)
    except Exception:  # a check of its own may never cost the answer
        return text


class Stream:
    """Around a sanitizer of the answer stream (feed/finish): the same text, with its weekdays put right, given out
    sentence by sentence as it comes (the chat shows and stores the answer while it is written). A sentence is read
    with the text given out before it (CONTEXT characters), so "12 January 2027. That day is a Monday." is put right
    in the second sentence. Held longer: a sentence with a weekday and no date yet (the date may follow: "is on
    Tuesday. ... 21 January 2027"), and the answer to a question which day of the week (the one weekday may stand far
    from its date), each until the paragraph ends or HOLD characters."""

    def __init__(self, inner, today: date, language: Optional[str], question: str = "", passages: str = "", mine=None, meant=None):
        self.inner, self.today, self.language, self.question = inner, today, language, question
        self.passages, self.mine, self.given = passages, mine, ""
        self.held, self.before, self.meant = "", "", meant
        self.asked = bool(date_check.WEEKDAY_ASKED.search(question or ""))

    def __getattr__(self, name):  # copied, ... of the sanitizer
        return getattr(self.inner, name)

    def _let_go(self, upto: int) -> str:
        part, self.held = self.held[:upto], self.held[upto:]
        if self.mine:
            part = self.mine.fix(part, self.given)
            self.given += part
        whole = fix(self.before + part, self.today, self.language, self.question, len(self.before), self.passages, meant=self.meant)
        out = whole[len(self.before):]
        self.before = (self.before + out)[-CONTEXT:]
        return out

    def _waits(self, part: str) -> bool:
        """A weekday without a date yet: the date may come in the next sentence."""
        if self.asked or (self.mine and self.mine.maybe(part)):
            return True
        text = normalize_digits(part)
        words = [m for m in date_check._WEEKDAY.finditer(text) if date_check._weekday_index(m.group(0)) is not None]
        return bool(words) and not date_check._all_dates(text, self.today)

    def feed(self, chunk: str) -> str:
        self.held += self.inner.feed(chunk)
        end = self.held.rfind("\n\n")
        if end >= 0:
            return self._let_go(end + 2)
        stops = [m.end() for m in date_check._SENTENCE_STOP.finditer(self.held)]
        if not stops:
            return self._let_go(len(self.held)) if len(self.held) > HOLD else ""
        if len(self.held) <= HOLD and self._waits(self.held[:stops[-1]]):
            return ""
        return self._let_go(stops[-1])

    def finish(self) -> str:
        self.held += self.inner.finish()
        return self._let_go(len(self.held))


def wrap(sanitizer, today: date, language: Optional[str], question: str = "", passages: str = "", mine=None, meant=None):
    if not harness_switches.on("weekday_fix"):
        return sanitizer
    return Stream(sanitizer, today, language, question, passages, mine, meant)
