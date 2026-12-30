"""The weekdays of the months a question is about, worked out by the program and given to the model.

MSI test of 11 Dec 2026 (qwen3.8:27b, de P6, a deadline "on the fourth day after posting"): the model counted the
weekdays itself, inside the answer, for about sixty lines ("29.12.2026 ist ein Mittwoch? Nein ... Wart"), and got them
wrong: 23.11.2026 is a Monday, not a Tuesday, and 28.12.2026 a Monday, not a Friday. The filter for leaked reasoning
(answer_midreasoning.py) did not catch it, because the lines were a list. So the program writes the calendar: one line
per weekday of every month that holds a date of the question or the passages, and of the month after it (a period of
"one month" ends there). The model looks a weekday up instead of counting.
"""
import calendar
import re
from datetime import date
from typing import Iterable, List, Optional

from app.services import amount_facts, contract_end, date_facts, net_pay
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
# MSI test of 2.8.1-beta.3 (13 Dec 2026, fa Q4 "how many days are left until the bill is due"): the count, 9 days, was
# right, and the due date was given as "Sunday 22 Azar 1405 (Monday 22 December 2026)": the Solar Hijri date of the line
# of today with the Gregorian day number of the due date and a weekday of neither. The lines were "13 December 2026 =
# Sunday 22 Azar 1405 (today)" and "22 December 2026 = Tuesday 1 Dey 1405": the number 22 in both, today marked only at
# its end. Now each line is one day, written as the answer writes it, Solar Hijri date first with its Persian weekday
# and the Gregorian date in Persian in brackets, then the English weekday and how far it is from today; the line of
# today starts with "today".
# MSI, 19 Dec 2026 (2.8.3, fa): "change the start date to 11 March 2027" wrote "21 Esfand 1405" into the file: "every date
# of the answer is a Solar Hijri date" asked for the conversion, and the tool turn had no line for it (it is 20 Esfand).
# The date the user gives is the user's; KEEP_RULE stands for every language, in front of the rules of the calendars.
KEEP_RULE = ("- DATES THE USER WRITES: a date of the user's message stays in the calendar the user wrote it in, in the answer\n"
             "  and above all in a file, a letter or a tool call: never convert it unless the user asks for another calendar.\n"
             "  When the user does ask, take the converted date from the lists below, never work it out yourself.\n")
SOLAR_RULE = ("- PERSIAN DATES: the user writes Persian, so every date of the answer that comes from a document or that you\n"
              "  give yourself (not one the user wrote in another calendar) is a Solar Hijri date, written as the\n"
              "  list below gives it before the \"=\": weekday, day, Persian month name, year, and the Gregorian date in\n"
              "  brackets behind it. A date a document writes in the Solar Hijri calendar is given as written, never as a\n"
              "  Gregorian date. Each line is one day: never take the weekday or a date of one line for the date of\n"
              "  another. The line that starts with \"today\" is today, never a date of a document (a due date, a deadline).\n")
MAX_SOLAR_DATES = 12

