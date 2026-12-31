"""The result date of a notice or deadline question, checked in the answer against the DATE FACTS (2.8.1).

Kit 2.8.1 on Topol (qwen3:14b, 2.8.1-beta.3, 13 Dec 2026), Arabic Q5 "If I give notice today, when does the notice
period end?": the contract says two months, the DATE FACTS of the prompt said "+ 2 months = Saturday, 13 February 2027",
and the answer said "two months from today" and then 20 February 2027 (beta.2: 11 February). The reasoning was right,
the date was not; a small model does not always copy a line. MSI (qwen3.8:27b) was right in all ten languages.

So after the answer is complete the program reads the dates of the answer (dates_service.DATE_PATTERNS through
date_facts: the month names of the ten languages, Arabic-Indic and Persian digits, Solar Hijri and Islamic dates) and
compares them with the one result the DATE FACTS worked out. It acts only when all of this holds:

* the DATE FACTS hold exactly one result date for the question: the notice period of the documents ("- notice period of
  the documents: … + 2 months = …"), else the period the question itself names; in months or weeks (a period in days
  has two ways of counting, the contract says which, so there is no single result);
* the answer does not contain that date in any form;
* the answer states exactly one other date that is no date of the documents, the question or the earlier chat, that
  lies after today and within three months of the right one, and that is either the only date after today in the
  answer or stands in the sentence about the period (its notice words or the period itself).

Then a line is written after the answer by rule, in the language of the answer: "Correction: by the dates in your
documents the notice period ends on Saturday, 13 February 2027." The model's text is never changed; today, the date of
the document, the start date and the dates of other letters are never looked at. Like payment_check.py the line is
plain text of the answer (shown, saved and exported) and taken out of the earlier answers a model reads again (strip,
through replaced_notice.strip). The texts in fr, es, it, pt, ru, hi, id, tr, ar, fa, zh and ja are drafts. Arabic script in escapes
(docs/RULES.md, R2).
"""
import re
from datetime import date, timedelta
from typing import List, Optional, Tuple

from app.services import date_facts, holiday_dates, locale_uk
from app.services.dates_service import DATE_PATTERNS, _parse, date_order
from app.services.date_check_texts import LETTER_TEXTS, TEXTS, UK_MISSING, UK_WEEKDAY  # the correction lines, per language
from app.services.locale_id_dates import ID_DAY as _ID_DAY, ID_MONTHS as _ID_MONTHS, ID_MONTH_NUMBERS, ID_WEEKDAY_OF
from app.services.locale_rules import normalize_digits

NEAR = 92  # days: a wrong count of a period of months lands within this of the right day

_EN_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_EN_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December")
# a date as date_facts.say / solar_hijri.say write it: "Saturday, 13 February 2027"
_PLAIN = re.compile(rf"(?:{'|'.join(_EN_DAYS)}), (\d{{1,2}}) ({'|'.join(_EN_MONTHS)}) (\d{{4}})")
# one line of the DATE FACTS with a period end: "- [notice period of the documents: ]X + 2 months = Y (…)."
_ROW = re.compile(r"^- (?P<notice>notice period of the documents: )?.*? \+ (?P<n>\d{1,3}) (?P<unit>days|weeks|months) = "
                  r"(?P<rest>.*)$", re.MULTILINE)
_HEAD = "DATE FACTS (worked out by StarkLLM"
_SENTENCE_END = re.compile(r"[.!?\n。！？\u061f\u0964]")
_DE_MONTHS = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split()
_TR_MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
_FA_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
_LANGUAGE_NAMES = {"de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "tr": "Turkish", "zh": "Chinese",
                   "ja": "Japanese", "ar": "Arabic", "uk": "Ukrainian", "hi": "Hindi"}
# Portuguese weekdays (weekday_calendar.LOCAL_WEEKDAYS has none): the names of the corrections, and read beside a date
PT_WEEKDAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
# Russian weekdays, and the forms an answer writes behind "в" and "на" ("в среду", "приходится на пятницу")
RU_WEEKDAYS = ("понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье")
_RU_WEEKDAY_FORMS = {"среду": 2, "пятницу": 4, "субботу": 5, "понедельника": 0, "вторника": 1, "среды": 2, "четверга": 3,
                     "пятницы": 4, "субботы": 5, "воскресенья": 6}


def _code(language: Optional[str]) -> str:
    code = (language or "").lower().split("-")[0]
    return code if code in TEXTS else "en"


def _plain_date(text: str) -> Optional[date]:
    m = _PLAIN.search(text or "")
    return date(int(m.group(3)), _EN_MONTHS.index(m.group(2)) + 1, int(m.group(1))) if m else None


def _block(prompt: str) -> str:
    """The DATE FACTS of the prompt: from its head to the first line that is no part of it."""
    at = (prompt or "").find(_HEAD)
    if at < 0:
        return ""
    lines = prompt[at:].split("\n")
    out = [lines[0]]
    for line in lines[1:]:
        if not line.startswith("- "):
            break
        out.append(line)
    return "\n".join(out)


def expected(prompt: str, question: str) -> Optional[Tuple[date, str]]:
    """(the one result date of the DATE FACTS for this question, "notice" or "period"), or None when the prompt has
    no DATE FACTS, no result for the question, more than one, or a period in days (two ways of counting); None for a
    letter to be written."""
    from app.services import notice_question
    if notice_question.writes(question):
        return None
    rows = [(bool(m.group("notice")), int(m.group("n")), m.group("unit"), _plain_date(m.group("rest")))
            for m in _ROW.finditer(_block(prompt))]
    notice = [r for r in rows if r[0]]
    if notice:
        chosen, kind = notice, "notice"
    else:
        asked = set(date_facts.periods(question or ""))
        chosen, kind = [r for r in rows if (r[1], r[2]) in asked], "period"
    if not chosen or any(unit == "days" or d is None for _, _, unit, d in chosen):
        return None
    results = {d for *_, d in chosen}
    return (results.pop(), kind) if len(results) == 1 else None


# a row of letter_periods.fact: "- period [to object ]counted from the letter …: 60 days, … the period ends on X. …
# only where … the next working day, that is Y."
_LETTER_ROW = re.compile(r"^- (?P<kind>period(?: to object)?) counted from the letter[^\n]*?: (?P<n>\d{1,3}) "
                         r"(?P<unit>days?|weeks?|months?), (?P<rest>[^\n]*)$", re.MULTILINE)


def letter_expected(prompt: str, question: str) -> Optional[Tuple[date, Optional[date]]]:
    """(the last day, the other day an answer may name or None) of the one period counted from the letter, for a
    question about objecting; None for another question, without such a period or with several different ends."""
    from app.services import letter_periods
    if not letter_periods.ASKED.search(question or ""):
        return None
    rows = []
    for m in _LETTER_ROW.finditer(_block(prompt)):
        rest = m.group("rest")
        right = _plain_date(rest[rest.rfind("the period ends on "):]) if "the period ends on " in rest else None
        other = _plain_date(rest[rest.find("that is "):]) if "that is " in rest else None
        if right:
            rows.append((m.group("kind") != "period", right, other))
    if any(r[0] for r in rows):  # the periods to object, when the letter has others too
        rows = [r for r in rows if r[0]]
    if len({r[1] for r in rows}) != 1:
        return None
    return rows[0][1:]


