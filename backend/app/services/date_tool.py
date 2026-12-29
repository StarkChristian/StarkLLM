"""The date calculator of the chat: a tool the model calls, run by the engine itself, and the same sums as plain lines
for the DATE FACTS of the prompt (date_facts.py), which every model gets, also one that never writes a tool call.

Why: date_math.py. The tool only reads the calendar, on this PC, so it needs no yes of the user and no approval card:
when the model's answer is a call of it, the engine works the call out, hands the result back as a note and the model
answers from it (api/chat.py, the place where a call for a missing file is refused). It is offered only for a message
that holds something to count (a date, a period, a weekday), so other questions stay free of it.

Results are written in English like the other facts of the prompt, each day with its ISO form and its weekday; for
Persian also as Persian is written (weekday, day, month name and year in Persian digits; the names of
locale_data/fa.json as the SOLAR HIJRI DATES of weekday_calendar.py use them). Public holidays are never counted, and
every result with working days says so.
"""
import calendar
import json
import re
from datetime import date
from typing import List, NamedTuple, Optional, Tuple

from app.services import date_facts, date_math, locale_rules, weekday_calendar
from app.services.letter_lines import _PERSIAN_DIGITS
from app.services.locale_rules import normalize_digits

NAME = "date_calculator"
HOLIDAYS = "public holidays not counted"
_OPERATIONS = ("add_days", "deadline", "days_between", "date_info", "month_length")
SCHEMA = {
    "name": NAME,
    "description": ("Exact calendar sums by StarkLLM, Gregorian and Solar Hijri (Persian). Call it whenever the answer "
                    "needs a date worked out: a date plus or minus days, a deadline (\"within N days of receipt\"), "
                    "working days, the days between two dates, the weekday of a date, the length of a month, a date in "
                    "the other calendar."),
    "parameters": {
        "type": "object",
        "properties": {
            "operation": {"type": "string", "enum": list(_OPERATIONS)},
            "date": {"type": "string", "description": "YYYY-MM-DD, Solar Hijri as 1405-09-27, \"today\", or a weekday "
                                                      "name (\"Monday\") when only a weekday is known"},
            "date2": {"type": "string", "description": "the second date, for days_between"},
            "days": {"type": "integer", "description": "the number of days; negative to count back"},
            "working_days": {"type": "boolean", "description": "true: count only working days"},
        },
        "required": ["operation", "date"],
    },
}
SECTION = f"""
═══════════════════════════════════════
DATE CALCULATOR (RUNS AT ONCE, NO QUESTION TO THE USER)
═══════════════════════════════════════
- `{NAME}`: {SCHEMA['description']}
  Parameters (JSON schema): {json.dumps(SCHEMA['parameters'], ensure_ascii=False)}
- When the answer needs a date sum that the DATE FACTS above do not already give, do not work it out yourself, not even
  a small one: write this block and nothing else, then quote the result you get exactly.
```tool_call
{{"name": "{NAME}", "arguments": {{"operation": "add_days", "date": "2026-12-18", "days": 10, "working_days": true}}}}
```
"""
NOTE = ("DATE RESULT (worked out by StarkLLM for this question; it is exact):\n{result}\n"
        "Answer the user's question now, in the language of the question. Take every date, weekday and number of days "
        "from these lines exactly as written, never count yourself, and write them as plain facts: do not mention a "
        "calculator, a tool or these lines.{holidays}")
_HOLIDAY_NOTE = " Say in one short sentence that public holidays are not counted."

WEEKDAYS = weekday_calendar.WEEKDAYS
EXAMPLE_DAY = date(2026, 12, 18)  # the day of the examples above, in both calendars (1405-09-27)
_LATIN_SOLAR = "Farvardin Ordibehesht Khordad Tir Mordad Shahrivar Mehr Aban Azar Dey Bahman Esfand".split()
_CODES = {name: code for code, name in reversed(list(locale_rules.LANGUAGE_NAMES.items()))}
_SOLAR_YEAR = r"(?<!\d)(1[34]\d\d)(?!\d)"


def _weekday_rules() -> List[Tuple[re.Pattern, int]]:
    """(a rule that finds one weekday in one language, its number; Monday = 0)."""
    out = [(re.compile(rf"(?<!\w){d}s?(?!\w)", re.I), n) for n, d in enumerate(WEEKDAYS)]
    for name, days in weekday_calendar.LOCAL_WEEKDAYS.items():
        for n, d in enumerate(days.split()):
            if name in ("Chinese", "Japanese"):
                out.append((re.compile(d), n))
            else:
                out.append((re.compile(rf"(?<!\w){locale_rules.loose(d) if name == 'Arabic' else re.escape(d)}(?!\w)", re.I), n))
    return out


_WEEKDAY_RULES = _weekday_rules()
_CJK_DAYS, _JA_DAYS = "\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u65e5", "\u6708\u706b\u6c34\u6728\u91d1\u571f\u65e5"
_SHORT_CJK = re.compile(f"(?:\u5468|\u9031|\u793c\u62dc)([{_CJK_DAYS}\u5929])|([{_JA_DAYS}])\u66dc")
_PERSIAN_DAY = re.compile(rf"(?<![\u0621-\u06d3])(?:{locale_rules.JALALI_WEEKDAY_PATTERN})")


def weekdays_in(text: str) -> List[int]:
    """The weekdays a text names, in the order of the text (Monday = 0), in the languages of the app."""
    text = text or ""
    found = [(m.start(), n) for rule, n in _WEEKDAY_RULES for m in rule.finditer(text)]
    found += [(m.start(), _CJK_DAYS.find(m.group(1).replace("\u5929", "\u65e5")) if m.group(1) else _JA_DAYS.index(m.group(2)))
              for m in _SHORT_CJK.finditer(text)]
    found += [(m.start(), locale_rules.jalali_weekday(m.group(0))) for m in _PERSIAN_DAY.finditer(text)]
    out = []
    for _, n in sorted((at, n) for at, n in found if n is not None):
        if n not in out:
            out.append(n)
    return out


