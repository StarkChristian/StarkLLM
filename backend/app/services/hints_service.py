"""Hints before deadlines (docs/design/proactive.md, section 4): a short card that says what is coming and offers the
next step, such as a cancellation letter before the last day to give notice.

A hint is built only from an entry of the deadline list (deadlines_service), so it has the same source: the letter, its
page and line. It is always an offer: nothing is written, sent or stored by a hint. No model, no network, no memory.
The functions are pure; the API (api/hints.py) hands in the deadlines and the stored states.

Working days: the last stage of a deadline the user has to act on (notice, objection, payment) counts working days, so
a weekend or a public holiday makes the hint come earlier, never later. Days off are Saturday, Sunday, the German public
holidays of every Land, and Friday for a user who reads the app in Persian or Arabic or a letter whose date line is in
Arabic script. An extra day off only moves a hint earlier; a missing one would move it later, so the list is the union.
The date counted to is always the date in the letter: a deadline on a Sunday is not moved to the Monday (§ 193 BGB), so
the hint never relies on the later legal day. Calendar days still hold: 3 days before the date the hint is there anyway.
"""
import json
import re
from datetime import date, timedelta
from functools import lru_cache
from typing import Dict, Iterable, List, Optional

from app.services.action_cards import holidays_de

# The owner's values, all here (design section 11, decided 25 December 2026: 30, 14 and 3 days; on by default).
STAGES = {                          # days before the date at which each kind of hint is shown again
    "notice_ahead": (30, 14, 3),    # the last day to give notice (cancel a contract, refuse a renewal)
    "objection_ahead": (14, 3),     # an objection or appeal deadline
    "payment_ahead": (3,),          # a payment that is not marked done
    "appointment_ahead": (1,),      # an appointment today or tomorrow
    "overdue": (0,),                # a deadline passed and not done
}
ON_BY_DEFAULT = True                # "Show hints before deadlines" for an account that never chose
MAX_SHOWN = 3                       # at most three hints at a time, the nearest date first
KEEP_DAYS = 62                      # stored states of deadlines further in the past are dropped
STATES = ("later", "never")         # "Not now" (until the next stage) and "Not for this letter" (for good)

WORKING_DAY_KINDS = ("notice_ahead", "objection_ahead", "payment_ahead")  # their last stage counts working days
FRIDAY_OFF_LANGUAGES = ("fa", "ar")  # app languages whose readers usually have Friday off
_ARABIC_SCRIPT = re.compile("[\u0600-\u06ff]")

# the reply letter a hint offers to prepare (services/reply_letters.KINDS); the dialog shows it, nothing is sent
ACTIONS = {"notice_ahead": "cancel", "objection_ahead": "objection"}


def kind_of(d: Dict) -> Optional[str]:
    """The kind of hint for one deadline entry, or None (done, money the user gets, a date with no hint)."""
    if d.get("done") or d.get("past") or d.get("incoming"):
        return None
    if d["days"] < 0:
        return "overdue"
    if d.get("notice") or d.get("cancel"):
        return "notice_ahead"
    if d["kind"] == "deadline" and d.get("amount"):
        return "payment_ahead"      # "Bitte überweisen Sie 96,00 EUR bis zum ...": a bill is read as a deadline with an amount
    return {"objection": "objection_ahead", "payment": "payment_ahead",
            "appointment": "appointment_ahead"}.get(d["kind"])


@lru_cache(maxsize=8)
def _holidays(year: int) -> frozenset:
    """The German public holidays of a year in any Land (the union: see the module's note on working days)."""
    out = set()
    for land in holidays_de.LANDS:
        out |= holidays_de.holidays(year, land)
    return frozenset(out)


def is_day_off(day: date, friday_off: bool = False) -> bool:
    return day.weekday() >= 5 or (friday_off and day.weekday() == 4) or day in _holidays(day.year)


def working_days_left(today: date, due: date, friday_off: bool = False) -> int:
    """The working days from today up to the day before the date: the days left to act (a letter sent on the date
    itself may be too late)."""
    return sum(1 for n in range(max(0, (due - today).days)) if not is_day_off(today + timedelta(days=n), friday_off))


def stage_of(kind: str, days: int, working: Optional[int] = None) -> Optional[int]:
    """The stage a date is in: the smallest stage it has reached (20 days before a notice date: stage 30, 10 days:
    stage 14). None before the first stage. A stage that was missed is not shown late: the current one is.
    working: the working days left (working_days_left); with it, the last stage of WORKING_DAY_KINDS is also reached
    when no more working days than its number are left (3 days before a date after Easter: from the Tuesday before)."""
    if kind == "overdue":
        return 0 if days < 0 else None
    if days < 0:
        return None
    reached = [s for s in STAGES[kind] if days <= s]
    last = min(STAGES[kind])
    if working is not None and kind in WORKING_DAY_KINDS and working <= last:
        reached.append(last)
    return min(reached) if reached else None


def _working(d: Dict, kind: str, friday_off: bool) -> Optional[int]:
    """The working days left before the entry's date, only where they can matter (a few weeks at most)."""
    if kind not in WORKING_DAY_KINDS or not 0 <= d["days"] <= 31:
        return None
    try:
        due = date.fromisoformat(d["date"])
    except (TypeError, ValueError):
        return None
    friday_off = friday_off or bool(_ARABIC_SCRIPT.search(d.get("text") or ""))
    return working_days_left(due - timedelta(days=d["days"]), due, friday_off)


def friday_off_for_app() -> bool:
    """Friday counts as a day off when the app is read in Persian or Arabic (the saved interface language)."""
    from app.core import ui_language
    return ui_language.saved() in FRIDAY_OFF_LANGUAGES