def letter_line(answer: str, prompt: str, question: str, read: str, today: date, language: Optional[str]) -> str:
    """For a question about a period the letter counts from its own date: the correction when the answer gives
    another last day, a note with the last day when it gives none; "" when it names the right one."""
    found = letter_expected(prompt, question)
    if not found:
        return ""
    right, other = found
    dates = {days[0] for _, _, days, _ in _all_dates(normalize_digits(answer or ""), today)}  # also "19 gennaio"
    if right in dates or (other and other in dates):
        return ""
    if wrong_date(answer, right, read + (f"\n{date_facts.say(other)}" if other else ""), today, question):
        return line(language, right, "period")
    return "\n\n" + LETTER_TEXTS[_code(language)].format(date=say(right, language))


def _dated(text: str) -> List[Tuple[int, int, date, bool]]:
    """(start, end, date, an Islamic date) of every date of the text, as date_facts.dates_in finds them."""
    from app.services import hijri_dates
    text = normalize_digits(text or "")
    order = date_order(text)
    out = []
    for p in DATE_PATTERNS:
        for m in p.finditer(text):
            d = _parse(m, order)
            if d:
                out.append((m.start(), m.end(), d, p is hijri_dates.WORD_DATE))
    out += [(s, e, d, False) for s, e, d in date_facts.pt_dates(text)]  # "15 de janeiro de 2027"
    out += [(s, e, d, False) for s, e, d in date_facts.ru_dates(text)]  # "15 января 2027 г."
    out += [(s, e, d, False) for s, e, d in date_facts.hi_dates(text) if not any(x[0] == s for x in out)]  # "15 जनवरी 2027"
    return sorted(out, key=lambda x: x[0])


def _sentence(text: str, start: int, end: int) -> str:
    before = [m.end() for m in _SENTENCE_END.finditer(text, 0, start)]
    after = _SENTENCE_END.search(text, end)
    return text[(before[-1] if before else 0):(after.start() if after else len(text))]


def wrong_date(answer: str, right: date, read: str, today: date, question: str = "") -> Optional[date]:
    """The one result date of the answer that is not the right one, or None (the right one is there, there is no such
    date, or more than one that could be meant). read: the text the model was given apart from the DATE FACTS (the
    passages, the question, the earlier chat); its dates are never taken for a result."""
    text = normalize_digits(answer or "")
    found = _dated(text)
    if not found or any(d == right for _, _, d, _ in found):
        return None
    named = date_facts.stated_today(question or "")
    known = set(date_facts.dates_in(read or "")) | set(date_facts.dates_in(question or "")) | {today, named}
    start = named or today
    future = {d for _, _, d, _ in found if d > start}
    candidates = {}
    for s, e, d, islamic in found:
        if d in known or d <= start or abs((d - right).days) > NEAR:
            continue
        if islamic and abs((d - right).days) <= 2:  # an Islamic month begins a day or two apart by sighting
            continue
        sentence = _sentence(text, s, e)
        about = bool(date_facts.NOTICE.search(sentence) or date_facts.periods(sentence))
        candidates[d] = candidates.get(d, False) or about
    if len(candidates) != 1:
        return None
    (d, about), = candidates.items()
    return d if about or future == {d} else None


def say(d: date, language: Optional[str]) -> str:
    """The date with its weekday, as the answer language writes it."""
    from app.services import reply_letters, weekday_calendar
    code = _code(language)
    if code == "fa":
        weekday = weekday_calendar._persian_weekdays()[d.weekday()]
        return f"{weekday} {reply_letters.format_date(d.isoformat(), 'fa')}"
    names = weekday_calendar.LOCAL_WEEKDAYS.get(_LANGUAGE_NAMES.get(code, ""), "").split()
    weekday = names[d.weekday()] if len(names) == 7 else _EN_DAYS[d.weekday()]
    if code == "de":
        return f"{weekday}, {d.day}. {_DE_MONTHS[d.month - 1]} {d.year}"
    if code == "tr":
        return f"{d.day} {_TR_MONTHS[d.month - 1]} {d.year} {weekday}"
    if code == "fr":
        return f"{weekday} {reply_letters.format_date(d.isoformat(), 'fr')}"
    if code == "es":
        return f"{weekday}, {reply_letters.format_date(d.isoformat(), 'es')}"
    if code == "it":
        return f"{weekday} {reply_letters.format_date(d.isoformat(), 'it')}"
    if code == "pt":
        return f"{PT_WEEKDAYS[d.weekday()]}, {reply_letters.format_date(d.isoformat(), 'pt')}"
    if code == "ru":
        return f"{RU_WEEKDAYS[d.weekday()]}, {reply_letters.format_date(d.isoformat(), 'ru')}"
    if code in ("hi", "uk"):
        return f"{weekday}, {reply_letters.format_date(d.isoformat(), code)}"
    if code == "id":  # "Senin, 14 Desember 2026"
        return f"{weekday_calendar.ID_WEEKDAYS.split()[d.weekday()]}, {d.day} {_ID_MONTHS[d.month - 1]} {d.year}"
    if code in ("zh", "ja"):
        return f"{reply_letters.format_date(d.isoformat(), code)}（{weekday}）"
    if code == "ar":
        return f"\u064a\u0648\u0645 {weekday}\u060c {reply_letters.format_date(d.isoformat(), 'ar')}"
    return f"{weekday}, {d.day} {_EN_MONTHS[d.month - 1]} {d.year}"


def line(language: Optional[str], right: date, kind: str = "notice") -> str:
    """The correction after the answer, starting with an empty line."""
    notice, period = TEXTS[_code(language)]
    return "\n\n" + (notice if kind == "notice" else period).format(date=say(right, language))


# ---- the conversion notes of the prompt in the answer -----------------------------------------------------------------
# The passages carry "(= Sunday, 31 January 2027)" behind a Solar Hijri or Islamic date (solar_hijri, date_facts.say),
# in English; the rule says to copy it in the language of the answer, but a model copies it as it stands (#591, MSI
# 2.8.1 baseline, Persian Q25: "... \u06cc\u06a9\u0634\u0646\u0628\u0647 \u06f1\u06f1 \u0628\u0647\u0645\u0646 \u06f1\u06f4\u06f0\u06f5 (= Sunday, 31 January 2027)"). In an answer in another language than
# English such a note is written in that language here, by rule.
_NOTE_IN_ANSWER = re.compile(r"\(=\s*(?:%s),\s+(\d{1,2})\s+(%s)\s+(\d{4})\s*\)" % (
    "|".join(_EN_DAYS), "|".join(_EN_MONTHS)))
