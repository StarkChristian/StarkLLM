"""A notice that has to be given before a contract ends is counted back from that end, never from today.

MSI, 20 Dec 2026 (letters next to documents): "End of the membership: 31 March 2027. A membership not cancelled in writing
at least one month before the end is extended by a year." The DATE FACTS said "notice period of the documents: 14 December
2026 + 1 months = 14 January 2027", the reminder behind the question (answer_facts.last_day) ordered the model to name that
day, and letters and answers did. "Until when can I cancel?" has the answer 28 February 2027.

in_passages() reads, document by document, each period in a sentence about giving notice and says which kind it is:
* "today": the period runs from the day of the notice ("Notice period: 2 months", "at any time with 30 days' notice");
* "back": it has to pass before the contract ends ("one month before the end", "30 days' notice to the end of the term",
  ten languages). The last day is counted back from the one end date the document gives, months of a date written in the
  calendar of Iran in that calendar. Without one end date nothing is counted;
* "fixed": "six weeks to the end of a quarter" or of a month: neither today plus the period nor the end of the contract.
  Nothing is counted, the period is said as written;
* "term": the document has a minimum term whose end is not certain or comes later (contract_terms.minimum): no date.
A document whose term still runs gives only its "back" periods: "after the term at any time" does not hold yet.

Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import List, Optional, Tuple

from app.services import contract_terms, date_facts
from app.services.locale_rules import normalize_digits

# a full stop behind a figure of one or two digits belongs to a date ("31. Dezember")
_SENTENCE = re.compile(r"[^\n\u3002\uff1b\uff01\uff1f\u061f\u061b]*?(?:(?<!\b\d)(?<!\b\d\d)[.;!?](?=\s)|[\n\u3002\uff1b\uff01\uff1f\u061f\u061b]|\Z)")
# the end of a month, a quarter or a calendar year: no end of the contract
_MONTH_END = re.compile(
    r"\bend of (?:the |a |any |each |that )?(?:calendar )?(?:month|quarter|week|year)|\b(?:monats|quartals|wochen|jahres|halbjahres)ende|"
    r"\bende (?:des|eines|jedes) (?:kalender)?(?:monats|quartals|jahres|vierteljahres)|\bfin (?:de |d['\u2019]|du )(?:mois|trimestre|ann[\u00e9e]e)|"
    r"\b(?:fin|final|finales) (?:de |del )(?:mes|trimestre|a[\u00f1n]o)|\bfine (?:del |di |dell['\u2019])(?:mese|trimestre|anno)|"
    r"\b(?:ay|y[\u0131i]l|hafta|[\u00e7c]eyrek|d[\u00f6o]nem[^ ]* [\u00e7c]eyrek)(?:[\u0131i]n)? sonu\w*|\u0646\u0647\u0627\u064a\u0629 (?:\u0643\u0644 )?(?:\u0627\u0644)?(?:\u0634\u0647\u0631|\u0631\u0628\u0639|\u0633\u0646\u0629|\u0639\u0627\u0645)(?!\w)(?! ?(?:\u0627\u0644)?(?:\u0639\u0642\u062f|\u0627\u0634\u062a\u0631\u0627\u0643))|(?:\u067e\u0627\u06cc\u0627\u0646|\u0622\u062e\u0631) (?:\u0647\u0631 )?(?:\u0645\u0627\u0647|\u0641\u0635\u0644|\u0633\u0627\u0644)(?! ?(?:\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0639\u0636\u0648\u06cc\u062a))|[\u6708\u5b63\u5e74\u5468](?:\u5ea6)?[\u5e95\u672b]|[\u6708\u5e74\u9031]\u672b|\u56db\u534a\u671f\u306e?(?:\u672b|\u7d42\u308f\u308a)", re.IGNORECASE)
# "to the 15th of a month", "Mitte des Monats", the first of the month
_MID_MONTH = re.compile(
    r"\b(?:\d{1,2}(?:st|nd|rd|th)|fifteenth|first|middle) (?:day )?of (?:the|a|any|each|every) (?:calendar )?month|\b(?:\d{1,2}\.|f[\u00fcu]nfzehnten|ersten|mitte) (?:tag )?(?:des|eines|jedes) (?:kalender)?monats|"
    r"\b(?:le |au )(?:\d{1,2}|quinze|premier) (?:du|de chaque) mois|\b(?:el |al )?(?:d[\u00eda]a )?(?:\d{1,2}|quince|primero) (?:del|de cada) mes\b|\b(?:il |al )?(?:\d{1,2}|quindici|primo) (?:del|di ogni) mese|\bmet[\u00e0a] mese|"
    r"\bay[\u0131i]n (?:\d{1,2}|on be[\u015fs]|ortas)|(?:15|\u0645\u0646\u062a\u0635\u0641) (?:\u0645\u0646 )?(?:\u0643\u0644 )?(?:\u0627\u0644)?\u0634\u0647\u0631|(?:15|\u067e\u0627\u0646\u0632\u062f\u0647\u0645|\u0646\u06cc\u0645\u0647|\u0648\u0633\u0637) (?:\u0647\u0631 )?\u0645\u0627\u0647|"
    r"(?:\u6bcf|\u6bce|\u5f53|\u5f53\u8be5)\u670815[\u65e5\u53f7]|\u6708\u4e2d|\u4e2d\u65ec", re.IGNORECASE)
# any other day of the month beside the end: a figure in the sentence that is not the period, or one of these words
_OTHER_DAY = re.compile(
    r"\d|\bfifteenth|\bfirst\b|\bmiddle|\bmid-?month|\bbeginning|\bstart\b|f[\u00fcu]nfzehnt|\bersten|\bmitte\b|anfang|beginn|\bquinz|\bpremier|\bmilieu|\bd[\u00e9e]but|\bquince|\bprimer|\bmediados|\bprincipio|\bquindic|\bprimo|\bmet[\u00e0a]\b|"
    r"\binizio|on be[\u015fs]|ortas|ba[\u015fs][\u0131i]|\u0645\u0646\u062a\u0635\u0641|\u0628\u062f\u0627\u064a\u0629|\u0639\u0634\u0631|\u067e\u0627\u0646\u0632\u062f\u0647|\u0646\u06cc\u0645\u0647|\u0627\u0648\u0627\u0633\u0637|\u0627\u0648\u0644|\u0622\u063a\u0627\u0632|\u5341\u4e94|\u6708\u4e2d|\u4e2d\u65ec|\u6708\u521d|\u5341\u4e94|\u521d\u65e5", re.IGNORECASE)
_ANY_TIME = re.compile(
    r"\bat any time|\bjederzeit|\b[\u00e0a] tout moment|\ben cualquier momento|\bin qualsiasi momento|\bin ogni momento|"
    r"\b(?:diledi[\u011fg]iniz|istedi[\u011fg]iniz|her) zaman|\u0641\u064a \u0623\u064a \u0648\u0642\u062a|\u0647\u0631 (?:\u0632\u0645\u0627\u0646|\u0648\u0642\u062a|\u0645\u0648\u0642\u0639)|\u968f\u65f6|\u96a8\u6642|\u3044\u3064\u3067\u3082|\u968f\u6642", re.IGNORECASE)
_END_WORDS = {
    "en": r"end(?:s|ing)?\b|expir\w*|renew\w*|runs out",
    "de": r"\w*ende\b|endet|ablauf\w*|abl[\u00e4a]uft|auslauf\w*|verl[\u00e4a]ngerung",
    "fr": r"fin\b|[\u00e9e]ch[\u00e9e]ance|expir\w*|terme\b|renouvellement|reconduction",
    "es": r"fin\b|final\b|finali\w*|vencimiento|t[\u00e9e]rmino|termina\w*|expira\w*|renovaci[\u00f3o]n|pr[\u00f3o]rroga",
    "it": r"fine\b|scadenza|scad[ea]\b|termine\b|termini\b|rinnovo|conclusione",
}
_LINK = {"en": r"before|prior to|ahead of|to", "de": r"vor|zum|bis zum", "fr": r"avant|pour", "es": r"antes|previ[oa]s? al?", "it": r"prima"}
# behind the period: "one month before the end", "einen Monat vor Ablauf"
_LATIN_BACK = re.compile("|".join(rf"\b(?:{_LINK[c]})\b[^.;\n]{{0,45}}?\b(?:{w})" for c, w in _END_WORDS.items()), re.IGNORECASE)
# "before the term ends, with one month's notice": the end in front of the period
_LATIN_FRONT = re.compile("|".join(rf"\b(?:{_LINK[c]})\b[^.;\n]{{0,30}}?\b(?:{w})" for c, w in _END_WORDS.items() if c != "en")
                          + r"|\b(?:before|prior to)\b[^.;\n]{0,30}?\b(?:" + _END_WORDS["en"] + ")", re.IGNORECASE)
_TR_END = re.compile(r"\b(?:son(?:u|undan|una|unun)\b|biti[\u015fs]\w*|bitim\w*|bitme\w*|dolma\w*|dolum\w*|sona er\w*|yenilen\w*|sona ermesi\w*)", re.IGNORECASE)
_TR_BEFORE = re.compile(r"\b[\u00f6o]nce", re.IGNORECASE)
_SCRIPTS = (  # (before, the end) of Arabic, Persian, Chinese, Japanese
    (re.compile("\u0642\u0628\u0644"), re.compile("\u0646\u0647\u0627\u064a\u0629|\u0627\u0646\u062a\u0647\u0627\u0621|\u0627\u0646\u0642\u0636\u0627\u0621|\u062a\u062c\u062f\u064a\u062f|\u0646\u0647\u0627\u064a\u062a\u0647")),
    (re.compile("\u067e\u06cc\u0634 \u0627\u0632|\u0642\u0628\u0644 \u0627\u0632|\u067e\u06cc\u0634|\u0642\u0628\u0644"), re.compile("\u067e\u0627\u06cc\u0627\u0646|\u0627\u062a\u0645\u0627\u0645|\u0627\u0646\u0642\u0636\u0627|\u0633\u0631\u0631\u0633\u06cc\u062f|\u062a\u0645\u062f\u06cc\u062f|\u062e\u0627\u062a\u0645\u0647")),
    (re.compile("\u524d"), re.compile("(?:\u5c4a\u6ee1|\u5c46\u6eff|\u5230\u671f|\u671f\u6ee1|\u671f\u6eff|\u7ed3\u675f|\u7d50\u675f|\u7ec8\u6b62\u65e5|\u7eed\u7ea6|\u7e8c\u7d04|\u7eed\u671f)(?![\u540e\u5f8c])")),
    (re.compile("\u524d"), re.compile("(?:\u6e80\u4e86|\u7d42\u4e86|\u671f\u9593\u672b|\u66f4\u65b0\u65e5|\u671f\u9650)(?!\u5f8c)")),
)
# the label or the sentence that gives the end of the contract; a payment or a return has an end as well
_END = re.compile("|".join(
    rf"\b(?:{w})" for w in _END_WORDS.values()) + "|" + _TR_END.pattern + "|" + "|".join(e.pattern for _, e in _SCRIPTS)
    + r"|\bterm:|\bduration|laufzeit|\bdur[\u00e9e]e|\bduraci[\u00f3o]n|\bdurata|\bs[\u00fcu]re\w*|\u0645\u062f\u0629|\u0645\u062f\u062a|\u0627\u0639\u062a\u0628\u0627\u0631|\u671f\u95f4|\u671f\u9650|\u5408\u7ea6\u671f|\u671f\u9593",
    re.IGNORECASE)
_OTHER_END = re.compile(
    r"\bpay\w*|\binvoice|zahl\w*|rechnung|\bpaie\w*|\bpaye\w*|\bfacture|\bpag[ao]\w*|\bfactura|\bfattura|[\u00f6o]deme|fatura|\bwarrant\w*|garanti\w*|"
    r"\u062f\u0641\u0639|\u0633\u062f\u0627\u062f|\u0641\u0627\u062a\u0648\u0631\u0629|\u0636\u0645\u0627\u0646|\u067e\u0631\u062f\u0627\u062e\u062a|\u0642\u0628\u0636|\u0641\u0627\u06a9\u062a\u0648\u0631|\u06af\u0627\u0631\u0627\u0646\u062a\u06cc|\u0636\u0645\u0627\u0646\u062a|\u652f\u4ed8|\u4ed8\u6b3e|\u7f34\u8d39|\u8d26\u5355|\u652f\u6255|\u8acb\u6c42", re.IGNORECASE)


PASSED = "has passed"


@dataclass
class Notice:
    file: str
    n: int
    unit: str                    # "days", "weeks" or "months"
    kind: str                    # "today", "back", "fixed" or "term"
    end: Optional[date] = None   # the end of the contract, when the document gives exactly one; "fixed": the next one in reach
    last: Optional[date] = None  # the last day to give notice, end minus the period


ONE = re.compile("(?:\u0642\u0628\u0644|\u0628)\\s*(?:\u0627\u0644)?(?P<unit>\u0634\u0647\u0631|\u0623\u0633\u0628\u0648\u0639)(?!\\w)")  # Arabic "one month before" has no number


def _periods(sentence: str) -> List[Tuple[int, int, str]]:
    """date_facts._periods_at, with the Arabic month or week without a number."""
    found = date_facts._periods_at(sentence)
    return sorted(found + [(m.start("unit"), 1, "months" if m.group("unit") == "\u0634\u0647\u0631" else "weeks")
                           for m in ONE.finditer(sentence) if m.start("unit") not in [p[0] for p in found]])


def _sentences(text: str) -> List[str]:
    return [m.group(0) for m in _SENTENCE.finditer(text) if m.group(0).strip()]


def _fixed(sentence: str, pos: int) -> bool:
    """The period at pos leads to the end of a month, a quarter or a year, or to a day of every month ("zum 15. eines Monats")."""
    return any(p.search(sentence, max(0, pos - 60), pos + 80) for p in (_MONTH_END, _MID_MONTH))


def _is_back(sentence: str, pos: int) -> bool:
    """The period at pos has to pass before the contract ends."""
    if _ANY_TIME.search(sentence):
        return False
    text = _MONTH_END.sub(lambda m: "_" * len(m.group(0)), sentence)
    if _LATIN_BACK.search(text, pos, pos + 110) or _LATIN_FRONT.search(text, max(0, pos - 80), pos):
        return True
    if _TR_BEFORE.search(text, pos, pos + 30) and _TR_END.search(text, max(0, pos - 80), pos):
        return True
    return any(before.search(text, max(0, pos - 80), pos + 40) and end.search(text, max(0, pos - 80), pos + 80)
               for before, end in _SCRIPTS)


def back(end: date, n: int, unit: str, written: str) -> date:
    """end minus the period; months of the Solar Hijri calendar when the date is written in it."""
    from app.services import notice_periods
    return notice_periods._back(end, n, unit, written)


def _end_of(sentences: List[str]) -> Tuple[Optional[date], str]:
    """(the one end date of the contract, the sentence that gives it), (None, "") without one or with two."""
    from app.services import contract_end
    found = {}
    for s in sentences:
        if not (_END.search(s) or contract_end.MIN_TERM.search(s)) or _OTHER_END.search(s):
            continue
        dates = contract_terms.ends_in(s)  # a start is no end
        # "by 28 February 2027, one month before the end": the day to give notice, not the end
        if dates and not (len(dates) == 1 and _names_the_day(s)):
            found.setdefault(max(dates), s)
    end, written = next(iter(found.items())) if len(found) == 1 else (None, "")
    least = contract_terms.minimum(sentences)
    if not end or contract_terms.TRIAL.search(written) or (isinstance(least, date) and end < least - timedelta(days=3)):
        return None, ""
    return end, written


_BY = re.compile(r"\b(?:by|no later than|sp[\u00e4a]testens (?:am|bis)|bis (?:zum|sp[\u00e4a]testens)|avant le|au plus tard le|antes del|a m[\u00e1a]s tardar el|entro il|en ge[\u00e7c])\s*(?:\w+,?\s+)?\d", re.IGNORECASE)


def _names_the_day(sentence: str) -> bool:
    return bool(date_facts.NOTICE.search(sentence) and _BY.search(sentence))


_QUARTER = re.compile("quart|trimestre|\u00e7eyrek|ceyrek|\u0631\u0628\u0639|\u0641\u0635\u0644|\u5b63|\u56db\u534a\u671f", re.IGNORECASE)
_MONTH = re.compile("month|monat|mois|\\bmes\\b|mese|\\bay\\b|\u0634\u0647\u0631|\u0645\u0627\u0647|\u6708", re.IGNORECASE)


def _other_day(sentence: str, n: int, unit: str) -> bool:
    """The sentence names a day beside the end of the month or the quarter; its period and its dates do not count."""
    for start, stop, *_ in reversed(_dates_at(sentence)):
        sentence = sentence[:start] + " " + sentence[stop:]
    return bool(_OTHER_DAY.search(re.sub(rf"(?<!\d){n}(?!\d|\.|st|nd|rd|th)", " ", sentence)))


def _dates_at(text: str):
    from app.services import date_check
    return date_check._dated(text)


def _next_end(text: str, n: int, unit: str, today: date) -> Tuple[Optional[date], Optional[date]]:
    """(the next end of a month or a quarter the notice still reaches, the last day to give it), only for a plain text:
    one period, in weeks, in a document without a date ahead, without a term that can still run and without a second day the
    notice can lead to ("to the 15th or to the end of the month"); (None, None) otherwise."""
    from app.services import hijri_dates, notice_periods
    text = normalize_digits(text)
    step = {3 if _QUARTER.search(m.group(0)) else 1 if _MONTH.search(m.group(0)) else 0 for m in _MONTH_END.finditer(text)}
    solar = bool(notice_periods._SOLAR_YEAR.search(text))  # a Persian season or month is one of that calendar
    if unit != "weeks" or len(step) != 1 or 0 in step or any(d > today for d in date_facts.dates_in(text)) \
            or hijri_dates.WORD_DATE.search(text) or (not solar and re.search("\u0641\u0635\u0644|\u0645\u0627\u0647", text)):
        return None, None
    sentences = _sentences(text)
    least = contract_terms.minimum(sentences)
    if contract_terms.longer(sentences, n, unit) if least is None else least is True or least >= today:
        return None, None
    if _MID_MONTH.search(text) or any(_other_day(s, n, unit) for s in sentences if date_facts.NOTICE.search(s) or (n, unit) in date_facts.periods(s)):
        return None, None
    every = step.pop()
    year, month = notice_periods.gregorian_to_jalali(today)[:2] if solar else (today.year, today.month)
    for i in range(16):
        y, m = year + (month - 1 + i) // 12, (month - 1 + i) % 12 + 1
        end = (notice_periods.jalali_to_gregorian(y, m, notice_periods.jalali_month_length(y, m)) if solar
               else date(y, m, calendar.monthrange(y, m)[1]))
        if m % every == 0 and end - timedelta(weeks=n) >= today:
            return end, end - timedelta(weeks=n)
    return None, None


# "after that at any time with one month's notice": the minimum term comes first
_AFTER = re.compile(
    r"\bafter|\bonce\b|\bnach\b|\bdanach|\banschlie|\bapr[\u00e8e]s|\bensuite|\bdespu[\u00e9e]s|\bluego|\btras\b|\bdopo|\bsuccessiv|\bsonra|\u0628\u0639\u062f|\u067e\u0633 \u0627\u0632|\u540e|\u5f8c", re.IGNORECASE)


def _held_by_term(sentences: List[str], n: int, unit: str, today: date) -> bool:
    """A notice given today would lead to a day before a minimum term is over, or that term has no certain end. Not where the
    contract can be ended at any time."""
    if any(_ANY_TIME.search(s) and not _AFTER.search(s) for s in sentences):
        return False
    least = contract_terms.minimum(sentences)
    return least is True or (least is not None and date_facts._add_months(today, n, "gregorian") < least if unit == "months"
                             else least is not None and today + timedelta(days=n * (7 if unit == "weeks" else 1)) < least)


def in_passages(passages: str, today: date) -> List[Notice]:
    """The notice periods of the passages, document by document, each once."""
    from app.services import contract_end
    documents = {}
    for name, text in contract_end._blocks(passages):
        documents[name] = documents.get(name, "") + "\n" + text
    out = []
    for name, text in documents.items():
        sentences = _sentences(normalize_digits(text))
        kinds = []
        for s in sentences:
            about = date_facts.NOTICE.search(s)
            for pos, n, unit in _periods(s):
                if n == 1 and any(m.start() <= pos < m.end() for m in _MID_MONTH.finditer(s)):
                    continue  # "the 15th of a month" is no period of one month
                kind = "back" if _is_back(s, pos) and (about or _END.search(s)) else "fixed" if _fixed(s, pos) else "today"
                if (about or kind == "back") and (kind, n, unit) not in [k[:3] for k in kinds]:
                    kinds.append((kind, n, unit))
        backs = [k for k in kinds if k[0] == "back"]
        fixed = [Notice(name, n, unit, "fixed") for kind, n, unit in kinds if kind == "fixed"]
        if not backs and fixed:
            if len(kinds) == 1:
                fixed[0].end, fixed[0].last = _next_end(text, fixed[0].n, fixed[0].unit, today)
            out += fixed + [Notice(name, n, unit, "today") for kind, n, unit in kinds if kind == "today"]
            continue
        running = lambda n, unit: "term" if _held_by_term(sentences, n, unit, today) else "today"
        if not backs:
            # the notice words can stand on the line of the period, in another sentence
            out += [Notice(name, n, unit, running(n, unit)) for n, unit in date_facts.notice_periods_in(text)]
            continue
        end, written = _end_of(sentences)
        others = [Notice(name, n, unit, kind) for kind, n, unit in kinds if kind != "back"]
        if end and end < today and others:
            out += others
            continue
        out += [Notice(name, n, unit, "back", end, back(end, n, unit, written) if end else None) for _, n, unit in backs]
    return out


def fact(p: Notice, cal: str, today: date) -> str:
    """The line of a "back", a "fixed" or a "term" period in the DATE FACTS."""
    say = lambda d: date_facts.say(d, cal)
    period = f"{p.n} {p.unit[:-1] if p.n == 1 else p.unit}"
    who = f"last day to give notice{f' ([{p.file}])' if p.file else ''}: "
    rule = f"the document asks for notice {period} before the contract ends"
    if p.kind == "fixed" and p.last:
        return (f"- {who}{say(p.last)}, that is {period} before {say(p.end)}, the next end of a month or a quarter, "
                "as the document counts it, that a notice still reaches. Notice given later runs to the end after that one. Never count this "
                "period from today.")
    if p.kind == "fixed":
        return (f"- {who}the document counts the notice, {period}, to the end of a month, a quarter or a year: say the period "
                "as written, name no date for it and never count it from today.")
    if p.kind == "term":
        return (f"- {who}the document has a minimum term, and its notice period of {period} does not end the contract before that term "
                "is over: say the minimum term and the notice period as written, name no date that is not written there and never "
                "count the notice from today.")
    if not p.end:
        return f"- {who}{rule}, and no single end date was found in it: say the period as written, never count it from today."
    if p.end < today:
        return (f"- {who}{rule}; the end it gives, {say(p.end)}, has passed: what holds after that is said by the document, "
                "never count the period from today.")
    ends = (f" That day {PASSED}: notice given now is too late for the end on {say(p.end)}; what follows, for example that the "
            "contract goes on for another term, is said by the document." if p.last < today else
            f" {'That day is today: notice given today' if p.last == today else 'Today is in time: notice given by then'} ends "
            f"the contract on {say(p.end)}.")
    return (f"- {who}{say(p.last)}, that is {say(p.end)} (the end of the contract) minus {period}.{ends} Never count this "
            "period from today.")


# a letter or a text to write: no day is asked for, and a day ordered by the program ends up in the letter
_WRITE = re.compile(
    r"(?<!\bto )(?<!\bi )(?<!\bwe )\b(?:write|draft|compose|prepare)\b|\b(?:schreibe?|verfasse?|formuliere?|entwirf|erstelle?)\b|\b(?:[\u00e9e]cris|[\u00e9e]crivez|r[\u00e9e]dige[zr]?|pr[\u00e9e]pare[zr]?)\b|"
    r"\b(?:escribe|escriba|esc[r]?[i\u00ed]beme|redacta|redacte|prepara)\b|\b(?:scrivi|scriva|scrivimi|redigi|prepara)\b|\b(?:yaz|yaz[\u0131i]n|yazar m[\u0131i]s[\u0131i]n\w*|haz[\u0131i]rla)\b|"
    r"(?:\u0627\u0643\u062a\u0628|\u0623\u0643\u062a\u0628|\u0635\u063a|\u062d\u0631\u0631|\u062c\u0647\u0632)\w*|\u0628\u0646\u0648\u06cc\u0633|\u062a\u0646\u0638\u06cc\u0645 \u06a9\u0646|\u0622\u0645\u0627\u062f\u0647 \u06a9\u0646|(?:\u5199|\u5beb|\u8d77\u8349|\u64b0\u5199)(?![\u7740\u8457\u660e\u5728])|\u66f8\u3044\u3066|\u66f8\u3044\u3066\u304f\u3060\u3055\u3044|\u4f5c\u6210\u3057\u3066", re.IGNORECASE)
# the same as a question ("K\u00f6nnen Sie einen Brief schreiben?"); "until when must I write the notice?" asks for a day
_WRITE_ASKED = re.compile(
    r"\b(?:write|draft|compose)\s+(?:an?|my|the|me|us)\b|\b(?:\w*brief|\w*schreiben|e-?mail|mail|\w*k[\u00fcu]ndigung)\b[^.?!]{0,80}\b(?:schreiben|verfassen|formulieren|entwerfen|aufsetzen)\b|"
    r"\b(?:[\u00e9e]crire|r[\u00e9e]diger)\s+(?:une?|ma|la|le)\b|\b(?:escribir|redactar)(?:me)?\s+(?:una?|mi|la)\b|\b(?:scriver(?:e|mi)|rediger(?:e|mi))\s+(?:una?|la|il)\b", re.IGNORECASE)
# a question for a day or a time
_WHEN = re.compile(
    r"\bwhen\b|\b(?:what|which) (?:is the |would be the )?(?:\w+ )?(?:date|day)\b|\blast (?:possible )?day\b|\blatest\b|\bdeadline\b|\bhow long\b|\bby what\b|\bearliest\b|"
    r"\bwann\b|\bwelche[mnrs]?\b[^?.]{0,20}\b(?:tag|datum)|\bletzte[rn]? tag\b|\bsp[\u00e4a]testens\b|\bfr[\u00fcu]hestens\b|\bwie lange\b|\bstichtag\b|"
    r"\bquand\b|\bquel(?:le)?\b[^?.]{0,20}\b(?:date|jour)\b|\bdernier (?:jour|d[\u00e9e]lai)\b|\bau plus t(?:ard|[\u00f4o]t)\b|\bcombien de temps\b|"
    r"\bcu[\u00e1a]ndo\b|\bqu[\u00e9e] (?:d[\u00edi]a|fecha)\b|\bcu[\u00e1a]l\b[^?.]{0,30}\b(?:d[\u00edi]a|fecha|plazo)\b|\b[\u00fau]ltimo d[\u00edi]a\b|\ba m[\u00e1a]s tardar\b|\bcu[\u00e1a]nto tiempo\b|"
    r"\bquando\b|\b(?:che|quale|qual) [^?.]{0,20}(?:giorno|data)\b|\bultimo giorno\b|\bal pi[\u00f9u] (?:tardi|presto)\b|\bquanto tempo\b|\b(?:entro|fino a) quando\b|"
    r"\bne zaman\w*|\bhangi (?:g[\u00fcu]n|tarih)\w*|\bson g[\u00fcu]n\w*|\ben (?:ge[\u00e7c]|erken)\b|\bne kadar s[\u00fcu]re\w*|\bka[\u00e7c][\u0131i]na kadar|"
    r"\u0645\u062a\u0649|\u0623\u064a (?:\u064a\u0648\u0645|\u062a\u0627\u0631\u064a\u062e)|\u0645\u0627 (?:\u0647\u0648 )?(?:\u0622\u062e\u0631|\u062a\u0627\u0631\u064a\u062e|\u0627\u0644\u064a\u0648\u0645)|\u0622\u062e\u0631 (?:\u064a\u0648\u0645|\u0645\u0648\u0639\u062f)|\u0645\u0648\u0639\u062f|\u0623\u0642\u0631\u0628 \u062a\u0627\u0631\u064a\u062e|\u0643\u0645 \u0645\u0646 \u0627\u0644\u0648\u0642\u062a|(?<!\w)\u06a9\u06cc(?!\w)|\u0686\u0647 (?:\u0632\u0645\u0627\u0646|\u0631\u0648\u0632|\u062a\u0627\u0631\u06cc\u062e|\u0645\u0648\u0642\u0639|\u0648\u0642\u062a)|\u06a9\u062f\u0627\u0645 (?:\u0631\u0648\u0632|\u062a\u0627\u0631\u06cc\u062e)|\u0622\u062e\u0631\u06cc\u0646 (?:\u0631\u0648\u0632|\u0645\u0647\u0644\u062a|\u0632\u0645\u0627\u0646)|\u0632\u0648\u062f\u062a\u0631\u06cc\u0646|\u062f\u06cc\u0631\u062a\u0631\u06cc\u0646|\u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627|\u0645\u0647\u0644\u062a|\u0686\u0642\u062f\u0631 (?:\u0648\u0642\u062a|\u0632\u0645\u0627\u0646|\u0641\u0631\u0635\u062a)|\u062a\u0627 \u06a9\u06cc|\u4ec0\u4e48\u65f6\u5019|\u4ec0\u9ebc\u6642\u5019|\u4f55\u65f6|\u54ea[\u4e00]?\u5929|\u54ea\u4e2a\u65e5\u671f|\u51e0\u53f7|\u51e0\u6708|\u6700[\u665a\u8fdf\u65e9\u540e]|\u591a\u4e45|\u622a\u6b62|"
    r"\u3044\u3064|\u4f55\u65e5|\u4f55\u6708|\u671f\u9650|\u6700\u7d42\u65e5|\u6700\u77ed", re.IGNORECASE)
# "until when can I cancel?": the last day to give notice, not the day the contract ends
_UNTIL = re.compile(
    r"\b(?:until|till|by) (?:when|what|which)|\bby when|\bwhen\b[^?.]{0,60}\b(?:latest|at the latest|have to|must|need to|should)\b|\blast (?:possible )?day\b|\blatest\b|\bdeadline\b|\bhow long (?:can|may|do i (?:still )?have)|"
    r"\bbis wann|\bbis (?:zu )?welche[mnr]|\bwie lange (?:kann|darf|habe)|\bsp[\u00e4a]testens\b|\bletzte[rn]? tag\b|\bstichtag\b|"
    r"\bjusqu['\u2019][\u00e0a] (?:quand|quel)|\bau plus tard\b|\bdernier (?:jour|d[\u00e9e]lai)\b|\bavant quand\b|"
    r"\bhasta (?:cu[\u00e1a]ndo|qu[\u00e9e])|\ba m[\u00e1a]s tardar\b|\b[\u00fau]ltimo d[\u00edi]a\b|\bantes de qu[\u00e9e]\b|"
    r"\b(?:entro|fino a) (?:quando|che|quale)|\bal pi[\u00f9u] tardi\b|\bultimo giorno\b|"
    r"\bne zamana? kadar|\ben ge[\u00e7c]\b|\bson g[\u00fcu]n\w*|\bhangi tarihe kadar|"
    r"\u062d\u062a\u0649 \u0645\u062a\u0649|(?:\u0625\u0644\u0649|\u0627\u0644\u0649) \u0645\u062a\u0649|\u0622\u062e\u0631 (?:\u064a\u0648\u0645|\u0645\u0648\u0639\u062f)|\u062d\u062a\u0649 \u0623\u064a|\u0642\u0628\u0644 \u0623\u064a|\u0627\u0644\u0645\u0648\u0639\u062f \u0627\u0644\u0646\u0647\u0627\u0626\u064a|\u062a\u0627 (?:\u06a9\u06cc|\u0686\u0647|\u06a9\u062f\u0627\u0645)|\u0622\u062e\u0631\u06cc\u0646 (?:\u0631\u0648\u0632|\u0645\u0647\u0644\u062a|\u0632\u0645\u0627\u0646)|\u062f\u06cc\u0631\u062a\u0631\u06cc\u0646|\u0645\u0647\u0644\u062a|\u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627|\u6700[\u665a\u8fdf\u540e]|\u622a\u6b62|\u4e4b\u524d|"
    r"\u3044\u3064\u307e\u3067|\u4f55\u65e5\u307e\u3067|\u4f55\u6708\u307e\u3067|\u671f\u9650|\u6700\u7d42\u65e5|\u3044\u3064\u8fc4", re.IGNORECASE)


def _asking(question: str) -> str:
    """The question without its sentences that ask for a text to be written."""
    return " ".join(s for s in _sentences(question or "") if not _wants_text(s))


def _wants_text(sentence: str) -> bool:
    return bool(_WRITE.search(sentence) or (_WRITE_ASKED.search(sentence) and not _WHEN.search(sentence)))


def writes(question: str) -> bool:
    """Something is to be written, and no sentence beside that asks for a day."""
    if not any(_wants_text(s) for s in _sentences(question or "")):
        return False
    return not _WHEN.search(_asking(question))


def asks_for_a_day(question: str) -> bool:
    return not writes(question) and bool(_WHEN.search(question or ""))


def asks_last_day(question: str) -> bool:
    """"Until when can I cancel?"; not "if I give notice today, what is the last day?"."""
    return asks_for_a_day(question) and bool(_UNTIL.search(_asking(question))) and not date_facts._TODAY.search(question or "")
