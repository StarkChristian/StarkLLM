"""The content of the morning brief (docs/design/proactive.md, section 6): what is overdue, what is due soon, the hints
and the letters that came in. Line I's routine runs the brief once a day and shows it in a card (docs/design/safe-agent.md,
section 8); this module only says what it shows.

Read only: built from the deadline list (deadlines_service), the hints (hints_service) and the inbox. No model, no
network, no memory. Every item has its source (letter, page, line); no item carries the text of a letter, only fixed
words the app translates (note_key) and the facts the deadline list already shows (title, date, amount).
"""
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Dict, Iterable, List, Optional

from app.services import hints_service

SOON_DAYS = 7          # "due soon": today and the next seven days, as in the deadline list
MAX_ITEMS = 5          # items per section; count gives the whole number
KINDS = ("overdue", "due_soon", "hint", "new_documents", "open_tasks")   # the order of the sections
AHEAD_DAYS = 30        # what the phone keeps for the days the computer is off (design 7.3)
DEFAULT_REMIND = (3, 0)  # the phone's own default when the user set no reminder: 3 days before and on the day
# the fields of a deadline the phone keeps while the computer is off: dates and states, no amount, name, file name or
# letter text (the phone's deadline page reads those from /dashboard/deadlines while it is connected)
PHONE_FIELDS = ("key", "date", "time", "kind", "workspace_id", "days", "state", "notice", "reminders", "done")

# the fixed English words the card translates (the same as the deadline list's labels in the app)
LABELS = {"deadline": "Deadline", "payment": "Payment", "appointment": "Appointment", "objection": "Objection deadline"}


def note_key(d: Dict) -> str:
    if d.get("notice") or d.get("cancel"):
        return "Last day to give notice"
    return LABELS.get(d.get("kind"), "Deadline")


def _source(d: Dict) -> Dict:
    first = (d.get("sources") or [{}])[0]
    return {"scope": d.get("scope"), "document_id": d.get("document_id"), "workspace_id": d.get("workspace_id"),
            "filename": d.get("filename"), "page": d.get("page") or first.get("page"), "line": d.get("line") or first.get("line")}


def _deadline_item(d: Dict) -> Dict:
    return {"id": d["key"], "title": d.get("title") or d.get("sender") or d.get("filename"), "date": d["date"],
            "days": d["days"], "kind_of_date": d["kind"], "amount": d.get("amount"), "note_key": note_key(d),
            "source": _source(d), "action": None}


def _hint_item(h: Dict) -> Dict:
    return {"id": h["key"], "title": h.get("title") or h.get("sender") or h.get("filename"), "date": h["date"],
            "days": h["days"], "kind_of_date": h["deadline_kind"], "amount": h.get("amount"), "note_key": h["kind"],
            "source": h["source"], "action": h.get("action")}


def _document_item(doc: Dict) -> Dict:
    return {"id": f"{doc['scope']}:{doc['id']}", "title": doc.get("title") or doc["filename"], "date": (doc.get("added") or "")[:10],
            "days": None, "kind_of_date": None, "amount": None, "note_key": "New letter",
            "source": {"scope": doc["scope"], "document_id": doc["id"], "workspace_id": doc.get("workspace_id"),
                       "filename": doc["filename"], "page": None, "line": None},
            "action": None}


def _task_item(task: Dict) -> Dict:
    # the task as the user confirmed it from a meeting (its words are the title, as in the inbox's task list)
    return {"id": f"task:{task['id']}", "title": task["text"], "date": task["due_date"], "days": task["days"],
            "kind_of_date": "task", "amount": None, "note_key": "Task from a meeting",
            "source": {"scope": "ws", "document_id": task["document_id"], "workspace_id": task.get("workspace_id"),
                       "filename": task.get("filename"), "page": None, "line": None, "seconds": task.get("seconds")},
            "action": None}


def _open(d: Dict) -> bool:
    return not d.get("done") and not d.get("past") and not d.get("incoming")


def _section(kind: str, items: List[Dict]) -> Dict:
    return {"kind": kind, "count": len(items), "items": items[:MAX_ITEMS]}