_NAME_CODES = {"english": "en", "german": "de", "french": "fr", "spanish": "es", "italian": "it", "turkish": "tr",
               "portuguese": "pt",
               "russian": "ru", "ukrainian": "uk", "hindi": "hi", "indonesian": "id",
               "arabic": "ar", "persian": "fa", "chinese": "zh", "japanese": "ja"}


def _gregorian_in(d: date, code: str) -> str:
    if code == "fa":  # the Gregorian date only: the Solar Hijri one stands in front of the note
        from app.services import reply_letters
        return (f"{weekday_name(d.weekday(), 'fa')} {d.day} {reply_letters.REPLY['fa']['months'][d.month - 1]} "
                f"{d.year}").translate(_FA_DIGITS)
    return say(d, code)


def local_notes(text: str, language: Optional[str]) -> str:
    """The text with the English conversion notes "(= Sunday, 31 January 2027)" in the answer language (a code or the
    name of a language); the text as it is in English or when the language is not known. Never raises."""
    low = (language or "").strip().lower()
    code = _NAME_CODES.get(low) or (low.split("-")[0] if low.split("-")[0] in TEXTS else "")
    if not code or code == "en" or "(=" not in (text or ""):
        return text
    try:
        return _NOTE_IN_ANSWER.sub(lambda m: f"(= {_gregorian_in(date(int(m.group(3)), _EN_MONTHS.index(m.group(2)) + 1, int(m.group(1))), code)})", text)
    except Exception:
        return text


# ---- weekdays -------------------------------------------------------------------------------------------------------
# Kit everyday-v1 on MSI (qwen3.8:27b, 2.8.1-beta.3, 13 Dec 2026): the most frequent date error was a weekday that does
# not fit its date, for dates in the documents: "January 21 falls on a Tuesday" (a Thursday), "Wednesday, 13 January
# 2027" (a Wednesday indeed, but the letter says Tuesday 12 January), "am 25.12.2026 (Montag)" (a Friday). Which weekday
# a date has is the calendar's matter, not the model's: a weekday written right beside a full date is looked up, and a
# wrong one gets "Correction: 25.12.2026 is a Friday." The date is quoted as the answer writes it; only the weekday is
# said. The year of a date without one ("January 21") is the one that puts it nearest to today, and nothing is said
# when the weekday written fits that day in another year within 200 days of today.

WEEKDAY_TEXTS = {
    "en": "**Correction:** {date} is a {weekday}.",
    "de": "**Korrektur:** Der {date} ist ein {weekday}.",
    "fr": "**Correction :** le {date} est un {weekday}.",
    "es": "**Corrección:** el {date} es {weekday}.",
    "it": "**Correzione:** il {date} è {weekday}.",
    "pt": "**Correção:** {date} é {weekday}.",
    "ru": "**Исправление:** {date} — это {weekday}.", "uk": UK_WEEKDAY,
    "hi": "**सुधार:** {date} को {weekday} है।",
    "id": "**Koreksi:** {date} adalah hari {weekday}.",
    "tr": "**Düzeltme:** {date} bir {weekday} günüdür.",
    "ar": "**\u062a\u0635\u062d\u064a\u062d:** {date} \u064a\u0648\u0627\u0641\u0642 \u064a\u0648\u0645 {weekday}.",
    "fa": "**\u0627\u0635\u0644\u0627\u062d:** {date} \u0631\u0648\u0632 {weekday} \u0627\u0633\u062a.",
    "zh": "**更正：**{date}是{weekday}。",
    "ja": "**訂正：**{date}は{weekday}です。",
}
_CJK_DAYS = "一二三四五六日"
_JA_DAYS = "月火水木金土日"


# the letters of Arabic and Persian, without their punctuation ("\u060c" is a comma)
_LETTER = "\u0621-\u064a\u0671-\u06d3"


def _weekday_names():
    """(regex, name -> weekday 0-6) for the weekday names of the ten languages."""
    from app.services import weekday_calendar
    names = {}
    for i, n in enumerate(_EN_DAYS):
        names[n.lower()] = i
    for words in [*weekday_calendar.LOCAL_WEEKDAYS.values(), " ".join(PT_WEEKDAYS), " ".join(RU_WEEKDAYS)]:
        for i, n in enumerate(words.split()):
            names[n.lower()] = i
    extra = {"sonnabend": 5, "miercoles": 2, "sabado": 5, "lunedi": 0, "martedi": 1, "mercoledi": 2, "giovedi": 3,
             "venerdi": 4, "sali": 1, "carsamba": 2, "persembe": 3, "terca-feira": 1,
             "\u0627\u0644\u0625\u062b\u0646\u064a\u0646": 0, "\u0627\u0644\u0627\u0631\u0628\u0639\u0627\u0621": 2, "\u0627\u0644\u0627\u062d\u062f": 6}
    names.update(extra)
    names.update({**_RU_WEEKDAY_FORMS, **locale_uk.WEEKDAY_CASE_FORMS})
    names.update({"बृहस्पतिवार": 3, "वीरवार": 3, "इतवार": 6})  # Hindi: the other names of Thursday and Sunday
    hindi = "|".join(sorted((n for n in names if re.match("[\u0900-\u0963\u0971-\u097f]", n)), key=len, reverse=True))
    for i, c in enumerate(_CJK_DAYS[:6]):
        names[f"星期{c}"] = names[f"周{c}"] = names[f"週{c}"] = names[f"礼拜{c}"] = i
    names["星期天"] = names["周日"] = names["礼拜天"] = 6
    for i, c in enumerate(_JA_DAYS):
        names[f"{c}曜日"] = i
    latin = "|".join(re.escape(n) for n in sorted((n for n in names if n.isascii() or re.match(r"[a-zà-ÿçğıışüа-яё]", n)),
                                                  key=len, reverse=True))
    arabic = "|".join(re.escape(n) for n in sorted((n for n in names if re.match("[\u0600-\u06ff]", n)), key=len,
                                                   reverse=True))
    cjk = "|".join(re.escape(n) for n in sorted((n for n in names if re.match("[　-鿿]", n)), key=len,
                                                reverse=True))
    # Persian: "\u0634\u0646\u0628\u0647" behind a number word is another day ("\u06cc\u06a9‌\u0634\u0646\u0628\u0647" Sunday, "\u062f\u0648\u0634\u0646\u0628\u0647" Monday ...)
    persian = "(?P<fa>(?:\u06cc\u06a9|\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631|\u067e\u0646\u062c)?[\\s‌]?\u0634\u0646\u0628\u0647|\u062c\u0645\u0639\u0647)"
    # Arabic without the article ("\u0648\u0647\u0648 \u064a\u0648\u0645 \u0627\u062b\u0646\u064a\u0646", Topol 13 Dec 2026): only behind "\u064a\u0648\u0645" (day), since "\u0627\u062b\u0646\u064a\u0646" alone is also the number two
    for n, i in list(names.items()):
        if n.startswith("\u0627\u0644") and re.match("[\u0600-\u06ff]", n):
            _AR_BARE[n[2:]] = i
    bare = "|".join(re.escape(n) for n in sorted(_AR_BARE, key=len, reverse=True))
    letter = _LETTER
    rx = re.compile(rf"(?<![\w])(?:{latin})(?![\w])|{_ID_DAY}|(?<![\u0900-\u0963\u0971-\u097f])(?:{hindi})(?![\u0900-\u0963\u0971-\u097f])|(?<![{letter}])\u064a\u0648\u0645\s+(?:{bare})(?![{letter}])|"
                    rf"(?<![{letter}])(?:\u064a\u0648\u0645\s+)?(?:{arabic})"
                    rf"(?![{letter}])|(?<![{letter}])(?:\u0631\u0648\u0632\s+)?{persian}(?![{letter}])|(?:{cjk})",
                    re.IGNORECASE)
    return rx, {**names, **ID_WEEKDAY_OF}  # the Indonesian names: only where _ID_DAY let them through