def code_of(text: str) -> Optional[str]:
    """The language code of a message, for its weekend and its way of writing a date; None when it is unclear."""
    from app.services import solar_hijri
    from app.services.language_detect import language_of
    if re.search("[\u0600-\u06ff]", text or "") and solar_hijri.is_persian(text):
        return "fa"
    return _CODES.get(language_of(text or "") or "")


def _local_days(code: Optional[str]) -> List[str]:
    if code == "fa":
        return weekday_calendar._persian_weekdays()
    return (weekday_calendar.LOCAL_WEEKDAYS.get(locale_rules.LANGUAGE_NAMES.get(code or "", "")) or "").split()


def weekday_word(n: int, code: Optional[str] = None) -> str:
    """"Thursday", with the name in the language of the answer behind it: "Thursday (Donnerstag)"."""
    local = _local_days(code)
    return WEEKDAYS[n] + (f" ({local[n]})" if len(local) == 7 else "")


def say(d: date, code: Optional[str] = None, solar: bool = False) -> str:
    """One day, ISO and written out: "Friday, 18 December 2026 (2026-12-18)"; with the weekday of the answer's language;
    for Persian, or a sum in the Solar Hijri calendar, that calendar first, as Persian writes it."""
    plain = f"{WEEKDAYS[d.weekday()]}, {d.day} {calendar.month_name[d.month]} {d.year} ({d.isoformat()})"
    if solar or code == "fa":
        jy, jm, jd = date_math.to_solar(d)
        written = (f"{weekday_calendar._persian_weekdays()[d.weekday()]} {jd} {date_facts.PERSIAN_MONTHS[jm - 1]} {jy}"
                   .translate(_PERSIAN_DIGITS))
        return f"{jd} {_LATIN_SOLAR[jm - 1]} {jy} (Solar Hijri {date_math.iso(d, date_math.SOLAR)}; in Persian: {written}) = {plain}"
    local = _local_days(code)
    return plain + (f" ({local[d.weekday()]})" if len(local) == 7 else "")


def weekend_words(code) -> str:
    """"Friday is off; public holidays not counted". code: a language code, or the weekend the question names (a tuple)."""
    days = [WEEKDAYS[n] for n in date_math.weekend(code)]
    said = (" and ".join([", ".join(days[:-1]), days[-1]]) if len(days) > 1 else days[0]) if days else "no day"
    return f"{said} {'is' if len(days) == 1 else 'are'} off{', as the question says' if isinstance(code, tuple) else ''}; {HOLIDAYS}"


# the weekend a question names itself ("only Fridays are off", "\u0641\u0642\u0637 \u062c\u0645\u0639\u0647\u200c\u0647\u0627 \u062a\u0639\u0637\u06cc\u0644 \u0627\u0633\u062a"): its sentence holds a weekday and one of
# these words (Topol, 23 Dec 2026: such a question got the weekend of its language, whatever it said)
_OFF_WORDS = re.compile(
    r"\boff\b|\bclosed\b|holiday|weekend|day of rest|rest day|non[\s\-]?working|\bfrei\b|arbeitsfrei|geschlossen|ruhetag|"
    r"wochenende|ferm[\u00e9e]|ch[\u00f4o]m[\u00e9e]|\brepos\b|cong[\u00e9e]|week-end|\blibres?\b|cerrad|descanso|festiv|"
    r"no laborable|fin de semana|chius|riposo|\bliber[oi]\b|fine settimana|non lavorativ|folga|fechad|feriado|fim de semana|"
    r"tatil|kapal[\u0131i]|hafta sonu|\u4f11|\u653e\u5047|\u5468\u672b|\u9031\u672b|"
    "\u0639\u0637\u0644\u0629|\u0625\u062c\u0627\u0632\u0629|\u0639\u0637\u0644|\u062a\u0639\u0637\u064a\u0644|\u0645\u063a\u0644\u0642|"
    "\u062a\u0639\u0637\u06cc\u0644|\u0628\u0633\u062a\u0647|\u0622\u062e\u0631[\\s\u200c]+\u0647\u0641\u062a\u0647", re.I)
_SENTENCE = re.compile("[.!?;\n\u061f\u061b\u3002\uff01\uff1f\uff1b]")


def asked_weekend(question: str) -> Optional[Tuple[int, ...]]:
    """The weekdays off a question names itself (Monday = 0), None when it names none."""
    days = set()
    for sentence in _SENTENCE.split(question or ""):
        if _OFF_WORDS.search(sentence):
            days.update(weekdays_in(sentence))
    return tuple(sorted(days)) if days and len(days) < 7 else None


# ---------------------------------------------------------------- the sums, one line each

def plus_line(d: date, n: int, working: bool, code: Optional[str], solar: bool = False, off=None) -> str:
    """off: the weekend, when it is not the one of the language of the answer (date_math.weekend)."""
    off = off or code
    if working:
        end = date_math.add_working_days(d, n, off)
        return (f"- {say(d, code, solar)} {'+' if n >= 0 else '-'} {abs(n)} working days = {say(end, code, solar)} "
                f"({weekend_words(off)}; the day itself is not counted).")
    return f"- {say(d, code, solar)} {'+' if n >= 0 else '-'} {abs(n)} days = {say(date_math.add_days(d, n), code, solar)}."


def deadline_line(d: date, n: int, working: bool, code: Optional[str], solar: bool = False, off=None,
                  start: Optional[bool] = None) -> str:
    """off: the language whose weekend counts, when it is not the language of the answer (a letter in another one), or
    the weekend itself (a tuple: the one the question names). start: False when the question says the day itself is
    not counted (start_counted); then the other way of counting is left out."""
    off = off or code
    r = date_math.deadline(d, n, off, working)
    kind = "working days" if working else "days"
    line = (f"- within {n} {kind} of {say(d, code, solar)}: the last day is {say(r.last_day, code, solar)}, the day of "
            "receipt not counted" + ("." if r.counting_first == r.last_day else
                                     ", as the question asks." if start is False else
                                     f" (counting it as day 1: {say(r.counting_first, code, solar)})."))
    if working:
        return line + f" Working days: {weekend_words(off)}."
    if r.on_weekend:
        line += (f" That last day is not a working day; the next working day is {say(r.next_working, code, solar)}: "
                 "whether the deadline moves to it is said by the letter, the contract or the law.")
    return line + f" Calendar days; {HOLIDAYS}."


