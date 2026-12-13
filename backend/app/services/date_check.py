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
through replaced_notice.strip). The texts in fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes
(docs/RULES.md, R2).
"""
import re
from datetime import date
from typing import List, Optional, Tuple

from app.services import date_facts
from app.services.dates_service import DATE_PATTERNS, _parse, date_order
from app.services.locale_rules import normalize_digits

NEAR = 92  # days: a wrong count of a period of months lands within this of the right day

# (the notice period of the documents, a period of the question)
TEXTS = {
    "en": ("**Correction:** by the dates in your documents, the notice period ends on {date}.",
           "**Correction:** counted on the calendar, this period ends on {date}."),
    "de": ("**Korrektur:** Nach den Daten in Ihren Dokumenten endet die Kündigungsfrist am {date}.",
           "**Korrektur:** Nach dem Kalender gezählt endet diese Frist am {date}."),
    "fr": ("**Correction :** d'après les dates de vos documents, le préavis prend fin le {date}.",
           "**Correction :** compté sur le calendrier, ce délai prend fin le {date}."),
    "es": ("**Corrección:** según las fechas de sus documentos, el plazo de preaviso termina el {date}.",
           "**Corrección:** contado en el calendario, este plazo termina el {date}."),
    "it": ("**Correzione:** in base alle date dei suoi documenti, il periodo di preavviso termina {date}.",
           "**Correzione:** contato sul calendario, questo periodo termina {date}."),
    "tr": ("**Düzeltme:** Belgelerinizdeki tarihlere göre bildirim süresi {date} tarihinde sona erer.",
           "**Düzeltme:** Takvime göre sayıldığında bu süre {date} tarihinde sona erer."),
    "ar": ("**تصحيح:** وفقًا للتواريخ "
           "الواردة في مستنداتك، "
           "تنتهي مدة الإشعار في {date}.",
           "**تصحيح:** بالعدّ على "
           "التقويم، تنتهي هذه "
           "المدة في {date}."),
    "fa": ("**اصلاح:** بر اساس تاریخ‌"
           "های اسناد شما، مهلت "
           "پیش‌آگهی در {date} به پایان "
           "می‌رسد.",
           "**اصلاح:** با شمارش در تقویم، "
           "این مهلت در {date} به پایان "
           "می‌رسد."),
    "zh": ("**更正：**根据您文件中的日期，通知期于{date}结束。",
           "**更正：**按日历计算，该期限于{date}结束。"),
    "ja": ("**訂正：**文書の日付によると、解約予告期間は{date}に終了します。",
           "**訂正：**暦どおりに数えると、この期間は{date}に終了します。"),
}

_EN_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_EN_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December")
# a date as date_facts.say / solar_hijri.say write it: "Saturday, 13 February 2027"
_PLAIN = re.compile(rf"(?:{'|'.join(_EN_DAYS)}), (\d{{1,2}}) ({'|'.join(_EN_MONTHS)}) (\d{{4}})")
# one line of the DATE FACTS with a period end: "- [notice period of the documents: ]X + 2 months = Y (…)."
_ROW = re.compile(r"^- (?P<notice>notice period of the documents: )?.*? \+ (?P<n>\d{1,3}) (?P<unit>days|weeks|months) = "
                  r"(?P<rest>.*)$", re.MULTILINE)
_HEAD = "DATE FACTS (worked out by StarkLLM"
_SENTENCE_END = re.compile(r"[.!?\n。！？؟]")
_DE_MONTHS = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split()
_TR_MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_LANGUAGE_NAMES = {"de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "tr": "Turkish", "zh": "Chinese",
                   "ja": "Japanese", "ar": "Arabic"}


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
    no DATE FACTS, no result for the question, more than one, or a period in days (two ways of counting)."""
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
    if code in ("zh", "ja"):
        return f"{reply_letters.format_date(d.isoformat(), code)}（{weekday}）"
    if code == "ar":
        return f"يوم {weekday}، {reply_letters.format_date(d.isoformat(), 'ar')}"
    return f"{weekday}, {d.day} {_EN_MONTHS[d.month - 1]} {d.year}"


def line(language: Optional[str], right: date, kind: str = "notice") -> str:
    """The correction after the answer, starting with an empty line."""
    notice, period = TEXTS[_code(language)]
    return "\n\n" + (notice if kind == "notice" else period).format(date=say(right, language))


def check(answer: str, prompt: str, question: str, read: str, today: date, language: Optional[str]) -> str:
    """line() when the answer gives another result date than the DATE FACTS of the prompt, else "". Never raises."""
    try:
        found = expected(prompt, question)
        if not found:
            return ""
        right, kind = found
        return line(language, right, kind) if wrong_date(answer, right, read, today, question) else ""
    except Exception:  # a check of its own may never cost the answer
        return ""


_LINE = re.compile(r"\s*(?:" + "|".join(
    re.escape(t).replace(re.escape("{date}"), r"[^\n]+?") for pair in TEXTS.values() for t in pair) + r")\s*\Z")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the correction after it."""
    return _LINE.sub("", answer or "")
