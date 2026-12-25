"""Routines (docs/design/safe-agent.md section 8, design #902 slice 1): ready-made kinds with fixed steps that run
while StarkLLM is open. The first and only kind is the morning brief: it reads deadlines, hints and the inbox count
(GET /brief), prepares nothing, sends nothing and uses no model, memory or network.

The engine keeps the routines and their runs and says when one is due, by its own local day and clock (like the
brief). The app runs it: it asks /brief, shows the card and reports the run here. A time that passed while
StarkLLM was closed runs once at the next start ("catch_up"), never once per missed day."""
import re
from datetime import datetime, timedelta

from app.db import models

# what each kind may do, shown on the permissions page and the routine list; code, not data: nothing changes it
KINDS = {
    "morning_brief": {"reads": ["deadlines", "inbox"], "prepares": [], "outward": "never", "model": False,
                      "network": False, "memory": False},
}
STATES = ("on", "paused")
CAUSES = ("first_start", "time", "catch_up", "run_now")
OUTCOMES = ("done", "nothing_new", "failed")
KEEP_RUNS = 50
_AT = re.compile(r"^(first_start|([01]\d|2[0-3]):[0-5]\d)$")


def valid_at(value: str) -> bool:
    return isinstance(value, str) and bool(_AT.match(value))


def ensure(db, user_id: int) -> list:
    """The user's routines; the morning brief exists for everyone (on, at the first start of the day)."""
    rows = db.query(models.Routine).filter(models.Routine.user_id == user_id).all()
    have = {r.kind for r in rows}
    added = False
    for kind in KINDS:
        if kind not in have:
            db.add(models.Routine(user_id=user_id, kind=kind))
            added = True
    if added:
        db.commit()
        rows = db.query(models.Routine).filter(models.Routine.user_id == user_id).all()
    return sorted((r for r in rows if r.kind in KINDS), key=lambda r: list(KINDS).index(r.kind))


def due(routine, now: datetime):
    """None, or why the routine runs now: "first_start", "time" or "catch_up". now: the engine's local time."""
    if routine.state != "on":
        return None
    last = routine.last_run_at
    if routine.at == "first_start":
        return "first_start" if last is None or last.date() < now.date() else None
    if not valid_at(routine.at):
        return None
    h, m = (int(x) for x in routine.at.split(":"))
    slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if now < slot:
        slot -= timedelta(days=1)                  # the last time it should have run
    if last is not None and last >= slot:
        return None
    if last is None and slot.date() < now.date():
        return None                                # a new routine does not catch up a day before it existed
    return "time" if now - slot < timedelta(minutes=10) else "catch_up"


def as_dict(routine, now: datetime, runs=None) -> dict:
    return {
        "id": routine.id, "kind": routine.kind, "state": routine.state, "at": routine.at, "notify": bool(routine.notify),
        "last_run_at": routine.last_run_at.isoformat(timespec="seconds") if routine.last_run_at else None,
        "due": due(routine, now), "may": KINDS[routine.kind],
        "runs": [{"started_at": r.started_at.isoformat(timespec="seconds"), "cause": r.cause, "outcome": r.outcome,
                  "parts": r.parts} for r in (runs or [])],
    }


def runs_of(db, routine_id: int, limit: int = 5) -> list:
    return (db.query(models.RoutineRun).filter(models.RoutineRun.routine_id == routine_id)
            .order_by(models.RoutineRun.started_at.desc(), models.RoutineRun.id.desc()).limit(limit).all())


def change(db, routine, state=None, at=None, notify=None) -> bool:
    """Apply the user's change; True when something changed."""
    changed = False
    if state is not None and state != routine.state:
        if state not in STATES:
            raise ValueError("state")
        routine.state, changed = state, True
    if at is not None and at != routine.at:
        if not valid_at(at):
            raise ValueError("at")
        routine.at, changed = at, True
    if notify is not None and bool(notify) != bool(routine.notify):
        routine.notify, changed = bool(notify), True
    if changed:
        routine.changed_at = datetime.utcnow()
        db.commit()
    return changed


def record_run(db, routine, cause: str, outcome: str, parts: int, now: datetime):
    if cause not in CAUSES or outcome not in OUTCOMES:
        raise ValueError("run")
    db.add(models.RoutineRun(routine_id=routine.id, started_at=now, cause=cause, outcome=outcome,
                             parts=max(0, min(int(parts or 0), 50))))
    routine.last_run_at = now
    db.flush()
    old = runs_of(db, routine.id, limit=10_000)[KEEP_RUNS:]
    for r in old:
        db.delete(r)
    db.commit()


def pause_all(db, user_id: int) -> int:
    rows = [r for r in ensure(db, user_id) if r.state != "paused"]
    for r in rows:
        r.state = "paused"
        r.changed_at = datetime.utcnow()
    db.commit()
    return len(rows)
