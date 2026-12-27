"""The day a question for a weekday means, when the question does not name it (api/chat.py, weekday_calendar.py, weekday_fix.py).

"The work starts on 20 Ordibehesht 1406." ... "Which weekday is that?" MSI, 20 December 2026, qwen3.8:27b: 0 of 4 right. The
list of weekdays in the prompt and the check of the answer both look for a date, and neither the question nor the answer
"Saturday." has one. So the date is taken from what the user wrote before:

- the dates of the sentences that share the most words with the question, else those of the exchange before it, go into
  the list of weekdays the model reads (days);
- when there is no doubt which one is meant, a weekday that stands alone in the answer is put right too (sure). A question
  that names something those sentences do not speak of ("Which weekday is Christmas?") leaves the answer as it is.

The weekday is worked out by the calendar alone. Arabic and Persian escaped (scripts/check-languages.py)."""
import logging
import re
from datetime import date
from typing import List, NamedTuple, Optional, Tuple

from app.services import date_check, relative_days

logger = logging.getLogger(__name__)
MOST_DAYS = 4
MOST_MESSAGES = 400
CORRECTION = 200           # characters: a newer short message with another date may have changed the day


class Meant(NamedTuple):
    days: Tuple[date, ...]
    sure: Optional[date]


NONE = Meant((), None)


def _dates(text: str, today: date) -> List[Tuple[date, bool]]:
    """(day, certain) for every date of the text; not certain without its year or in the Islamic calendar."""
    from app.services.locale_rules import normalize_digits
    out = {}
    for _, _, days, islamic in date_check._all_dates(normalize_digits(text or ""), today):
        out.setdefault(days[0], len(days) == 1 and not islamic)
    return list(out.items())


def _words(text: str) -> set:
    from app.services import summary_check, summary_tidy
    return summary_check._words(text) - summary_check._words(" ".join(summary_tidy.weekday_words(text)))


# words a question for a weekday may have without naming anything: which, what, that, day, is (shortened as _words does)
_POINTING = _words("which what that this then does will would was were falls fall date day and welcher welches welchen welchem dieser dieses "
                   "denn f\u00e4llt tag datum quel quelle cela tombe jour date donc qu\u00e9 cu\u00e1l esto eso cae d\u00eda fecha che quale questo quello cade giorno "
                   "data g\u00fcn g\u00fcn\u00fc hangi tarih denk geliyor "
                   "\u0648\u0623\u064a \u0647\u0630\u0627 \u0630\u0644\u0643 \u064a\u0648\u0645 \u064a\u0648\u0627\u0641\u0642 \u0627\u0644\u062a\u0627\u0631\u064a\u062e \u0631\u0648\u0632 \u0627\u0633\u062a \u0686\u0647 \u0622\u0646 \u0627\u06cc\u0646 \u0634\u0648\u062f \u0645\u06cc\u200c\u0634\u0648\u062f \u0627\u0641\u062a\u062f \u0645\u06cc\u200c\u0627\u0641\u062a\u062f \u062a\u0627\u0631\u06cc\u062e")
_CJK_POINTING = re.compile("[\u90a3\u8fd9\u5929\u662f\u7684\u5462\u554a\u65e5\u305d\u308c\u306e\u3053\u3067\u3059\u304b\u306f\u307e\u308a\u3057\u305f\u306b\u3092\u304c\u5f00\u59cb\uff1f\u3002\\s]+")


def _named(words: set) -> set:
    """The words of a question that name what it is about."""
    return {w for w in words - _POINTING if _CJK_POINTING.sub("", w)}


def find(question: str, told: List[str], today: date, last_answer: str = "") -> Meant:
    """told: what the user wrote in this chat before the question, the oldest first."""
    from app.services import summary_check
    question = question or ""
    if not date_check.WEEKDAY_ASKED.search(question) or _dates(question, today) or relative_days.find(question):
        return NONE
    words = _words(date_check.WEEKDAY_ASKED.sub(" ", question))
    pieces = []                                     # (words shared, message, dates, its words)
    for at, text in enumerate(told):
        for piece in summary_check._pieces(text or ""):
            dates = _dates(piece, today)
            if dates:
                own = _words(piece)
                pieces.append((len(words & own), at, dates, own))
    best = max((p[0] for p in pieces), default=0)
    if best:
        top = [p for p in pieces if p[0] == best]
        found = [d for p in reversed(top) for d in p[2]]
        newer = [d for _, at, dates, _ in pieces if at > top[-1][1] and len(told[at]) <= CORRECTION for d in dates]
    else:
        found, newer = _dates(told[-1] if told else "", today) + _dates(last_answer, today), []
    days = tuple(dict.fromkeys(d for d, _ in newer + found))[:MOST_DAYS]
    named = _named(words)
    known = not named or 2 * max((len(named & p[3]) for p in pieces if p[0] == best), default=0) > len(named)
    return Meant(days, days[0] if known and len(days) == 1 and all(certain for _, certain in newer + found) else None)


def of(ct, question: str) -> Meant:
    """The day meant by the question of this turn; never in the way of the answer."""
    try:
        if not date_check.WEEKDAY_ASKED.search(question or "") or not ct.chat_obj:
            return NONE
        from app.db import models
        rows = (ct.db.query(models.Message.role, models.Message.content).filter(models.Message.chat_id == ct.chat_obj.id)
                .order_by(models.Message.created_at.desc(), models.Message.id.desc()).limit(MOST_MESSAGES).all())[::-1]
        if rows and rows[-1][0] == "user" and (rows[-1][1] or "").strip() == question.strip():
            rows = rows[:-1]
        answers = [text for role, text in rows[-2:] if role == "assistant"]
        return find(question, [text or "" for role, text in rows if role == "user"], ct._today, answers[-1] if answers else "")
    except Exception as e:  # noqa: BLE001 - the answer comes without the help
        logger.warning(f"the day of the question not found: {e}")
        return NONE


def text(meant: Meant) -> str:
    """The days for the list of weekdays of the prompt (weekday_calendar.prompt_part)."""
    return "\n".join(f"{d.day} {date_check._EN_MONTHS[d.month - 1]} {d.year}" for d in meant.days)


def wrong(answer: str, day: Optional[date], today: date) -> List[Tuple[int, int]]:
    """The places of the weekday in an answer that names one weekday and no date, when the day meant has another one."""
    from app.services.locale_rules import normalize_digits
    answer = normalize_digits(answer or "")
    if day is None or date_check._all_dates(answer, today) or relative_days.find(answer):
        return []
    words = [(date_check._weekday_index(m.group(0)), m.start(), m.end()) for m in date_check._WEEKDAY.finditer(answer)]
    words = [w for w in words if w[0] is not None]
    return [w[1:] for w in words] if len({w[0] for w in words}) == 1 and words[0][0] != day.weekday() else []