# how a question wants the days between two dates counted (Topol, 22 Dec 2026: with "54 days; counting both days 55" in
# one line a small model answered 55 to "first day not counted, last day counted", and 15 where both days were asked)
_BOTH_DAYS = re.compile(
    r"inclusiv|including|both\s+(?:days|dates)|count(?:ing)?\s+both|einschlie(?:\u00df|ss)lich|inklusive|beide[nr]?\s+tage|"
    r"\binclu[si]|incluid|incluyendo|ambos|y\s+compris|les\s+deux\s+jours|compres[oi]|entrambi|\bdahil\b|включ(?:ая|ительно)|об(?:а|оих)\s+дн|обе\s+даты|दोनों\s+(?:दिन|तारीख)|शामिल|सहित|समेत|"
    "\u5305\u62ec|\u542b\u9996\u5c3e|\u90fd\u7b97|\u542b\u3081|\u542b\u3080|\u4e21\u65b9|"
    "\u0628\u0627[\\s\u200c]+\u0627\u062d\u062a\u0633\u0627\u0628|\u0634\u0627\u0645\u0644|\u0647\u0631[\\s\u200c]+\u062f\u0648[\\s\u200c]+\u0631\u0648\u0632|"
    "\u0643\u0644\u0627\\s+\u0627\u0644\u064a\u0648\u0645\u064a\u0646|\u0628\u0645\u0627\\s+\u0641\u064a\\s+\u0630\u0644\u0643", re.I)
_FIRST_DAY = re.compile(r"\bfirst\b|\bstart|\berste[nr]?\b|anfangs|\bprimer|\bprimeir|\bpremier|\bprimo\b|\bilk\b|\bперв|\bначал|पहल[ाेी]|शुरुआत|\u7b2c\u4e00|\u9996\u65e5|\u521d\u65e5|"
                        "\u0627\u0648\u0644|\u0623\u0648\u0644|\u0634\u0631\u0648\u0639", re.I)
_NOT_COUNTED = re.compile(r"\bnot\b|n't|exclud|without|\bnicht\b|\bohne\b|\bsin\b|\bno\b|\bsans\b|\bpas\b|\bsenza\b|\bnon\b|\bsem\b|\bn[\u00e3a]o\b|\bне\b|\bбез\b|исключ|नहीं|बिना|छोड़कर|"
                          r"hari[c\u00e7]|\bsayma|\u4e0d|\u9664|\u542b\u3081\u305a|\u542b\u307e\u305a|"
                          "\u0628\u062f\u0648\u0646|\u0646\u06a9\u0646|\u062f\u0648\u0646|\u0644\u0627\\s", re.I)
ONE_DAY, BOTH_DAYS = "one", "both"


def counting(question: str) -> Optional[str]:
    """How the question counts the days between two dates: BOTH_DAYS ("bis einschlie\u00dflich", "inclusive", both days
    counted), ONE_DAY when it says that the first day is not counted, None when it does not say."""
    q = normalize_digits(question or "")
    if _FIRST_DAY.search(q) and _NOT_COUNTED.search(q):
        return ONE_DAY
    return BOTH_DAYS if _BOTH_DAYS.search(q) else None


# "do not count the day of the letter" (\u0631\u0648\u0632 \u0646\u0627\u0645\u0647 \u0631\u0627 \u062d\u0633\u0627\u0628 \u0646\u06a9\u0646): a sentence with a day, counting and not, and not about the last day
_DAY_WORD = re.compile(r"\bday|\btag|\bjour|\bd[i\u00ed]a|\bgiorn|\bg[\u00fcu]n|\u5929|\u65e5|\u0631\u0648\u0632|\u064a\u0648\u0645", re.I)
_COUNT_WORD = re.compile(r"count|z[\u00e4a]hl|compt|cont[aei]|\bsay(?:ma|[\u0131i]l|[\u0131i]n)|hesap|\u7b97|\u6570|\u542b|"
                         "\u062d\u0633\u0627\u0628|\u0627\u062d\u062a\u0633\u0627\u0628|\u064a\u062d\u0633\u0628|\u062a\u062d\u0633\u0628", re.I)
_LAST_WORD = re.compile(r"\blast\b|\bletzte|derni|[\u00fau]ltim|\bson\b|\u6700\u540e|\u6700\u5f8c|\u672b\u65e5|"
                        "\u0622\u062e\u0631|\u0627\u0644\u0623\u062e\u064a\u0631|\u0627\u0644\u0627\u062e\u064a\u0631", re.I)
_CLAUSE = re.compile("[.!?;,()\n\u060c\u061f\u061b\u3001\u3002\uff08\uff09\uff0c\uff1f]")


def start_counted(question: str) -> Optional[bool]:
    """False when the question says the day a period runs from is not counted ("do not count the day of the letter",
    "first day not counted"); None when it does not say."""
    q = normalize_digits(question or "")
    if counting(q) == ONE_DAY:
        return False
    for clause in _CLAUSE.split(q):
        if _DAY_WORD.search(clause) and _COUNT_WORD.search(clause) and _NOT_COUNTED.search(clause) \
                and not _LAST_WORD.search(clause):
            return False
    return None


BETWEEN = "- from "  # how a line with the days between two dates begins (date_facts.section)


