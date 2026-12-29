"""Going back in a chat and starting a new chat from a point of it (services/chat_rewind.py)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.deps import get_chat_or_404
from app.db import models
from app.db.session import get_db
from app.services import chat_rewind, temporary_chat


def switched_on():
    if not chat_rewind.enabled():
        raise HTTPException(status_code=404, detail="Not here.")


router = APIRouter(dependencies=[Depends(switched_on)])


class RewindRequest(BaseModel):
    chat_id: int
    # the first message that leaves the chat, or how many stay (as for /chat/truncate)
    from_message_id: Optional[int] = None
    keep_count: Optional[int] = Field(None, ge=0)
    part_title: str = Field("", max_length=300)    # the name of the removed part in the trash, in the app's language


class ForkRequest(BaseModel):
    chat_id: int
    message_id: Optional[int] = None             # the last message the new chat has
    keep_count: Optional[int] = Field(None, ge=1)    # or how many messages it gets (the page knows no id yet)
    title: str = Field("", max_length=300)


def _kept(chat):
    """A temporary chat is never kept (services/temporary_chat.py): nothing of it goes into the trash or a new chat."""
    if temporary_chat.is_temporary(chat):
        raise HTTPException(status_code=409, detail={"code": "temporary",
                                                     "message": "A temporary chat is not kept, so it cannot be rewound or copied."})
    return chat


def _problem(e: chat_rewind.RewindProblem):
    texts = {"gone": "This is no longer there.",
             "chat_changed": "The chat has gone on since. The removed part is in the trash."}
    return HTTPException(status_code=e.status, detail={"code": e.code, "message": texts.get(e.code, e.code)})


@router.post("/rewind")
def rewind(req: RewindRequest, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """The messages from the chosen one on leave the chat into the trash; "Undo" brings them back."""
    if req.from_message_id is None and req.keep_count is None:
        raise HTTPException(status_code=422, detail="from_message_id or keep_count is needed")
    chat = _kept(get_chat_or_404(db, req.chat_id, user.id))
    ws = db.get(models.Workspace, chat.workspace_id)
    return chat_rewind.rewind(db, chat, ws, req.from_message_id, req.keep_count, req.part_title)


@router.post("/rewind/{part_id:int}/undo")
def undo_rewind(part_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    try:
        return chat_rewind.undo(db, user.id, part_id)
    except chat_rewind.RewindProblem as e:
        raise _problem(e)


@router.post("/fork")
def fork(req: ForkRequest, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """A new chat with copies of the messages up to the chosen one; the chat itself stays as it is."""
    if req.message_id is None and req.keep_count is None:
        raise HTTPException(status_code=422, detail="message_id or keep_count is needed")
    chat = _kept(get_chat_or_404(db, req.chat_id, user.id))
    try:
        return chat_rewind.fork(db, chat, req.message_id, user.id, req.title, req.keep_count)
    except chat_rewind.RewindProblem as e:
        raise _problem(e)
