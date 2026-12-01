"""The second reader of letters (services/second_reader*.py): Settings, reading one letter now, and what the user decides.

GET  /second-reader            the setting, which model reads (or why none) and what it is doing
PUT  /second-reader            the setting of this PC, for the administrator: "auto", "on" or "off"; older letters too
POST /second-reader/read       read one document now (the user's click)
POST /second-reader/decision   this value is right, is not right, or the decision is taken back

Nothing here waits for a model: reading happens in the background. No value of the second reader becomes a deadline, a
reminder or a payment before the decision here says that it is right."""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.system import admin_only, is_admin
from app.db import models
from app.db.session import get_db
from app.services import second_reader_store, second_reader_worker

router = APIRouter()

require_owner = admin_only("Only the PC owner (an administrator account) can change the second reader.")


class SettingsIn(BaseModel):
    mode: Optional[Literal["auto", "on", "off"]] = None
    older: Optional[bool] = None


class DocumentIn(BaseModel):
    scope: Literal["ws", "kb"]
    document_id: int


class DecisionIn(DocumentIn):
    field: Literal["sender", "letter_date", "amount_due", "deadlines", "references"]
    key: str = Field(..., min_length=1, max_length=200)
    correct: Optional[bool] = None  # none: take the decision back


def _own_document(db, user_id: int, body: DocumentIn) -> None:
    from app.api.dashboard import _owns
    if not _owns(db, user_id, body.scope, body.document_id):
        raise HTTPException(status_code=404, detail="Document not found")


@router.get("")
def get_status(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return {**second_reader_worker.status(db), "can_manage": is_admin(current_user, db)}


@router.put("")
def put_settings(body: SettingsIn, db: Session = Depends(get_db), current_user: models.User = Depends(require_owner)):
    second_reader_worker.save_settings(**body.model_dump(exclude_none=True))
    if second_reader_worker.load_settings()["mode"] != "off":
        second_reader_worker.start()
        second_reader_worker.wake()
    return {**second_reader_worker.status(db), "can_manage": True}


@router.post("/read", status_code=202)
def read_now(body: DocumentIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Read one document with the model of this PC as soon as it is free. Without a suitable model, or with the second
    reader switched off, a 409 that says so."""
    _own_document(db, current_user.id, body)
    state = second_reader_worker.status(db)
    if state["mode"] == "off" or not state["model"]:
        raise HTTPException(status_code=409, detail={"code": "off" if state["mode"] == "off" else "no_model", "reason": state["reason"]})
    second_reader_worker.request(body.scope, body.document_id)
    return {"scope": body.scope, "document_id": body.document_id, "queued": True}


@router.post("/decision")
def decide(body: DecisionIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The user looked at the letter: the value is right or not. Only a value the second reader found in this text can be
    decided about, so a request cannot put a made-up day into the deadlines."""
    _own_document(db, current_user.id, body)
    got = second_reader_worker.pages_of(db, body.scope, body.document_id)
    entry = second_reader_store.load(db, current_user.id).get((body.scope, body.document_id))
    fields = second_reader_store.current(entry, got[0] if got else {})["fields"] or {}
    found = fields.get(body.field)
    keys = {f["key"] for f in (found if isinstance(found, list) else [found] if found else [])}
    if body.correct is not None and body.key not in keys:
        raise HTTPException(status_code=404, detail="The second reader did not find this value")
    second_reader_store.decide(db, current_user.id, body.scope, body.document_id, body.field, body.key, body.correct)
    return {"scope": body.scope, "document_id": body.document_id, "field": body.field, "key": body.key, "correct": body.correct}