def between_line(a: date, b: date, code: Optional[str], solar: bool = False, how: Optional[str] = None,
                 working: bool = True, today: bool = False, off=None) -> str:
    """ONE number, the one the question asks for (how: counting()), with its way of counting right beside it. A question
    that does not say how to count gets the days as people count them, the first day not counted ("from 1 to 3 March" is
    2 days), says so, and holds no second number: with "Only if someone asks to count the first day AND the last day:
    N+1" behind it the answer was that bigger number (Topol, 22 Dec 2026: the count a day too many in German and Persian).
    working: the working days too. today: the first day is today."""
    n = abs(date_math.days_between(a, b))
    off = off or code  # the weekend: of the language, or the one the question names
    w = date_math.working_days_between(a, b, off)
    line = f"{BETWEEN}{'today, ' if today else ''}{say(a, code, solar)} to {say(b, code, solar)}: "
    if how == BOTH_DAYS:
        line += (f"{n + 1} days, the first day and the last day both counted, as the question asks "
                 f"(with the first day not counted it would be {n})")
    elif how == ONE_DAY:
        line += f"{n} days, the first day not counted and the last day counted, as the question asks"
    else:
        line += (f"{n} days, the first day not counted and the last day counted: this is the number of days between the "
                 "two dates, the way people count them. Give this number and say with it that the first day is not counted")
    if date_math.days_between(a, b) < 0:
        line += " (the second date is the earlier one)"
    if working:
        line += f"; working days after the first date up to the second: {abs(w)} ({weekend_words(off)})"
    return line + "."


# a question about the other calendar ("which Gregorian date is 27 Dey 1405?"); Topol, 22 Dec 2026: no line of the facts
# said it for a question that is not Persian, and the answer was the day of the calculator's own example
_CALENDAR_WORD = re.compile(
    r"gregor|\bmilad[i\u00ee]\b|hijri|hicri|jalal[i\u00ee]|\bshamsi\b|\b\u015femsi\b|"
    r"ग्रेगोरियन|हिजरी|जलाली|शम्सी|(?:फ़ारसी|फारसी|ईरानी|पर्शियन)\s+(?:कैलेंडर|कैलेण्डर|पंचांग)|"
    r"григориан|хиджр|джалал|(?:перс|иран)\w*\s+календар|календар\w*\s+(?:\w+\s+)?(?:перс|иран)|"
    r"(?:pers|iran|\u0130ran)\w*[\s\-]+(?:calendar|kalender|calendrier|calend[a\u00e1]rio|takvim)|"
    r"(?:calendar|kalender|calendrier|calend[a\u00e1]rio|takvim)\w*\s+(?:\w+\s+)?(?:pers|iran)|"
    "\u516c\u5386|\u516c\u66c6|\u6ce2\u65af\u5386|\u4f0a\u6717\u5386|\u897f\u66a6|\u30b0\u30ec\u30b4\u30ea\u30aa|"
    "\u30da\u30eb\u30b7\u30a2\u66a6|\u30a4\u30e9\u30f3\u66a6|"
    "\u0645\u06cc\u0644\u0627\u062f\u06cc|\u0645\u064a\u0644\u0627\u062f\u064a|\u0634\u0645\u0633\u06cc|\u0634\u0645\u0633\u064a|"
    "\u062e\u0648\u0631\u0634\u06cc\u062f\u06cc|\u0647\u062c\u0631\u06cc|\u0647\u062c\u0631\u064a", re.I)
MAX_CONVERSIONS = 2


def written_solar(d: date, text: str) -> bool:
    """The text writes this day in the Solar Hijri calendar: its Solar Hijri year stands there, its Gregorian one not."""
    text = normalize_digits(text or "")
    return str(date_math.to_solar(d)[0]) in text and str(d.year) not in text


def convert_line(d: date, solar: bool, code: Optional[str] = None) -> str:
    """One day in both calendars, the calendar it was written in first."""
    jy, jm, jd = date_math.to_solar(d)
    persian = (f"{weekday_calendar._persian_weekdays()[d.weekday()]} {jd} {date_facts.PERSIAN_MONTHS[jm - 1]} {jy}"
               .translate(_PERSIAN_DIGITS))
    there = f"{jd} {_LATIN_SOLAR[jm - 1]} {jy} (month {jm} of the Solar Hijri calendar, {date_math.iso(d, date_math.SOLAR)}; in Persian: {persian})"
    local = _local_days(code)
    here = (f"{WEEKDAYS[d.weekday()]}, {d.day} {calendar.month_name[d.month]} {d.year} ({d.isoformat()})"
            + (f" ({local[d.weekday()]})" if len(local) == 7 and code != "fa" else ""))
    if solar:
        return f"- calendar conversion: {there} in the Solar Hijri (Persian) calendar is {here} in the Gregorian calendar."
    return f"- calendar conversion: {here} in the Gregorian calendar is {there} in the Solar Hijri (Persian) calendar."


def conversion_lines(question: str, code: Optional[str], today: Optional[date] = None) -> List[str]:
    """The days of the question in the other calendar, when it asks about a calendar or, not being Persian, writes a day
    in the Solar Hijri one. With today: also a day written without its year (the year taken is said), Nowruz, and
    today itself when the question names no day."""
    q = question or ""
    asked = bool(_CALENDAR_WORD.search(q))
    dates = date_facts.dates_in(q)
    lines = [convert_line(d, written_solar(d, q), code) for d in dates if asked or (code != "fa" and written_solar(d, q))]
    if today:
        loose, new_year = unwritten(q, today, dates)
        lines += [convert_line(x.day, x.solar, code)[:-1] + f" (the question names no year: {x.year} is taken, the year of today)."
                  for x in loose if asked or (x.solar and (code != "fa" or asks_weekday(q)))]
        if new_year:
            lines.append("- Nowruz, the Persian new year, is 1 Farvardin: " + convert_line(new_year, True, code)[len("- calendar conversion: "):])
        if asked and not lines and date_facts._TODAY.search(normalize_digits(q)):
            lines.append("- today: " + convert_line(today, code == "fa", code)[len("- calendar conversion: "):])
    return lines[:MAX_CONVERSIONS]


