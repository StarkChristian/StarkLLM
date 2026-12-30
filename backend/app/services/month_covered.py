"""A question about a payment of a month that the account statement does not cover (#663).

MSI and Topol, everyday-v1.1 Q26 (tr: "Ekim ay\u0131nda kasko i\u00e7in ne kadar \u00f6dedim?", how much did I pay for the car
insurance in October): the only statement is the one of November, with the insurance row of 18 November, and the answer
gave November's amount as October's. Nothing told the model that the statement holds no day of October.

reminder() says it, behind the question, when the question names one month and is about money paid or received, and a
passage states the period it covers ("Statement period: 1 November 2026 to 30 November 2026", two dates in one line)
that has no day of that month. Only about a month that is over, and never when another statement covers it. The other
documents may still show the payment, so the line speaks of this statement alone.

English, like the other reminders. Month names come from reply_letters, date_check and the Solar Hijri months, so a
Persian question about Mehr is compared in its own calendar. Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import calendar
import re
from datetime import date
from typing import List, Optional, Tuple

from app.services import date_facts
from app.services.locale_rules import normalize_digits

MIN_DAYS, MAX_DAYS = 5, 400  # a period of a statement: a week, a month, a quarter, a year

# money paid, spent or received, in the eleven languages
_MONEY = re.compile(
    r"\bpa(?:y|id)\w*|\bspen[dt]\w*|\bcost|\breceiv|\bearn|zahl|\u00fcberw[ie]|ausgegeben|ausgab|gekostet|verdien|bekomm|abgebucht|"
    r"\bpay\w*|\br[e\u00e9]gl\w*|d[e\u00e9]pens|vers[e\u00e9]|co[u\u00fb]t|touch[e\u00e9]|re[c\u00e7]u|d[e\u00e9]bit|"
    r"\bpag\w*|\bgast\w*|cobr|abon|ingres|\bspes\w*|\bspend\w*|\bvers\w*|costat|ricevut|addebit|"
    r"\bpaguei|\bgastei|\brecebi|\bdebitad|\bdescontad|\bcust\w*|"
    r"\b\u043f\u043b\u0430\u0442\u0438\w*|\b\u0437\u0430\u043f\u043b\u0430\u0442\w*|\b\u043e\u043f\u043b\u0430\u0442\w*|\b\u043f\u043e\u0442\u0440\u0430\u0442\w*|\b\u043f\u043e\u043b\u0443\u0447\u0438\w*|\b\u0441\u043f\u0438\u0441\u0430\w*|\b\u0441\u0442\u043e\u0438[\u043b\u0442]\w*|\b\u0437\u0430\u0440\u0430\u0431\u043e\u0442\u0430\w*|"
    r"\bсплат\w*|\bплат[иі]\w*|\bвитрат\w*|\bотрима\w*|\bсписа\w*|\bкошту\w*|\bзароб\w*|"
    r"\u00f6de|harca|yat[\u0131i]r|\u00e7ekil|kazan|\bbayar|\w+bayar\w*|belanja|pengeluaran|menerima|diterima|\bgaji|\bbiaya|ditagih|dipotong|didebit|चुका|भुगतान|ख़?र्च|अदा\s+क|कमा[ईय]|"
    "\u062f\u0641\u0639|\u0633\u062f\u062f|\u0623\u0646\u0641\u0642|\u0635\u0631\u0641|\u0627\u0633\u062a\u0644\u0645|\u067e\u0631\u062f\u0627\u062e\u062a|\u062e\u0631\u062c|\u0647\u0632\u06cc\u0646\u0647|\u062f\u0631\u06cc\u0627\u0641\u062a|\u062f\u0627\u062f\u0645|"
    "\u4ea4\u4e86|\u4ed8|\u82b1\u4e86|\u652f|\u6536\u5230|\u7f34|\u6263|\u6255|\u4f7f\u3063|\u53d7\u3051\u53d6|\u5f15\u304d\u843d\u3068", re.IGNORECASE)
_CJK_MONTH = re.compile(r"(?<!\d)(1[0-2]|[1-9])\s*月(?!\s*\d)(?:份)?")
_YEAR = re.compile(r"(?<!\d)(1[34]\d\d|20\d\d)(?!\d)")


def _names() -> List[Tuple[re.Pattern, int, str]]:
    """(pattern, month, calendar) of every month name; an ending may follow in Turkish ("Ekim'de", "ekimde")."""
    from app.services import date_check, locale_rules, locale_uk, reply_letters
    out = []
    lists = [(reply_letters.MONTHS[c], "", "gregorian") for c in ("en", "fr", "es", "it", "pt")]
    lists.append(([locale_rules.strip_accents(n) for n in reply_letters.MONTHS["pt"]], "", "gregorian"))  # "marco"
    # Russian: the name, the form of a date and the form behind "in" (nominative, genitive, prepositional)
    lists += [(reply_letters.RU_MONTH_NAMES, "", "gregorian"), (reply_letters.MONTHS["ru"], "", "gregorian"),
              ([n[:-1] + "\u0435" for n in reply_letters.MONTHS["ru"]], "", "gregorian")]
    lists += [(forms, "", "gregorian") for forms in (locale_uk.MONTH_NOMINATIVE, locale_uk.MONTH_GENITIVE, locale_uk.MONTH_LOCATIVE)]
    lists += [(date_check._DE_MONTHS, "s?", "gregorian"), (date_check._TR_MONTHS, r"(?:['\u2019]?[dt][ea](?:n|ki)?)?", "gregorian")]
    lists += [(reply_letters.REPLY[c]["months"], "", "gregorian") for c in ("ar", "fa")]
    lists.append((date_facts.PERSIAN_MONTHS, "", "solar"))
    for names, ending, cal in lists:
        for i, name in enumerate(names):
            if len(name) < 3 and name != "\u062f\u06cc":  # Persian "\u0645\u0647" (May) is also "fog"
                continue
            # "may" is a verb in English and "mars" a planet: those two with a capital letter or a word for "in"
            flags = 0 if name in ("May", "March") else re.IGNORECASE
            # Arabic joins "in" to the name
            front = "(?<![\\w])(?:\u0628|\u0644)?" if re.match("[\u0600-\u06ff]", name) else r"(?<![\w])"
            out.append((re.compile(front + re.escape(name) + ending + r"(?![\w])", flags), i + 1, cal))
    # Hindi, every spelling of reply_letters.HI_MONTHS; "मई" is a short name that is no other word
    out += [(re.compile(rf"(?<![\u0900-\u0963\u0971-\u097f]){n}(?![\u0900-\u0963\u0971-\u097f])"), m, "gregorian") for n, m in reply_letters.HI_MONTHS.items()]
    # Indonesian (locale_data/id.json); "Mei" is a name too: only with a word for a month or a time in front, or a year behind
    for n, m in (locale_rules.MONTH_NAMES.get("id") or {}).items():
        rx = r"(?:(?:bulan|pada|selama|sejak|awal|akhir|pertengahan)\s+mei|mei(?=\s+(?:19|20)\d\d))" if n == "mei" else re.escape(n)
        out.append((re.compile(rf"(?<![\w]){rx}(?![\w])", re.IGNORECASE), m, "gregorian"))
    return out


_NAMES: list = []


def asked_month(question: str) -> Optional[Tuple[int, Optional[int], str]]:
    """(month, year or None, calendar) when the question names exactly one month and no day of it; else None."""
    if not _NAMES:
        _NAMES.extend(_names())
    text = normalize_digits(question or "")
    if date_facts.dates_in(text):
        return None  # a full date: a question about a day
    found = {(month, cal) for rx, month, cal in _NAMES if rx.search(text)}
    found |= {(int(m.group(1)), "gregorian") for m in _CJK_MONTH.finditer(text)}
    if len(found) != 1:
        return None
    (month, cal), = found
    years = {int(y) for y in _YEAR.findall(text)}
    if len(years) > 1:
        return None
    return month, (years.pop() if years else None), cal


def _span(year: int, month: int, cal: str) -> Tuple[date, date]:
    from app.services.locale_rules import jalali_month_length, jalali_to_gregorian
    if cal == "solar":
        return jalali_to_gregorian(year, month, 1), jalali_to_gregorian(year, month, jalali_month_length(year, month))
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def month_span(question: str, today: date) -> Optional[Tuple[date, date, int, int, str]]:
    """(first day, last day, month, year, calendar) of the month the question names, when it has begun; without a year the
    one nearest to today ("in January?" asked in December is the January ahead: None)."""
    from app.services.locale_rules import gregorian_to_jalali
    got = asked_month(question)
    if not got:
        return None
    month, year, cal = got
    if cal == "solar" and year and year > 1900 or cal == "gregorian" and year and year < 1900:
        return None
    if not year:
        now = gregorian_to_jalali(today)[0] if cal == "solar" else today.year
        year = min((now - 1, now, now + 1), key=lambda y: abs((_span(y, month, cal)[0] - today).days))
    first, last = _span(year, month, cal)
    return (first, last, month, year, cal) if first <= today else None


def statement_periods(passages: str) -> List[Tuple[str, date, date]]:
    """[(file, first day, last day)] of the statements in the passages: a line among the first of a document that
    holds exactly two dates, the first day and the last of a period."""
    from app.services.letter_periods import _blocks
    out = []
    for file, text in _blocks(passages or ""):
        for line in [x for x in text.splitlines() if x.strip()][:14]:
            days = date_facts.dates_in(line)
            if len(days) == 2 and MIN_DAYS <= (days[1] - days[0]).days <= MAX_DAYS and re.search(
                    r"[-\u2013\u2014~\u301c\uff5e\u81f3\u5230]|\b(?:to|until|bis|au|al|a|hasta|sampai|hingga)\b|\bs\.d\.|\bs/d\b|\u062a\u0627|\u0625\u0644\u0649|\u0627\u0644\u0649", line):
                out.append((re.sub(r"\s*\([^)]*\)\s*$", "", file), days[0], days[1]))
                break
    return list(dict.fromkeys(out))


# a booking: a line that begins with its day ("18.11", "18 Nov", "11-18", "11\u670818\u65e5", "1405/08/02") and has an amount,
# there or in the indented line below
_ROW = re.compile(r"^\W*\d{1,4}\s*(?:[./\-\u6708]\s*\d{1,2}|\w{3,})[^\n]*?(?:\n[^\S\n]+[^\n]*?)?\d(?:[.,\u066b\u066c]\d{2,3})+(?!\d)", re.MULTILINE)
MIN_ROWS = 4


def _is_statement(passages: str, file: str) -> bool:
    """The document lists bookings: an annual energy bill states a period and amounts too, but no days of payment."""
    from app.services.letter_periods import _blocks
    text = "\n".join(t for f, t in _blocks(passages or "") if re.sub(r"\s*\([^)]*\)\s*$", "", f) == file)
    return len(_ROW.findall(normalize_digits(text))) >= MIN_ROWS


def reminder(question: str, passages: str, today: Optional[date], cal: str = "gregorian") -> str:
    """The line behind the question, or ""."""
    if not today or not _MONEY.search(question or ""):
        return ""
    span = month_span(question, today)
    if not span:
        return ""
    first, last, month, year, month_cal = span
    found = [(f, a, b) for f, a, b in statement_periods(passages) if _is_statement(passages, f)]
    if not found or any(a <= last and b >= first for _, a, b in found):
        return ""
    name = (f"{date_facts.PERSIAN_MONTHS[month - 1]} {year} (= {date_facts.say(first)} to {date_facts.say(last)})"
            if month_cal == "solar" else f"{calendar.month_name[month]} {year}")
    covers = "; ".join(f"[{f}] covers only {date_facts.say(a, cal)} to {date_facts.say(b, cal)}" for f, a, b in found[:3])
    return (f"The question asks about {name}, and no account statement among the passages covers it: {covers}. An amount "
            f"of that statement was not paid in the month asked about. Unless another document states the payment for "
            "that month, say first that the documents do not show it; you may then name the amount the statement does "
            "show, with its own date.")
