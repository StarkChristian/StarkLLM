"""Date arithmetic worked out by the program and given to the model: the day a period ends, the days left in a month,
the calendars of Iran and of the Islamic year, and the "today" the question itself names.

MSI test of 2.8.1-beta.1 (12 Dec 2026, qwen3:8b; every needed passage was in the prompt):
  * en P3: "30 days' written notice" from Tuesday 8 December 2026: the model counted day 1 = 9 December and wrote day 30 =
    6 January (it is 7 January);
  * fa P3: 60 days from 17 Azar 1405, the day of receipt not counted: "16 Bahman", with a garbled month name (it is
    Saturday 17 Bahman 1405);
  * fa P1: rent from the delivery day, 15 Aban, to the end of Aban: 15 days (it is 16; Aban has 30 days).
The prompt held a calendar of weekdays (weekday_calendar.py), in Gregorian months only, and nothing that counts.
Counting is the program's job: this block gives, for the dates of the question and the periods of the question and its
passages ("30 days", "dreißig (30) Tage", "\u0634\u0635\u062a (\u06f6\u06f0) \u0631\u0648\u0632", "60日以内"), the day the period ends, both ways
of counting, and for each date the days to the end of its month. In a Persian question every date is also written in
the Solar Hijri calendar with its Persian month name, in an Arabic question with Islamic dates in the Islamic one.

Also: the questions of that test said "today is Wednesday, 2 December 2026" while the PC's date was 12 December; the
prompt said "Today is Saturday, 12 December" and the model argued with itself about which day was meant. A date the
question names as today is now the day everything is counted from (stated_today).

The words of the ten languages: units and number words of Latin languages here, those of Arabic, Persian, Chinese
and Japanese from locale_data/<code>.json ("notice_period"), so Arabic script stays in the data files.
"""
import calendar
import re
from datetime import date, timedelta
from typing import List, Optional, Tuple

from app.services import date_math, devanagari, locale_hi, locale_rules, reply_letters, solar_hijri
from app.services.dates_service import DATE_PATTERNS, _parse, date_order
from app.services.locale_rules import gregorian_to_jalali, jalali_month_length, jalali_to_gregorian, normalize_digits

MAX_ANCHORS, MAX_PERIODS, MAX_MONTH_ENDS, MAX_MONTHS = 2, 6, 6, 3
FAR = 400  # days from today: a date further away is history, not for counting
_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

# "today" in the ten languages (Arabic and Persian escaped)
_TODAY = re.compile(r"(?<!\w)(?:today|heute|aujourd['’]hui|hoy|oggi|hoje|сегодня|bug[üu]n|hari\s+ini)(?!\w)|今天|今日|本日|(?<![\u0900-\u0963\u0971-\u097f])आज(?![\u0900-\u0963\u0971-\u097f])|"
                    "\u0627\u0644\u064a\u0648\u0645|\u0627\u0645\u0631\u0648\u0632", re.IGNORECASE)
# a word that makes the date behind "today" the other end of a span ("from today until 1 February", "between today and
# ..."), not the day the question calls today (Topol, 22 Dec 2026: the end of the span was taken for today)
_SPAN = re.compile(r"(?<!\w)(?:until|till|to|through|thru|and|bis|und|y|hasta|jusqu\w*|et|fino|e|at[\u00e9e]|ve|ile|до|по|и)(?!\w)|"
                   r"(?<![\u0900-\u097f])(?:से|और)(?![\u0900-\u097f])|"
                   "\u304b\u3089|\u307e\u3067|\u5230|\u81f3|\u548c|\u4e0e|\u8207|"
                   "(?<![\u0621-\u06d3])(?:\u062a\u0627|\u0648|\u0625\u0644\u0649|\u0627\u0644\u0649|\u062d\u062a\u0649)(?![\u0621-\u06d3])",
                   re.IGNORECASE)

