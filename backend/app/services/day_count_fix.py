"""A wrong count of the days left until a date is put right in the answer itself (#633).

MSI 2.8.1 everyday-v1.1, fa Q08 ("how many days are left until the back-payment is collected?"): the date lines of the
prompt said "8 January 2027, in 24 days", the answer "25 days". The reminder behind the question (answer_facts.days_until)
made this rarer; which count a date has is the calendar's matter, so a miscount is replaced like a wrong weekday
(weekday_fix.py, which calls fix() for every sentence before it is given out).

Narrow: only for a question how many days are left (answer_facts.DAYS_UNTIL), only when the text so far names one date
ahead, only a number off by at most MAX_OFF, and never a usual period (7, 14, 30 ...), a count of working days, one
before or after something else ("arrived 25 days ago"), or a sentence that counts today or the last day in. Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date

from app.services import date_check, date_facts
from app.services.locale_rules import normalize_digits

MAX_OFF = 3
PERIODS = {7, 10, 14, 15, 20, 21, 28, 30, 45, 60, 90}
_COUNT = re.compile(
    r"(?<![A-Za-z0-9.,/\-\u6708\u5e74])(\d{1,3})(?:\*\*|__)?\s*(?:(?:calendar\s+|full\s+)?days?\b|(?:kalender)?tage?n?\b|jours?\b|d[i\u00ed]as?\b|giorn[io]\b|"
    r"g\u00fcn|\u5929|\u65e5(?=[\u9593\u5f8c\u3067\u3001\u3002\u3042\u6b8b\u307e*]|\s|$)|\u064a\u0648\u0645|\u0623\u064a\u0627\u0645|\u0631\u0648\u0632)", re.IGNORECASE)
_OTHER_COUNT = re.compile(
    r"includ|inclus|counting|business|working|werktag|arbeitstag|einschlie|mitgez|mitgerechnet|ouvr|compris|h[a\u00e1]bil|"
    r"contando|lavorativ|compres|contand|dahil|i[s\u015f] g\u00fcn|\u5de5\u4f5c\u65e5|\u55b6\u696d\u65e5|\u5305\u62ec|\u542b|"
    "\u0639\u0645\u0644|\u0634\u0627\u0645\u0644|\u06a9\u0627\u0631\u06cc|\u0628\u0627 \u0627\u062d\u062a\u0633\u0627\u0628", re.IGNORECASE)

# another count than the days left: "arrived 25 days ago", "vor 25 Tagen", "25 days before the end", "il y a 25 jours"
_ELSEWHEN_BEFORE = re.compile(
    r"(?:\bvor|\bseit|\bsince|\b(?:last|past)|\bhace|\bdesde hace|\bil y a|\bdepuis|\bda|\u0642\u0628\u0644|\u0645\u0646\u0630)\s*(?:\*\*|__)?$", re.IGNORECASE)
_ELSEWHEN_AFTER = re.compile(
    r"^(?:\*\*|__|\s)*(?:ago\b|earlier\b|before\b|after\b|later\b|vor\b|nach\b|sp[a\u00e4]ter\b|antes\b|despu[e\u00e9]s\b|avant\b|apr[e\u00e8]s\b|prima\b|dopo\b|fa\b|"
    r"[o\u00f6]nce|\u4ee5?\u524d|\u4e4b\u524d|\u067e\u06cc\u0634|\u0642\u0628\u0644)", re.IGNORECASE)


def _like(written: str, number: int) -> str:
    """The number in the digits it was written with."""
    zero = next((z for z in (0x660, 0x6F0) if any(z <= ord(c) <= z + 9 for c in written)), 0x30)
    return "".join(chr(zero + int(c)) for c in str(number))


def fix(text: str, today: date, question: str, start: int = 0) -> str:
    """The text with a miscounted number of days replaced; only from start on (what stands before it was given out
    and is read for its date)."""
    from app.services.answer_facts import DAYS_UNTIL
    try:
        if not text or not DAYS_UNTIL.search(question or ""):
            return text
        plain = normalize_digits(text)
        if len(plain) != len(text):
            return text
        day = date_facts.stated_today(question) or today
        ahead = {d[0] for _, _, d, _ in date_check._all_dates(plain, day) if d and d[0] > day}
        if len(ahead) != 1:
            return text
        right = (ahead.pop() - day).days
        out = text
        for m in reversed(list(_COUNT.finditer(plain))):
            n = int(m.group(1))
            if m.start() < start or n == right or n in PERIODS or abs(n - right) > MAX_OFF:
                continue
            if _ELSEWHEN_BEFORE.search(plain[:m.start()]) or _ELSEWHEN_AFTER.search(plain[m.end():]):
                continue
            around = plain[max(plain.rfind("\n", 0, m.start()), m.start() - 80, 0):m.end() + 80]
            if not _OTHER_COUNT.search(around):
                out = out[:m.start(1)] + _like(text[m.start(1):m.end(1)], right) + out[m.end(1):]
        return out
    except Exception:  # a check of its own may never cost the answer
        return text
