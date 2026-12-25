"""Routines (services/routines.py): the list, a change of the user, the report of a run, "pause everything".

GET  /routines                  the user's routines (the morning brief always), when each is due, its last runs
PUT  /routines/{id}             state "on" | "paused", at "first_start" | "HH:MM", notify true | false
POST /routines/{id}/runs        the app ran it: cause, outcome, parts (never content)
POST /routines/pause-all        every routine paused"""
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import models
from app.db.session import get_db
from app.services import audit_log, routines

router = APIRouter()


def _now() -> datetime:
    return datetime.now()          # the engine's own local time, like the brief's day


def _view(db, user_id):
    now = _now()
    return {"now": now.isoformat(timespec="seconds"),
            "routines": [routines.as_dict(r, now, routines.runs_of(db, r.id)) for r in routines.ensure(db, user_id)]}


def _mine(db, user_id, routine_id):
    row = db.get(models.Routine, routine_id)
    if row is None or row.user_id != user_id or row.kind not in routines.KINDS:
        raise HTTPException(status_code=404, detail="No such routine.")
    return row


class RoutineChange(BaseModel):
    state: Optional[Literal["on", "paused"]] = None
    at: Optional[str] = Field(None, max_length=11)
    notify: Optional[bool] = None


class RunReport(BaseModel):
    cause: Literal["first_start", "time", "catch_up", "run_now"]
    outcome: Literal["done", "nothing_new", "failed"]
    parts: int = Field(0, ge=0, le=50)


@router.get("")
def list_routines(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return _view(db, current_user.id)


@router.post("/pause-all")
def pause_all(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if routines.pause_all(db, current_user.id):
        audit_log.record(current_user.id, "all_paused", target="routines")
    return _view(db, current_user.id)


@router.put("/{routine_id}")
def change_routine(routine_id: int, body: RoutineChange, db: Session = Depends(get_db),
                   current_user: models.User = Depends(get_current_user)):
    row = _mine(db, current_user.id, routine_id)
    if body.at is not None and not routines.valid_at(body.at):
        raise HTTPException(status_code=422, detail="A time is written HH:MM.")
    if routines.change(db, row, state=body.state, at=body.at, notify=body.notify):
        audit_log.record(current_user.id, "routine_changed", target=row.kind)
    return _view(db, current_user.id)


@router.post("/{routine_id}/runs")
def report_run(routine_id: int, body: RunReport, db: Session = Depends(get_db),
               current_user: models.User = Depends(get_current_user)):
    row = _mine(db, current_user.id, routine_id)
    routines.record_run(db, row, body.cause, body.outcome, body.parts, _now())
    audit_log.record(current_user.id, "routine_run", actor="ai", target=row.kind)
    return _view(db, current_user.id)
