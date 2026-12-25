"""The activity log (owner 29 Nov): one local, append-only list of what the user and the AI did. Documents added or
deleted, web tasks, tools, settings, exports and changes on the "Who may do what" page. Only the event is kept: when, who (the user or the AI), what, and a
short code (a file kind, a tool's name, a setting's name). No document content, no file name, no question, no web
address. On this PC only; the user sees, filters and exports it in Settings and chooses how long it is kept.

Append-only: rows are never changed (a trigger in the database refuses an UPDATE); they are removed only when they
are older than the user's retention, or with the account."""
import logging
import re
from datetime import datetime, timedelta

from sqlalchemy import text

from app.db import models
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

EVENTS = ("document_added", "document_deleted", "web_task_run", "tool_used", "settings_changed", "export",
          "grant_changed")
ACTORS = ("user", "ai")
# what the page itself may report (things the engine does not see: the look of the app, a chat saved as a file)
PAGE_EVENTS = ("settings_changed", "export", "grant_changed")
RETENTION_CHOICES = (30, 90, 365, 0)   # days; 0: kept until the user deletes the account
DEFAULT_RETENTION = 90
_TARGET = re.compile(r"^[A-Za-z0-9_.:-]{1,60}$")

TRIGGER = ("CREATE TRIGGER IF NOT EXISTS audit_log_append_only BEFORE UPDATE ON audit_log "
           "BEGIN SELECT RAISE(ABORT, 'the activity log is append-only'); END")


def ensure_append_only(engine) -> None:
    """The trigger that refuses changes to rows of the log (at every start, also in a restored older database)."""
    try:
        with engine.begin() as conn:
            conn.execute(text(TRIGGER))
    except Exception as e:
        logger.warning("The activity log could not be made append-only: %s", e)


def clean_target(target) -> str | None:
    """A short code, or nothing: free text (a file name, a question, an address) is never stored."""
    target = str(target or "").strip()
    return target if _TARGET.match(target) else None


def retention_days(db, user_id: int) -> int:
    row = db.get(models.AuditSettings, user_id)
    return row.retention_days if row and row.retention_days in RETENTION_CHOICES else DEFAULT_RETENTION


def purge(db, user_id: int) -> int:
    """Remove the user's events older than the retention. Returns how many went."""
    days = retention_days(db, user_id)
    if not days:
        return 0
    cut = datetime.utcnow() - timedelta(days=days)
    return (db.query(models.AuditEvent)
            .filter(models.AuditEvent.user_id == user_id, models.AuditEvent.created_at < cut)
            .delete(synchronize_session=False))


def record(user_id, event: str, actor: str = "user", target=None, workspace_id=None) -> bool:
    """Add one event. Never raises: an action of the user must not fail because its line in the log could not be
    written. Called after the action's own commit (a session of its own)."""
    if not user_id or event not in EVENTS or actor not in ACTORS:
        return False
    db = SessionLocal()
    try:
        db.add(models.AuditEvent(user_id=user_id, actor=actor, event=event, target=clean_target(target),
                                 workspace_id=workspace_id if isinstance(workspace_id, int) else None))
        purge(db, user_id)
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        logger.warning("An event could not be written to the activity log: %s", e)
        return False
    finally:
        db.close()


def query(db, user_id: int, event=None, actor=None, since=None, until=None):
    """The user's events, newest first, filtered by event, actor and days (ISO, inclusive, UTC days)."""
    q = db.query(models.AuditEvent).filter(models.AuditEvent.user_id == user_id)
    if event:
        q = q.filter(models.AuditEvent.event == event)
    if actor:
        q = q.filter(models.AuditEvent.actor == actor)
    if since:
        q = q.filter(models.AuditEvent.created_at >= datetime.fromisoformat(since))
    if until:
        q = q.filter(models.AuditEvent.created_at < datetime.fromisoformat(until) + timedelta(days=1))
    return q.order_by(models.AuditEvent.created_at.desc(), models.AuditEvent.id.desc())


def as_dict(row) -> dict:
    return {"id": row.id, "time": row.created_at.isoformat() if row.created_at else None, "actor": row.actor,
            "event": row.event, "target": row.target, "workspace_id": row.workspace_id}


def _cell(value) -> str:
    value = "" if value is None else str(value)
    if value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        value = "'" + value     # a spreadsheet must not take a cell for a formula
    if any(c in value for c in ',"\n\r'):
        value = '"' + value.replace('"', '""') + '"'
    return value


def to_csv(rows) -> str:
    """The events as CSV (UTF-8 with BOM, so Excel shows every language), oldest first."""
    lines = ["time_utc,actor,event,detail,workspace_id"]
    for r in reversed(list(rows)):
        d = as_dict(r)
        lines.append(",".join(_cell(d[k]) for k in ("time", "actor", "event", "target", "workspace_id")))
    return "﻿" + "\r\n".join(lines) + "\r\n"