# ---------------------------------------------------------------- a day the question does not write as a full date
# "15 Bahman", "24. Dezember", "today", "Nowruz 1406": dates_in reads only a day with its year, so no line said such a
# day in the other calendar or counted the days to it, and the model worked it out itself (Topol, 22 Dec 2026: a
# Solar Hijri day about ten days off, a count of days one too many).
_NAME_END = r"(?![\w\u0621-\u06d3])"
_NO_YEAR = r"(?!\.?,?[\s\u200c]*(?:(?:de|of|" + locale_rules.JALALI_MONTH_WORD + "|" + locale_rules.JALALI_YEAR_WORD + r")[\s\u200c]+)*\d{3,4})"
_ORDINAL = r"(?:\.|\u00ba|\u00b0|er|st|nd|rd|th|-го)?"
_LOOSE_SOLAR = re.compile(
    rf"(?<![\d/.\-])(?P<d>\d{{1,2}}){_ORDINAL}[\s\u200c]+(?:of\s+|de\s+)?"
    rf"(?P<name>{locale_rules.JALALI_MONTH_PATTERN}|{locale_rules.JALALI_LATIN_PATTERN}){_NAME_END}{_NO_YEAR}", re.I)
_LOOSE_GREGORIAN = re.compile(
    rf"(?<![\d/.\-])(?P<d>\d{{1,2}}){_ORDINAL}[\s\u200c]+(?:of\s+|de\s+)?(?P<name>{locale_rules.MONTH_PATTERN}){_NAME_END}{_NO_YEAR}|"
    rf"(?<![\w\u0621-\u06d3])(?P<name2>{locale_rules.MONTH_PATTERN})\s+(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?(?![\w.]\w)(?!\d)(?!,?\s*\d{{4}})|"
    r"(?<![\d\u5e74])(?P<m3>\d{1,2})\s*\u6708\s*(?P<d3>\d{1,2})\s*[\u65e5\u53f7\u865f]", re.I)
_NOWRUZ = re.compile(r"(?<!\w)n[aeo][uvw]{0,2}r[ou]{1,2}[zs](?!\w)|\u0646\u0648\u0631\u0648\u0632|\u0627\u0644\u0646\u064a\u0631\u0648\u0632|"
                     "\u8bfa\u9c81\u5b5c|\u30ce\u30a6\u30eb\u30fc\u30ba|\u30ce\u30fc\u30eb\u30fc\u30ba", re.I)
_GREGORIAN_YEAR = r"(?<!\d)((?:19|20)\d\d)(?!\d)"
_HOW_MANY_DAYS = re.compile(
    r"how many (?:\w+ )?days|number of days|days (?:are |is )?(?:left|between)|wie ?viele (?:\w+ )?tage|anzahl (?:der|an) tage|"
    r"combien de jours|nombre de jours|cu[a\u00e1]ntos d[i\u00ed]as|quanti giorni|quantos dias|ka[c\u00e7] (?:i[s\u015f] )?g[u\u00fc]n|"
    r"сколько (?:\w+ )?дней|(?:количество|число) (?:\w+ )?дней|कितने\s+(?:\S+\s+)?दिन|दिनों\s+की\s+संख्या|"
    "\u591a\u5c11\u5929|\u51e0\u5929|\u5e7e\u5929|\u4f55\u65e5|"
    "\u0686\u0646\u062f[\\s\u200c]+\u0631\u0648\u0632|\u0643\u0645\\s+(?:\u0639\u062f\u062f\\s+)?(?:\u064a\u0648\u0645|\u0627\u0644[\u0623\u0627]\u064a\u0627\u0645)", re.I)


class Loose(NamedTuple):
    day: date
    solar: bool     # written in the Solar Hijri calendar
    year: str       # the year taken, as the line says it: the question names none


# "what weekday is 15 Bahman?", Persian "which day is 1 Dey?": the weekday of a Solar Hijri day written without its year
# (roadmap: the weekday of a Solar Hijri date in plain chat). Besides date_check.WEEKDAY_ASKED the Persian and Arabic
# "which day" (escaped, scripts/check-languages.py).
_WHICH_DAY = re.compile("\u0686\u0647[\\s\u200c]+\u0631\u0648\u0632(?:\u06cc)?(?![\u0621-\u06d3])|"
                        "\u0623\u064a\\s+\u064a\u0648\u0645(?![\u0621-\u064a])")


def asks_weekday(question: str) -> bool:
    """The question asks which weekday a day is, in the languages of the app."""
    from app.services.date_check import WEEKDAY_ASKED
    q = question or ""
    return bool(WEEKDAY_ASKED.search(q) or _WHICH_DAY.search(q))


def counts_days(question: str) -> bool:
    """The question asks for a number of days ("how many days until ...", "wie viele Tage zwischen ...")."""
    return bool(_HOW_MANY_DAYS.search(normalize_digits(question or "")))


def loose_days(text: str, today: date, ahead: bool = False, year: Optional[int] = None) -> List[Loose]:
    """The days a text names without a year, in order: in the Solar Hijri year of today ("15 Bahman") or the Gregorian
    one ("24. Dezember", "December 24", "24 de dezembro"). year: the Gregorian year to take instead (the one of a full
    date beside it). ahead: the next such day from today on, as "how many days until" means it."""
    text, found = normalize_digits(text or ""), []
    for m in _LOOSE_SOLAR.finditer(text):
        if m.group("name")[0].islower():  # "5 mehr" is German, "15 Mehr" a day
            continue
        month = locale_rules.jalali_month_number(m.group("name"))
        found.append((m.start(), True, month, int(m.group("d"))))
    for m in _LOOSE_GREGORIAN.finditer(text):
        month = int(m.group("m3")) if m.group("m3") else locale_rules.month_number(m.group("name") or m.group("name2"))
        found.append((m.start(), False, month, int(m.group("d") or m.group("d2") or m.group("d3"))))
    out = []
    for _, solar, month, day in sorted(found):
        first = date_math.to_solar(today)[0] if solar else (year or today.year)
        for y in (first, first + 1):
            try:
                d = date_math.from_solar(y, month, day) if solar else date(y, month, day)
            except (ValueError, TypeError):
                continue
            if d >= today or not ahead or (year and not solar):
                break
        else:
            continue
        taken = date_math.to_solar(d)[0] if solar else d.year
        if d not in [x.day for x in out]:
            out.append(Loose(d, solar, f"{taken}{' in the Solar Hijri calendar' if solar else ''}"))
    return out