# The weekday names of the answer languages, Monday first. MSI, 12 Dec 2026 (fr): 12 March 2027 was called "jeudi"
# (a Friday), although the DATE FACTS said Friday in English: the model translated, or counted, wrongly. So every date
# of the question, the passages and the DATE FACTS is listed with its weekday in the language of the question.
LOCAL_WEEKDAYS = {
    "German": "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag",
    "French": "lundi mardi mercredi jeudi vendredi samedi dimanche",
    "Spanish": "lunes martes mi\u00e9rcoles jueves viernes s\u00e1bado domingo",
    "Italian": "luned\u00ec marted\u00ec mercoled\u00ec gioved\u00ec venerd\u00ec sabato domenica",
    "Portuguese": "segunda-feira ter\u00e7a-feira quarta-feira quinta-feira sexta-feira s\u00e1bado domingo",
    "Russian": "\u043f\u043e\u043d\u0435\u0434\u0435\u043b\u044c\u043d\u0438\u043a \u0432\u0442\u043e\u0440\u043d\u0438\u043a \u0441\u0440\u0435\u0434\u0430 \u0447\u0435\u0442\u0432\u0435\u0440\u0433 \u043f\u044f\u0442\u043d\u0438\u0446\u0430 \u0441\u0443\u0431\u0431\u043e\u0442\u0430 \u0432\u043e\u0441\u043a\u0440\u0435\u0441\u0435\u043d\u044c\u0435",
    "Ukrainian": "\u043f\u043e\u043d\u0435\u0434\u0456\u043b\u043e\u043a \u0432\u0456\u0432\u0442\u043e\u0440\u043e\u043a \u0441\u0435\u0440\u0435\u0434\u0430 \u0447\u0435\u0442\u0432\u0435\u0440 \u043f\u2019\u044f\u0442\u043d\u0438\u0446\u044f \u0441\u0443\u0431\u043e\u0442\u0430 \u043d\u0435\u0434\u0456\u043b\u044f",
    "Hindi": "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार",
    "Turkish": "Pazartesi Sal\u0131 \u00c7ar\u015famba Per\u015fembe Cuma Cumartesi Pazar",
    "Chinese": "\u661f\u671f\u4e00 \u661f\u671f\u4e8c \u661f\u671f\u4e09 \u661f\u671f\u56db \u661f\u671f\u4e94 "
               "\u661f\u671f\u516d \u661f\u671f\u65e5",
    "Japanese": "\u6708\u66dc\u65e5 \u706b\u66dc\u65e5 \u6c34\u66dc\u65e5 \u6728\u66dc\u65e5 \u91d1\u66dc\u65e5 "
                "\u571f\u66dc\u65e5 \u65e5\u66dc\u65e5",
    "Arabic": "\u0627\u0644\u0627\u062b\u0646\u064a\u0646 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621 "
              "\u0627\u0644\u0623\u0631\u0628\u0639\u0627\u0621 \u0627\u0644\u062e\u0645\u064a\u0633 "
              "\u0627\u0644\u062c\u0645\u0639\u0629 \u0627\u0644\u0633\u0628\u062a \u0627\u0644\u0623\u062d\u062f",
}
# Indonesian, apart from LOCAL_WEEKDAYS: whoever reads those names as plain words in any text (date_check, summary_tidy)
# would take the Turkish "senin" (your) for Monday and "minggu" (week) for Sunday; date_check reads them by its own rule
ID_WEEKDAYS = "Senin Selasa Rabu Kamis Jumat Sabtu Minggu"


def local_names(language: Optional[str]) -> List[str]:
    """The seven weekday names of a language by its English name ("German", "Indonesian"), [] when it has none here."""
    return (ID_WEEKDAYS if language == "Indonesian" else LOCAL_WEEKDAYS.get(language or "") or "").split()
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
    # "month" before the name: "..., 27" + a new line + "January 2027:" was read as the date 27 January 2027
    lines = [f"month {calendar.month_name[month]} {year}:"]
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


def _persian_months() -> List[str]:
    """The Gregorian months in Persian (locale_data/fa.json), January first."""
    from app.services.locale_rules import DATA
    names = {}
    for name, number in ((DATA.get("fa") or {}).get("months") or {}).items():
        names.setdefault(number, name)
    return [names.get(i, calendar.month_name[i]) for i in range(1, 13)]


def _from_today(d: date, today: date) -> str:
    days = (d - today).days
    if days == 0:
        return "today"
    if abs(days) == 1:
        return "tomorrow" if days > 0 else "yesterday"
    return f"in {days} days" if days > 0 else f"{-days} days ago"


def _solar_line(d: date, today: date, names: List[str], relative: bool = True) -> str:
    """One day for a Persian answer: "- <weekday> 1 Dey 1405 (22 <December> 2026) = Tuesday, 22 December 2026, in 9 days"
    (Persian words), today as "- today: ...". relative: False leaves out "in 9 days"."""
    from app.services.locale_rules import gregorian_to_jalali
    jy, jm, jd = gregorian_to_jalali(d)
    persian = (f"{names[d.weekday()]} {jd} {date_facts.PERSIAN_MONTHS[jm - 1]} {jy} "
               f"({d.day} {_persian_months()[d.month - 1]} {d.year})")
    english = f"{WEEKDAYS[d.weekday()]}, {d.day} {calendar.month_name[d.month]} {d.year}"
    if d == today:
        return f"- today: {persian} = {english}"
    return f"- {persian} = {english}" + (f", {_from_today(d, today)}" if relative else "")


def _asks_islamic(question: Optional[str]) -> bool:
    """The question names the Islamic calendar (Arabic "hijri", Persian "qamari")."""
    return bool(re.search("\u0647\u062c\u0631\u064a|\u0642\u0645\u0631\u06cc|\\bhijri\\b", question or "", re.I))


