"""A temporary chat (services/temporary_chat.py): made, switched while it is empty, and removed when it is closed."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.deps import get_chat_or_404, get_workspace_or_404
from app.db import models
from app.db.session import get_db
from app.services import temporary_chat

router = APIRouter()


class TemporarySwitch(BaseModel):
    temporary: bool


def _need_enabled():
    if not temporary_chat.enabled():
        raise HTTPException(status_code=409, detail={"code": "temporary_off", "message": "Temporary chats are turned off."})


@router.get("/temporary")
def temporary_available(current_user: models.User = Depends(get_current_user)):
    """Whether the app may offer a temporary chat."""
    return {"enabled": temporary_chat.enabled()}


@router.post("/temporary/{workspace_id}")
def create_temporary_chat(workspace_id: int, db: Session = Depends(get_db),
                          current_user: models.User = Depends(get_current_user)):
    """A new, empty temporary chat in the workspace."""
    _need_enabled()
    get_workspace_or_404(db, workspace_id, current_user.id)
    chat = models.Chat(workspace_id=workspace_id, user_id=current_user.id, title="New Chat", temporary=1)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return {"id": chat.id, "title": chat.title, "created_at": chat.created_at, "temporary": True}


@router.put("/session/{chat_id}/temporary")
def switch_temporary(chat_id: int, req: TemporarySwitch, db: Session = Depends(get_db),
                     current_user: models.User = Depends(get_current_user)):
    """Turns an empty chat into a temporary one, or back. A chat with messages stays what it was."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    if req.temporary:
        _need_enabled()
    if bool(temporary_chat.is_temporary(chat)) != req.temporary:
        if not temporary_chat.can_change(db, chat):
            raise HTTPException(status_code=409, detail={"code": "not_empty",
                                                         "message": "Only a new, empty chat can be switched."})
        chat.temporary = 1 if req.temporary else None
        db.commit()
    return {"id": chat.id, "temporary": req.temporary}


@router.delete("/temporary/{chat_id}")
def close_temporary_chat(chat_id: int, db: Session = Depends(get_db),
                         current_user: models.User = Depends(get_current_user)):
    """The temporary chat was closed: it goes for good. Any other chat is left alone (it has the trash)."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    if not temporary_chat.is_temporary(chat):
        raise HTTPException(status_code=409, detail={"code": "not_temporary", "message": "This chat is kept."})
    return {"removed": temporary_chat.wipe(db, [chat])}