def nowruz(text: str, today: date) -> Optional[date]:
    """1 Farvardin of the year the text names beside Nowruz (a Solar Hijri year, or the Gregorian year it falls in); with
    no year the next Nowruz from today on. None for a text without the word."""
    text = normalize_digits(text or "")
    if not _NOWRUZ.search(text):
        return None
    solar, gregorian = re.search(_SOLAR_YEAR, text), re.search(_GREGORIAN_YEAR, text)
    if solar or gregorian:
        return date_math.from_solar(int(solar.group(1)) if solar else int(gregorian.group(1)) - 621, 1, 1)
    jy = date_math.to_solar(today)[0]
    return next(d for d in (date_math.from_solar(jy, 1, 1), date_math.from_solar(jy + 1, 1, 1)) if d >= today)


def unwritten(question: str, today: date, dates: List[date]) -> Tuple[List[Loose], Optional[date]]:
    """(the days without a year, the day of Nowruz) a question means, when it counts days or asks about a calendar."""
    q = question or ""
    asked, count = bool(_CALENDAR_WORD.search(q)), counts_days(q)
    new_year = nowruz(q, today) if not dates else None
    full = [d for d in dates if d != date_facts.stated_today(q)]
    loose = loose_days(q, today, count and not asked, full[0].year if len(full) == 1 else None)
    if not (asked or count):  # "5 mehr", "may 5": only a question about days or calendars means a day by it,
        loose = [x for x in loose if x.solar] if asks_weekday(q) else []  # or one for the weekday of a Solar Hijri day
    return [x for x in loose if x.day not in dates][:2], new_year


def weekday_line(start: int, n: int, code: Optional[str]) -> str:
    """"Monday + 10 days = Thursday": a weekday alone, no date known."""
    return (f"- {weekday_word(start % 7, code)} {'+' if n >= 0 else '-'} {abs(n)} days = {weekday_word((start + n) % 7, code)} "
            f"({abs(n) // 7} full week(s) and {abs(n) % 7} day(s)).")


def month_line(year: int, month: int, cal: str) -> str:
    n = date_math.month_length(year, month, cal)
    if cal == date_math.SOLAR:
        leap = date_math.is_leap(year, cal)
        return (f"- {_LATIN_SOLAR[month - 1]} ({date_facts.PERSIAN_MONTHS[month - 1]}) {year} has {n} days; {year} is "
                f"{'a leap year (Esfand has 30 days)' if leap else 'not a leap year (Esfand has 29 days)'}; its day 1 is "
                f"{say(date_math.from_solar(year, month, 1))}.")
    return f"- {calendar.month_name[month]} {year} has {n} days ({year} is {'a' if date_math.is_leap(year) else 'not a'} leap year)."


# ---------------------------------------------------------------- the tool

def _day(value, today: date):
    """(a date, written in the Solar Hijri calendar) | a weekday number | None, for one argument of the model."""
    text = normalize_digits(str(value if value is not None else "")).strip()
    if not text or text.lower() in ("today", "now"):
        return today, False
    iso = date_math.parse_iso(text)
    if iso:
        return iso[0], iso[1] == date_math.SOLAR
    found = date_facts.dates_in(text)
    if found:
        d = found[0]
        return d, written_solar(d, text)
    loose, new_year = loose_days(text, today), nowruz(text, today)
    if loose or new_year:
        return (loose[0].day, loose[0].solar) if loose else (new_year, True)
    days = weekdays_in(text)
    return days[0] if days else None


def _month(args: dict, today: date):
    """(year, month, calendar) for month_length: from "date" ("1403-12", "Esfand 1403", a whole date) or year + month."""
    text = normalize_digits(str(args.get("date") or "")).strip()
    m = re.match(r"(\d{3,4})[-/.](\d{1,2})$", text)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        return y, mo, date_math.SOLAR if y < 1700 else date_math.GREGORIAN
    found = months_in(text)
    if found:
        return found[0]
    day = _day(text, today)
    if isinstance(day, tuple):
        d, solar = day
        return (*date_math.to_solar(d)[:2], date_math.SOLAR) if solar else (d.year, d.month, date_math.GREGORIAN)
    return None


def run(arguments: dict, today: date, code: Optional[str] = None, question: str = "") -> str:
    """The result of one call as lines of text; a line that says what is missing when the arguments give no sum.
    question: the message of the user, for the way it counts the days between two dates."""
    args = arguments if isinstance(arguments, dict) else {}
    op = str(args.get("operation") or "").strip().lower()
    try:
        n = int(str(args.get("days")).strip()) if args.get("days") not in (None, "") else None
    except ValueError:
        n = None
    working = args.get("working_days") is True or str(args.get("working_days")).lower() == "true" or "working" in op
    off = asked_weekend(question) or code  # the weekend the question names, else the one of its language
    try:
        if op == "month_length":
            found = _month(args, today)
            return month_line(*found) if found else "- No month was given: the date argument must be like 1403-12 or 2028-02."
        first = _day(args.get("date"), today)
        if first is None and date_math._ISO.match(normalize_digits(str(args.get("date")))):
            return "- That day does not exist in the calendar: check the number of the month and the length of the month (month_length)."
        if first is None:
            return "- The date argument could not be read. Give it as YYYY-MM-DD (Solar Hijri: 1405-09-27) or ask the user for the date."
        if isinstance(first, int):
            return weekday_line(first, n, code) if n is not None and not working else \
                "- Only a weekday is known, no date: working days and deadlines need a full date. Ask the user for the date."
        d, solar = first
        if op == "days_between" or (args.get("date2") and n is None):
            second = _day(args.get("date2"), today)
            if not isinstance(second, tuple):
                return "- The second date (date2) could not be read. Give it as YYYY-MM-DD."
            return between_line(d, second[0], code, solar or second[1], counting(question),
                                working or bool(date_facts._WORKING.search(question or "")) or not question, off=off)
        if op == "date_info" or n is None:
            y, m = date_math.to_solar(d)[:2] if solar else (d.year, d.month)
            return convert_line(d, solar, code) + "\n" + month_line(y, m, date_math.SOLAR if solar else date_math.GREGORIAN)
        return deadline_line(d, n, working, code, solar, off, start_counted(question)) if op == "deadline" \
            else plus_line(d, n, working, code, solar, off)
    except (ValueError, OverflowError) as e:
        return f"- This cannot be counted: {e}."


