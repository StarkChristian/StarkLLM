"""The months of a text as search words, so "October" finds a piece that only says "01/10/2026" (2.8.1).

The keyword search compares words. "¿Cuánto más cobré neto en noviembre que en octubre?" (everyday-v1 es Q05, MSI,
2.8.1-beta.3) shares no word with the October payslip: the scan says "Peri0do de 1iquidaci0n: 01/10/2026 a 31/10/2026",
never "octubre". The payslip did not reach the 24 pieces, and the answer said the October payslip was missing.

`tokens` gives one search word per month a text names, written out ("octubre", "Oktober", "10月") or as a date
("01/10/2026", "30.10.2026", "2026-10"): "@m10" for the tenth month of the Gregorian calendar, "@j7" for the seventh
of the Solar Hijri one ("\u0645\u0647\u0631", "1405/07/26"). The question and every piece get them, so a question about
a month finds the pieces with its dates. Day-first dates are read as day-first ("01/10/2026" is October), the order of
the kit's and the app's countries; a first number above 12 is a day, a second one above 12 makes the first the month.
"""
import re
from typing import List

from app.services.locale_rules import (JALALI_MONTH_PATTERN, MONTH_PATTERN, bounded, jalali_month_number, month_number,
                                       normalize_digits)

_NAMES = re.compile(bounded(MONTH_PATTERN), re.IGNORECASE)
_JALALI_NAMES = re.compile(bounded(JALALI_MONTH_PATTERN), re.IGNORECASE)
# names that are words of their own in a question ("may I", "march"): no month
_NOT_MONTHS = {"may", "march"}
_DAY_MONTH_YEAR = re.compile(r"(?<![\d/.-])(\d{1,2})[./-](\d{1,2})[./-]((?:19|20)\d\d)(?!\d)")
_YEAR_MONTH = re.compile(r"(?<![\d/.-])((?:19|20)\d\d)[/-](\d{1,2})(?:[/-]\d{1,2})?(?![\d])")
_JALALI_DATE = re.compile(r"(?<![\d/.-])(1[34]\d\d)[/-](\d{1,2})(?:[/-]\d{1,2})?(?![\d])")
_CJK_MONTH = re.compile(r"(?<!\d)(\d{1,2})\s?月")
_CJK = re.compile("[\u3040-\u30ff\u3400-\u9fff]")


def _whole(t: str, m) -> bool:
    """The name is a word of its own: the Persian name of May ("\u0645\u0647") is the start of the month Mehr."""
    before = t[m.start() - 1] if m.start() else " "
    after = t[m.end()] if m.end() < len(t) else " "
    return not any(c.isalpha() and not _CJK.match(c) for c in (before, after))


def _month(n: str) -> int:
    m = int(n)
    return m if 1 <= m <= 12 else 0


def tokens(text: str) -> List[str]:
    """The month words of a text ("@m10", "@j7"), each once, in the order found."""
    if not text:
        return []
    t = normalize_digits(text)
    out = []
    for m in _NAMES.finditer(t):
        if m.group(0).lower() not in _NOT_MONTHS and _whole(t, m):
            n = month_number(m.group(0))
            if n:
                out.append(f"@m{n}")
    for m in _JALALI_NAMES.finditer(t):
        n = jalali_month_number(m.group(0)) if _whole(t, m) else 0
        if n:
            out.append(f"@j{n}")
    for m in _DAY_MONTH_YEAR.finditer(t):
        first, second = int(m.group(1)), int(m.group(2))
        n = second if second <= 12 else (first if first <= 12 else 0)
        if n:
            out.append(f"@m{n}")
    for m in _YEAR_MONTH.finditer(t):
        if _month(m.group(2)):
            out.append(f"@m{_month(m.group(2))}")
    for m in _JALALI_DATE.finditer(t):
        if _month(m.group(2)):
            out.append(f"@j{_month(m.group(2))}")
    for m in _CJK_MONTH.finditer(t):
        if _month(m.group(1)):
            out.append(f"@m{_month(m.group(1))}")
    return list(dict.fromkeys(out))