_AR_BARE = {}
_WEEKDAY, _WEEKDAY_OF = _weekday_names()
_FA_NUMBERS = {"\u06cc\u06a9": 6, "\u062f\u0648": 0, "\u0633\u0647": 1, "\u0686\u0647\u0627\u0631": 2, "\u067e\u0646\u062c": 3}


def _weekday_index(word: str) -> Optional[int]:
    w = re.sub(r"^(?:\u064a\u0648\u0645|\u0631\u0648\u0632)\s+", "", word.strip()).lower()
    if w in _WEEKDAY_OF:
        return _WEEKDAY_OF[w]
    if w in _AR_BARE and word.strip() != w:  # "\u064a\u0648\u0645 \u0627\u062b\u0646\u064a\u0646", never the bare number word
        return _AR_BARE[w]
    m = re.fullmatch("(\u06cc\u06a9|\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631|\u067e\u0646\u062c)?[\\s‌]?\u0634\u0646\u0628\u0647", w)
    if m:
        return _FA_NUMBERS[m.group(1)] if m.group(1) else 5
    return 4 if w == "\u062c\u0645\u0639\u0647" else None


# between a weekday and the date behind it: "Wednesday, 13 January", "Freitag, den 25.12.", "le vendredi 25",
# "\u0627\u0644\u0633\u0628\u062a\u060c 13", "\u0634\u0646\u0628\u0647 \u06f2\u06f2 \u0628\u0647\u0645\u0646"; the Arabic "\u060c \u0648\u0630\u0644\u0643 \u064a\u0648\u0645" (that is on the day; Topol, 13 Dec 2026: "\u064a\u0648\u0645 **\u0627\u0644\u0623\u062d\u062f**\u060c \u0648\u0630\u0644\u0643 \u064a\u0648\u0645 **21 \u064a\u0646\u0627\u064a\u0631 2027**")
_GAP_BEFORE = re.compile(r"[\s,\u060c]*(?:(?:den|dem|der|le|the|el|il|lo|dia|tanggal|tgl\.?)\s+|(?:\u0648\u0630\u0644\u0643\s+)?\u064a\u0648\u0645\s+)?",
                         re.IGNORECASE)
# between a date and the weekday behind it: "25.12.2026 (Montag)", "January 21 falls on a Tuesday", "13 Şubat 2027
# Cumartesi", "2027年2月13日（土）", "2027年2月13日是星期六"; also a relative clause that links the date to its weekday
# and nothing else (MSI, 2.8.1-beta.4: "**21 January 2027**, which is a Monday"): ", which is a", ", that is a",
# ", a", ", der ein", ", also ein", ", qui est un", ", soit un", ", que es", ", que cae en", ", che è un", ", cioè un",
# the Arabic "and it is" and "which falls on", the Persian "that" and "that is", "，即", "，也就是"; in Japanese and
# Chinese also with a subject between (MSI, everyday kit, 13 Dec 2026: "**2027年1月12日** で、その日は **木曜日** です",
# "令和9年1月21日で、これは**土曜日**です"): "で、その日は", "で、これは", "、この日は", "で、", "，这天是", "，那天是",
# "这是", "，当天为"; the Turkish "tarihinde, haftanın" before "<weekday> günü" (MSI, 13 Dec 2026: "12 Ocak 2027
# tarihinde, haftanın Perşembe günü"); the Persian "a" ("is a Wednesday"; a bold "a" + Saturday is not Sunday), "equal to"
# and a bracket with the same day in the other calendar (MSI, 20 Dec 2026: "20 Ordibehesht 1406 (10 May 2027) is a ...")
_GAP_AFTER = re.compile(r"\s*(?:[)\uff09]\s*(?=(?:is|falls|was|ist|fällt|est|tombe|es|cae|è|cade|é|cai|это|приходится|выпадает|будет|це|припадає|випадає|буде|\u06cc\u06a9|\u0631\u0648\u0632|\u0645\u0637\u0627\u0628\u0642|\u0628\u0631\u0627\u0628\u0631|\u0645\u0635\u0627\u062f\u0641|\u06cc\u0639\u0646\u06cc|\u064a\u0648\u0627\u0641\u0642|\u0647\u0648)\b))?(?:[,\u060c\uff0c\u3001]\s*)?(?:[(\uff08]\s*)?(?:"
                        r"tarih(?:inde|i)\s*,?\s*(?:haftanın\s+)?(?=\w+\s+günü)|"
                        r"(?:(?:which|that)\s+)?(?:falls on|is on|is|was|will be|will fall on)\s+(?:a\s+)?|a\s+|"
                        r"(?:(?:welcher|welches|der|das)\s+)?(?:ist|war|fällt auf)\s+(?:ein(?:en)?\s+)?|"
                        r"(?:also|welcher|welches|der|das)\s+ein(?:en)?\s+|ein(?:en)?\s+|"
                        r"(?:qui\s+)?(?:est|tombe)\s+(?:un\s+)?|soit\s+(?:un\s+)?|"
                        r"(?:que\s+)?(?:es|cae)\s+(?:(?:un|en)\s+)?|"
                        r"(?:che\s+)?(?:è|cade)\s+(?:(?:un|di)\s+)?|cioè\s+(?:(?:un|di)\s+)?|"
                        r"(?:que\s+)?(?:é|cai)\s+(?:(?:em|n?uma?)\s+)?(?:uma?\s+)?|ou\s+seja\s+(?:uma?\s+)?|"
                        r"(?:[—–-]\s*)?(?:це\s+)?(?:(?:припадає|випадає|припаде)\s+на\s+|(?:буде|був|була|було)\s+)|(?:[—–-]\s*)?це\s+|"
                        r"(?:[—–-]\s*)?(?:это\s+)?(?:(?:приходится|выпадает|выпал[ао]?|пришл[ао]сь|прид[её]тся|попадает)\s+на\s+|"
                        r"(?:будет|был[ао]?)\s+)|[—–-]\s*(?:это\s+)?(?=[а-яё])|это\s+|"
                        r"(?:(?:这|那)一?天|当天|这|那|此日|该日)?\s*(?:是|为)|即|也就是|"
                        r"(?:को|के\s+दिन|का\s+दिन|यानी)\s+|"
                        r"(?:(?:yang\s+)?(?:jatuh|bertepatan)\s+(?:pada|di|dengan)|adalah|ialah|merupakan|yaitu|yakni|pada)\s+(?:hari\s+)?|hari\s+|"
                        r"(?:で\s*[、，,]?\s*)?(?:(?:その日|この日|当日|同日|これ|それ)\s*[はが]|は)|で\s*[、，,]|"
                        r"(?:\u0627\u0644\u0630\u064a\s+)?\u064a\u0648\u0627\u0641\u0642\s+|\u0648\u0647\u0648\s+|"
                        r"(?:\u06a9\u0647|\u06cc\u0639\u0646\u06cc)\s+|"
                        r"(?:\u0645\u0637\u0627\u0628\u0642|\u0628\u0631\u0627\u0628\u0631|\u0645\u0635\u0627\u062f\u0641)\s+(?:\u0627\u0633\u062a\s+)?(?:\u0628\u0627\s+)?(?:\u0631\u0648\u0632\s+)?|"
                        r"\u06cc\u06a9(?:\s+(?=(?:\u06cc\u06a9|\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631|\u067e\u0646\u062c|\u062c\u0645\u0639\u0647))|\s{2,}(?=\u0634\u0646\u0628\u0647)))?\s*", re.IGNORECASE)