# periods in the languages written in Latin letters: units and the number words letters use (1-12, 15, 20, 30, 60, 90)
_UNITS = {
    "days": r"days?|calendar days?|tage?n?|kalendertage?n?|jours?|d[ií]as?|giorni|giorno|g[üu]n|день|дн(?:я|ей|ям|ями|ях)?|календарн\w+\s+дн(?:я|ей)|суток|дневн\w+|दिनों|दिन(?!ा)|दिवस",
    "weeks": r"weeks?|wochen?|semaines?|semanas?|settimane|settimana|hafta|недел\w+|हफ़्त(?:ों|[ेा])|हफ्त(?:ों|[ेा])|सप्ताह",
    "months": r"months?|monate?n?|mois|m[eê]s(?:es)?|mesi|mese|ay|месяц\w*|мес|महीन(?:ों|[ेा])|माह",
}
_NUMBER_WORDS = {  # 1 to 12, then 14, 15, 20, 30, 60, 90
    "en": "one two three four five six seven eight nine ten eleven twelve fourteen fifteen twenty thirty sixty ninety",
    "de": "ein zwei drei vier fünf sechs sieben acht neun zehn elf zwölf vierzehn fünfzehn zwanzig dreißig sechzig neunzig",
    "fr": "un deux trois quatre cinq six sept huit neuf dix onze douze quatorze quinze vingt trente soixante quatre-vingt-dix",
    "es": "un dos tres cuatro cinco seis siete ocho nueve diez once doce catorce quince veinte treinta sesenta noventa",
    "it": "un due tre quattro cinque sei sette otto nove dieci undici dodici quattordici quindici venti trenta sessanta novanta",
    "pt": "um dois três quatro cinco seis sete oito nove dez onze doze catorze quinze vinte trinta sessenta noventa",
    "ru": "один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать четырнадцать пятнадцать двадцать тридцать шестьдесят девяносто",
    "tr": "bir iki üç dört beş altı yedi sekiz dokuz on onbir oniki ondört onbeş yirmi otuz altmış doksan",
}
_VALUES = list(range(1, 13)) + [14, 15, 20, 30, 60, 90]
_WORDS = {w: n for words in _NUMBER_WORDS.values() for w, n in zip(words.split(), _VALUES)}
_WORDS.update({"eine": 1, "einen": 1, "einem": 1, "dreissig": 30, "une": 1, "uno": 1, "una": 1, "a": 1, "an": 1,
               "uma": 1, "duas": 2, "tres": 3, "quatorze": 14})
# Russian: the forms behind "в течение" and "не позднее" ("в течение четырнадцати дней", "двух недель")
_WORDS.update({"одного": 1, "одной": 1, "одна": 1, "одну": 1, "две": 2, "двух": 2, "трех": 3, "трёх": 3, "четырех": 4,
               "четырёх": 4, "пяти": 5, "шести": 6, "семи": 7, "восьми": 8, "девяти": 9, "десяти": 10, "одиннадцати": 11,
               "двенадцати": 12, "четырнадцати": 14, "пятнадцати": 15, "двадцати": 20, "тридцати": 30,
               "шестидесяти": 60, "девяноста": 90})
_WORDS.update(locale_hi.NUMBER_WORDS)  # Hindi: 1 to 31, 45, 60, 90 and their other spellings


def _latin_rule():
    words = "|".join(sorted((re.escape(w) for w in _WORDS), key=len, reverse=True))
    units = "|".join(f"(?P<{u}>{rx})" for u, rx in _UNITS.items())
    return re.compile(rf"(?<![\w.,/])(?P<n>\d{{1,3}}|{words})(?:\s*\(\d{{1,3}}\))?[\s\-]+(?:{units})(?!\w)", re.IGNORECASE)


_CJK_NUMBER = "[〇零一二两三四五六七八九十]{1,3}"