def _asks_weekday(question: Optional[str]) -> bool:
    from app.services.date_check import WEEKDAY_ASKED
    return bool(WEEKDAY_ASKED.search(question or ""))


def solar_dates(today: date, *texts: Optional[str]) -> str:
    """Today and every date of the texts near today (at most MAX_SOLAR_DATES) with its weekday in the language of the
    question (texts[0]). For a Persian question SOLAR_RULE and one line per day (_solar_line); for German,
    French, Spanish, Italian, Turkish, Chinese, Japanese and Arabic LOCAL_RULE and "Gregorian = weekday"; "" for English
    and a question whose language is unclear, and when a text in another language alone is asked for ("write a letter in
    German")."""
    from app.services.language_detect import language_of
    from app.services.language_wish import asked_languages
    question = texts[0] if texts else ""
    wished = asked_languages(question or "")
    if wished and language_of(question or "") not in wished:
        return ""
    solar = date_facts.calendar_of(question or "", "") == "solar"
    names = _persian_weekdays() if solar else local_names(language_of(question or ""))
    if not names and language_of(question or "") == "English" and _asks_weekday(question):
        names = list(WEEKDAYS)  # #633: the weekday asked for, from the list (en Q11/Q15 got it wrong from the CALENDAR)
    if len(names) != 7:
        return ""
    found = [today] + date_facts.dates_in(question or "")  # the user's own dates also when they are far away
    found += [d for t in texts for d in date_facts.dates_in(t or "") if abs((d - today).days) <= FAR]
    islamic = _asks_islamic(question)
    # a question that counts the days between two of its dates (a line "- from <day> to <day>: N days" in the DATE
    # FACTS): no "in N days" from today beside its dates. Topol, 2.9.0-beta.1 (23 Dec 2026, gemma3:4b): "from 20 Bahman
    # 1405 to 15 Farvardin 1406, how many days?" was answered with 102, the "in 102 days" of the second date, not 54
    relative = not re.search(r"^- from (?!today)", "\n".join(t or "" for t in texts), re.M)
    lines = []
    for d in list(dict.fromkeys(found))[:MAX_SOLAR_DATES]:
        if solar:
            lines.append(_solar_line(d, today, names, relative) + (f" = {date_facts.say(d, 'islamic')}" if islamic else ""))
            continue
        line = f"- {d.day} {calendar.month_name[d.month]} {d.year} = {names[d.weekday()]}" + (f" = {date_facts.say(d, 'islamic')}" if islamic else "")
        lines.append(line + (" (today)" if d == today else ""))
    if solar:
        return SOLAR_RULE + "SOLAR HIJRI DATES (worked out by StarkLLM):\n" + "\n".join(lines) + "\n"
    return LOCAL_RULE + "WEEKDAY NAMES (worked out by StarkLLM):\n" + "\n".join(lines) + "\n"


def prompt_part(today: date, *texts: Optional[str], workspace=None) -> str:
    """RULE, the CALENDAR and the DATE FACTS (date_facts.py), the Solar Hijri dates of a Persian question and the order
    of the amounts of a comparison (amount_facts.py) for the system prompt, or "" without a date and
    without a period. texts: the question first, then the passages. A date the question names as today ("Today is
    Tuesday, December 8, 2026") is the today of both blocks (MSI test of 12 Dec 2026)."""
    question = texts[0] if texts else ""
    named = date_facts.stated_today(question or "")
    section = calendar_section(named or today, *texts)
    facts = date_facts.section(today, question or "", "\n".join(t or "" for t in texts[1:]))
    # which of the amounts is larger (amount_facts.py), for a question that compares them
    # the weekdays of the dates of the question, the passages and the DATE FACTS, in the language of the question
    given = bool(date_facts.dates_in(question or ""))
    local = (KEEP_RULE if given else "") + (solar_dates(named or today, *texts, facts) if section or facts or given else "")
    passages = "\n".join(t or "" for t in texts[1:])
    # net pay from the passages and the whole payslips (#571, #634); the end of the minimum term and the notice period
    # of a contract, kept apart (contract_end.py, #619)
    return ((RULE + section + facts if section or facts else "") + local
            + amount_facts.section(question or "", passages)
            + net_pay.section(question or "", passages + "\n" + net_pay.whole_documents(question or "", workspace))
            + contract_end.section(named or today, question or "", passages, date_facts.calendar_of(question or "", passages)))
