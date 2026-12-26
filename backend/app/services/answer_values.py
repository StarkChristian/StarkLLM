"""The values of a document answer, checked against what the model was given (harness idea A, 23 Dec 2026).

A small model copies a date, a reference code or an amount from up to 24 pieces of text and sometimes gets one figure
wrong, takes it from the other letter, or makes it up. After the answer is written, every date, reference code, long
reference number and amount of it is looked for in the text the model read: the passages, the question, the earlier
chat and the facts StarkLLM worked out itself and put into the prompt (DATE FACTS, amount and sum facts). The values are
read by chat_values.py, so "14.03.2027" and "14 March 2027", "1.234,56" and "1,234.56", Persian and Arabic figures and a
Solar Hijri date and its Gregorian one are the same value, as in the check of a chat's summary (summary_check.py).

What is not found gets a note after the answer, written by rule in the language of the answer, like payment_check.py
and date_check.py (a streamed answer was shown already; nothing in it is changed):

* a code or reference number: when exactly one of the text read is the same but for a figure or two, the note says
  which one the document has (as summary_check puts a copied code right); else it is named as not found;
* a date: not found and not worked out of a date of the text read or today (a number of days, weeks, months or years
  later or earlier, the end of the month) - a deadline counted by the model is no alarm;
* an amount without a currency sign: not found and not worked out of the amounts read (payment_check's rules: sums,
  differences, multiples, shares, rounding).

Account numbers (IBAN) and amounts with a currency are payment_check.py's (2.8.1) and are left to it, so one value never
gets two notes. Only for answers given from documents (the chat passes the text read only then). On only with
STARKLLM_ANSWER_VALUES=on (off until measured). Arabic script in escapes (docs/RULES.md, R2); the texts other than en and de are
drafts."""
import calendar
import logging
import os
import re
from datetime import date, timedelta
from typing import Callable, Iterable, List, NamedTuple, Optional

from app.services import chat_values as cv
from app.services.locale_rules import normalize_digits

logger = logging.getLogger(__name__)

MAX_NAMED = 3                  # values named in the note
NEAR = 0.8                     # likeness of a code copied with a wrong figure (summary_check._copied_wrong)
DAYS = 31                      # a date this many days before or after one read is worked out ("within 14 days")
WEEKS = 8
MONTHS = (1, 2, 3, 4, 6, 9, 12, 18, 24, 36)
YEARS = 5

