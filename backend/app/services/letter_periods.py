"""Periods a letter counts from its own date (#589): "within 60 days from the date of this letter", "dans un délai de
deux mois à compter de la date d'établissement du présent avis", "ihbarname tarihinden itibaren 30 gün içinde",
"自本通知书落款日期起60日内", "この通知書の日付から起算して3か月以内".

Kit everyday-v1.1 on MSI (2.8.1, 14 Dec 2026), Q10 "Until what date can I object?" to a tax notice dated 20 November
2026: the answers said "within 60 days" with no date, or a wrong one (it 13 Feb, tr 29 Dec, de 25.12, fa 15 Dey). The
DATE FACTS of the prompt (date_facts.py) counted every period of the passages from today: "Monday, 14 December 2026 +
60 days = Friday, 12 February 2027", and the model copied that. A period the letter counts from its own date is now
counted from that date, once, with the way of counting the letter names:

* "from the date of the letter" and the like: the day of the letter is not counted (day 1 is the day after), so 60
  days from 20 November end on 19 January and two months on 20 January;
* Japanese "日付から起算して" counts the day of the letter as day 1: three months from 20 November end on 19 February;
* German "Bekanntgabe ... mit dem vierten Tag nach Aufgabe zur Post": the period runs from the fourth day after the
  letter's date (24 November), one month ends on 24 December;
* a last day on a weekend: when the letter says such a day moves to the next working day (Turkish "Sürenin son günü
  resmî tatil gününe (cumartesi veya pazar dahil) rastlarsa"), the next working day is the end; otherwise both days
  are named and the model is told the letter or the law decides (Spanish "un mes" ends on Sunday 20 December; the law
  moves it to Monday 21 December). Public holidays are not known here.

The date the period starts from is the date of the letter (dates_service.letter_date) of the same file among the
passages; without one nothing is said, and the period is not counted from today either. Periods from the day of receipt
or delivery are left alone: that day is not in the letter. Arabic script in locale_data (rules "period_from_letter").
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import List, Optional

from app.services import locale_rules
from app.services.locale_rules import normalize_digits

_A = "['’]"
# "from the date of this letter" in the languages written in Latin letters (Arabic, Persian, Chinese and Japanese:
# locale_data rules "period_from_letter")
FROM_LETTER = {
    "en": r"(?:from|of|after)\s+the\s+date\s+(?:of|on)\s+(?:this|the|our)\s+(?:letter|notice|notification|decision|"
          r"assessment|bill|invoice|statement|communication|calculation|demand)|"
          r"(?:from|of|after)\s+(?:the\s+)?(?:date\s+of\s+)?purchase",
    "de": r"(?:ab|nach|seit)\s+(?:dem\s+)?(?:Datum|Ausstellungsdatum)\s+(?:dieses|des)\s+(?:Schreibens|Bescheids?|Briefes)|"
          r"ab\s+(?:Bescheid|Rechnungs|Brief|Kauf)datum|(?:ab|nach)\s+(?:dem\s+)?Kauf(?:tag)?",
    "fr": rf"(?:à\s+compter|à\s+partir|à\s+dater)\s+(?:de\s+la\s+date\s+(?:d{_A}\s?(?:établissement|émission|envoi)|"
          rf"de\s+(?:la\s+)?(?:notification|présente?|cet|ce))|du\s+présent|de\s+la\s+présente)|"
          rf"(?:à\s+compter\s+de|après)\s+(?:la\s+date\s+d{_A}\s?)?(?:l{_A}\s?)?achat",
    "es": r"(?:a\s+partir|desde)\s+(?:(?:del|el)\s+día\s+siguiente\s+al\s+de\s+(?:la\s+|esta\s+)?notificación|de\s+la\s+fecha\s+de\s+"
          r"(?:la\s+notificación|(?:este|esta|la\s+presente|el\s+presente)\s+\w+|emisión))|"
          r"(?:desde|a\s+partir\s+de)\s+la\s+(?:fecha\s+de\s+(?:la\s+)?)?compra",
    "it": rf"dalla\s+data\s+(?:della\s+presente|del\s+presente|di\s+questa|di\s+questo|di\s+emissione|"
          rf"dell{_A}\s?(?:avviso|atto))|dall{_A}\s?acquisto|dalla\s+data\s+(?:di\s+|d{_A}\s?)acquisto",
    # "a partir da data desta notificação", "contados da data de emissão"; not "da data da notificação" (the day it
    # was received)
    "pt": r"(?:(?:a\s+partir|a\s+contar|contad[oa]s)\s+da|ap[óo]s\s+a)\s+data\s+(?:dest[ae]\s+\w+|d[ao]\s+present[e]"
          r"(?:\s+\w+)?|de\s+emiss[ãa]o)|(?:a\s+partir|a\s+contar|contad[oa]s|ap[óo]s\s+a)\s+(?:da\s+)?(?:data\s+da\s+)?compra",
    # "с даты настоящего уведомления", "со дня выставления счета"; not "со дня получения" (the day it was received)
    "ru": r"(?:с|со|от|после)\s+(?:дня|даты|момента)\s+(?:(?:настоящего|данного|этого)\s+\w+|"
          r"(?:выставления|составления|отправки|направления|вынесения)(?:\s+\w+)?|покупки|приобретения)",
    # "з дати цього повідомлення", "з дня виставлення рахунку"; not "з дня отримання" (the day it was received)
    "uk": r"(?:з|із|зі|від|після)\s+(?:дня|дати|моменту)\s+(?:(?:цього|даного|цієї|даної)\s+\w+|"
          r"(?:виставлення|складання|відправлення|надсилання|винесення|формування)(?:\s+\w+)?|покупки|придбання|купівлі)",
    # "इस पत्र की तारीख़ से", "चालान की तारीख से", "जारी होने की तिथि से", "ख़रीद की तारीख़ से"; not "प्राप्ति की तारीख़ से" (the day it was received)
    "hi": r"(?:(?:इस|इसी)\s+)?(?:पत्र|नोटिस|सूचना|आदेश|बिल|चालान|इनवॉइस|स्टेटमेंट)\s+(?:की|के\s+जारी\s+होने\s+की)\s+(?:तारीख़?|तिथि|दिनांक)\s+से|"
          r"जारी\s+(?:होने|करने)\s+की\s+(?:तारीख़?|तिथि|दिनांक)\s+से|ख़?रीद(?:ारी|ी)?\s+(?:की\s+(?:तारीख़?|तिथि|दिनांक)\s+से|के\s+बाद)",
    "tr": r"(?:ihbarname|yazı|karar|belge|fatura|düzenleme|satış|satın\s+alma|teslim)(?:nin|nın)?\s+tarihinden\s+itibaren|"
          r"bu\s+\w+\s+tarihinden\s+itibaren",
}
# a period under the return rule of a receipt ("RETURNS: unused items ... within 30 days with this receipt") runs from
# the day of the purchase, the receipt's date, also where the receipt does not say so; the rule is a label ("RETURNS:",
# "UMTAUSCH/RÜCKGABE:", "【返品・交換】"), so "the router must be returned within 30 days after the contract ends" is
# none. Arabic and Persian words in locale_data rules "return_words".
RETURNS = {
    "en": r"returns?|refunds?", "de": r"r[üu]ckgabe|umtausch", "fr": r"retours?|remboursements?",
    "es": r"devoluci[oó]n(?:es)?|cambios?", "it": r"resi|reso|cambi", "pt": r"devolu[çc](?:[ãa]o|[õo]es)|trocas?", "ru": r"возврат\w*|обмен\w*",
    "uk": r"повернення|обмін\w*",
    "hi": r"(?:वापसी|रिटर्न|रिफ़?ंड)(?:\s*/\s*[\u0900-\u0963\u0971-\u097f]+)?(?:\s+(?:नीति|पॉलिसी|के\s+नियम))?",
    "tr": r"[iİ]ade|değişim",
}
# a purchase, in the anchors of FROM (a period from the purchase is a shop's rule: no weekend moves it)
PURCHASE = re.compile(r"purchase|kauf|achat|compra|acquist|satış|satın|придбан|купівл|购买|買上|買い上|購入|ख़?रीद|pembelian|"
                      "\u0627\u0644\u0634\u0631\u0627\u0621|\u062e\u0631\u06cc\u062f", re.IGNORECASE)
NEAR_RETURN = 160
# a scan: "3O days", "l4 giorni", "2O26", "dal1a data di acquist0", "次曰起" (#590): a token of figures with one or
# two letters that look like them is read as figures, a word with one or two such figures as a word
_TOKEN = re.compile(r"[A-Za-zÀ-ÿ0-9]+")
_AS_FIGURE, _AS_LETTER = str.maketrans("OoIl", "0011"), str.maketrans("01", "ol")


def _repair(text: str) -> str:
    """The text with the usual misreadings of a scan put right, and without the spaces around its line breaks and the
    runs of spaces of its layout (an Arabic receipt breaks "from the date of purchase" over two lines)."""
    def one(m):
        t = m.group(0)
        figures, letters = sum(c.isdigit() for c in t), sum(c.isalpha() for c in t)
        if figures and letters and letters <= 2 and all(c in "OoIl" for c in t if c.isalpha()):
            return t.translate(_AS_FIGURE)
        if figures and letters >= 3 and figures <= 2 and all(c in "01" for c in t if c.isdigit()) and not t[0].isdigit():
            return t.translate(_AS_LETTER)
        return t
    text = re.sub(r"[ \t\u3000]*\n[ \t\u3000]*", "\n", re.sub(r"[ \t\u3000]{2,}", " ", text))
    return _TOKEN.sub(one, text).replace("曰", "日")


# German: the period runs from the day the notice counts as delivered, "der vierte Tag nach Aufgabe zur Post"
_DE_DELIVERED = re.compile(r"bekannt\s*gegeben|Bekanntgabe", re.IGNORECASE)
_DE_POST = re.compile(r"(?P<n>dritten|vierten|3\.|4\.)\s+Tag\s+nach\s+(?:der\s+)?Aufgabe\s+zur\s+Post", re.IGNORECASE)
_DE_POST_DAYS = {"dritten": 3, "3.": 3, "vierten": 4, "4.": 4}
# Japanese "起算して" from the date itself: that day is day 1 ("翌日から起算して" is the usual way)
_INCLUSIVE = re.compile(r"(?<!翌日から)起算")
# the letter says a last day on a weekend or holiday moves to the next working day
WEEKEND_MOVES = {
    "en": r"(?:weekend|saturday|sunday|public holiday|bank holiday)[^.\n]{0,160}(?:next|following)\s+(?:working|business)\s+day",
    "de": r"(?:Sonnabend|Samstag|Sonntag|Feiertag)[^.\n]{0,160}(?:nächsten|folgenden)\s+Werktag",
    "fr": r"(?:samedi|dimanche|jour\s+férié)[^.\n]{0,160}(?:premier|prochain)\s+jour\s+ouvr",
    "es": r"(?:sábado|domingo|inhábil|festivo)[^.\n]{0,160}(?:primer|siguiente)\s+día\s+hábil",
    "it": r"(?:sabato|domenica|festiv)[^.\n]{0,160}(?:primo|successivo)\s+giorno\s+(?:non\s+festivo|lavorativo|feriale)",
    "pt": r"(?:s[áa]bado|domingo|feriado)[^.\n]{0,160}(?:primeiro|pr[óo]ximo|seguinte)\s+dia\s+[úu]til",
    "ru": r"(?:суббот\w+|воскресень\w+|выходн\w+|праздничн\w+|нерабоч\w+)[^.\n]{0,160}(?:ближайш\w+|следующ\w+|перв\w+)\s+(?:за\s+ним\s+)?рабоч\w+\s+д(?:ень|ня)",
    "uk": r"(?:субот\w+|неділ\w+|вихідн\w+|святков\w+|неробоч\w+)[^.\n]{0,160}(?:найближч\w+|наступн\w+|перш\w+)\s+(?:за ним\s+)?робоч\w+\s+д(?:ень|ня)",
    "hi": r"(?:शनिवार|रविवार|छुट्टी|अवकाश)[^.\n\u0964]{0,160}अगल[ेा]\s+(?:कार्य\s?दिवस|कामकाजी\s+दिन)",
    "tr": r"(?:tatil|cumartesi|pazar)[^.\n]{0,160}(?:ilk|izleyen)\s+iş\s+gün",
}
NEAR_BEFORE, NEAR_AFTER, DE_AFTER = 30, 120, 260
_HEADER = re.compile(r"^\[(?:[^:\]\n]*:\s*)?(?P<file>[^\]\n]+?)(?:\s*\([^()\n]*\))?\]\s*$", re.MULTILINE)
_SENTENCE_END = re.compile(r"[.!?\n。！？\u061f\u0964]")


def _data_rule(name: str) -> str:
    return "|".join(f"(?:{f})" for code, f in locale_rules.RULES.get(name, {}).items() if f and code not in FROM_LETTER)


FROM = re.compile("|".join(f"(?:{f})" for f in list(FROM_LETTER.values()) + [_data_rule("period_from_letter")] if f),
                  re.IGNORECASE)
RETURN = re.compile(r"(?:^|[\s\[【(])(?:" + "|".join(f"(?:{f})" for f in list(RETURNS.values())
                                                        + [_data_rule("return_words")] if f)
                    + r")(?:\s*[/・]\s*\w+)?\s*[:：】]", re.IGNORECASE | re.MULTILINE)
MOVES = re.compile("|".join(f"(?:{f})" for f in list(WEEKEND_MOVES.values()) + [_data_rule("weekend_moves")] if f),
                   re.IGNORECASE)


OBJECTION = locale_rules.compiled("objection", "(?:{})")
# a question about objecting: the objection words of the ten languages, and "contestare", "dispute", "disagree"
# (date_check acts on a period counted from the letter only for such a question: "when do I have to pay?" is
# about another day)
ASKED = re.compile(r"(?:" + locale_rules.rule("objection") + r")|contest\w*|disput\w*|disagree\w*|आपत्ति|अपील", re.IGNORECASE)


def _sentence(text: str, pos: int) -> str:
    """The sentence around a position, with the one before it (the German period names the objection there)."""
    before = [m.end() for m in _SENTENCE_END.finditer(text, 0, pos)]
    after = _SENTENCE_END.search(text, pos)
    return text[(before[-2] if len(before) > 1 else 0):(after.start() if after else len(text))]


@dataclass
class LetterPeriod:
    file: str
    n: int
    unit: str            # "days", "weeks" or "months"
    letter: date         # the date of the letter
    start: date          # the day the period is counted from (the letter's date, or the day it counts as delivered)
    inclusive: bool      # the start day is day 1
    end: date            # the last day by the calendar
    moved: Optional[date]  # the next working day when the end falls on a weekend
    letter_moves: bool   # the letter itself says a weekend end moves to the next working day
    objection: bool = False  # the sentence of the period is about an objection or appeal
    purchase: bool = False   # counted from the day of a purchase (the date of the receipt)
    sentence: str = ""       # the sentence of the period

    @property
    def result(self) -> date:
        return self.moved if self.moved and self.letter_moves else self.end

    @property
    def other(self) -> Optional[date]:
        """The other day the answer may name: the end by the calendar when the letter does not say how a weekend end
        is treated."""
        return self.moved if self.moved and not self.letter_moves else None


def _blocks(passages: str) -> List[tuple]:
    """[(file, text)] of the passages, as chat() writes them ("[Document: 07_tax_notice.txt (Chunk 1)]")."""
    heads = list(_HEADER.finditer(passages or ""))
    if not heads:
        return [("", passages or "")]
    out = []
    for i, m in enumerate(heads):
        out.append((m.group("file").strip(), passages[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(passages)]))
    return out


def _weekend(text: str) -> tuple:
    """The weekend days of the letter's country: Friday and Saturday for Arabic, Friday for Persian, else Saturday
    and Sunday."""
    from app.services import solar_hijri
    if re.search("[\u0600-\u06ff]", text):
        return (4,) if solar_hijri.is_persian(text) else (4, 5)
    return (5, 6)


def _end(start: date, n: int, unit: str, inclusive: bool) -> date:
    from app.services.dates_service import plus_period
    end = plus_period(start, n, unit)
    return end - timedelta(days=1) if inclusive else end


def _anchor(text: str, pos: int, length: int) -> Optional[re.Match]:
    """The "from the date of this letter" of the period at text[pos:pos+length]: right before it, or behind it in its
    sentence."""
    for m in FROM.finditer(text, max(0, pos - NEAR_BEFORE - 60), pos):
        if 0 <= pos - m.end() <= NEAR_BEFORE:
            return m
    stop = _SENTENCE_END.search(text, pos + length)
    m = FROM.search(text, pos + length, min(stop.start() if stop else len(text), pos + length + NEAR_AFTER))
    return m


def _counted(text: str):
    """(position, number, unit, days after the letter's date the period starts, the start day is day 1) of every
    period of the text that the letter counts from its own date."""
    from app.services import date_facts
    spots = date_facts._periods_at(text)
    for i, (pos, n, unit) in enumerate(spots):
        length = 1 + len(re.match(r"\S*(?:\s+\S+)?", text[pos:]).group(0))
        m = _anchor(text, pos, length)
        if m:
            yield pos, n, unit, 0, bool(_INCLUSIVE.search(m.group(0))), bool(PURCHASE.search(m.group(0)))
            continue
        # German: "Die Frist ... beträgt einen Monat. Sie beginnt mit Ablauf des Tages, an dem Ihnen dieser Bescheid
        # bekannt gegeben worden ist ... gilt die Bekanntgabe mit dem vierten Tag nach Aufgabe zur Post als bewirkt"
        window = text[pos:min(spots[i + 1][0] if i + 1 < len(spots) else len(text), pos + DE_AFTER + 200)]
        post = _DE_POST.search(window)
        if _DE_DELIVERED.search(window[:DE_AFTER]) and post:
            yield pos, n, unit, _DE_POST_DAYS[post.group("n").lower()], False, False
            continue
        # the return rule of a receipt, in the paragraph before the period
        before = text[max(0, pos - NEAR_RETURN):pos].split("\n\n")[-1]
        if RETURN.search(before) and (i == 0 or spots[i - 1][0] < pos - len(before)):
            yield pos, n, unit, 0, False, True


def _receipt_date(text: str) -> Optional[str]:
    """The date at the head of a receipt without a label ("2026年11月14日(土) 14:32" under the shop's address): the
    first date of its first ten lines, for a text with a return rule. ISO or None."""
    from app.services import date_facts
    if not RETURN.search(text):
        return None
    head = "\n".join([line for line in text.splitlines() if line.strip()][:10])
    found = date_facts.dates_in(head)
    return found[0].isoformat() if found else None


def counted_periods(passages: str) -> set:
    """{(number, unit)} of the periods the letters count from their own date, whether or not their date is known:
    date_facts never counts these from today."""
    return {(n, unit) for _, raw in _blocks(passages) for _, n, unit, *_ in _counted(_repair(normalize_digits(raw)))}


def found(passages: str) -> List[LetterPeriod]:
    """The periods of the passages that the letter counts from its own date, with their last day (a letter without a
    date of its own has none)."""
    from app.services.dates_service import letter_date
    blocks = _blocks(passages)
    dates = {}
    for name, text in blocks:
        if not dates.get(name):
            written = letter_date(_repair(text)) or _receipt_date(_repair(normalize_digits(text)))
            dates[name] = date.fromisoformat(written) if written else None
    out = []
    for name, raw in blocks:
        text, letter = _repair(normalize_digits(raw)), dates.get(name)
        if not letter:
            continue
        for pos, n, unit, after, inclusive, purchase in _counted(text):
            start = letter + timedelta(days=after)
            end = _end(start, n, unit, inclusive)
            moved = None
            if end.weekday() in _weekend(text) and not purchase:
                moved = end
                while moved.weekday() in _weekend(text):
                    moved += timedelta(days=1)
            item = LetterPeriod(name, n, unit, letter, start, inclusive, end, moved, bool(MOVES.search(text)),
                                bool(OBJECTION.search(_sentence(text, pos))), purchase, _sentence(text, pos).strip())
            if all((o.file, o.n, o.unit) != (name, n, unit) for o in out):
                out.append(item)
    return out


def deadlines(text: str, have: list) -> list:
    """The last days of the periods a letter counts from its own date, as dates_service.FoundDate deadlines (an objection
    when the sentence is about one), for the deadline list (#676: the traffic fines of the kit, "Within 28 days of the
    date of this notice, tell us who was driving", "dentro de los 20 días naturales contados desde el día siguiente al
    de esta notificación", had no due date at all). have: the dates found already; a day among them is not added twice
    ("au plus tard le 15 janvier 2027" is the end of the 45 days). Not a return window of a receipt: that is no task."""
    from app.services.dates_service import FoundDate
    days = {f.date for f in have}
    out = []
    for p in found(text):
        if p.purchase or p.result.isoformat() in days:
            continue
        days.add(p.result.isoformat())
        out.append(FoundDate(date=p.result.isoformat(), kind="objection" if p.objection else "deadline",
                             text=p.sentence[:240]))
    return out


def status(p: LetterPeriod, today: date, cal: str = "gregorian") -> str:
    """Where today stands in the period: the last day itself still belongs to it (#590, MSI en/es Q24 on 14 December,
    the last day of a 30-day return window: "30 days have passed, you can no longer return it")."""
    from app.services.date_facts import say
    left = (p.result - today).days
    if left > 0:
        return (f" Today, {say(today, cal)}, the period is still open: {left} more day{'s' if left > 1 else ''} after "
                "today, the last day included.")
    if left == 0:
        return (f" Today, {say(today, cal)}, IS that last day: the period is still open today, to the end of the day; "
                "it is not over.")
    return f" That last day has passed: the period ended {-left} day{'s' if left < -1 else ''} before today."


def fact(p: LetterPeriod, cal: str = "gregorian", today: Optional[date] = None) -> str:
    """One line of the DATE FACTS (date_check.letter_rows reads "the period ends on" and "if it moves")."""
    from app.services.date_facts import say
    of = f" of {p.file}" if p.file else ""
    if p.start != p.letter:
        way = (f"counted from the day the letter counts as delivered, {say(p.start, cal)} (the letter dated "
               f"{say(p.letter, cal)} says so), that day not counted")
    elif p.purchase:
        way = f"counted from the day of purchase, the date of the receipt, {say(p.letter, cal)}, that day not counted"
    elif p.inclusive:
        way = f"counted from the date of the letter, {say(p.letter, cal)}, that day counted as day 1"
    else:
        way = f"counted from the date of the letter, {say(p.letter, cal)}, that day not counted"
    unit = p.unit[:-1] if p.n == 1 else p.unit
    kind = "period to object" if p.objection else "period"
    line = f"- {kind} counted from the letter{of}: {p.n} {unit}, {way}: the period ends on {say(p.end, cal)}."
    if p.moved and p.letter_moves:
        line += (" That day is a weekend day, and the letter says such a last day moves to the next working day: "
                 f"the period ends on {say(p.moved, cal)}.")
    elif p.moved:
        line += (" That day is a weekend day; only where the letter or the law moves such a last day to the next "
                 f"working day, that is {say(p.moved, cal)}.")
    return line + (status(p, today, cal) if today else "") + " Count this period from the letter, never from today."