def _data_rules():
    """(code, regex, numbers) for the languages of locale_data with a "notice_period" entry."""
    out = []
    for code, data in locale_rules.DATA.items():
        words = data.get("notice_period") or {}
        if not words.get("units"):
            continue
        frag = lambda f: locale_rules._frag(code, f) if f else ""
        numbers = {(locale_rules._ar_key(k) if data.get("script") == "arabic" else k): v
                   for k, v in (words.get("numbers") or {}).items()}
        number = "|".join([r"\d{1,3}", _CJK_NUMBER] + [frag(w) for w in sorted(words.get("numbers") or {}, key=len, reverse=True)])
        dual = "|".join(f"(?P<{u}_2>{frag(w)})" for u, w in (words.get("dual") or {}).items())
        unit = "|".join(f"(?P<{u}>{frag(w)})" for u, w in words["units"].items())
        if code in ("zh", "ja"):  # "30日" after a month is a day of the month, not a period
            rx = rf"(?<![月\d〇零一二两三四五六七八九十])(?P<n>{number})\s*(?:{unit})(?!月)"
        else:
            # Arabic: no letter right behind the unit ("\u06f2\u06f8 \u0634\u0647\u0631\u06cc\u0648\u0631", the Persian month Shahrivar, is not "28 \u0634\u0647\u0631",
            # 28 months; Topol, 23 Dec 2026). Persian keeps "\u06f1\u06f0 \u0631\u0648\u0632\u0647" (a ten-day period).
            end = r"(?![\u0621-\u064a\u066e-\u06d3])" if code == "ar" else ""
            rx = rf"(?<![\w.,/])(?:(?P<n>{number})(?:\s*\(\d{{1,3}}\))?\s*(?:{unit}){end}|{dual or '(?!)'})"
        out.append((code, re.compile(rx, re.IGNORECASE), numbers))
    return out


_LATIN = _latin_rule()
# Indonesian, a rule of its own: its number words stand only before its own units ("Lima" is a city, "dua" and "tiga"
# words of other languages). "30 (tiga puluh) hari", "dua minggu", "1 bulan"; "sebulan", "seminggu" and "sehari" (one
# month, week, day) only before "sebelum" (before): "tiga kali sehari" is three times a day.
_ID_NUMBERS = {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9,
               "sepuluh": 10, "sebelas": 11, "dua belas": 12, "empat belas": 14, "lima belas": 15, "dua puluh": 20,
               "tiga puluh": 30, "enam puluh": 60, "sembilan puluh": 90}
_ID_WORD = "|".join(sorted(_ID_NUMBERS, key=len, reverse=True)).replace(" ", r"\s+")
_ID = re.compile(rf"(?<![\w.,/])(?:(?P<n>\d{{1,3}}|{_ID_WORD})(?:\s*\((?:\d{{1,3}}|{_ID_WORD})\))?[\s\-]+"
                 r"(?:(?P<days>hari(?:\s+kalender)?)|(?P<weeks>minggu|pekan)|(?P<months>bulan))|"
                 r"(?:(?P<days_1>sehari)|(?P<weeks_1>seminggu|sepekan)|(?P<months_1>sebulan))(?=\s+sebelum))(?!\w)", re.IGNORECASE)
_DATA = _data_rules()
# a period of working days is counted by other rules (holidays, the weekend of the country): left to the letter; one
# the question itself asks about is counted by date_tool.py, with the weekend of the language and without holidays
_WORKING = re.compile(r"business|working|werk|arbeits|ouvr|h[aá]bil|lavorativ|[úu]te(?:is|l)|рабоч|i[sş] g[üu]n|\bkerja\b|工作日|営業日|कार्य|कामकाजी|वर्किंग|"
                      "\u0639\u0645\u0644|\u06a9\u0627\u0631\u06cc", re.IGNORECASE)