# ---------------------------------------------------------------- what a message itself asks to count

def months_in(text: str) -> List[Tuple[int, int, str]]:
    """(year, month, calendar) of a Solar Hijri month the text names with its year and without a day ("Esfand 1403")."""
    text, out = normalize_digits(text or ""), []
    names = "|".join([locale_rules.JALALI_MONTH_PATTERN, locale_rules.JALALI_LATIN_PATTERN])
    words = "|".join([locale_rules.JALALI_MONTH_WORD, locale_rules.JALALI_YEAR_WORD])
    for m in re.finditer(rf"(?<![\w\u0600-\u06ff])(?P<name>{names})(?:[\s\u200c]+(?:{words}))*[\s\u200c]+{_SOLAR_YEAR}", text, re.I):
        if re.search(r"\d{1,2}[\s\u200c]*$", text[:m.start()]):
            continue  # a whole date: the DATE FACTS have its month already
        month = locale_rules.jalali_month_number(m.group("name")) or locale_rules.JALALI_MONTHS_LATIN.get(m.group("name").lower())
        if month and (int(m.group(m.lastindex)), month, date_math.SOLAR) not in out:
            out.append((int(m.group(m.lastindex)), month, date_math.SOLAR))
    return out


# the number words of the periods of letters: Latin languages (date_facts), Persian and Arabic (locale_data); the short
# Latin words ("a", "un") stay out, the short Hindi ones ("दो", "दस") come in
_DATA_NUMBERS = {k: v for _, _, numbers in date_facts._DATA for k, v in numbers.items()}
_DATA_WORDS = [locale_rules._frag(code, w) for code, data in locale_rules.DATA.items()
               for w in sorted((data.get("notice_period") or {}).get("numbers") or {}, key=len, reverse=True)]
_NUMBER = (r"(?<![\w.,/])(?P<n>\d{1,3}|" + "|".join(sorted((re.escape(w) for w in date_facts._WORDS if len(w) > 2 or not w.isascii()), key=len, reverse=True))
           + "".join(f"|{w}" for w in _DATA_WORDS) + "|" + date_facts._CJK_NUMBER + ")")
# "10 working days" in the languages of the app (Persian and Arabic escaped)
_WORKING_DAYS = re.compile(
    _NUMBER + r"(?:\s*\(\d{1,3}\))?[\s\-]*(?:"
    r"(?:working|business|work)[\s\-]+days?|(?:arbeits|werk|bank(?:arbeits)?)tage?n?|"
    r"jours?\s+(?:ouvrables?|ouvr[ée]s?)|d[ií]as?\s+(?:h[aá]biles|laborables|[úu]teis)|giorni\s+lavorativi|"
    r"(?:рабоч|банковск)\w+\s+(?:дн\w+|день)|(?:कार्य|कामकाजी|वर्किंग)[\s\-]*(?:दिनों|दिन|दिवसों|दिवस|डेज़|डेज|डे)|"
    r"i[s\u015f]\s*g[\u00fcu]n[\u00fcu]?|\u4e2a?\u5de5\u4f5c\u65e5|\u55b6\u696d\u65e5|"
    "\u0631\u0648\u0632[\\s\u200c]*(?:\u06a9\u0627\u0631\u06cc|\u0627\u062f\u0627\u0631\u06cc)|"
    "(?:[\u0623\u0627]\u064a\u0627\u0645|\u064a\u0648\u0645\u0627?\u064b?)\\s+\u0639\u0645\u0644)", re.I)


def working_spans(text: str) -> List[Tuple[int, int, int]]:
    """(start, end, number) of every period of working days in a text with Latin digits (normalize_digits)."""
    out = []
    for m in _WORKING_DAYS.finditer(text or ""):
        n = date_facts._number(m.group("n"), _DATA_NUMBERS)
        if n and 0 < n <= 400:
            out.append((m.start(), m.end(), n))
    return out


def working_periods(text: str) -> List[int]:
    """The periods of working days a text names, in order, without repeats: [10] for "within ten business days"."""
    return list(dict.fromkeys(n for _, _, n in working_spans(normalize_digits(text or ""))))


def _day_periods(text: str) -> List[int]:
    return [n for _, _, n, unit in date_facts.period_spans(text) if unit == "days"]


def counts_from_weekday(question: str) -> bool:
    """"Monday + 10 days", "ten days after a Friday": one weekday, no date, a number of days."""
    q = question or ""
    return len(weekdays_in(q)) == 1 and not date_facts.dates_in(q) and bool(_day_periods(q))


def wanted(question: str) -> bool:
    """The message holds something to count: a date, a period, a weekday or a month of the Solar Hijri calendar."""
    q = question or ""
    if date_facts.dates_in(q) or date_facts.period_spans(q) or working_periods(q) or weekdays_in(q) or months_in(q):
        return True
    today = date.today()  # only whether there is such a day, not which
    return bool(any(unwritten(q, today, [])) or (_CALENDAR_WORD.search(q) and date_facts._TODAY.search(normalize_digits(q))))


