"""Web pages for the chat (services/web_page.py): may the app offer to open this address, and the text of a page whose
button the user clicked."""
import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.chat import _flagged_letters
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import household, web_page

logger = logging.getLogger(__name__)
router = APIRouter()

EARLIER_MESSAGES = 30


class PageRequest(BaseModel):
    workspace_id: int
    chat_id: Optional[int] = None
    url: str = Field(..., max_length=2000)
    message: str = Field("", max_length=2000)


def _refusal(db: Session, user, req: PageRequest) -> Optional[dict]:
    """Why this address is not offered or read: {"code", "file"}; None when it may be."""
    ws = db.query(models.Workspace).filter(models.Workspace.id == req.workspace_id, household.ws_visible(user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if netguard.is_offline():
        return {"code": netguard.level(), "file": ""}
    if not web_page.host_of(req.url):
        return {"code": "address", "file": ""}
    earlier = []
    if req.chat_id:
        rows = (db.query(models.Message.content).join(models.Chat, models.Chat.id == models.Message.chat_id)
                .filter(models.Chat.id == req.chat_id, models.Chat.workspace_id == ws.id,
                        household.chat_owned(ws, user.id), models.Message.role == "user")
                .order_by(models.Message.id.desc()).limit(EARLIER_MESSAGES))
        earlier = [content or "" for (content,) in rows]
    file = web_page.suspicious(req.url, req.message, _flagged_letters(db, user.id, ws.id, True), earlier)
    return None if file is None else {"code": "suspicious", "file": file}


@router.post("/check")
def check_page(req: PageRequest, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """May the app show a button for this address? Connects to nothing."""
    return _refusal(db, current_user, req) or {"code": "ok", "file": ""}


@router.post("/read")
async def read_page(req: PageRequest, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The text of the page, after the user clicked "Read ...". The question goes to the model with it (POST /chat)."""
    refused = await asyncio.to_thread(_refusal, db, current_user, req)
    if refused:
        raise HTTPException(status_code=409, detail=refused)
    try:
        page = await asyncio.to_thread(web_page.read, req.url)
    except netguard.OfflineBlocked:
        raise HTTPException(status_code=409, detail={"code": netguard.level(), "file": ""})
    except web_page.PageProblem as e:
        logger.info(f"A web page could not be read for the chat: {e.code}")
        raise HTTPException(status_code=422, detail={"code": e.code, "file": ""})
    return page.model_dump()
