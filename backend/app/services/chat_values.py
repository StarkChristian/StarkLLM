"""The exact values of a text a person would be hurt by if one digit were wrong: account numbers, dates, times, codes,
amounts and numbers. Used to compare a chat's running summary with the messages it was made from (summary_check.py).

Two ways to write the same value are the same value: "14 March 2027" and "14.03.2027", "1.050,00" and "1,050", figures of
other scripts, a Solar Hijri date and its Gregorian one. Built on the readers of letters (dates_service, document_checks,
exact_codes), so every language they read is read here too."""
import difflib
import re
from bisect import bisect_left
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import List, NamedTuple, Optional

from app.services import dates_service as ds
from app.services import document_checks, exact_codes
from app.services.locale_rules import MONTH_PATTERN, gregorian_to_jalali, jalali_month_number, \
    month_number, normalize_digits


class Value(NamedTuple):
    kind: str          # "iban", "date", "time", "code" or "num"
    key: tuple
    text: str          # as written
    start: int
    end: int
    strong: bool       # an amount, a long number, an account ...: not just "12"


_MONTH_FIRST = re.compile(rf"(?<!\w)(?P<mn>{MONTH_PATTERN})\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?(?![\d\w:])(?!,?\s+\d{{4}})", re.IGNORECASE)
_CJK_DAY = re.compile(r"(?<!\d)(?P<m>1[0-2]|0?[1-9])\s*\u6708\s*(?P<d>3[01]|[12]?\d)\s*[\u65e5\u53f7\u865f]")
_PLAIN = re.compile(ds.NUMBER)
_PERCENT = re.compile(r"\s?%")


def _number_keys(written: str) -> tuple:
    """Every way the number can be meant: "1.050" is 1050 or 1.05."""
    out = []
    first = ds.parse_number(written)
    if first is not None:
        out.append(Decimal(first).normalize())
    s = re.sub(r"[\s\u00a0\u202f'\u2019]", "", written)
    if re.fullmatch(r"\d{1,3}[.,]\d{3}", s):
        out.append(Decimal(s.replace(",", ".")).normalize())
    return tuple(dict.fromkeys(out))


def _solar(d: date) -> tuple:
    _, m, day = gregorian_to_jalali(d)
    return m, day


def _dates(t: str, add) -> None:
    order = ds.date_order(t)
    for p in ds.DATE_PATTERNS:
        for m in p.finditer(t):
            d = ds._parse(m, order)
            if d:
                add("date", ("day", d), m.start(), m.end(), True)
    for rx, solar in ((ds.SOLAR_NO_YEAR, True), (ds.NO_YEAR_NAMED, False), (_MONTH_FIRST, False), (_CJK_DAY, False), (ds.NO_YEAR, False)):
        for m in rx.finditer(t):
            g = m.groupdict()
            month = jalali_month_number(g["jmn"]) if solar else month_number(g["mn"]) if g.get("mn") else int(g["m"])
            if month and 1 <= month <= 12 and 1 <= int(g["d"]) <= 31:
                add("date", ("solar" if solar else "md", month, int(g["d"])), m.start(), m.end(), True)