# (head word, not found: {values}, a near one: {right} {wrong}, compare it)
TEXTS = {
    "en": ("Check against the letter:", "Not found like this in the documents: {values}.",
           "The document has {right}, not {wrong}.", "Compare it with the letter before you rely on it."),
    "de": ("Mit dem Brief vergleichen:", "So nicht in den Dokumenten gefunden: {values}.",
           "Im Dokument steht {right}, nicht {wrong}.", "Vergleichen Sie es mit dem Brief, bevor Sie sich darauf verlassen."),
    "fr": ("À vérifier :", "Introuvable tel quel dans les documents : {values}.",
           "Le document indique {right}, pas {wrong}.", "Comparez avec la lettre avant de vous y fier."),
    "es": ("A comprobar:", "No se encontró así en los documentos: {values}.",
           "El documento dice {right}, no {wrong}.", "Compárelo con la carta antes de fiarse de ello."),
    "it": ("Da verificare:", "Non trovato così nei documenti: {values}.",
           "Il documento riporta {right}, non {wrong}.", "Confronti con la lettera prima di fidarsi."),
    "pt": ("Para conferir:", "Não encontrado assim nos documentos: {values}.",
           "O documento diz {right}, não {wrong}.", "Compare com a carta antes de confiar nisso."),
    "tr": ("Kontrol edin:", "Belgelerde bu şekilde bulunamadı: {values}.",
           "Belgede {wrong} değil, {right} yazıyor.", "Güvenmeden önce mektupla karşılaştırın."),
    "zh": ("请核对：", "文件中未找到这样写的内容：{values}。", "文件中写的是{right}，不是{wrong}。", "使用前请与信件核对。"),
    "ja": ("確認してください：", "文書にこの形では見つかりません：{values}。", "文書には{wrong}ではなく{right}とあります。",
           "使う前に手紙と照らし合わせてください。"),
    "ar": ("\u062a\u062d\u0642\u0642:",
           "\u0644\u0645 \u064a\u064f\u0639\u062b\u0631 \u0639\u0644\u0649 \u0647\u0630\u0627 \u0628\u0647\u0630\u0627 \u0627\u0644\u0634\u0643\u0644 \u0641\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a: {values}.",
           "\u0641\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f {right} \u0648\u0644\u064a\u0633 {wrong}.",
           "\u0642\u0627\u0631\u0646\u0647 \u0628\u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0642\u0628\u0644 \u0627\u0644\u0627\u0639\u062a\u0645\u0627\u062f \u0639\u0644\u064a\u0647."),
    "fa": ("\u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f:",
           "\u062f\u0631 \u0627\u0633\u0646\u0627\u062f \u0628\u0647 \u0627\u06cc\u0646 \u0634\u06a9\u0644 \u067e\u06cc\u062f\u0627 \u0646\u0634\u062f: {values}.",
           "\u062f\u0631 \u0633\u0646\u062f {right} \u0622\u0645\u062f\u0647 \u0627\u0633\u062a\u060c \u0646\u0647 {wrong}.",
           "\u067e\u06cc\u0634 \u0627\u0632 \u0627\u062a\u06a9\u0627 \u0628\u0647 \u0622\u0646\u060c \u0628\u0627 \u0646\u0627\u0645\u0647 \u0645\u0642\u0627\u06cc\u0633\u0647 \u06a9\u0646\u06cc\u062f."),
}
_CLOSE = ("zh", "ja")   # no space between sentences
_RTL = ("ar", "fa")
_REFERENCE = re.compile(r"\d{5,}")          # a customer or invoice number of figures only
_BARE_AMOUNT = re.compile(r"\d(?:[\d.,'\u2019 \u00a0\u202f]*\d)?[.,]\d{2}")   # "1.234,56", "1,234.56", "84.20"
# "300-word", "600-750": read as a code, but plain numbers (summary_check._NUMBERS)
_NUMBERS = re.compile(r"\d+\s?[-\u2013]\s?(?:\d{1,4}|[^\W\d_A-Z]+)")


class Finding(NamedTuple):
    wrong: str          # the value as the answer writes it
    right: str = ""     # the one of the text read it is a copy of, or ""


def _compact(text: str) -> str:
    return re.sub(r"[\W_]+", "", normalize_digits(text or "")).upper()


def _add_months(d: date, n: int) -> Optional[date]:
    y, m = divmod(d.month - 1 + n, 12)
    year = d.year + y
    if not 1 <= year <= 9999:
        return None
    month = m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _worked_out_days(days: Iterable[date]) -> set:
    """Every day a deadline or a period counted from one of `days` may end on."""
    out = set()
    for d in set(days):
        try:
            out.update(d + timedelta(days=k) for k in range(-DAYS, DAYS + 1))
            out.update(d + timedelta(weeks=k) for k in range(-WEEKS, WEEKS + 1))
            for n in MONTHS + tuple(12 * y for y in range(1, YEARS + 1)):
                out.update(x for x in (_add_months(d, n), _add_months(d, -n)) if x)
            out.add(d.replace(day=calendar.monthrange(d.year, d.month)[1]))
            # the end of the next months ("by the end of next month")
            out.update(x.replace(day=calendar.monthrange(x.year, x.month)[1]) for x in (_add_months(d, n) for n in (1, 2, 3)) if x)
        except (OverflowError, ValueError):   # pragma: no cover - a date at the edge of the calendar
            continue
    return out


