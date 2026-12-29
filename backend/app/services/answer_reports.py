"""The user's report of an answer ("Report this answer", on the phone and in the app window). The owner's decision of
26 Dec 2026: the report is kept on the user's own computer, with the answer; nothing is sent anywhere. Sending it to
StarkLLM is a later, opt-in step of the phone (off until a server receives reports).

Stored as JSON {"reason", "note", "at"} in messages.report, protected like the answer itself. It is separate from the
thumbs (messages.feedback), which stay as they are."""
import json
from datetime import datetime, timezone
from typing import Optional

REASONS = ("offensive", "wrong", "other")
MAX_NOTE = 500


def made(reason: str, note: Optional[str] = None, now: Optional[datetime] = None) -> dict:
    """A report from what the user chose, or ValueError for a reason that is not one of REASONS or a note that is too
    long. An empty note is no note."""
    if reason not in REASONS:
        raise ValueError("reason must be one of " + ", ".join(REASONS))
    note = (note or "").strip()
    if len(note) > MAX_NOTE:
        raise ValueError(f"the note is longer than {MAX_NOTE} characters")
    try:
        note.encode("utf-8")
    except UnicodeEncodeError:   # half of a character (a lone surrogate) cannot be stored
        raise ValueError("the note is not readable text")
    at = (now or datetime.now(timezone.utc)).replace(microsecond=0).isoformat()
    return {"reason": reason, "note": note or None, "at": at}


def of(message) -> Optional[dict]:
    """The report of a message as the session and the routes give it, or None (none, or a value that cannot be read)."""
    raw = getattr(message, "report", None)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("reason") not in REASONS:
        return None
    return {"reason": data["reason"], "note": data.get("note") or None, "at": data.get("at")}


def put(db, message, reason: str, note: Optional[str] = None) -> dict:
    """Marks an answer as reported (a second report replaces the first). ValueError for a message that is not an
    answer, or for what made() refuses."""
    if message.role != "assistant":
        raise ValueError("only an answer can be reported")
    report = made(reason, note)
    message.report = json.dumps(report, ensure_ascii=False)
    db.commit()
    return report


def take_back(db, message) -> None:
    """Takes a report back; nothing happens when there was none."""
    if message.report is not None:
        message.report = None
        db.commit()
