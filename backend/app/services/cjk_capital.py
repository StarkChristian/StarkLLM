"""Chinese amounts written in the formal numerals (daxie), as bills, receipts and contracts print them beside the
figures so that nobody can change them: "\u4eba\u6c11\u5e01\u58f9\u4edf\u67d2\u4f70\u58f9\u62fe\u9646\u5143\u6574" is 1,716.00 yuan.

with_figures() writes each such amount as figures behind it ("...\u5143\u6574 (1716.00\u5143)"), so the amount finders, which
read figures, see it too: on a scan whose figures came out wrong, the written amount is still there, and where both
stand they say the same. Only a well-formed amount with the yuan sign is written; anything else stays as it is.
"""
import re
from decimal import Decimal
from typing import Optional

DIGITS = {"\u96f6": 0, "\u3007": 0, "\u58f9": 1, "\u8d30": 2, "\u8cb3": 2, "\u53c1": 3, "\u53c3": 3, "\u8086": 4,
          "\u4f0d": 5, "\u9646": 6, "\u9678": 6, "\u67d2": 7, "\u634c": 8, "\u7396": 9}
UNITS = {"\u62fe": 10, "\u4f70": 100, "\u4edf": 1000}
BIG = {"\u4e07": 10_000, "\u842c": 10_000, "\u4ebf": 100_000_000, "\u5104": 100_000_000}
YUAN = "\u5143\u5706\u5713"            # yuan, also as the older "round"
JIAO, FEN = "\u89d2", "\u5206"          # tenths and hundredths
END = "\u6574\u6b63"                    # "whole": nothing after the yuan
_CHARS = "".join(DIGITS) + "".join(UNITS) + "".join(BIG)
AMOUNT = re.compile(rf"[{_CHARS}]+[{YUAN}](?:[{_CHARS}]{{1,2}}{JIAO})?(?:[{_CHARS}]{{1,2}}{FEN})?[{END}]?")


def _whole(part: str) -> Optional[int]:
    """The number of the formal numerals before the yuan sign; None when they do not form a number."""
    total = section = 0
    digit = None
    for ch in part:
        if ch in DIGITS:
            if digit is not None and digit != 0 and DIGITS[ch] != 0:
                return None              # two figures without a unit between them
            digit = DIGITS[ch]
        elif ch in UNITS:
            section += (digit if digit else (1 if UNITS[ch] == 10 and not section else 0)) * UNITS[ch]
            if digit == 0:
                return None
            digit = None
        elif ch in BIG:
            section += digit or 0
            if not section:
                return None
            total += section * BIG[ch]
            section, digit = 0, None
        else:
            return None
    return total + section + (digit or 0)


def _small(part: str) -> Optional[int]:
    """Tenths or hundredths: one figure, maybe after a zero ("\u96f6\u4f0d")."""
    part = part.lstrip("\u96f6\u3007")
    return DIGITS.get(part) if len(part) == 1 else (0 if not part else None)


def parse(text: str) -> Optional[Decimal]:
    """The amount of one formal written amount, or None."""
    m = AMOUNT.fullmatch((text or "").strip())
    if not m:
        return None
    s = m.group(0).rstrip(END)
    whole, rest = re.split(f"[{YUAN}]", s, maxsplit=1)
    if not any((c in DIGITS and DIGITS[c]) or c in UNITS for c in whole):
        return None
    value = _whole(whole)
    if value is None:
        return None
    cents = 0
    if JIAO in rest:
        jiao, rest = rest.split(JIAO, 1)
        n = _small(jiao)
        if n is None:
            return None
        cents += 10 * n
    if FEN in rest:
        fen, rest = rest.split(FEN, 1)
        n = _small(fen)
        if n is None:
            return None
        cents += n
    if rest:
        return None
    return Decimal(value) + Decimal(cents) / 100


def with_figures(text: Optional[str]) -> Optional[str]:
    """The text with each formal written amount followed by its figures and the yuan sign."""
    if not text or not any(c in text for c in YUAN):
        return text

    def add(m):
        value = parse(m.group(0))
        return f"{m.group(0)} ({value:.2f}\u5143)" if value is not None else m.group(0)

    return AMOUNT.sub(add, text)