def _number(text: str, numbers: dict) -> Optional[int]:
    text = text.strip().lower()
    if text.isdigit():
        return int(text)
    from app.services.cjk_dates import small_number
    if numbers is _ID_NUMBERS:
        return _ID_NUMBERS.get(" ".join(text.split()))
    return (_WORDS.get(text) or numbers.get(locale_rules._ar_key(text)) or numbers.get(text)
            or small_number(text.replace("两", "二")))


def periods(text: str) -> List[Tuple[int, str]]:
    """The periods written in the text, in order, without repeats: [(30, "days"), (2, "months")]."""
    out = []
    for _, n, unit in _periods_at(text):
        if (n, unit) not in out:
            out.append((n, unit))
    return out


def _notice_words() -> re.Pattern:
    """The words that make a sentence about giving notice of a contract, in the ten languages (locale_rules.NOTICE_WORDS
    for the languages in Latin letters, locale_data notice_period.words for Arabic, Persian, Chinese and Japanese)."""
    from app.services import notice_periods
    parts = list(locale_rules.NOTICE_WORDS.values()) + [lang.words.pattern for lang in notice_periods.LANGUAGES]
    return re.compile("|".join(f"(?:{p})" for p in parts if p), re.IGNORECASE)


NOTICE = _notice_words()


def period_spans(text: str) -> List[Tuple[int, int, int, str]]:
    """(start, stop, number, unit) of every period of the text, in order."""
    text = normalize_digits(text or "")
    found = []
    for rx, numbers in [(_LATIN, {}), (_ID, _ID_NUMBERS)] + [(rx, numbers) for _, rx, numbers in _DATA]:
        for m in rx.finditer(text):
            if _WORKING.search(text[m.end():m.end() + 12]) or _WORKING.search(m.group(0)):
                continue
            unit = next((k for k, v in m.groupdict().items() if v and k != "n"), None)
            if not unit or m.group(unit) == "月":  # "3月" is March; three months are "三个月", "3か月"
                continue
            n = int(unit[-1]) if unit[-2:] in ("_1", "_2") else _number(m.group("n") or "", numbers)
            unit = unit[:-2] if unit[-2:] in ("_1", "_2") else unit
            if n and 0 < n <= 400 and (m.start(), m.end(), n, unit) not in found:
                found.append((m.start(), m.end(), n, unit))
    return sorted(found)


def _periods_at(text: str) -> List[Tuple[int, int, str]]:
    """(position, number, unit) of every period of the text, in order."""
    return [(start, n, unit) for start, _, n, unit in period_spans(text)]


# Portuguese dates ("15 de janeiro de 2027", "1º de março de 2027"): the date patterns of dates_service are those of
# the languages letters are read in, and Portuguese is none yet
PT_DATE = re.compile(rf"(?<![\w.])(?P<d>\d{{1,2}})(?:º|°)?\s+de\s+(?P<m>{reply_letters.PT_MONTH_PATTERN})\s+de\s+"
                     r"(?P<y>\d{4})(?!\d)", re.IGNORECASE)


def pt_dates(text: str) -> List[Tuple[int, int, date]]:
    """(start, end, date) of the Portuguese dates of the text."""
    out = []
    for m in PT_DATE.finditer(text or ""):
        try:
            out.append((m.start(), m.end(), date(int(m.group("y")), reply_letters.month_number(m.group("m")), int(m.group("d")))))
        except (ValueError, TypeError):
            pass
    return out


# Russian dates ("15 января 2027 г.", "1-го марта 2027 года"), like the Portuguese ones
RU_DATE = re.compile(rf"(?<![\w.])(?P<d>\d{{1,2}})(?:-?го)?\s+(?P<m>{reply_letters.RU_MONTH_PATTERN})\s+(?P<y>\d{{4}})(?!\d)"
                     r"(?:\s*(?:года\b|г\.|г\b))?", re.IGNORECASE)


