"""The trash (services/trash.py): what this account deleted, restoring it, deleting it for good. Not for phones: what
a phone deletes goes into the trash of its account on the PC (desktop/phonelink.js lets nothing of this through)."""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import trash


def not_by_phone():
    if netguard.is_phone_request():
        raise HTTPException(status_code=403, detail="The trash is only on the PC.")


router = APIRouter(dependencies=[Depends(not_by_phone)])
Kind = Literal["chat", "document"]


@router.get("")
def list_trash(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    days = trash.days_of(user)
    return {"days": days, "items": [{
        "kind": kind, "id": row.id, "name": (row.title if kind == "chat" else row.filename) or "",
        "workspace_id": ws.id, "workspace": ws.name, "deleted_at": row.trashed_at.isoformat(),
        "removed_at": (row.trashed_at + timedelta(days=days)).isoformat() if days else None,
    } for kind, row, ws in trash.rows(db, user.id)]}


class TrashSettings(BaseModel):
    auto_empty: bool


@router.put("/settings")
def set_trash_settings(body: TrashSettings, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Whether what lies in the trash for 30 days is deleted for good by itself."""
    days = trash.DAYS if body.auto_empty else 0
    db.get(models.User, user.id).trash_days = days
    db.commit()
    return {"days": days}


@router.post("/{kind}/{item_id}/restore")
def restore(kind: Kind, item_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    found = trash.find(db, user.id, kind, item_id)
    if not found:
        raise HTTPException(status_code=404, detail="This is no longer in the trash.")
    row, ws = found
    reading = False
    if kind == "chat":
        trash.restore_chat(db, row)
    else:
        try:
            reading = trash.restore_document(db, ws, row, user.id)
        except trash.TrashProblem as e:
            raise HTTPException(status_code=e.status, detail=e.detail)
        if reading:
            from app.api.documents import read_restored
            read_restored(db, row, ws, user.id)
    return {"status": "restored", "workspace_id": ws.id, "reading": reading}


@router.delete("/{kind}/{item_id}")
def delete_for_good(kind: Kind, item_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    try:
        trash.delete_for_good(db, kind, item_id, user.id)
    except trash.TrashProblem as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return {"status": "deleted"}


@router.delete("")
def empty_trash(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return trash.empty(db, user.id)