def hint_key(kind: str, deadline_key: str) -> str:
    return f"{kind}|{deadline_key}"


def _hidden(keys: List[str], kind: str, stage: int, states: Dict) -> bool:
    for key in keys:
        if states.get(("*", key), {}).get("state") == "never":
            return True
        row = states.get((kind, key))
        if row and row.get("state") == "later" and row.get("stage") == stage:
            return True
    return False


def _hint(d: Dict, kind: str, stage: int) -> Dict:
    first = (d.get("sources") or [{}])[0]
    return {
        "key": hint_key(kind, d["key"]), "kind": kind, "stage": stage, "deadline_key": d["key"],
        "date": d["date"], "time": d.get("time"), "days": d["days"], "deadline_kind": d["kind"],
        "notice": bool(d.get("notice") or d.get("cancel")), "amount": d.get("amount"),
        "title": d.get("title"), "sender": d.get("sender"), "filename": d["filename"],
        # no reply letter for a letter with signs of a scam: a reply would confirm the address to the sender
        "action": None if d.get("suspicious") else ACTIONS.get(kind),
        "source": {"scope": d["scope"], "document_id": d["document_id"], "workspace_id": d.get("workspace_id"),
                   "filename": d["filename"], "page": d.get("page") or first.get("page"),
                   "line": d.get("line") or first.get("line")},
        "text": d.get("text"),
    }


def hints(deadlines: Iterable[Dict], states: Dict, friday_off: Optional[bool] = None) -> Dict:
    """{"hints": at most MAX_SHOWN, nearest first, "more": how many wait, "off": deadlines with hints off for good}.
    states: {(kind, deadline_key): {"state", "stage"}} with kind "*" for "never" (see states_of). friday_off: whether
    Friday is a day off for the user; None reads it from the app language (friday_off_for_app)."""
    if friday_off is None:
        friday_off = friday_off_for_app()
    found = []
    for d in deadlines:
        kind = kind_of(d)
        stage = stage_of(kind, d["days"], _working(d, kind, friday_off)) if kind else None
        if stage is None or _hidden(d.get("keys") or [d["key"]], kind, stage, states):
            continue
        found.append(_hint(d, kind, stage))
    found.sort(key=lambda h: (h["date"], h.get("time") or "", h["filename"]))
    off = sum(1 for (kind, _), row in states.items() if kind == "*" and row.get("state") == "never")
    return {"hints": found[:MAX_SHOWN], "more": max(0, len(found) - MAX_SHOWN), "off": off}


def ahead(deadlines: Iterable[Dict], states: Dict, days: int, friday_off: Optional[bool] = None) -> List[Dict]:
    """The days in the next `days` days (0 = today) on which a hint starts, for the phone's reminders while the computer
    is off (design 7.3): [{"in_days", "key", "kind", "stage", "deadline_key", "date", "action"}], soonest first.
    A hint is listed on the first day of each stage (today for the stage it is in now), with the same rules as hints():
    "Not for this letter" hides every stage, "Not now" only the stage it was chosen in; the last stage counts working
    days, so the phone reminds on the day the computer would show it; at most MAX_SHOWN start on one day, the nearest
    date first. No title, sender or amount: the phone joins the entry by deadline_key. friday_off: as in hints()."""
    if friday_off is None:
        friday_off = friday_off_for_app()
    found = []
    for d in deadlines:
        keys, seen = d.get("keys") or [d["key"]], None
        for k in range(days + 1):
            then = {**d, "days": d["days"] - k}
            kind = kind_of(then)
            stage = stage_of(kind, then["days"], _working(then, kind, friday_off)) if kind else None
            if stage is None or (kind, stage) == seen:
                continue
            seen = (kind, stage)
            if not _hidden(keys, kind, stage, states):
                found.append({"in_days": k, "key": hint_key(kind, d["key"]), "kind": kind, "stage": stage,
                              "deadline_key": d["key"], "date": d["date"],
                              "action": None if d.get("suspicious") else ACTIONS.get(kind),
                              "_order": (d["date"], d.get("time") or "", d["filename"])})
    found.sort(key=lambda h: (h["in_days"], h["_order"]))
    out, per_day = [], {}
    for h in found:
        per_day[h["in_days"]] = per_day.get(h["in_days"], 0) + 1
        if per_day[h["in_days"]] <= MAX_SHOWN:
            h.pop("_order")
            out.append(h)
    return out


def states_of(rows: Iterable) -> Dict:
    """The stored rows (models.HintState) as the states hints() reads: "never" is for the deadline, whatever the kind."""
    out = {}
    for r in rows:
        if r.state == "never":
            out[("*", r.deadline_key)] = {"state": "never", "stage": None}
        elif r.state == "later":
            out[(r.kind, r.deadline_key)] = {"state": "later", "stage": r.stage}
    return out


def stale(due: str, today: str) -> bool:
    """A stored state whose deadline lies more than KEEP_DAYS in the past is of no use any more."""
    try:
        return date.fromisoformat(due) < date.fromisoformat(today) - timedelta(days=KEEP_DAYS)
    except (TypeError, ValueError):
        return True


def is_on(user) -> bool:
    """The account's "Show hints before deadlines" (users.hint_settings); ON_BY_DEFAULT until the user chooses."""
    try:
        value = json.loads(getattr(user, "hint_settings", None) or "{}").get("on")
    except (TypeError, ValueError, AttributeError):
        value = None
    return value if isinstance(value, bool) else ON_BY_DEFAULT


def settings_text(on: bool) -> str:
    return json.dumps({"on": bool(on)})