# Markdown emphasis around a date or a weekday ("**21 January 2027**", "__Monday__", "*Montag*"): read as blanks of the
# same length, so the places of the dates stay those of the answer (a "_" inside a word stays)
_EMPHASIS = re.compile(r"\*+|(?<![^\W_])_+|_+(?![^\W_])")


def _unmarked(text: str) -> str:
    return _EMPHASIS.sub(lambda m: " " * len(m.group(0)), text)


_JA_SHORT = re.compile(r"\s*[(（]([月火水木金土日])(?:曜日?)?[)）]")
# a date without its year: "January 21", "21 January", "21. Januar", "2月13日", "13 \u0641\u0628\u0631\u0627\u064a\u0631"
_MONTH_WORDS = {}


def _month_words():
    from app.services import reply_letters
    lists = [reply_letters.MONTHS[c] for c in ("en", "fr", "es", "it", "pt")] + [_DE_MONTHS, _TR_MONTHS]
    lists.append(reply_letters.REPLY["ar"]["months"])
    for months in lists:
        for i, n in enumerate(months):
            _MONTH_WORDS[n.lower()] = i + 1
    _MONTH_WORDS.update({k: v for k, v in reply_letters.PT_MONTHS.items() if k not in _MONTH_WORDS})  # "marco"
    _MONTH_WORDS.update({**reply_letters.RU_MONTHS, **locale_uk.MONTH_FORMS, **reply_letters.HI_MONTHS})  # "декабря", "декабрь", "декабре"; "दिसंबर"
    _MONTH_WORDS.update({k: v for k, v in ID_MONTH_NUMBERS.items() if k not in _MONTH_WORDS})  # "desember", "pebruari"
    names = "|".join(re.escape(n) for n in sorted(_MONTH_WORDS, key=len, reverse=True))
    return re.compile(rf"(?<![\w\d.])(?:(?P<d1>\d{{1,2}})(?:\.|er|st|nd|rd|th|º)?\s+(?:de\s+)?(?P<m1>{names})|"
                      rf"(?P<m2>{names})\s+(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?)(?![\w])(?!,?\s*(?:de\s+)?\d)|"
                      r"(?<![年\d])(?P<m3>\d{1,2})月(?P<d3>\d{1,2})[日号]", re.IGNORECASE)


_YEARLESS = None


def _near_year(month: int, day: int, today: date) -> List[date]:
    """The day in the year before, this year and the year after, nearest to today first."""
    out = []
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            out.append(date(y, month, day))
        except ValueError:
            pass
    return sorted(out, key=lambda d: abs((d - today).days))


def _all_dates(text: str, today: date) -> List[Tuple[int, int, List[date], bool]]:
    """(start, end, the days it may be (the first is meant), Islamic) for every date of the text, the longest of
    overlapping finds; dates without a year in the ten languages' month names and in Chinese and Japanese."""
    global _YEARLESS
    if _YEARLESS is None:
        _YEARLESS = _month_words()
    found = [(s, e, [d], isl) for s, e, d, isl in _dated(text)]
    for m in _YEARLESS.finditer(text):
        month = (_MONTH_WORDS.get((m.group("m1") or m.group("m2") or "").lower())
                 or int(m.group("m3") or 0))
        day = int(m.group("d1") or m.group("d2") or m.group("d3") or 0)
        days = _near_year(month, day, today) if month and day else []
        if days:
            found.append((m.start(), m.end(), days, False))
    found += holiday_dates.find(text)  # "Weihnachten 2026": the named day with its year
    found.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    out = []
    for f in found:
        if out and f[0] < out[-1][1]:
            continue
        out.append(f)
    return out


