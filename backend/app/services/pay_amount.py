"""The amount to pay, said with the date, for a question by when to pay (MSI context stack, 15 Dec 2026).

es Q09 "\u00bfHasta cu\u00e1ndo tengo que pagar lo que debo a Hacienda y cu\u00e1ntos d\u00edas quedan desde hoy?" and fr Q09: the date and the
day count were right, the amount owed (283,54 EUR, 312 EUR) was left out. A user who asks by when to pay is helped by
the amount too.

Narrow, by rule: only for a question by when to pay (WHEN_PAY, ten languages), only from the best-matching document
(the first of the passages), only when its sentence about paying by a date (or else its lines about paying, PAY_LINE)
holds one amount with a currency, and
never when that document has signs of a scam or the amount would get the payment check's note (payment_check: the
amount as written must be in the text read). Then one reminder line behind the question names it, as written.
Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable, Optional

from app.services import payment_check

# a question by when to pay: a word for when, and one for paying or owing
_WHEN = re.compile(
    r"\bby when\b|\bwhen\b|\bdeadline\b|\bbis wann\b|\bwann\b|jusqu['\u2019]\s?\u00e0 quand|\bquand\b|hasta cu\u00e1ndo|"
    r"\bcu\u00e1ndo\b|\bentro quando\b|\bquando\b|ne zamana kadar|\bne zaman\b|"
    "\u0622\u062e\u0631 \u0645\u0648\u0639\u062f|\u0645\u062a\u0649|\u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc|\u062a\u0627 \u06a9\u06cc|\u0686\u0647 \u0632\u0645\u0627\u0646\u06cc|"
    "\u4ec0\u4e48\u65f6\u5019|\u4f55\u65f6|\u622a\u6b62|\u3044\u3064\u307e\u3067|\u671f\u9650", re.IGNORECASE)
_PAY = re.compile(
    r"\bpay|\bowe|zahl|\u00fcberweis|\bpayer|r\u00e9gler|\bdois\b|\bpagar|\bpago\b|\bdebo\b|\bpagare|\bversare|\u00f6de|bor\u00e7|"
    "\u0633\u062f\u0627\u062f|\u062f\u0641\u0639|\u0645\u0633\u062a\u062d\u0642|\u0628\u067e\u0631\u062f\u0627\u0632|\u067e\u0631\u062f\u0627\u062e\u062a|\u0628\u062f\u0647\u06a9\u0627\u0631|"
    "\u7f34|\u4ed8\u6b3e|\u6b20|\u6255|\u7d0d\u4ed8|\u7d0d\u3081", re.IGNORECASE)
# a line of a letter about the amount to pay ("You must pay \u00a3286.40 by ...", "RESTE \u00c0 PAYER : 312 \u20ac", "\u5408\u8a08\u7d0d\u4ed8\u984d")
PAY_LINE = re.compile(
    r"\bpay|\bowe|\bdue\b|payable|zahl|f\u00e4llig|nachzahlung|\bpayer|r\u00e9gler|exigible|\bpagar|ingresar|\bpagare|"
    r"versare|pagamento|dovut|\u00f6de|bor\u00e7|"
    "\u0633\u062f\u0627\u062f|\u062f\u0641\u0639|\u0645\u0633\u062a\u062d\u0642|\u067e\u0631\u062f\u0627\u062e\u062a|\u0628\u062f\u0647\u06cc|\u0628\u067e\u0631\u062f\u0627\u0632|"
    "\u7f34|\u8865\u7a0e|\u5e94\u8865|\u652f\u4ed8|\u4ed8\u6b3e|\u7d0d\u4ed8|\u652f\u6255|\u7d0d\u3081", re.IGNORECASE)

# the total of a list of amounts ("\u5408\u8a08\u7d0d\u4ed8\u984d\uff1a 36,600\u5186" below the tax and the surcharge)
_TOTAL = re.compile(r"\btotal|gesamt|\btoplam|"
                    "\u0625\u062c\u0645\u0627\u0644\u064a|\u0645\u062c\u0645\u0648\u0639|\u062c\u0645\u0639 \u06a9\u0644|"
                    "\u5408\u8a08|\u5408\u8ba1|\u603b\u8ba1|\u603b\u989d", re.IGNORECASE)

TEXT = ("The amount to pay that {file} states: {amount}. The question asks by when to pay: give this amount, as "
        "written, together with the date.")


def asks_when_to_pay(question: str) -> bool:
    q = question or ""
    return bool(_WHEN.search(q) and _PAY.search(q))


def _amounts(line: str):
    """(value in cents, the amount as written with its currency) of the amounts with a currency in a line."""
    plain = payment_check._plain(line)
    for m in payment_check._NUMBER.finditer(plain):
        values = payment_check._cents(m.group(0))
        before = payment_check._CURRENCY_BEFORE.search(plain[max(0, m.start() - 6):m.start()])
        after = payment_check._CURRENCY_AFTER.match(plain[m.end():m.end() + 8])
        if len(values) != 1 or not (before or after):
            continue
        value = values.pop()
        if value > 0:
            start = m.start() - len(before.group(0)) if before else m.start()
            end = m.end() + len(after.group(0)) if after else m.end()
            yield value, line[start:end].strip() if len(line) == len(plain) else m.group(0)


def amount_due(passages: str, skip: Iterable[str] = ()) -> Optional[tuple]:
    """(file, the amount as written) of the best-matching document, when its lines about paying hold one amount with a
    currency, it has no signs of a scam (skip) and the amount passes the payment check; else None."""
    from app.services.letter_periods import _blocks
    blocks = [(f, t) for f, t in _blocks(passages or "") if t.strip()]
    if not blocks:
        return None
    first = blocks[0][0]
    name = re.sub(r"\s*\([^)]*\)\s*$", "", first)
    if not name or name in set(skip or ()):
        return None
    text = "\n".join(t for f, t in blocks if f == first or re.sub(r"\s*\([^)]*\)\s*$", "", f) == name)
    from app.services.date_facts import dates_in
    # the sentence that says what to pay by when ("You must pay \u00a3286.40 by 31 January 2027."), else every line about
    # paying with a total ("\u5408\u8a08\u7d0d\u4ed8\u984d"), else every line about paying ("RESTE \u00c0 PAYER : 312 \u20ac"): one amount, or none is
    # said
    lines = [line for part in text.splitlines() for line in re.split(r"(?<=[.!?\u3002])\s+", part) if PAY_LINE.search(line)]
    dated = [line for line in lines if dates_in(line)]
    totals = [line for line in lines if _TOTAL.search(line)]
    found = {}
    for line in dated or totals or lines:
        for value, written in _amounts(line):
            found.setdefault(value, written)
    if len(found) != 1:
        return None
    written = next(iter(found.values()))
    if payment_check.problems(written, passages):
        return None
    return name, written


def reminder(question: str, passages: str, skip: Iterable[str] = ()) -> str:
    """The line behind a question by when to pay, or ""."""
    if not asks_when_to_pay(question):
        return ""
    try:
        got = amount_due(passages, skip)
    except Exception:  # a reminder of its own may never cost the answer
        return ""
    return TEXT.format(file=f"[{got[0]}]", amount=got[1]) if got else ""