def _date_explained(v: cv.Value, worked: set) -> bool:
    kind = v.key[0]
    if kind == "day":
        return v.key[1] in worked
    if kind == "md":
        return any((d.month, d.day) == v.key[1:] for d in worked)
    if kind == "solar":
        return any(cv._solar(d) == v.key[1:] for d in worked)
    return True   # pragma: no cover - an unknown kind of date is not doubted


def _near(v: cv.Value, read: List[cv.Value]) -> Optional[cv.Value]:
    """The one value of the text read that `v` is a copy of with a wrong figure or two; None when that is not clear."""
    alike = []
    for r in read:
        if r.kind != v.kind or len(cv.digits(r)) != len(cv.digits(v)):
            continue
        if v.kind == "code" and len(r.key[0]) != len(v.key[0]):
            continue
        if cv.likeness(v, r) >= NEAR and not cv.find(r, alike):
            alike.append(r)
    return alike[0] if len(alike) == 1 else None


def _unexplained_amounts(texts: List[str], read: str) -> Optional[List[str]]:
    """Of the amounts written without a currency, those the amounts read do not explain (payment_check's rules: the
    same, a sum, a difference, a multiple, a share, a rounding). None when the text read holds no amounts at all."""
    from app.services import payment_check as pc
    if not any(currency or decimal for _, currency, decimal in pc._money(pc._plain(read))):
        return None
    asked = {t: pc._cents(pc._plain(t)) for t in texts}
    asked = {t: c for t, c in asked.items() if c}
    if not asked:
        return []
    open_ = {c for c, _ in pc._unexplained("", read, asked=[(c, True) for cs in asked.values() for c in cs])}
    return [t for t, cs in asked.items() if cs <= open_]


def _money_spans(answer: str) -> List[tuple]:
    """Where the answer has an amount with a currency (payment_check's, left to it)."""
    from app.services import payment_check as pc
    plain = pc._plain(answer)
    if len(plain) != len(answer):   # pragma: no cover - normalize_digits keeps every place
        return []
    return [span for _, currency, _, span in pc._money(plain, spans=True) if currency]


def findings(answer: str, read: str, today: Optional[date] = None, skip_dates: bool = False) -> List[Finding]:
    """The values of the answer the text read does not hold and that are not worked out of it, in the order they stand
    in. read: everything the model was given (passages, prompt with its facts, question, earlier chat). Never raises."""
    try:
        return _findings(answer or "", read or "", today, skip_dates)
    except Exception as e:   # a check of its own may never cost the answer
        logger.warning(f"values of the answer not checked: {e}")
        return []


def _findings(answer: str, read: str, today: Optional[date], skip_dates: bool) -> List[Finding]:
    mine = [v for v in cv.values(answer) if v.kind in ("date", "code", "num") and cv.worth_keeping(v)]
    if not mine or not read.strip():
        return []
    given = cv.values(read)
    compact = _compact(read)
    days = [v.key[1] for v in given if v.kind == "date" and v.key[0] == "day"] + ([today] if today else [])
    worked = None
    out: List[Finding] = []
    bare: List[str] = []
    money = _money_spans(answer)
    for v in mine:
        if cv.find(v, given) or (v.kind == "num" and any(a < v.end and v.start < b for a, b in money)):
            continue
        if v.kind == "date":
            if skip_dates:
                continue
            worked = worked if worked is not None else _worked_out_days(days)
            if not _date_explained(v, worked):
                out.append(Finding(v.text))
        elif v.kind == "code":
            if _NUMBERS.fullmatch(v.text) or _compact(v.text) in compact:
                continue
            good = _near(v, given)
            out.append(Finding(v.text, good.text if good else ""))
        elif _REFERENCE.fullmatch(cv.digits(v)) and _REFERENCE.fullmatch(normalize_digits(v.text).strip()):
            if cv.digits(v) in re.sub(r"\D", "", normalize_digits(read)) or _unexplained_amounts([v.text], read) == []:
                continue   # in the text read with other spaces, or a whole amount worked out of its amounts
            good = _near(v, given)
            out.append(Finding(v.text, good.text if good else ""))
        elif _BARE_AMOUNT.fullmatch(normalize_digits(v.text).strip()):
            bare.append(v.text)
    doubted = set(_unexplained_amounts(bare, read) or ())   # no amounts read: nothing to compare with
    out.extend(Finding(t) for t in bare if t in doubted)
    order = {v.text: v.start for v in mine}
    unique = list(dict.fromkeys(sorted(out, key=lambda f: order.get(f.wrong, 0))))
    return unique