def ru_dates(text: str) -> List[Tuple[int, int, date]]:
    """(start, end, date) of the Russian dates of the text."""
    out = []
    for m in RU_DATE.finditer(text or ""):
        try:
            out.append((m.start(), m.end(), date(int(m.group("y")), reply_letters.month_number(m.group("m")), int(m.group("d")))))
        except (ValueError, TypeError):
            pass
    return out


# Hindi dates ("15 जनवरी 2027", "१५ जनवरी २०२७"), like the Portuguese ones
HI_DATE = re.compile(rf"(?<![\w.])(?P<d>\d{{1,2}})\s+(?P<m>{reply_letters.HI_MONTH_PATTERN})(?![\u0900-\u0963\u0971-\u097f]),?\s+(?P<y>\d{{4}})(?!\d)")


def hi_dates(text: str) -> List[Tuple[int, int, date]]:
    """(start, end, date) of the Hindi dates of the text."""
    out = []
    for m in HI_DATE.finditer(devanagari.digits(text)):
        try:
            out.append((m.start(), m.end(), date(int(m.group("y")), reply_letters.HI_MONTHS[m.group("m")], int(m.group("d")))))
        except ValueError:
            pass
    return out
def _dates_at(text: str) -> List[Tuple[int, date]]:
    """(place, date) of every date written in the text (normalized digits), in order of place."""
    order = date_order(text)
    return sorted([(m.start(), _parse(m, order)) for p in DATE_PATTERNS for m in p.finditer(text)]
                  + [(s, d) for s, _, d in pt_dates(text) + ru_dates(text) + hi_dates(text)])


def dates_in(text: str) -> List[date]:
    """The dates written in the text, in order (all the calendars of dates_service, and Portuguese, Russian and Hindi dates)."""
    out = []
    for _, d in _dates_at(normalize_digits(text or "")):
        if d and d not in out:
            out.append(d)
    return out


def stated_today(question: str) -> Optional[date]:
    """The date the question names as today ("Today is Tuesday, December 8, 2026", "\u0627\u0645\u0631\u0648\u0632 \u0633\u0647\u200c\u0634\u0646\u0628\u0647 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5"), else None."""
    text = normalize_digits(question or "")
    for m in _TODAY.finditer(text):
        behind = text[m.end():m.end() + 45]
        span = _SPAN.search(behind)
        near = dates_in(behind[:span.start()] if span else behind)
        if near:
            return near[0]
    return None


# ---------------------------------------------------------------- calendars

def _persian_months() -> List[str]:
    names = {}
    for name, number in (locale_rules.DATA.get("fa", {}).get("jalali_months") or {}).items():
        names.setdefault(number, name)
    return [names.get(i, str(i)) for i in range(1, 13)]


def _islamic_months() -> List[str]:
    names = {}
    for name, number in ((locale_rules.DATA.get("ar", {}).get("hijri") or {}).get("months") or {}).items():
        names.setdefault(number, name)
    return [names.get(i, str(i)) for i in range(1, 13)]


PERSIAN_MONTHS = _persian_months()
ISLAMIC_MONTHS = _islamic_months()


def _islamic(d: date):
    try:
        from hijridate import Gregorian
        h = Gregorian(d.year, d.month, d.day).to_hijri()
        return h.year, h.month, h.day, h.month_length()
    except (ImportError, ValueError, OverflowError):
        return None


def say(d: date, cal: str = "gregorian") -> str:
    """"Thursday, 7 January 2027"; in the Solar Hijri or Islamic calendar that date first, the Gregorian one behind."""
    plain = solar_hijri.say(d)
    if cal == "solar":
        jy, jm, jd = gregorian_to_jalali(d)
        return f"{jd} {PERSIAN_MONTHS[jm - 1]} {jy} (= {plain})"
    if cal == "islamic" and _islamic(d):
        hy, hm, hd, _ = _islamic(d)
        return f"{hd} {ISLAMIC_MONTHS[hm - 1]} {hy} AH (= {plain})"
    return plain


