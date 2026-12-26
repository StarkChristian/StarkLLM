"""Hints before deadlines (docs/design/proactive.md, section 4): a short card that says what is coming and offers the
next step, such as a cancellation letter before the last day to give notice.

A hint is built only from an entry of the deadline list (deadlines_service), so it has the same source: the letter, its
page and line. It is always an offer: nothing is written, sent or stored by a hint. No model, no network, no memory.
The functions are pure; the API (api/hints.py) hands in the deadlines and the stored states.
"""
import json
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional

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


def stage_of(kind: str, days: int) -> Optional[int]:
    """The stage a date is in: the smallest stage it has reached (20 days before a notice date: stage 30, 10 days:
    stage 14). None before the first stage. A stage that was missed is not shown late: the current one is."""
    if kind == "overdue":
        return 0 if days < 0 else None
    if days < 0:
        return None
    reached = [s for s in STAGES[kind] if days <= s]
    return min(reached) if reached else None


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


def hints(deadlines: Iterable[Dict], states: Dict) -> Dict:
    """{"hints": at most MAX_SHOWN, nearest first, "more": how many wait, "off": deadlines with hints off for good}.
    states: {(kind, deadline_key): {"state", "stage"}} with kind "*" for "never" (see states_of)."""
    found = []
    for d in deadlines:
        kind = kind_of(d)
        stage = stage_of(kind, d["days"]) if kind else None
        if stage is None or _hidden(d.get("keys") or [d["key"]], kind, stage, states):
            continue
        found.append(_hint(d, kind, stage))
    found.sort(key=lambda h: (h["date"], h.get("time") or "", h["filename"]))
    off = sum(1 for (kind, _), row in states.items() if kind == "*" and row.get("state") == "never")
    return {"hints": found[:MAX_SHOWN], "more": max(0, len(found) - MAX_SHOWN), "off": off}


def ahead(deadlines: Iterable[Dict], states: Dict, days: int) -> List[Dict]:
    """The days in the next `days` days (0 = today) on which a hint starts, for the phone's reminders while the computer
    is off (design 7.3): [{"in_days", "key", "kind", "stage", "deadline_key", "date", "action"}], soonest first.
    A hint is listed on the first day of each stage (today for the stage it is in now), with the same rules as hints():
    "Not for this letter" hides every stage, "Not now" only the stage it was chosen in; at most MAX_SHOWN start on one
    day, the nearest date first. No title, sender or amount: the phone joins the entry by deadline_key."""
    found = []
    for d in deadlines:
        keys, seen = d.get("keys") or [d["key"]], None
        for k in range(days + 1):
            then = {**d, "days": d["days"] - k}
            kind = kind_of(then)
            stage = stage_of(kind, then["days"]) if kind else None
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
