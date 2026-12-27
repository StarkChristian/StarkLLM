"""The running summary of a long chat, as the user sees it (services/chat_compaction.py, proposal P5 of 29 Nov 2026).

The chat window shows where the summary ends ("up to here the AI keeps a summary"), how full the conversation memory is,
and lets the user read, correct or undo the summary, summarise up to a message, or start a new chat from it. Nothing
here deletes a message."""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.chat import _chat_model
from app.api.deps import get_chat_or_404
from app.db import models
from app.db.session import get_db
from app.services import (chat_compaction, chat_pins, chat_settings, chat_trace, cloud_keys, model_route, model_stay,
                          model_window, temporary_chat)

logger = logging.getLogger(__name__)
router = APIRouter()


class SummaryEdit(BaseModel):
    summary: str = Field("", max_length=chat_compaction.SUMMARY_MAX_CHARS * 2)


class SummaryRequest(BaseModel):
    upto_message_id: Optional[int] = None    # "summarise everything up to here"; None: all but the newest turns
    model: Optional[str] = Field(None, max_length=200)
    provider: Optional[str] = "ollama"
    base_url: Optional[str] = None
    api_key: Optional[str] = Field(None, repr=False)


class PinRequest(BaseModel):
    message_id: Optional[int] = None
    document_id: Optional[int] = None


class NewChatRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=200)


# ------------------------------------------------------------------------------------------------ Settings > Chat

@router.get("/settings")
def get_settings(current_user: models.User = Depends(get_current_user)):
    """Automatic summary, its fill level, the turns kept word for word and the context size per model."""
    return dict(chat_settings.read(current_user), limits={"trigger_percent": chat_settings.TRIGGER_RANGE,
                                                          "keep_turns": chat_settings.KEEP_RANGE})


