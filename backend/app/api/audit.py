"""The activity log in Settings (services/audit_log.py): see, filter and export it as CSV, choose how long it is kept.

GET  /audit                 the user's events, newest first (event, actor, since, until, limit, offset)
GET  /audit/export.csv      the same as a CSV file, made on this PC
GET  /audit/settings        how long events are kept
PUT  /audit/settings        change it (30, 90, 365 days, or 0: kept)
POST /audit/events          what only the page sees: a setting of the page changed, a chat saved as a file

There is no route that changes or deletes an event."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import models
from app.db.session import get_db
from app.services import audit_log

router = APIRouter()


def _day(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise HTTPException(status_code=422, detail="A day is written yyyy-mm-dd.")


def _filtered(db, user_id, event, actor, since, until):
    if event and event not in audit_log.EVENTS:
        raise HTTPException(status_code=422, detail="Unknown event.")
    if actor and actor not in audit_log.ACTORS:
        raise HTTPException(status_code=422, detail="Unknown actor.")
    audit_log.purge(db, user_id)
    db.commit()
    return audit_log.query(db, user_id, event=event, actor=actor, since=_day(since), until=_day(until))


@router.get("")
def list_events(event: Optional[str] = None, actor: Optional[str] = None, since: Optional[str] = None,
                until: Optional[str] = None, limit: int = Query(200, ge=1, le=1000), offset: int = Query(0, ge=0),
                db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    q = _filtered(db, current_user.id, event, actor, since, until)
    return {"total": q.count(), "events": [audit_log.as_dict(r) for r in q.offset(offset).limit(limit).all()],
            "retention_days": audit_log.retention_days(db, current_user.id)}


@router.get("/export.csv")
def export_csv(event: Optional[str] = None, actor: Optional[str] = None, since: Optional[str] = None,
               until: Optional[str] = None, db: Session = Depends(get_db),
               current_user: models.User = Depends(get_current_user)):
    data = audit_log.to_csv(_filtered(db, current_user.id, event, actor, since, until).all())
    audit_log.record(current_user.id, "export", target="activity_log")
    return Response(content=data.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="starkllm-activity.csv"'})


class SettingsIn(BaseModel):
    retention_days: int


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return {"retention_days": audit_log.retention_days(db, current_user.id), "choices": list(audit_log.RETENTION_CHOICES)}


@router.put("/settings")
def put_settings(body: SettingsIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if body.retention_days not in audit_log.RETENTION_CHOICES:
        raise HTTPException(status_code=422, detail="Choose 30, 90 or 365 days, or 0 to keep the events.")
    row = db.get(models.AuditSettings, current_user.id)
    if row is None:
        row = models.AuditSettings(user_id=current_user.id)
        db.add(row)
    row.retention_days = body.retention_days
    db.commit()
    audit_log.record(current_user.id, "settings_changed", target="activity_log.retention")
    return {"retention_days": row.retention_days, "choices": list(audit_log.RETENTION_CHOICES)}


class PageEvent(BaseModel):
    event: str = Field(..., max_length=40)
    target: Optional[str] = Field(None, max_length=60)


@router.post("/events")
def page_event(body: PageEvent, current_user: models.User = Depends(get_current_user)):
    if body.event not in audit_log.PAGE_EVENTS:
        raise HTTPException(status_code=422, detail="This event is written by the engine itself.")
    return {"recorded": audit_log.record(current_user.id, body.event, target=body.target)}