def month_end(d: date, cal: str = "gregorian") -> str:
    """"from X through the last day of its month: 16 days, counting both (the month has 30 days)"."""
    if cal == "solar":
        jy, jm, jd = gregorian_to_jalali(d)
        length, day, name = date_math.month_length(jy, jm, date_math.SOLAR), jd, f"{PERSIAN_MONTHS[jm - 1]} {jy}"
    elif cal == "islamic" and _islamic(d):
        hy, hm, day, length = _islamic(d)
        name = f"{ISLAMIC_MONTHS[hm - 1]} {hy} AH"
    else:
        length, day, name = date_math.month_length(d.year, d.month), d.day, f"{calendar.month_name[d.month]} {d.year}"
    left = length - day + 1
    return (f"- {say(d, cal)} through the last day of {name}: {left} days counting both "
            f"({left - 1} days after it; {name} has {length} days).")


def _add_months(d: date, n: int, cal: str) -> date:
    return date_math.add_months(d, n, date_math.SOLAR if cal == "solar" else date_math.GREGORIAN)


def period_end(d: date, n: int, unit: str, cal: str = "gregorian", start_counted: Optional[bool] = None) -> str:
    """One line: the day a period from d ends. start_counted: what the question says of the day d itself (False: "do
    not count the day of the letter"), None when it says nothing; then both ways of counting are given."""
    if unit == "days" and start_counted is not None:
        # one count, the one the question asks for: with both a small model took the other one (Topol, 23 Dec 2026)
        if start_counted:
            return f"- {say(d, cal)} + {n} days, the day itself counted as day 1, as the question asks: day {n} is {say(d + timedelta(days=n - 1), cal)}."
        return f"- {say(d, cal)} + {n} days, the day itself not counted, as the question asks: day {n} is {say(d + timedelta(days=n), cal)}."
    if unit == "days":
        return (f"- {say(d, cal)} + {n} days = {say(d + timedelta(days=n), cal)}. Counting from the day after it (the "
                f"day itself not counted), day {n} is {say(d + timedelta(days=n), cal)}; counting the day itself as day 1, "
                f"day {n} is {say(d + timedelta(days=n - 1), cal)}.")
    if unit == "weeks":
        return f"- {say(d, cal)} + {n} weeks = {say(d + timedelta(weeks=n), cal)} (the same weekday)."
    end = _add_months(d, n, cal)
    if cal == "islamic" and _islamic(d) and _islamic(end):
        # Gregorian months, so the Gregorian dates come first: "3 Rajab + 2 months = 5 Ramadan (the same day of the
        # month)" read as a contradiction, and an Arabic answer (kit 2.8.1, Topol, ar Q5, a contract dated in Hijri)
        # counted 60 days and gave 11 instead of 12 February 2027
        (hy, hm, hd, _), (ey, em, ed, _) = _islamic(d), _islamic(end)
        return (f"- {solar_hijri.say(d)} (= {hd} {ISLAMIC_MONTHS[hm - 1]} {hy} AH) + {n} months = {solar_hijri.say(end)} "
                f"(= {ed} {ISLAMIC_MONTHS[em - 1]} {ey} AH): the same day of the Gregorian month, never {n} x 30 days.")
    return (f"- {say(d, cal)} + {n} months = {say(end, cal)} (the same day of the month"
            + (", in the Solar Hijri calendar" if cal == "solar" else "") + ").")


def solar_month(jy: int, jm: int) -> str:
    """One Solar Hijri month, one line per weekday, as weekday_calendar.month_block does for Gregorian months."""
    length = jalali_month_length(jy, jm)
    first = jalali_to_gregorian(jy, jm, 1)
    # "month" in front: "..., 27" + a new line + "<Bahman> 1405" was read as the date 27 Bahman 1405 (Topol, 23 Dec 2026)
    lines = [f"month {PERSIAN_MONTHS[jm - 1]} {jy} ({length} days; day 1 = {solar_hijri.say(first)}):"]
    for wd, name in enumerate(_DAYS):
        lines.append(f"  {name}: {', '.join(str(i) for i in range(1, length + 1) if (first + timedelta(days=i - 1)).weekday() == wd)}")
    return "\n".join(lines)