def values(text: str) -> List[Value]:
    """The values of a text in the order they stand in, none inside another."""
    raw = str(text or "")
    t = normalize_digits(raw)
    if len(t) != len(raw):   # pragma: no cover - normalize_digits keeps every place
        raw = t
    found: List[Value] = []
    starts: List[int] = []

    def add(kind, key, start, end, strong):
        # found is in order and nothing in it overlaps: only the two neighbours can stand in the way
        at = bisect_left(starts, start)
        if (at and found[at - 1].end > start) or (at < len(found) and starts[at] < end):
            return
        while end > start and raw[end - 1].isspace():
            end -= 1
        starts.insert(at, start)
        found.insert(at, Value(kind, key, raw[start:end], start, end, strong))

    for m in document_checks.IBAN_LIKE.finditer(t):
        iban = document_checks._iban_of(m, document_checks.iban_shape) or (document_checks.iban_candidates(m.group(1)) or [None])[0]
        if iban:
            end, seen = m.start(1), 0
            while seen < len(iban) and end < m.end(1):
                seen += not t[end].isspace()
                end += 1
            add("iban", (iban,), m.start(1), end, True)
    _dates(t, add)
    for m in ds.TIME_OF_DAY.finditer(t):
        hour, minute = ds._clock(m).split(":")
        add("time", (int(hour) % 12, int(minute)), m.start(), m.end(), True)
    for m in ds.AMOUNT.finditer(t):
        written, value, _ = ds.amount_parts(m)
        if value is not None:
            keys = _number_keys(written)
            add("num", tuple(dict.fromkeys((Decimal(value).normalize(),) + keys)), m.start(), m.end(), True)
    for start, end in exact_codes.spans(t):
        code = re.sub(r"[^\w]|_", "", t[start:end]).upper()
        if not code.isdigit() or re.search(r"\D", t[start:end]):
            add("code", (code,), start, end, True)
    for m in _PLAIN.finditer(t):
        keys = _number_keys(m.group(0))
        if keys:
            add("num", keys, m.start(), m.end(), len(re.sub(r"\D", "", m.group(0))) >= 5 or bool(_PERCENT.match(t, m.end())))
    return found


def same(a: Value, b: Value) -> bool:
    if a.kind != b.kind:
        # "4117" and "ZK-4117": one place calls it a number, the other a code
        if {a.kind, b.kind} == {"code", "num"}:
            return digits(a) == digits(b) and len(digits(a)) >= 4
        return False
    if a.kind == "num":
        return bool(set(a.key) & set(b.key))
    if a.kind == "code":   # "K-SL 4711" is read as "SL 4711" in one place and whole in another
        short, long = sorted((a.key[0], b.key[0]), key=len)
        return long == short or (len(short) >= 5 and long.endswith(short))
    if a.kind != "date" or a.key[0] == b.key[0]:
        return a.key == b.key
    day, part = (a, b) if a.key[0] == "day" else (b, a)
    if day.key[0] != "day":
        return False   # a Solar and a Gregorian day, both without a year
    d = day.key[1]
    return part.key[1:] == (_solar(d) if part.key[0] == "solar" else (d.month, d.day))


def digits(v: Value) -> str:
    return re.sub(r"\D", "", normalize_digits(v.text))


def likeness(a: Value, b: Value) -> float:
    """How alike two values of a kind are written, 0 to 1 (a copied value with one wrong figure is close to the right one)."""
    if a.kind == "date" and a.key[0] == b.key[0] == "day":
        x, y = a.key[1], b.key[1]
        return ((x.day == y.day) + (x.month == y.month) + (x.year == y.year)) / 3
    if a.kind in ("iban", "code"):
        return difflib.SequenceMatcher(None, a.key[0], b.key[0]).ratio() if a.kind == b.kind else 0.0
    x, y = digits(a), digits(b)
    ratio = difflib.SequenceMatcher(None, x, y).ratio()
    if len(x) == len(y):     # 11,200,003 is 11,200,000 with one wrong figure, not 520,000; 580 is 850
        return max(ratio, sum(i == j for i, j in zip(x, y)) / max(1, len(x)))
    return 0.8 * ratio


def worth_keeping(v: Value) -> bool:
    """A plain small number ("2", "in 5 minutes") or a bare year says nothing without its sentence."""
    if v.strong:
        return True
    try:
        n = v.key[0]
        return n >= 10 and not (n == n.to_integral_value() and 1900 <= n <= 2099) if isinstance(n, Decimal) else True
    except (InvalidOperation, IndexError):   # pragma: no cover
        return False


def find(v: Value, others) -> Optional[Value]:
    return next((o for o in others if same(v, o)), None)