def _code(language: Optional[str]) -> str:
    code = (language or "").lower().split("-")[0]
    return code if code in TEXTS else "en"


def _named(values: List[str], code: str) -> str:
    if code in _CLOSE:
        return "\u3001".join(values)
    if code in _RTL:   # isolated, so Latin figures do not turn the sentence round
        return "\u060c ".join("\u2068" + v + "\u2069" for v in values)
    return ", ".join(values)


def line(language: Optional[str], found: Iterable[Finding]) -> str:
    """The note after the answer, starting with an empty line, or "" when nothing was found."""
    found = list(found or ())
    if not found:
        return ""
    code = _code(language)
    head, missing, near, rest = TEXTS[code]
    iso = (lambda s: "\u2068" + s + "\u2069") if code in _RTL else (lambda s: s)
    plain = [f.wrong for f in found if not f.right][:MAX_NAMED]
    copied = [f for f in found if f.right][:MAX_NAMED]
    sentences = ([missing.format(values=_named(plain, code))] if plain else []) + \
        [near.format(right=iso(f.right), wrong=iso(f.wrong)) for f in copied] + [rest]
    return "\n\n**" + head + "** " + ("" if code in _CLOSE else " ").join(sentences)


def enabled() -> bool:
    """On only with STARKLLM_ANSWER_VALUES=on: a new stage, off until measured (like the other new stages)."""
    return os.environ.get("STARKLLM_ANSWER_VALUES", "off").strip().lower() in ("on", "1", "true", "yes")


def check(answer: str, read: Optional[str], language: Optional[str], today: Optional[date] = None,
          skip_dates: bool = False) -> str:
    """line() for the values of the answer that the text read does not hold; "" without a text read or when off."""
    if read is None or not enabled():
        return ""
    found = findings(answer, read, today, skip_dates)
    if found:
        logger.info(f"Answer values not in the documents: {len(found)}")
    return line(language, found)


def _date_corrected(notes: str, answer: str) -> bool:
    """The notes before this one put a date of the answer right (date_check): its dates are left to that note."""
    if not notes:
        return False
    theirs = [v for v in cv.values(notes) if v.kind == "date"]
    return any(not cv.find(v, [a for a in cv.values(answer) if a.kind == "date"]) for v in theirs)


def read_of(ct) -> Optional[str]:
    """What the model read for this answer, or None when it was no answer from documents."""
    if not str(getattr(ct, "_passages", "") or "").strip():
        return None
    return "\n".join(m["content"] for m in getattr(ct, "messages", None) or [] if isinstance(m.get("content"), str))


def after_notes(ct, language: Optional[str], notes: Callable[[str], str]) -> Callable[[str], str]:
    """The notes after the answer (empty_answer.after_notes, last of all) with this one behind them. The text read is taken when the
    answer is done (the messages may be folded while the model is asked)."""
    def run(answer: str) -> str:
        before = notes(answer)
        try:
            mine = check(answer, read_of(ct), language, getattr(ct, "_today", None), skip_dates=_date_corrected(before, answer))
        except Exception as e:   # noqa: BLE001 - a check of the answer is never a reason to fail it
            logger.warning(f"answer values not checked: {e}")
            mine = ""
        return before + mine
    return run


_LINE = re.compile(r"\s*(?:" + "|".join(
    rf"\*\*{re.escape(head)}\*\* [^\n]*{re.escape(rest)}" for head, _, _, rest in TEXTS.values()) + r")\s*\Z")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the note after it."""
    return _LINE.sub("", answer or "")