def calendar_of(question: str, passages: str) -> str:
    """"solar" for a Persian question, "islamic" for an Arabic one whose texts hold Islamic dates, else "gregorian"."""
    q = question or ""
    if solar_hijri.is_persian(q) and re.search("[\u0600-\u06ff]", q):
        return "solar"
    from app.services import hijri_dates
    if re.search("[\u0600-\u06ff]", q) and not solar_hijri.is_persian(q) \
            and hijri_dates.WORD_DATE.search(normalize_digits(f"{q}\n{passages}")):
        return "islamic"
    return "gregorian"


MAX_UNTIL = 2
NEAR = 150  # characters around a date, within its paragraph, where the question's words count
STEM = 5    # a word of the question counts by its first letters (Turkish and German endings)


def asked_first(day: date, question: str, passages: str) -> List[date]:
    """The dates after day (at most FAR days on) in the passages: first those with words of the question near them
    (most words first), then the rest, nearest first. Topol RC3 (2 Jan 2027): with eight letters, "how many days are
    left to apply for the restructuring?" got the two nearest dates of other letters (4 and 6 January) and no count to
    26 February, the date next to "Yapilandirma ... basvurursaniz"; the answer counted 25 days instead of 55."""
    text = normalize_digits(passages or "")
    stems = {w[:STEM] for w in re.findall(r"[^\W\d_]{%d,}" % STEM, (question or "").casefold())}
    score = {}
    for at, d in _dates_at(text):
        if not d or not (day < d and (d - day).days <= FAR):
            continue
        start, end = max(0, at - NEAR), min(len(text), at + NEAR)
        cut = text.rfind("\n\n", start, at)
        start = cut + 2 if cut >= 0 else start
        cut = text.find("\n\n", at, end)
        end = cut if cut >= 0 else end
        near = {w[:STEM] for w in re.findall(r"[^\W\d_]{%d,}" % STEM, text[start:end].casefold())}
        score[d] = max(score.get(d, 0), len(stems & near))
    return sorted(score, key=lambda d: (-score[d], d))


def _until_letter_dates(day: date, question: str, passages: str, sums: List[str]) -> List[str]:
    """"How many days until this deadline?" names no date of its own (at most the day it calls today): the days from
    today to the next dates of the letter. Mac smoke test of 2.9.0-beta.1 (22 Dec 2026): only "22 December through the
    last day of December: 10 days" was there, and the answer said 10 days instead of 24."""
    from app.services import date_tool
    if not date_tool.counts_days(question) or any(s.startswith(date_tool.BETWEEN) for s in sums):
        return []
    named = stated_today(question)
    if [d for d in dates_in(question) if d != named]:
        return []
    ahead = asked_first(day, question, passages)[:MAX_UNTIL]
    code = date_tool.code_of(question)
    return [date_tool.between_line(day, d, code, code == "fa", date_tool.counting(question),
                                   bool(_WORKING.search(question)), today=True) for d in ahead]