def brief(deadlines: Iterable[Dict], hints: Optional[Dict], documents: Iterable[Dict], today: str,
          since: Optional[str] = None, now: Optional[datetime] = None, tasks: Iterable[Dict] = ()) -> Dict:
    """{"generated_at", "today", "sections": [{"kind", "count", "items"}]}, in the order of KINDS; a section with no
    items is left out. hints: hints_service.hints() or None when the user turned hints off. since: only letters added at
    or after this ISO time count as new (the last brief); without it, every letter still marked new. tasks: the meeting
    tasks (api/meetings.task_list); those not done whose day has passed or comes within SOON_DAYS are open tasks, soonest
    first; a task without a day is not in the brief (it would be there every morning)."""
    deadlines = [d for d in deadlines if _open(d)]
    overdue = [_deadline_item(d) for d in deadlines if d["days"] < 0]
    soon = [_deadline_item(d) for d in deadlines if 0 <= d["days"] <= SOON_DAYS]
    hinted = [_hint_item(h) for h in (hints or {}).get("hints", [])]
    hint_count = len(hinted) + (hints or {}).get("more", 0)
    new = [_document_item(doc) for doc in documents
           if doc.get("status") == "new" and (not since or (doc.get("added") or "") >= since)]
    new.sort(key=lambda i: i["date"], reverse=True)
    open_tasks = sorted((t for t in tasks if not t.get("done") and t.get("due_date") and t.get("days") is not None
                         and t["days"] <= SOON_DAYS), key=lambda t: (t["due_date"], t.get("seconds") or 0))
    sections = [_section("overdue", overdue), _section("due_soon", soon),
                {"kind": "hint", "count": hint_count, "items": hinted}, _section("new_documents", new),
                _section("open_tasks", [_task_item(t) for t in open_tasks])]
    return {"generated_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"), "today": today,
            "sections": [s for s in sections if s["count"]]}


def hints_for(user, deadlines: List[Dict], states: Dict) -> Optional[Dict]:
    """The hints of the brief, or None when the user turned hints off."""
    return hints_service.hints(deadlines, states) if hints_service.is_on(user) else None


def _on(today: str, days: int) -> str:
    return (date.fromisoformat(today) + timedelta(days=days)).isoformat()


def ahead(deadlines: Iterable[Dict], hints_on: bool, states: Dict, today: str, days: int = AHEAD_DAYS,
          ids: Callable[[str], str] = str) -> Dict:
    """What the phone keeps when it syncs, so its reminders come while the computer is off (design 7.3): the open
    deadlines up to `days` days ahead (and those overdue), each with the days the phone should remind ("remind_on",
    from the user's reminders or the phone's default), and the days a hint starts (hints_service.ahead), empty when
    the user turned hints off. A deadline further ahead is kept too when one of its hints starts in these days (a
    notice date in 40 days has its first hint in 10). ids: the opaque key the phone gets in "key" and "deadline_key" for
    a deadline's key (deadline_ids.opaque: the key itself holds the amount of a bill); there is no "id" field. Read
    only; the computer's list stays the truth, the phone's copy is a cache."""
    until = _on(today, days)
    open_ones = [d for d in deadlines if _open(d)]
    hinted = hints_service.ahead(open_ones, states, days) if hints_on else []
    with_hint = {h["deadline_key"] for h in hinted}
    kept = [d for d in open_ones if d["days"] <= days or d["key"] in with_hint]
    out = []
    for d in kept:
        entry = {f: d.get(f) for f in PHONE_FIELDS}
        entry.update(key=ids(d["key"]), notice=bool(d.get("notice") or d.get("cancel")))
        entry["remind_on"] = sorted({_on(d["date"], -n) for n in (d.get("reminders") or DEFAULT_REMIND)
                                     if today <= _on(d["date"], -n) <= until})
        out.append(entry)
    for h in hinted:
        h.update(on=_on(today, h["in_days"]), deadline_key=ids(h["deadline_key"]))
        h["key"] = f'{h["kind"]}|{h["deadline_key"]}'
    return {"today": today, "until": until, "days": days, "hints_on": hints_on, "deadlines": out, "hints": hinted}