# The weekday in the next sentence, which points back to the date (MSI, 2.8.1-beta.4, English Q15: "… scheduled for 12
# January 2027. According to the calendar, this date falls on a Sunday." – a Tuesday): read only when the sentence of
# the date holds that one full date and no other, the next sentence holds no date, and the weekday follows right on
# "this date / that day / it" and its verb ("falls on a", "is a"; German, French and Spanish alike).
_SENTENCE_STOP = re.compile(r"[.!?\u061f](?=\s|\Z)|[\n。！？\u0964]")
_BACK_REFERENCE = re.compile(
    r"\b(?:(?:this|that|the)\s+(?:date|day)|it)\s+(?:falls|fell|will\s+fall|is|was|will\s+be)\s+(?:on\s+)?(?:a\s+)?|"
    r"\b(?:(?:dieser|jener|der)\s+Tag|(?:dieses|das)\s+Datum|er|es)\s+(?:ist|war|fällt\s+auf)\s+(?:ein(?:en)?\s+)?|"
    r"\b(?:cette\s+date|ce\s+jour(?:-là)?|il|elle)\s+(?:tombe|est|était|sera)\s+(?:un\s+)?|"
    r"\b(?:(?:esta|esa)\s+fecha|(?:este|ese)\s+día)\s+(?:cae|es|será)\s+(?:en\s+)?(?:un\s+)?|"
    # MSI kit (15 Dec 2026): it, tr, ar, fa, zh, ja too; fa Q15 "\u0627\u06cc\u0646 \u0631\u0648\u0632 \u06cc\u06a9\u200c\u0634\u0646\u0628\u0647 \u0627\u0633\u062a" for a Tuesday, uncorrected
    r"\b(?:(?:questa|quella)\s+data|(?:questo|quel)\s+giorno)\s+(?:cade|è|sarà)\s+(?:di\s+)?(?:un\s+)?|"
    r"\b(?:(?:esta|essa)\s+data|(?:este|esse)\s+dia)\s+(?:cai|é|será|caiu)\s+(?:em\s+|n)?(?:uma?\s+)?|"
    r"\b(?:эт[аоу]\s+дат[аеу]|этот\s+день)\s+(?:[—–-]\s*)?(?:это\s+)?(?:(?:приходится|выпадает|выпал[ао]?|пришл[ао]сь|прид[её]тся)\s+на\s+|"
    r"(?:будет|был[ао]?)\s+)?|" r"\b(?:ц(?:я|ю|ієї)\s+дат[ауи]|цей\s+день)\s+(?:[—–-]\s*)?(?:це\s+)?(?:(?:припадає|випадає|припаде)\s+на\s+|(?:буде|був|була|було)\s+)?|"
    r"\b(?:bu|o)\s+(?:tarih|gün)(?:\s+bir)?\s+|"
    r"(?<![\u0900-\u0963\u0971-\u097f])(?:यह|वह|उस|इस)\s+(?:तारीख़?|तिथि|दिन)\s+(?:को\s+)?|"
    r"\b(?:(?:tanggal|hari)\s+(?:ini|itu|tersebut)|itu)\s+(?:(?:jatuh|bertepatan)\s+(?:pada|di|dengan)|adalah|ialah|merupakan)\s+(?:hari\s+)?|"
    "\\b(?:\u0647\u0630\u0627|\u0630\u0644\u0643)\\s+(?:\u0627\u0644\u064a\u0648\u0645|\u0627\u0644\u062a\u0627\u0631\u064a\u062e)\\s+"
    "(?:(?:\u0647\u0648|\u064a\u0648\u0627\u0641\u0642|\u064a\u0635\u0627\u062f\u0641)\\s+)?|"
    "\\b(?:\u0627\u06cc\u0646|\u0622\u0646)\\s+(?:\u0631\u0648\u0632|\u062a\u0627\u0631\u06cc\u062e)\\s+"
    "(?:(?:\u0645\u0635\u0627\u062f\u0641|\u0628\u0631\u0627\u0628\u0631)\\s+\u0628\u0627\\s+)?|"
    "(?:\u8fd9|\u90a3)\u4e00?\u5929(?:\u662f)?|\u8be5\u65e5(?:\u4e3a|\u662f)|(?:\u3053\u306e|\u305d\u306e)\u65e5\u306f", re.IGNORECASE)


def _said_next(text: str, s: int, e: int, found) -> Optional[Tuple[int, int, int]]:
    before = [m.end() for m in _SENTENCE_STOP.finditer(text, 0, s)]
    start = before[-1] if before else 0
    stop = _SENTENCE_STOP.search(text, e)
    if not stop:
        return None
    nxt = _SENTENCE_STOP.search(text, stop.end())
    end = nxt.start() if nxt else len(text)
    if any(f[0] != s and start <= f[0] < stop.start() for f in found) or any(stop.end() <= f[0] < end for f in found):
        return None  # another date in the sentence of the date, or a date in the next one
    for m in _BACK_REFERENCE.finditer(text, stop.end(), end):
        w = _WEEKDAY.match(text, m.end())
        if w and w.end() <= end and _weekday_index(w.group(0)) is not None:
            return _weekday_index(w.group(0)), w.start(), w.end()
    return None


# a question for the weekday of a day (#591, MSI 2.8.1 baseline, English Q11: "On which day of the week is Lily's school
# trip?" - "... is on a **Tuesday**. According to the letter ..., the trip is scheduled for **21 January 2027**.", a
# Thursday, and no correction, since the weekday stood two sentences before its date)
WEEKDAY_ASKED = re.compile(
    r"day\s+of\s+the\s+week|\bweekday|wochentag|jour\s+de\s+la\s+semaine|d[ií]a\s+de\s+la\s+semana|"
    r"giorno\s+della\s+settimana|dia\s+da\s+semana|д(?:ень|ня|н[её]м)\s+недели|д(?:ень|ня|нем)\s+тижня|haftan[ıi]n\s+hangi\s+g[üu]n|"
    "\u0623\u064a\u0627\u0645\\s+\u0627\u0644\u0623\u0633\u0628\u0648\u0639|"
    "\u064a\u0648\u0645\\s+\u0645\u0646\\s+\u0627\u0644\u0623\u0633\u0628\u0648\u0639|"
    "\u0631\u0648\u0632(?:\u06cc)?\\s+(?:\u0627\u0632\\s+)?\u0647\u0641\u062a\u0647|"
    "\u0686\u0646\u062f[\\s\u200c]?\u0634\u0646\u0628\u0647|"
    r"星期几|星期幾|周几|週幾|礼拜几|禮拜幾|何曜|(?:सप्ताह|हफ़?्ते)\s+का\s+(?:कौन[\s-]?सा\s+)?दिन|कौन[\s-]?सा\s+(?:दिन|वार)|\bhari\s+apa(?:kah)?\b|\bhari\s+ke\s*berapa\b", re.IGNORECASE)


def _asked_alone(text: str, found) -> Optional[Tuple[int, int, int]]:
    """For a question for a weekday: the weekday said when the answer names one weekday only, and all its dates are one
    and the same day: that weekday is the one of that day, wherever it stands. (weekday, start, end of its first)"""
    from app.services import relative_days
    if relative_days.find(text):
        return None            # "I know that today is Sunday, but for 10 May 2027 ...": the weekday of another day
    words = [m for m in _WEEKDAY.finditer(text) if _weekday_index(m.group(0)) is not None]
    days = {f[2][0] for f in found}
    if len({_weekday_index(m.group(0)) for m in words}) != 1 or len(days) != 1 or any(f[3] for f in found):
        return None
    return _weekday_index(words[0].group(0)), words[0].start(), words[0].end()


def _said_beside(text: str, f, found) -> Optional[Tuple[int, int, int]]:
    """(the weekday, start, end of its word) the answer writes beside this date (in front, behind, or in the next
    sentence pointing back)."""
    s, e, days, islamic = f
    said = None
    for m in _WEEKDAY.finditer(text, max(0, s - 30), s):  # the weekday in front, right before the date
        if _GAP_BEFORE.fullmatch(text, m.end(), s) and _weekday_index(m.group(0)) is not None:
            said = _weekday_index(m.group(0)), m.start(), m.end()
    if said is None:
        short = _JA_SHORT.match(text, e)
        if short:
            said = _JA_DAYS.index(short.group(1)), short.start(1), short.end(1)
    if said is None:
        gap = _GAP_AFTER.match(text, e)
        m = _WEEKDAY.match(text, gap.end()) if gap else None
        if m and _weekday_index(m.group(0)) is not None:
            said = _weekday_index(m.group(0)), m.start(), m.end()
    if said is None and len(days) == 1 and not islamic:
        said = _said_next(text, s, e, found)
    return said