def section(today: date, question: str, passages: str = "") -> str:
    """The DATE FACTS block for the prompt, "" when the question needs none (no date and no period near it)."""
    cal = calendar_of(question, passages)
    named = stated_today(question)
    near = lambda d: abs((d - (named or today)).days) <= FAR
    asked = [d for d in dates_in(question) if near(d)]
    written = [d for d in dates_in(passages) if near(d) and d not in asked]
    # the periods of the question first; "1 day" and "1 week" need no counting
    found = [p for p in periods(question) + periods(passages) if p not in (((1, "days"), (1, "weeks")))]
    found = [p for i, p in enumerate(found) if p not in found[:i]]
    # A question about giving notice: the notice period of the documents alone, named as such, and no month ends of the
    # dates in the documents. Kit 2.8.1 (Topol, qwen3:14b): with "+ 24 months" (the lease term) first and four month
    # ends, the Turkish answer said 12 October 2027 and the Arabic one 11 February 2027 for a notice of two months.
    # a period the letter counts from its own date ("within 60 days from the date of this letter") is counted from
    # that date, never from today (#589: "today + 60 days" was copied as the last day to object)
    from app.services import letter_periods, notice_end, notice_question
    own = letter_periods.found(passages)
    counted = letter_periods.counted_periods(passages)
    found = [p for p in found if p not in counted or p in periods(question)]
    # a period of a sentence about cancelling is counted only where the contract and the question leave no doubt: from the
    # day of the notice (running) or back from the end of the contract (last_day), see notice_end.py
    # a period the question itself names, the same way: only for a question that counts from today ("... so that it is not
    # extended by 3 months?" is not today + 3 months)
    held, own_day = notice_end.periods(passages), bool(named) or notice_question.from_today(question)
    found = [p for p in found if p not in held or (p in periods(question) and (asked or own_day) and p not in notice_end.renewals("", question))]
    runs = notice_end.running(question, passages, named or today)
    back = notice_end.last_day(question, passages, named or today)
    notice = [runs] if runs else []
    if notice or back or notice_question.cancels(question):
        found = [p for p in periods(question) if own_day and p not in notice + notice_end.renewals(passages, question)] + notice
        written = []
    from app.services import date_tool
    if date_tool.counts_from_weekday(question):  # "Monday + 10 days": counted from that weekday, not from today
        found = [p for p in found if p[1] != "days" or p not in periods(question)]
    # the sums of the question the lines here leave out: working days, the days between two dates, a weekday plus
    # days, the length of a Solar Hijri month, a day in the other calendar (date_tool.py; test laptop, 21 Dec 2026)
    sums = date_tool.fact_lines(named or today, question) + date_tool.letter_lines(named or today, passages, question)
    sums = _until_letter_dates(named or today, question, passages, sums) + sums
    # a question that counts the days between two dates gets that one count: "through the last day of the month: 14
    # days counting both" beside it was added up to a day too many (Topol, 22 Dec 2026)
    between = any(line.startswith(date_tool.BETWEEN) for line in sums)
    anchors = (asked or [named or today])[:MAX_ANCHORS]
    lines = [letter_periods.fact(p, cal, named or today) for p in own[:MAX_PERIODS]]
    lines += [notice_end.fact(back, cal, named or today)] if back else []
    if asked or found:
        start = date_tool.start_counted(question)
        lines += [("- notice period of the documents: " if (n, unit) in notice else "- ")
                  + period_end(a, n, unit, cal, start if (n, unit) in periods(question) else None)[2:]
                  for a in anchors for n, unit in found[:MAX_PERIODS]]
        lines += [month_end(d, cal) for d in (written if between else asked + written)[:MAX_MONTH_ENDS]]
    if cal == "solar" and (asked or written):
        months = []
        for d in [today] + asked + written:
            jy, jm, _ = gregorian_to_jalali(d)
            for ym in ((jy, jm), (jy + (jm == 12), jm % 12 + 1)):
                if ym not in months:
                    months.append(ym)
        lines += [solar_month(jy, jm) for jy, jm in months[:MAX_MONTHS]]
    lines += sums
    if not lines:
        return ""
    head = f"today is {say(today, cal)}"
    if named and named != today:
        head = (f"the question says today is {say(named, cal)}: that is the day the user means by today, take it for "
                f"every count; the computer's date is {say(today, cal)}")
    return (f"DATE FACTS (worked out by StarkLLM; {head}). Take every period end, count of days and month length from "
            "here, never count yourself; which way of counting applies is said by the contract, letter or law:\n"
            + "\n".join(lines) + "\n")