def fact_lines(today: date, question: str) -> List[str]:
    """The sums a question asks for that the DATE FACTS did not have: a period of working days, the days between its two
    dates, a weekday plus days when it names no date, the length of a Solar Hijri month. For every model. today: the day
    the question means by today."""
    q, code = question or "", code_of(question or "")
    solar = code == "fa"
    dates = date_facts.dates_in(q)
    named, lines = date_facts.stated_today(q), []
    off, start = asked_weekend(q) or code, start_counted(q)
    for n in working_periods(q)[:2]:
        for d in ([x for x in dates if x != named] or [today])[:2]:
            lines.append(deadline_line(d, n, True, code, solar, off, start))
    others = [x for x in dates if x != named]
    loose, new_year = unwritten(q, today, dates)
    works, count = bool(date_facts._WORKING.search(q)), counts_days(q)
    if len(dates) == 2 and named not in dates:
        lines.append(between_line(dates[0], dates[1], code, solar, counting(q), works, off=off))
    elif count:  # "how many days until ...", "from today to ...": counted from today, or between two days without a year
        ends = others + [x.day for x in loose] + ([new_year] if new_year else [])
        in_solar = solar or any(x.solar for x in loose)
        if len(ends) == 1 and ends[0] > today and not date_facts.period_spans(q) and not working_periods(q):
            lines.append(between_line(today, ends[0], code, in_solar, counting(q), works, today=True, off=off))
        elif len(loose) == 2 and len(ends) == 2:
            # "from 20 December to 5 January": the 20 December of this year and the 5 January after it; when both are
            # over, the next ones
            for first_day in (loose_days(q, today)[0].day, loose_days(q, today, True)[0].day):
                later = loose_days(q, first_day, True)
                if len(later) == 2 and later[1].day >= today:
                    lines.append(between_line(first_day, later[1].day, code, in_solar, counting(q), works, off=off))
                    break
        elif len(loose) == 1 and len(others) == 1 and len(ends) == 2:  # "between 1 March and 3 March 2027"
            lines.append(between_line(min(ends), max(ends), code, in_solar, counting(q), works, off=off))
    lines += conversion_lines(q, code, today)
    if counts_from_weekday(q):
        lines += [weekday_line(weekdays_in(q)[0], n, code) for n in _day_periods(q)[:2]]
    lines += [month_line(*m) for m in months_in(q)[:2]]
    return list(dict.fromkeys(lines))


# ---------------------------------------------------------------- the chat

MAX_LETTER_LINES = 4
NEAR_DATE = 90  # characters behind a period in which the letter names the day it runs from ("... a partir de 01/12/2026")
_OWN_LINE = re.compile(r"^- .*\(\d{4}-\d\d-\d\d\).*$", re.M)


def letter_lines(today: date, passages: str, question: str = "") -> List[str]:
    """The periods of working days the passages of letters name ("15 dias \u00fateis a partir de 01/12/2026"), each with
    its last day: counted from the date the letter names right behind the period, else from the date of the letter;
    with the weekend of the letter's language, written for the language of the question. A letter without either date
    gets no line: nothing is counted from today."""
    if not passages or not _WORKING_DAYS.search(normalize_digits(passages)):
        return []
    from app.services import letter_periods
    from app.services.dates_service import letter_date
    code = code_of(question or "")
    blocks = [(name, letter_periods._repair(normalize_digits(raw))) for name, raw in letter_periods._blocks(passages)]
    written, lines = {}, []
    for name, text in blocks:
        if not written.get(name):
            written[name] = letter_date(text)
    for name, text in blocks:
        spans = working_spans(text)
        off = (code_of(text[:1500]) or code) if spans else None
        for _, end, n in spans:
            named = date_facts.dates_in(re.split(r"\n\s*\n", text[end:end + NEAR_DATE])[0])
            start = named[0] if named else (date.fromisoformat(written[name]) if written.get(name) else None)
            if not start or abs((start - today).days) > date_facts.FAR:
                continue
            where = (f"{name}: " if name else "") + f"{n} working days counted from the day the letter names" if named else \
                (f"{name}: " if name else "") + f"{n} working days counted from the date of the letter (if the letter counts from the day it was received, the last day is later)"
            lines.append(f"- {where}: " + deadline_line(start, n, True, code, code == "fa", off)[2:])
    return list(dict.fromkeys(lines))[:MAX_LETTER_LINES]


def quotable(ct) -> List[str]:
    """The lines of fact_lines and letter_lines in this turn's prompt (each names a day with its ISO form). They are
    sentences ("the last day is Friday, 1 January 2027"), and an answer that says the same in the same words quotes a
    fact, not the instructions (answer_sanitizer.py)."""
    return [m.group(0) for m in _OWN_LINE.finditer(getattr(ct, "calendar_rule", "") or "")]


def first(ct, refused, without_tools):
    """The check of a held tool call (api/chat.py, _refused) with the calculator in front of it."""
    return lambda call_text: (answered(ct, call_text, without_tools) if call_text else None) or refused(call_text)


def offer(ct) -> str:
    """The part of the system prompt that offers the calculator, "" when the message has nothing to count; the tool
    joins the tools of the turn, so its call is held back from the user like every leading call."""
    if ct.tool_result_turn or ct.tool_cancelled or not wanted(ct.req.message):
        return ""
    ct.active_tools = list(ct.active_tools) + [SCHEMA]
    return SECTION


def own_dates(arguments, question: str):
    """The arguments of a call, with the day of the question in place of the day of the example above when the model
    copied the example (a small model does) and the question names one day of its own."""
    if not isinstance(arguments, dict):
        return arguments
    mine = date_facts.dates_in(question or "")
    out = dict(arguments)
    for key in ("date", "date2"):
        d = date_math.parse_iso(normalize_digits(str(out.get(key) or "")))
        if d and d[0] == EXAMPLE_DAY and len(mine) == 1 and EXAMPLE_DAY not in mine:
            out[key] = date_math.iso(mine[0], date_math.SOLAR if written_solar(mine[0], question) else date_math.GREGORIAN)
    return out


def answered(ct, call_text: str, without_tools) -> Optional[list]:
    """The messages to ask the model again with the result, when its answer is a call of the calculator; else None.
    The calculator is then taken from the tools of the turn: one sum per answer, no second call."""
    from app.services import refused_calls
    call = refused_calls.parse_call(call_text or "")
    if not call or call.get("name") != NAME:
        return None
    result = run(own_dates(call["arguments"], ct.req.message), ct._today,
                 code_of(ct.req.message) or getattr(ct, "_answer_code", None), ct.req.message)
    ct.active_tools = [t for t in ct.active_tools if t.get("name") != NAME]
    mine = getattr(ct, "_user_dates", None)
    if mine is not None:  # the dates of the result are given to the model, not copying slips (user_dates.py)
        mine._given.append(result)
        mine._known = mine._days = None
    note = NOTE.format(result=result, holidays=_HOLIDAY_NOTE if HOLIDAYS in result else "")
    return without_tools(ct.messages) + [{"role": "assistant", "content": call_text}, {"role": "system", "content": note}]
