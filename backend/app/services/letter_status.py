"""Letter status (owner 29 Nov): the user marks a letter replied, waiting for an answer, or paid, and may give it a due
day of their own. Only the user sets it; nothing is read from the letter or sent anywhere. The morning brief and the
due-date notice of the app read it (computed on this PC).

A document is (scope, id) as in DocumentReview: "ws" for a workspace document, "kb" for one of the knowledge base. For
a document of a shared workspace the status is the household's one status, kept under the owner's id."""
from datetime import date
from typing import Optional

from app.db import models
from app.services import household

STATUSES = ("replied", "waiting", "paid")


def valid_day(value: Optional[str]) -> Optional[str]:
    """An ISO day (yyyy-mm-dd) as it is, None for nothing; ValueError for anything else."""
    value = (value or "").strip()
    if not value:
        return None
    if len(value) != 10:
        raise ValueError("not a day")
    return date.fromisoformat(value).isoformat()


def as_dict(row) -> dict:
    return {"scope": row.scope, "document_id": row.document_id, "status": row.status, "due_date": row.due_date}


def set_status(db, user_id: int, scope: str, document_id: int, sent: dict):
    """Change what was sent ("status", "due_date"; an empty value clears it). Returns the row, or None once nothing is
    left of it. The caller checks that the user may see the document, and commits."""
    owner = household.decision_owner(db, scope, document_id, user_id)
    row = db.query(models.LetterStatus).filter_by(user_id=owner, scope=scope, document_id=document_id).first()
    if row is None:
        row = models.LetterStatus(user_id=owner, scope=scope, document_id=document_id)
        db.add(row)
    if "status" in sent:
        row.status = sent["status"] or None
    if "due_date" in sent:
        row.due_date = valid_day(sent["due_date"])
    row.actor_id = user_id
    if not row.status and not row.due_date:
        if row.id is not None:
            db.delete(row)
        else:
            db.expunge(row)
        return None
    return row


def of_workspace(db, ws, user_id: int, document_ids) -> dict:
    """{document id: status dict} of the documents of one workspace the user sees."""
    ids = [i for i in document_ids if i is not None]
    if not ids:
        return {}
    owner = ws.user_id if ws.shared else user_id
    rows = (db.query(models.LetterStatus)
            .filter(models.LetterStatus.user_id == owner, models.LetterStatus.scope == "ws",
                    models.LetterStatus.document_id.in_(ids)).all())
    return {r.document_id: as_dict(r) for r in rows}


def of_user(db, user_id: int) -> list:
    """Every letter status the user sees, with the document's name and workspace: the user's own documents, those of
    shared workspaces the user belongs to, and the user's knowledge base."""
    out = []
    docs = (db.query(models.Document.id, models.Document.filename, models.Document.workspace_id,
                     models.Workspace.user_id, models.Workspace.shared)
            .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
            .filter(household.ws_visible(user_id)).all())
    owner_of = {d[0]: (d[3] if d[4] else user_id) for d in docs}
    info = {d[0]: (d[1], d[2]) for d in docs}
    if owner_of:
        rows = (db.query(models.LetterStatus)
                .filter(models.LetterStatus.scope == "ws", models.LetterStatus.document_id.in_(list(owner_of)),
                        models.LetterStatus.user_id.in_(set(owner_of.values()))).all())
        for r in rows:
            if owner_of.get(r.document_id) == r.user_id:
                name, ws_id = info[r.document_id]
                out.append({**as_dict(r), "filename": name, "workspace_id": ws_id})
    kb = dict(db.query(models.KnowledgeBaseDocument.id, models.KnowledgeBaseDocument.file_name)
              .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
              .filter(models.KnowledgeBaseFolder.user_id == user_id).all())
    if kb:
        rows = (db.query(models.LetterStatus)
                .filter(models.LetterStatus.user_id == user_id, models.LetterStatus.scope == "kb",
                        models.LetterStatus.document_id.in_(list(kb))).all())
        out += [{**as_dict(r), "filename": kb[r.document_id], "workspace_id": None} for r in rows]
    return sorted(out, key=lambda s: (s["due_date"] or "9999-99-99", s["scope"], s["document_id"]))


SOON_DAYS = 3


def is_open(mark: dict) -> bool:
    """A due day that still matters: not paid, not replied."""
    return bool(mark.get("due_date")) and mark.get("status") not in ("paid", "replied")


def morning_brief(db, user_id: int, today: date, since=None, soon_days: int = SOON_DAYS) -> dict:
    """The morning brief of the app (owner 29 Nov), computed on this PC: overdue and soon due letters (from the
    letter status), documents added since the last brief, and unfinished tasks of meetings. Names only, no text."""
    from datetime import datetime, timedelta
    marks = [m for m in of_user(db, user_id) if is_open(m)]
    day, until = today.isoformat(), (today + timedelta(days=soon_days)).isoformat()
    overdue = [m for m in marks if m["due_date"] < day]
    due = [m for m in marks if day <= m["due_date"] <= until]
    since = since or (datetime.utcnow() - timedelta(days=1))
    docs = (db.query(models.Document.id, models.Document.filename, models.Document.workspace_id, models.Document.created_at)
            .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
            .filter(household.ws_visible(user_id), models.Document.created_at >= since)
            .order_by(models.Document.created_at.desc()).all())
    tasks = (db.query(models.MeetingTask)
             .filter(models.MeetingTask.user_id == user_id, models.MeetingTask.done == 0)
             .order_by(models.MeetingTask.due_date.is_(None), models.MeetingTask.due_date, models.MeetingTask.id).all())
    return {
        "today": day,
        "overdue": overdue,
        "due": due,
        "new_documents": {"count": len(docs), "items": [
            {"id": d[0], "filename": d[1], "workspace_id": d[2], "created_at": d[3].isoformat() if d[3] else None}
            for d in docs[:5]]},
        "unfinished_tasks": {"count": len(tasks), "items": [
            {"id": t.id, "text": t.text, "due_date": t.due_date, "document_id": t.document_id} for t in tasks[:5]]},
    }
