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

from app.services import amount_facts, date_facts
from app.services.dates_service import DATE_PATTERNS, _parse, date_order

MAX_MONTHS = 4  # the months nearest to today, so a letter full of old dates does not fill the prompt
FAR = 400  # days: a date further from today than this is history (a birth date, a contract of 2019), not for counting
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

RULE = ("- CALENDAR: the weekday of a date is in the CALENDAR below, and the end of a period, the days left in a month\n"
        "  and the length of a month in the DATE FACTS below, both worked out by StarkLLM. Never work out a weekday or count\n"
        "  days yourself and never show such counting in the answer: look the day up and write only the result.\n"
        # MSI, 12 Dec 2026 (en): "This is derived from the DATE FACTS provided:"
        "  Write dates, weekdays and counts as plain facts: never name these lists, \"the system\" or \"system\n"
        "  information\", and never say where a date comes from. The day a \"notice period of the documents\" line\n"
        "  gives is the last day of the notice period (the earliest day the contract can end after notice given\n"
        "  today), never \"the end of the lease\" as such.\n")

# A Persian answer gives its dates in the Solar Hijri calendar (the rule of the app for Persian). MSI, 12 Dec 2026 (fa):
# answers put the Gregorian date first with the Solar Hijri one in brackets, a summary turned the contract's Solar Hijri
# start date into a Gregorian one, and 22 December 2026 was called a Monday (a Tuesday). Each date near today is written
# here in the Solar Hijri calendar with its Persian weekday, worked out by the program.
SOLAR_RULE = ("- PERSIAN DATES: the user writes Persian, so every date of the answer is a Solar Hijri date (day, Persian\n"
              "  month name, year), as in the list below; a Gregorian date may follow it in brackets, never come first. A\n"
              "  date a document writes in the Solar Hijri calendar is given as written, never as a Gregorian date. Take the\n"
              "  weekday from this list, never work it out.\n")
MAX_SOLAR_DATES = 12

# The weekday names of the answer languages, Monday first. MSI, 12 Dec 2026 (fr): 12 March 2027 was called "jeudi"
# (a Friday), although the DATE FACTS said Friday in English: the model translated, or counted, wrongly. So every date
# of the question, the passages and the DATE FACTS is listed with its weekday in the language of the question.
LOCAL_WEEKDAYS = {
    "German": "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag",
    "French": "lundi mardi mercredi jeudi vendredi samedi dimanche",
    "Spanish": "lunes martes mi\u00e9rcoles jueves viernes s\u00e1bado domingo",
    "Italian": "luned\u00ec marted\u00ec mercoled\u00ec gioved\u00ec venerd\u00ec sabato domenica",
    "Turkish": "Pazartesi Sal\u0131 \u00c7ar\u015famba Per\u015fembe Cuma Cumartesi Pazar",
    "Chinese": "\u661f\u671f\u4e00 \u661f\u671f\u4e8c \u661f\u671f\u4e09 \u661f\u671f\u56db \u661f\u671f\u4e94 "
               "\u661f\u671f\u516d \u661f\u671f\u65e5",
    "Japanese": "\u6708\u66dc\u65e5 \u706b\u66dc\u65e5 \u6c34\u66dc\u65e5 \u6728\u66dc\u65e5 \u91d1\u66dc\u65e5 "
                "\u571f\u66dc\u65e5 \u65e5\u66dc\u65e5",
    "Arabic": "\u0627\u0644\u0627\u062b\u0646\u064a\u0646 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621 "
              "\u0627\u0644\u0623\u0631\u0628\u0639\u0627\u0621 \u0627\u0644\u062e\u0645\u064a\u0633 "
              "\u0627\u0644\u062c\u0645\u0639\u0629 \u0627\u0644\u0633\u0628\u062a \u0627\u0644\u0623\u062d\u062f",
}
LOCAL_RULE = "- WEEKDAYS: write a weekday only as the list below gives it for its date, never translate or work it out.\n"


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


def _persian_weekdays() -> List[str]:
    from app.services.locale_rules import DATA
    names = {n: w for w, n in ((DATA.get("fa") or {}).get("jalali_weekdays") or {}).items()}
    return [names.get(i, WEEKDAYS[i]) for i in range(7)]


def solar_dates(today: date, *texts: Optional[str]) -> str:
    """Today and every date of the texts near today (at most MAX_SOLAR_DATES) with its weekday in the language of the
    question (texts[0]). For a Persian question SOLAR_RULE and "Gregorian = weekday, Solar Hijri date"; for German,
    French, Spanish, Italian, Turkish, Chinese, Japanese and Arabic LOCAL_RULE and "Gregorian = weekday"; "" for English
    and a question whose language is unclear."""
    from app.services.language_detect import language_of
    question = texts[0] if texts else ""
    solar = date_facts.calendar_of(question or "", "") == "solar"
    names = _persian_weekdays() if solar else (LOCAL_WEEKDAYS.get(language_of(question or "") or "") or "").split()
    if len(names) != 7:
        return ""
    from app.services.locale_rules import gregorian_to_jalali
    found = [today] + [d for t in texts for d in date_facts.dates_in(t or "") if abs((d - today).days) <= FAR]
    lines = []
    for d in list(dict.fromkeys(found))[:MAX_SOLAR_DATES]:
        line = f"- {d.day} {calendar.month_name[d.month]} {d.year} = {names[d.weekday()]}"
        if solar:
            jy, jm, jd = gregorian_to_jalali(d)
            line += f" {jd} {date_facts.PERSIAN_MONTHS[jm - 1]} {jy}"
        lines.append(line + (" (today)" if d == today else ""))
    if solar:
        return SOLAR_RULE + "SOLAR HIJRI DATES (worked out by StarkLLM):\n" + "\n".join(lines) + "\n"
    return LOCAL_RULE + "WEEKDAY NAMES (worked out by StarkLLM):\n" + "\n".join(lines) + "\n"


def prompt_part(today: date, *texts: Optional[str]) -> str:
    """RULE, the CALENDAR and the DATE FACTS (date_facts.py), the Solar Hijri dates of a Persian question and the order
    of the amounts of a comparison (amount_facts.py) for the system prompt, or "" without a date near today and
    without a period. texts: the question first, then the passages. A date the question names as today ("Today is
    Tuesday, December 8, 2026") is the today of both blocks (MSI test of 12 Dec 2026)."""
    question = texts[0] if texts else ""
    named = date_facts.stated_today(question or "")
    section = calendar_section(named or today, *texts)
    facts = date_facts.section(today, question or "", "\n".join(t or "" for t in texts[1:]))
    # which of the amounts is larger (amount_facts.py), for a question that compares them
    # the weekdays of the dates of the question, the passages and the DATE FACTS, in the language of the question
    local = solar_dates(named or today, *texts, facts) if section or facts else ""
    return ((RULE + section + facts if section or facts else "") + local
            + amount_facts.section(question or "", "\n".join(t or "" for t in texts[1:])))