def wrong_weekdays(answer: str, today: date, question: str = "") -> List[Tuple[str, int]]:
    """(the date as the answer writes it, its true weekday 0-6) for every date the answer gives a wrong weekday; for a
    question for the weekday also a weekday apart from its date (_asked_alone)."""
    return [(written, right) for written, right, _ in wrong_weekday_words(answer, today, question)][:3]


def wrong_weekday_words(answer: str, today: date, question: str = ""):
    """(the date as written, its true weekday 0-6, (start, end) of the wrong weekday word in the answer) for every
    date of the answer with a wrong weekday (services/weekday_fix.py puts the right weekday there)."""
    original = answer or ""
    text = normalize_digits(original)
    if len(text) != len(original):
        original = text
    text = _unmarked(text)
    out = []
    found = _all_dates(text, today)
    if not found and WEEKDAY_ASKED.search(question or ""):
        return _asked_holiday(text, question, today)
    named_days = {(h[0], h[1]) for h in holiday_dates.find(text)}
    said_by = [_said_beside(text, f, found) for f in found]
    if all(said is None for said in said_by) and WEEKDAY_ASKED.search(question or ""):
        said_by = [_asked_alone(text, found)] + [None] * (len(found) - 1) if found else []
    for (s, e, days, islamic), said in zip(found, said_by):
        if said is None:
            continue
        said, ws, we = said
        right = days[0]
        # a date without its year: also the day of another year that is about as near to today
        possible = [d for d in days if abs((d - today).days) <= 200] or [right]
        if islamic:  # an Islamic month begins a day or two apart by sighting
            possible = [right + timedelta(days=k) for k in (-1, 0, 1)]
        if any(d.weekday() == said for d in possible):
            continue
        written = original[s:e].strip()
        if (s, e) in named_days:  # "Der Weihnachten 2026 ist ein ..." reads wrong: the day is quoted as its date
            written = f"{right.day}.{right.month}.{right.year}"
        if all(o[:2] != (written, right.weekday()) for o in out):
            out.append((written, right.weekday(), (ws, we)))
    return out


def _asked_holiday(text: str, question: str, today: date):
    """"Which weekday is Weihnachten 2026?" - "Donnerstag.": the answer names no date, the question a named day (holiday_dates).
    The day is quoted as day.month.year; the answer's one weekday is checked."""
    held = [h for h in _all_dates(normalize_digits(question), today) if h in holiday_dates.find(normalize_digits(question))]
    if len({h[2][0] for h in held}) != 1:
        return []
    said = _asked_alone(text, held)
    right = held[0][2][0]
    if said is None or said[0] == right.weekday():
        return []
    return [(f"{right.day}.{right.month}.{right.year}", right.weekday(), (said[1], said[2]))]


def weekday_name(i: int, language: Optional[str]) -> str:
    from app.services import weekday_calendar
    code = _code(language)
    if code == "fa":
        return weekday_calendar._persian_weekdays()[i]
    if code == "pt":
        return PT_WEEKDAYS[i]
    if code == "ru":
        return RU_WEEKDAYS[i]
    if code == "id":
        return weekday_calendar.ID_WEEKDAYS.split()[i]
    names = weekday_calendar.LOCAL_WEEKDAYS.get(_LANGUAGE_NAMES.get(code, ""), "").split()
    return names[i] if len(names) == 7 else _EN_DAYS[i]


def weekday_line(answer: str, today: date, language: Optional[str], question: str = "") -> str:
    """The correction of the weekdays of the answer, starting with an empty line, or ""."""
    wrong = wrong_weekdays(answer, today, question)
    if not wrong:
        return ""
    code = _code(language)
    head, _, rest = WEEKDAY_TEXTS[code].partition("{date}")
    sentences = [(head + "{date}" + rest).format(date=w, weekday=weekday_name(i, code)) for w, i in wrong]
    return _one_line(sentences, code)


def _one_line(sentences: List[str], code: str) -> str:
    """Sentences of one kind under one head word: "Correction: X is a Friday. Y is a Monday." """
    word = re.match(r"\*\*[^*]+\*\*\s?", sentences[0]).group(0)
    tail = [s[len(word):] for s in sentences[1:]]
    tail = [t[:1].upper() + t[1:] for t in tail]
    return "\n\n" + ("" if code in ("zh", "ja") else " ").join([sentences[0]] + tail)


# ---- dates that do not exist ----------------------------------------------------------------------------------------
# MSI, 2.8.1-beta.4 (13 Dec 2026), English: an answer said "by **31 June 2027**" twice; June has 30 days. A date written
# with its month name (or as 6月31日) whose day is past the end of that month gets one line after the answer: "Correction:
# 31 June 2027 does not exist; June has 30 days." The date is quoted as the answer writes it; "29.02.2027" in figures
# counts too. 29 February counts as missing only when its written year is no leap year: without a year it is the day
# of every leap year ("Wie viele Tage hat ein Schaltjahr?" got "Den 29. Februar gibt es nicht", 31 Dec 2026). At most
# three dates, in one line.

MISSING_TEXTS = {
    "en": "**Correction:** {date} does not exist; {month} has {days} days.",
    "de": "**Korrektur:** Den {date} gibt es nicht; der {month} hat {days} Tage.",
    "fr": "**Correction :** le {date} n'existe pas ; {month} compte {days} jours.",
    "es": "**Corrección:** el {date} no existe; {month} tiene {days} días.",
    "it": "**Correzione:** il {date} non esiste; {month} ha {days} giorni.",
    "pt": "**Correção:** {date} não existe; {month} tem {days} dias.",
    "ru": "**Исправление:** даты «{date}» не существует; дней в месяце {month} — {days}.", "uk": UK_MISSING,
    "hi": "**सुधार:** {date} जैसी कोई तारीख़ नहीं है; {month} में {days} दिन होते हैं।",
    "id": "**Koreksi:** tanggal {date} tidak ada; bulan {month} hanya {days} hari.",
    "tr": "**Düzeltme:** {date} diye bir tarih yoktur; {month} {days} gün çeker.",
    "ar": "**\u062a\u0635\u062d\u064a\u062d:** \u0644\u0627 \u064a\u0648\u062c\u062f \u062a\u0627\u0631\u064a\u062e "
           "{date}\u061b \u0639\u062f\u062f \u0623\u064a\u0627\u0645 \u0634\u0647\u0631 {month} {days} \u064a\u0648\u0645\u064b\u0627.",
    "fa": "**\u0627\u0635\u0644\u0627\u062d:** \u062a\u0627\u0631\u06cc\u062e "
           "{date} \u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f\u061b \u0645\u0627\u0647 {month} {days} \u0631\u0648\u0632 \u062f\u0627\u0631\u062f.",
    "zh": "**更正：**{date}不存在，{month}只有{days}天。",
    "ja": "**訂正：**{date}は存在しません。{month}は{days}日までです。",
}
_WRITTEN = None


