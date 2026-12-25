"""The trash (services/trash.py): what this account deleted, restoring it, deleting it for good. Not for phones: what
a phone deletes goes into the trash of its account on the PC (desktop/phonelink.js lets nothing of this through)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from app.core.user_error import UserError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import trash


def not_by_phone():
    if netguard.is_phone_request():
        raise UserError("trash_pc_only", status_code=403, detail="The trash is only on the PC.")


router = APIRouter(dependencies=[Depends(not_by_phone)])
Kind = Literal["chat", "document"]


@router.get("")
def list_trash(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    found = trash.rows(db, user.id)
    saved = trash.saved_memories(found)
    return {"items": [{
        "kind": kind, "id": row.id, "name": (row.title if kind == "chat" else row.filename) or "",
        "workspace_id": ws.id, "workspace": ws.name, "deleted_at": row.trashed_at.isoformat(),
        "memories": saved.get(row.id, 0) if kind == "chat" else 0,   # facts the user saved from it: kept or forgotten?
    } for kind, row, ws in found]}


@router.post("/{kind}/{item_id}/restore")
def restore(kind: Kind, item_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    found = trash.find(db, user.id, kind, item_id)
    if not found:
        raise UserError("trash_gone", status_code=404, detail="This is no longer in the trash.")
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
def delete_for_good(kind: Kind, item_id: int, forget_memories: bool = False, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    try:
        trash.delete_for_good(db, kind, item_id, user.id, forget_memories)
    except trash.TrashProblem as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return {"status": "deleted"}


@router.delete("")
def empty_trash(forget_memories: bool = False, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return trash.empty(db, user.id, forget_memories)
