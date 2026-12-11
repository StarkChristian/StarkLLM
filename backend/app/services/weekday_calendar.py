"""The weekdays of the months a question is about, worked out by the program and given to the model.

MSI test of 11 Dec 2026 (qwen3.8:27b, de P6, a deadline "on the fourth day after posting"): the model counted the
weekdays itself, inside the answer, for about sixty lines ("29.12.2026 ist ein Mittwoch? Nein ... Wart"), and got them
wrong: 23.11.2026 is a Monday, not a Tuesday, and 28.12.2026 a Monday, not a Friday. The filter for leaked reasoning
(answer_midreasoning.py) did not catch it, because the lines were a list. So the program writes the calendar: one line
per weekday of every month that holds a date of the question or the passages, and of the month after it (a period of
"one month" ends there). The model looks a weekday up instead of counting.
"""
import calendar
from datetime import date
from typing import Iterable, List, Optional

from app.services.dates_service import DATE_PATTERNS, _parse, date_order

MAX_MONTHS = 4  # the months nearest to today, so a letter full of old dates does not fill the prompt
FAR = 400  # days: a date further from today than this is history (a birth date, a contract of 2019), not for counting
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

RULE = ("- CALENDAR: the weekday of a date is in the CALENDAR below, worked out by StarkLLM. Never work out a weekday or\n"
        "  count days yourself and never show such counting in the answer: look the day up in the CALENDAR and write only\n"
        "  the result.\n")


def dates_in(text: str) -> List[date]:
    """Every date written in the text (the patterns of dates_service: 23.11.2026, 23 November 2026, 2026-11-23 ...)."""
    if not text:
        return []
    order = date_order(text)
    found = (_parse(m, order) for p in DATE_PATTERNS for m in p.finditer(text))
    return [d for d in found if d]


def _next(year: int, month: int):
    return (year + 1, 1) if month == 12 else (year, month + 1)


def months_for(dates: Iterable[date], today: date) -> List[tuple]:
    """The months to show: those of the dates near today, each with the month after it, at most MAX_MONTHS of them,
    the nearest to today first chosen, then listed in calendar order."""
    months = set()
    for d in dates:
        if abs((d - today).days) > FAR:
            continue
        months.add((d.year, d.month))
        months.add(_next(d.year, d.month))
    if not months:
        return []
    months.add((today.year, today.month))
    distance = lambda ym: abs((date(ym[0], ym[1], 15) - today).days)
    return sorted(sorted(months, key=distance)[:MAX_MONTHS])


def month_block(year: int, month: int) -> str:
    """One month, one line per weekday: "Monday: 2, 9, 16, 23, 30"."""
    days = calendar.monthrange(year, month)[1]
    lines = [f"{calendar.month_name[month]} {year}:"]
    for wd, name in enumerate(WEEKDAYS):
        numbers = [str(d) for d in range(1, days + 1) if date(year, month, d).weekday() == wd]
        lines.append(f"  {name}: {', '.join(numbers)}")
    return "\n".join(lines)


def calendar_section(today: date, *texts: Optional[str]) -> str:
    """The CALENDAR block for the prompt, or "" when no text holds a date near today (the prompt stays as it was)."""
    months = months_for([d for t in texts for d in dates_in(t or "")], today)
    if not months:
        return ""
    return ("CALENDAR (worked out by StarkLLM; today is "
            f"{WEEKDAYS[today.weekday()]}, {today.isoformat()}):\n" + "\n".join(month_block(y, m) for y, m in months) + "\n")


def prompt_part(today: date, *texts: Optional[str]) -> str:
    """RULE and the CALENDAR for the system prompt, or "" without a date near today."""
    section = calendar_section(today, *texts)
    return RULE + section if section else ""