@router.put("/settings")
def put_settings(body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user = db.get(models.User, current_user.id)
    # the tips already given and "Don't show again" (model_route) stay when the page sends the settings without them
    now = chat_settings.read(user)
    return chat_settings.save(db, user, {"route_hints": now["route_hints"], "route_tips": now["route_tips"], **(body or {})})


@router.post("/route-tip")
def route_tip(body: dict, current_user: models.User = Depends(get_current_user)):
    """Whether an answer starts with the tip that comes back in every new chat (services/model_route.py), so the window
    offers "Don't show again" under it."""
    text = str((body or {}).get("text") or "")[:2000]
    return {"offer": chat_settings.read(current_user)["route_tips"] and model_route.repeating_tip(text)}


@router.put("/route-tips")
def put_route_tips(body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """{"show": false}: "Don't show again" under the tip; {"show": true} shows it again."""
    user = db.get(models.User, current_user.id)
    return chat_settings.save(db, user, dict(chat_settings.read(user), route_tips=(body or {}).get("show") is True))


@router.get("/trace")
def get_trace(limit: int = 50, current_user: models.User = Depends(get_current_user)):
    """The local trace of this account's newest answers, newest first (#563; only when tracing is on: Settings > Chat
    "trace"). Sizes, names and times; never the text of a question, a document or an answer."""
    return {"enabled": chat_trace.enabled(chat_settings.read(current_user)),
            "answers": chat_trace.read(current_user.id, limit)}


@router.delete("/trace")
def delete_trace(current_user: models.User = Depends(get_current_user)):
    chat_trace.clear(current_user.id)
    return {"ok": True}


@router.get("/settings/context-size")
def context_size(model: str, provider: str = "ollama", base_url: Optional[str] = None,
                 current_user: models.User = Depends(get_current_user)):
    """What the engine allows for this model on this PC, and the size the user chose for it (null: the engine decides)."""
    out = chat_settings.engine_limit(model[:200], provider, base_url)
    prefs = chat_settings.read(current_user)
    out["chosen"] = chat_settings.window(prefs, model, out["max"]) if chat_settings.context_size(prefs, model) else None
    return out


@router.get("/{chat_id:int}/context")
def chat_context(chat_id: int, calls_after: Optional[int] = None, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The summary of the chat and how full the conversation memory of its last answer was."""
    out = chat_compaction.state(db, get_chat_or_404(db, chat_id, current_user.id))
    if calls_after is not None:      # the test programs: the window and the loading time of every request to the model
        out["model_calls"] = model_window.calls_since(calls_after)
    return out


@router.post("/{chat_id:int}/open")
def chat_is_open(chat_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """This chat is open in the app's window: its model stays loaded a little longer (services/model_stay.py)."""
    get_chat_or_404(db, chat_id, current_user.id)
    return {"kept": model_stay.keep()}


@router.put("/{chat_id:int}/summary")
def edit_summary(chat_id: int, req: SummaryEdit, db: Session = Depends(get_db),
                 current_user: models.User = Depends(get_current_user)):
    """The user corrects the summary; the AI reads the corrected text from the next question on."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    if not (chat.summary or "").strip():
        raise HTTPException(status_code=409, detail="This chat has no summary.")
    chat_compaction.edit(db, chat, req.summary)
    return chat_compaction.state(db, chat)


@router.delete("/{chat_id:int}/summary")
def undo_summary(chat_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Forget the summary: the AI reads the messages again as far as they fit, and no summary is made by itself."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    chat_compaction.undo(db, chat)
    return chat_compaction.state(db, chat)


@router.post("/{chat_id:int}/summary")
def make_summary(chat_id: int, req: SummaryRequest, db: Session = Depends(get_db),
                 current_user: models.User = Depends(get_current_user)):
    """Summarise now (up to a message the user chose). Takes as long as one answer of the model."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    if req.upto_message_id is not None:
        msg = db.query(models.Message).filter(models.Message.id == req.upto_message_id,
                                              models.Message.chat_id == chat.id).first()
        if not msg:
            raise HTTPException(status_code=404, detail="Message not found")
    model = _chat_model(cloud_keys.attach(req, current_user.id), current_user.default_model)
    if (req.provider or "ollama") == "ollama" and not req.base_url:     # the model that answers the chat
        model = model_route.of_chat(chat.id, model, chat_settings.read(current_user)["route_by_language"])
    result = chat_compaction.compact(chat.id, model, req.provider or "ollama", req.base_url, req.api_key,
                                     req.upto_message_id, manual=True)
    if not result.get("ok"):
        reason = result.get("reason")
        if reason == "nothing to summarise":
            raise HTTPException(status_code=409, detail="There is nothing before this message to summarise.")
        if reason == "running":
            raise HTTPException(status_code=409, detail="A summary of this chat is being made already.")
        raise HTTPException(status_code=503, detail="The summary could not be made. Please try again in a moment.")
    db.refresh(chat)
    return chat_compaction.state(db, chat)


@router.post("/{chat_id:int}/pins")
def pin(chat_id: int, req: PinRequest, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Pin a message (it stays whole in what the AI reads) or a document (named in every prompt, its passages preferred)."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    if req.message_id is None and req.document_id is None:
        raise HTTPException(status_code=422, detail="message_id or document_id is needed")
    try:
        chat_pins.pin(db, chat, req.message_id, req.document_id)
    except chat_pins.PinRefused as e:
        if str(e) == "too many":
            raise HTTPException(status_code=409, detail="Too many pins in this chat. Unpin one first.")
        raise HTTPException(status_code=404, detail="Not found")
    return chat_compaction.state(db, chat)


@router.post("/{chat_id:int}/pins/remove")
def unpin(chat_id: int, req: PinRequest, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    chat = get_chat_or_404(db, chat_id, current_user.id)
    chat_pins.unpin(db, chat, req.message_id, req.document_id)
    return chat_compaction.state(db, chat)


@router.post("/{chat_id:int}/summary/new-chat")
def new_chat_from_summary(chat_id: int, req: NewChatRequest, db: Session = Depends(get_db),
                          current_user: models.User = Depends(get_current_user)):
    """A new, empty chat in the same workspace that starts with this chat's summary (the old chat stays as it is)."""
    chat = get_chat_or_404(db, chat_id, current_user.id)
    if temporary_chat.is_temporary(chat):   # what a temporary chat says is kept nowhere, also not in a new chat
        raise HTTPException(status_code=409, detail="A temporary chat is not continued in a new chat.")
    state = chat_compaction.state(db, chat)
    if not state["summary"]:
        raise HTTPException(status_code=409, detail="This chat has no summary.")
    new = models.Chat(workspace_id=chat.workspace_id, user_id=current_user.id,
                      title=(req.title or "").strip() or chat.title or "New Chat", folder_id=chat.folder_id,
                      summary=state["summary"], summary_upto=0, summary_auto=1)
    db.add(new)
    db.commit()
    db.refresh(new)
    return {"id": new.id, "title": new.title, "created_at": new.created_at}
