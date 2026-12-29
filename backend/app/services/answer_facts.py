"""Computed dates and day counts said once more right behind the question (#633, the remainder).

MSI 2.8.1 everyday-v1.1 (15 Dec 2026, branch runs with #589): the DATE FACTS of the prompt held the right last day to
object (de Q10 "Bis zu welchem Datum kann ich Einspruch ... einlegen?": Thursday, 24 December 2026; it Q10: Tuesday,
19 January 2027), but the answers said "Anfang Dezember 2026" and "fine gennaio 2027"; only the note after the answer
(date_check.letter_line) gave the day. fa Q08 "how many days until the back-payment is collected?": the Solar Hijri
lines said "8 January 2027, in 24 days", the answer said 25 days.

The facts stood far above, among the calendar and many other lines. reminder() repeats the one result the question asks
for in the reminders behind the question, where the model reads last before it answers:

* a question about the last day of a period the letter counts from its own date, or a notice period
  (date_check.letter_expected / expected): that day, to be named exactly;
* a question how many days are left until a date (DAYS_UNTIL, ten languages): the days from today to the dates of the
  passages ahead (the first MAX_DATES), to be taken as given;
* a question whether a purchase can still be returned (RETURN_ASKED): the last day of the receipt's return window
  (letter_periods, #605) and where today stands (still open, today the last day, or over);
* a question by when to pay: the one amount due of the best-matching document (pay_amount.py);
* a question for the total of amounts the user gave in the chat: the calculation (sum_facts.py);
* a question about a payment of a month no statement covers: that it is not covered (month_covered.py, #663).

English, like the other reminders; the dates as date_facts.say writes them for the question (Solar Hijri first for a
Persian one). Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date
from typing import Iterable, List, Optional

from app.services import date_check, date_facts, month_covered, notice_end, notice_question, pay_amount, sum_facts, world_time

MAX_DATES = 4

# "how many days are left until ...", "Wie viele Tage sind es noch, bis ...", "...\u3042\u3068\u4f55\u65e5\u3067\u3059\u304b"; never "how many days
# of holiday do I have left"
DAYS_UNTIL = re.compile("|".join([
    r"how many days\b[^?.!]*?\b(?:until|till|before|from (?:today|now))|days (?:are )?left (?:until|till|before)",
    r"wie viele tage\b[^?.!]*?\b(?:noch|bis|ab heute)\b|in wie vielen tagen",
    r"combien de jours\b[^?.!]*?\b(?:avant|jusqu)|dans combien de jours",
    r"cu[a\u00e1]ntos d[i\u00ed]as\b[^?.!]*?\b(?:faltan|quedan|hasta|para que)|dentro de cu[a\u00e1]ntos d[i\u00ed]as",
    r"quanti giorni\b[^?.!]*?\b(?:mancano|restano|fino|prima)|(?:tra|fra) quanti giorni",
    r"quantos dias\b[^?.!]*?\b(?:faltam|restam|at[\u00e9e]|para)|(?:daqui a|dentro de|em) quantos dias",
    r"ka[c\u00e7] g[u\u00fc]n (?:kald[\u0131i]|sonra|var)",
    r"сколько (?:\w+ )?дней\b[^?.!]*?\bдо\b|через сколько дней",
    "तक\\s+(?:और\\s+)?कितने\\s+दिन|कितने\\s+दिन[^?.!\u0964]*?(?:बचे|बाकी|बाक़ी|शेष)[^?.!\u0964]*?तक|तक[^?.!\u0964]*?कितने\\s+दिन\\s+(?:बचे|बाकी|बाक़ी|शेष)",
    "\u0643\u0645 \u064a\u0648\u0645(?:\u0627|\u064b\u0627)?[^\u061f?]*?(?:\u0628\u0642\u064a|\u0645\u062a\u0628\u0642|\u062d\u062a\u0649|\u0628\u0627\u0642)",
    "\u0686\u0646\u062f \u0631\u0648\u0632[^\u061f?]*?(?:\u0645\u0627\u0646\u062f\u0647|\u0628\u0627\u0642\u06cc|\u062a\u0627|\u062f\u06cc\u06af\u0631)",
    "\u8fd8\u6709(?:\u591a\u5c11|\u51e0)\u5929|(?:\u591a\u5c11|\u51e0)\u5929(?:\u540e|\u4ee5\u540e|\u4e4b\u540e)|\u8ddd\u79bb[^\uff1f?]*?(?:\u591a\u5c11|\u51e0)\u5929",
    "\u3042\u3068\u4f55\u65e5|\u4f55\u65e5\u5f8c|\u307e\u3067[^\uff1f?]*?\u4f55\u65e5|\u4f55\u65e5(?:\u6b8b|\u3042\u308b)",
]), re.IGNORECASE)


def last_day(prompt: str, question: str, cal: str) -> str:
    """The reminder with the last day the question asks for, or ""."""
    if notice_question.writes(question):  # a day ordered here ended up in the letter
        return ""
    found = date_check.letter_expected(prompt, question)
    if found:
        right, other = found
    else:
        got = date_check.expected(prompt, question) if notice_question.asks_for_a_day(question) else None
        right, other = (got[0], None) if got else (None, None)
    if not right:
        return ""
    also = (f" Where the end falls on a weekend and the letter or the law moves it to the next working day, that is "
            f"{date_facts.say(other, cal)}." if other else "")
    return (f"The last day the question asks for, worked out by StarkLLM: {date_facts.say(right, cal)}.{also} "
            "Name this "
            "exact date in the answer with day, month and year, never only the period, a vague time such as "
            "\"early December\" or \"end of January\", or another day.")


def days_until(question: str, passages: str, today: date, cal: str) -> str:
    """The reminder with the days from today to the dates ahead in the passages, for a question how many days are
    left until a date; or ""."""
    if not DAYS_UNTIL.search(question or ""):
        return ""
    today = date_facts.stated_today(question) or today  # "Today is 18 December. How many days until ...?"
    named = date_facts.stated_today(question)
    if len([d for d in date_facts.dates_in(question) if d != named]) >= 2:
        # "how many days from 20 February 2027 until 4 April 2027?": the days between its two dates (the DATE FACTS),
        # never those from today to one of them (Topol, 23 Dec 2026: 102 instead of 54)
        return ""
    ahead = [d for d in date_facts.dates_in(question) + date_facts.dates_in(passages)
             if 0 < (d - today).days <= date_facts.FAR]
    ahead = list(dict.fromkeys(ahead))[:MAX_DATES]
    if not ahead:
        return ""
    counts = "; ".join(f"to {date_facts.say(d, cal)}: {(d - today).days} days" for d in ahead)
    return (f"Days from today, {date_facts.say(today, cal)}, worked out by StarkLLM: {counts}. Give the count for the "
            "date the question is about exactly as given here, never count yourself.")


# "Can I still return the laptop?": a question about giving a purchase back (MSI context stack, 15 Dec 2026, tr Q24:
# "13 Aral\u0131k 2026", one day short of the window's last day, 14 December)
RETURN_ASKED = re.compile("|".join([
    r"\breturn|\brefund|take\s+(?:it\s+|them\s+)?back|zur[\u00fcu]ck(?:geben|bringen|gegeben)|umtausch|r[\u00fcu]ckgabe",
    r"rapporter|retourner|\brendre\b|rembours|devolver|devoluci[o\u00f3]n|restituire|\breso\b|\brendere\b|\biade",
    r"\bвернуть\b|\bверну\b|\bвозврат\w*|\bобменять\b|\bсдать\s+обратно",
    "\u0625\u0631\u062c\u0627\u0639|\u0627\u0633\u062a\u0631\u062c\u0627\u0639|\u0627\u0633\u062a\u0631\u062f\u0627\u062f",
    "\u067e\u0633 \u0628\u062f|\u067e\u0633 \u062f\u0627\u062f|\u0645\u0631\u062c\u0648\u0639",
    "\u9000\u56de|\u9000\u8d27|\u9000\u6362|\u9000\u6b3e|\u8fd4\u54c1|\u8fd4\u5374|\u8fd4\u91d1",
]), re.IGNORECASE)


def return_window(question: str, passages: str, today: date, cal: str) -> str:
    """The reminder with the last day of a receipt's return window and where today stands, for a question about
    returning a purchase; or ""."""
    if not RETURN_ASKED.search(question or ""):
        return ""
    from app.services import letter_periods
    # the return window, not the warranty the receipt also counts from the purchase (24 months)
    windows = [p for p in letter_periods.found(passages) if p.purchase and p.unit in ("days", "weeks")]
    if len({p.result for p in windows}) != 1:
        return ""
    p = windows[0]
    return (f"The last day to return it, worked out by StarkLLM from the receipt: {date_facts.say(p.result, cal)}."
            + letter_periods.status(p, today, cal) + " Name this exact date in the answer and say from it whether "
            "the item can still be returned, never another day.")


def reminder(prompt: str, question: str, passages: str, today: Optional[date], skip: Iterable[str] = ()) -> List[str]:
    """The reminders behind the question (at most five lines), [] when it asks for none of them; skip: the documents
    with signs of a scam."""
    if not today or not question:
        return []
    try:
        cal = date_facts.calendar_of(question, passages or "")
        return [r for r in (last_day(prompt or "", question, cal) or notice_end.reminder(question, passages or "", today, cal, prompt or ""),
                            days_until(question, passages or "", today, cal),
                            return_window(question, passages or "", today, cal),
                            pay_amount.reminder(question, passages or "", skip),
                            month_covered.reminder(question, passages or "", today, cal)) if r]
    except Exception:  # a reminder of its own may never cost the answer
        return []


def for_chat(ct) -> List[str]:
    """The chat's part (api/chat.py, the reminders behind the question)."""
    req = getattr(ct, "req", None)
    passages = "\n".join(t or "" for t in (getattr(ct, "ws_context", ""), getattr(ct, "kb_context", "")))
    found = [w for name in ("warnings", "waiting_warnings", "scam_removal") for w in getattr(ct, name, None) or []]
    scams = [w.get("file") for w in found if isinstance(w, dict) and w.get("kind") == "scam_signs"]
    return [r for r in (sum_facts.reminder(sum_facts.for_chat(ct)),) if r] + reminder(
        getattr(ct, "calendar_rule", "") or "", getattr(req, "message", "") or "", passages, getattr(ct, "_today", None), skip=scams
    ) + ([world_time.REMINDER] if getattr(ct, "world_time", "") else [])
