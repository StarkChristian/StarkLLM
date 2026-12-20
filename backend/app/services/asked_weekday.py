"""The day a question for a weekday means, when the question does not name it (api/chat.py, weekday_calendar.py, weekday_fix.py).

"The work starts on 20 Ordibehesht 1406." ... "Which weekday is that?" MSI, 20 December 2026, qwen3.8:27b: 0 of 4 right. The
list of weekdays in the prompt and the check of the answer both look for a date, and neither the question nor the answer
"Saturday." has one. So the date is taken from what the user wrote before:

- the dates of the sentences that share the most words with the question, else those of the exchange before it, go into
  the list of weekdays the model reads (days);
- when there is no doubt which one is meant, a weekday that stands alone in the answer is put right too (sure).

The weekday is worked out by the calendar alone. Arabic and Persian escaped (scripts/check-languages.py)."""
import logging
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


def find(question: str, told: List[str], today: date, last_answer: str = "") -> Meant:
    """told: what the user wrote in this chat before the question, the oldest first."""
    from app.services import summary_check
    question = question or ""
    if not date_check.WEEKDAY_ASKED.search(question) or _dates(question, today) or relative_days.find(question):
        return NONE
    words = _words(date_check.WEEKDAY_ASKED.sub(" ", question))
    pieces = []                                     # (words shared, message, dates)
    for at, text in enumerate(told):
        for piece in summary_check._pieces(text or ""):
            dates = _dates(piece, today)
            if dates:
                pieces.append((len(words & _words(piece)), at, dates))
    best = max((p[0] for p in pieces), default=0)
    if best:
        top = [p for p in pieces if p[0] == best]
        found = [d for p in reversed(top) for d in p[2]]
        newer = [d for _, at, dates in pieces if at > top[-1][1] and len(told[at]) <= CORRECTION for d in dates]
    else:
        found, newer = _dates(told[-1] if told else "", today) + _dates(last_answer, today), []
    days = tuple(dict.fromkeys(d for d, _ in newer + found))[:MOST_DAYS]
    return Meant(days, days[0] if len(days) == 1 and all(certain for _, certain in newer + found) else None)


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
