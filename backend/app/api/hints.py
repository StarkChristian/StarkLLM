"""Hints before deadlines (docs/design/proactive.md, section 4): the list, the user's "Not now" and "Not for this
letter", and the switch "Show hints before deadlines". The rules are in services/hints_service.py; the deadlines are the
deadline list's (api/dashboard.py). A hint only offers a step: nothing here writes or sends a letter."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import models
from app.db.session import get_db
from app.services import hints_service
from app.services.deadlines_service import parse_key

router = APIRouter()


class HintChoice(BaseModel):
    deadline_key: str = Field(max_length=120)
    kind: str = Field(max_length=40)
    stage: Optional[int] = Field(default=None, ge=0, le=365)
    state: str = Field(max_length=10)        # "later", "never" or "clear" (undo)


class HintSwitch(BaseModel):
    on: bool


def _rows(db: Session, user_id: int):
    return db.query(models.HintState).filter(models.HintState.user_id == user_id)


def _prune(db: Session, user_id: int, today: str) -> None:
    for row in _rows(db, user_id).all():
        parts = parse_key(row.deadline_key)
        if not parts or hints_service.stale(parts["due"], today):
            db.delete(row)


@router.get("")
def get_hints(
    workspace_id: Optional[int] = Query(default=None),
    include_kb: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """At most three hints, the nearest date first, each with its source (letter, page, line) and the reply letter it
    can prepare, if any. Empty when the user turned hints off. workspace_id and include_kb as for /dashboard/deadlines."""
    on = hints_service.is_on(current_user)
    if not on:
        return {"on": False, "hints": [], "more": 0, "off": 0}
    from app.api.dashboard import _deadlines
    today, deadlines = _deadlines(db, current_user.id, workspace_id, include_kb)
    states = hints_service.states_of(_rows(db, current_user.id).all())
    return {"on": True, "today": today, **hints_service.hints(deadlines, states)}


@router.put("/state")
def put_hint_state(body: HintChoice, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """"later" (Not now: hidden until the next stage), "never" (Not for this letter: no more hints for this deadline)
    or "clear" (undo both)."""
    parts = parse_key(body.deadline_key)
    if not parts:
        raise HTTPException(status_code=400, detail="Not a deadline")
    if body.state not in hints_service.STATES + ("clear",):
        raise HTTPException(status_code=400, detail="Unknown state")
    if body.state == "later" and (body.kind not in hints_service.STAGES or body.stage is None):
        raise HTTPException(status_code=400, detail="Unknown hint")
    kind = "*" if body.state == "never" else body.kind
    mine = _rows(db, current_user.id).filter(models.HintState.deadline_key == body.deadline_key)
    if body.state == "clear":
        mine.delete(synchronize_session=False)
    else:
        row = mine.filter(models.HintState.kind == kind).first()
        if row is None:
            row = models.HintState(user_id=current_user.id, deadline_key=body.deadline_key, kind=kind,
                                   scope=parts["scope"], document_id=parts["document_id"])
            db.add(row)
        row.state, row.stage = body.state, (body.stage if body.state == "later" else None)
    _prune(db, current_user.id, date.today().isoformat())
    db.commit()
    return {"ok": True}


@router.get("/off")
def get_hints_off(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The deadline keys with "Not for this letter": the deadline list shows "Hints for this letter are off." there,
    with the way back. Reads the user's choices only (no deadline is looked up)."""
    rows = _rows(db, current_user.id).filter(models.HintState.state == "never").all()
    return {"keys": sorted({r.deadline_key for r in rows})}


@router.post("/turn-back-on")
def turn_back_on(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Undo every "Not for this letter": the hints of those deadlines come back at their next stage."""
    removed = _rows(db, current_user.id).filter(models.HintState.state == "never").delete(synchronize_session=False)
    db.commit()
    return {"removed": removed}


@router.put("/settings")
def put_hint_settings(body: HintSwitch, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The account's switch "Show hints before deadlines" (on until the user turns it off)."""
    current_user.hint_settings = hints_service.settings_text(body.on)
    db.commit()
    return {"on": body.on}