def _written_dates():
    """A date with its month name and maybe its year ("31 June 2027", "June 31, 2027", "31. Juni", "31 de junio de
    2027"), or in Chinese and Japanese ("2027年6月31日"), or in figures with its year ("29.02.2027")."""
    global _YEARLESS
    if _YEARLESS is None:
        _YEARLESS = _month_words()
    names = "|".join(re.escape(n) for n in sorted(_MONTH_WORDS, key=len, reverse=True))
    return re.compile(rf"(?<![\w\d.])(?:(?P<d1>\d{{1,2}})(?:\.|er|st|nd|rd|th|º)?\s+(?:de\s+)?(?P<m1>{names})"
                      rf"(?:,?\s+(?:de\s+)?(?P<y1>\d{{4}}))?|(?P<m2>{names})\s+(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?"
                      rf"(?:,?\s+(?P<y2>\d{{4}}))?)(?![\w])(?!,?\s*\d)|"
                      r"(?<!\d)(?:(?P<y3>\d{4})年)?(?P<m3>\d{1,2})月(?P<d3>\d{1,2})[日号]|"
                      r"(?<![\w.])(?P<d4>\d{1,2})\.(?P<m4>\d{1,2})\.(?P<y4>\d{4})(?![\w]|\.\d)", re.IGNORECASE)


def missing_dates(answer: str, today: date) -> List[Tuple[str, int, int]]:
    """(the date as the answer writes it, its month 1-12, the days of that month) for every date of the answer whose
    day does not exist in its month."""
    import calendar
    global _WRITTEN
    if _WRITTEN is None:
        _WRITTEN = _written_dates()
    original = answer or ""
    text = normalize_digits(original)
    if len(text) != len(original):
        original = text
    out = []
    for m in _WRITTEN.finditer(_unmarked(text)):
        month = _MONTH_WORDS.get((m.group("m1") or m.group("m2") or "").lower()) or int(m.group("m3") or m.group("m4") or 0)
        day = int(m.group("d1") or m.group("d2") or m.group("d3") or m.group("d4") or 0)
        year = int(m.group("y1") or m.group("y2") or m.group("y3") or m.group("y4") or 0)
        if not 1 <= month <= 12 or not 29 <= day <= 31:
            continue
        length = calendar.monthrange(year or 2028, month)[1]  # no year: any year, so a leap year
        if day <= length:
            continue
        written = original[m.start():m.end()].strip()
        if written not in [w for w, _, _ in out]:
            out.append((written, month, length))
    return out[:3]


def _month_name(month: int, code: str) -> str:
    from app.services import reply_letters
    if code in ("zh", "ja"):
        return f"{month}月"
    if code in ("ar", "fa"):
        return reply_letters.REPLY[code]["months"][month - 1]
    if code in ("ru", "uk"):  # the name itself ("февраль"); MONTHS has the form of a date ("февраля")
        return (reply_letters.RU_MONTH_NAMES if code == "ru" else locale_uk.MONTH_NOMINATIVE)[month - 1]
    if code in reply_letters.MONTHS:
        return reply_letters.MONTHS[code][month - 1]
    return {"de": _DE_MONTHS, "tr": _TR_MONTHS, "id": _ID_MONTHS}.get(code, _EN_MONTHS)[month - 1]


def missing_line(answer: str, today: date, language: Optional[str]) -> str:
    """The correction of the dates of the answer that do not exist, starting with an empty line, or ""."""
    found = missing_dates(answer, today)
    if not found:
        return ""
    code = _code(language)
    sentences = []
    for written, month, length in found:
        days = str(length).translate(_FA_DIGITS) if code == "fa" else str(length)
        sentences.append(MISSING_TEXTS[code].format(date=written, month=_month_name(month, code), days=days))
    return _one_line(sentences, code)


def check(answer: str, prompt: str, question: str, read: str, today: date, language: Optional[str]) -> str:
    """line() when the answer gives another result date than the DATE FACTS of the prompt, then weekday_line() for
    the weekdays of the answer that do not fit their dates, then missing_line() for its dates that do not exist; ""
    when all is right. Never raises."""
    out = ""
    try:
        found = expected(prompt, question)
        if found and wrong_date(answer, found[0], read, today, question):
            out = line(language, found[0], found[1])
        out = out or letter_line(answer, prompt, question, read, today, language)
    except Exception:  # a check of its own may never cost the answer
        out = ""
    try:
        out += weekday_line(answer, date_facts.stated_today(question or "") or today, language, question)
    except Exception:
        pass
    try:
        out += missing_line(answer, date_facts.stated_today(question or "") or today, language)
    except Exception:
        pass
    return out


def notes_after(messages, pay_read: Optional[str], language: Optional[str], unreadable: bool, prompt: str,
                question: str, passages: str, today: date):
    """The function chat() calls with the finished answer: the notes written after it by rule, in this order: check()
    (a wrong result date, wrong weekdays) and payment_check.check (an account number or an amount not in the text
    read; only when pay_read, the text the model read, is given). The dates of the passages, the question and the
    earlier chat are never taken for a result."""
    import logging
    from app.services import payment_check
    log = logging.getLogger("app.api.chat")
    read = "\n".join([passages or ""] + [m["content"] for m in messages or []
                                         if m.get("role") != "system" and isinstance(m.get("content"), str)])

    def notes(answer: str) -> str:
        dates = check(answer, prompt, question, read, today, language)
        pay = payment_check.check(answer, pay_read, language, unreadable=unreadable) if pay_read is not None else ""
        if dates:
            log.info("Date correction after the answer")
        if pay:
            log.info("Payment data note after the answer")
        return dates + pay
    return notes


_LINE = re.compile(r"\s*(?:" + "|".join(
    [re.escape(t).replace(re.escape("{date}"), r"[^\n]+?") for pair in TEXTS.values() for t in pair]
    + [re.escape(t).replace(re.escape("{date}"), r"[^\n]+?") for t in LETTER_TEXTS.values()]
    + [re.escape(re.match(r"\*\*[^*]+\*\*", t).group(0)) + r"[^\n]*"
       for t in list(WEEKDAY_TEXTS.values()) + list(MISSING_TEXTS.values())])
    + r")\s*\Z")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the corrections after it."""
    answer = answer or ""
    for _ in range(3):  # the result date, the weekdays, the dates that do not exist
        answer = _LINE.sub("", answer)
    return answer
