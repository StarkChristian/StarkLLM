"""
Memory routes (long-term memory, 2.8 option 7).

Mounted at /api/v1/chat (same prefix as before, no URL changes). These routes are the only way memory is written,
and each one is a click of the user in the app: "Remember this" on a message, "Add" in the memory panel, "Accept" on
a suggestion. A text that looks like a password, PIN, code, card number or IBAN is saved only after a second click:
the route answers 422 with the code "secret", the app asks, and the same request with confirm_secret saves it. See services/memory_service.py for the rules against memory poisoning.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.api.auth import get_current_user
from app.api.deps import get_workspace_or_404
from app.services.household import memory_scope, chat_owned  # memories come from private chats: per account in a shared workspace
from app.services.memory_service import memory_service, MemoryRejected, MAX_CHARS, MAX_GLOBAL
from app.services.memory_extras import global_scope
from app.services import memory_card, temporary_chat

router = APIRouter()
logger = logging.getLogger(__name__)

REJECTED = {
    "empty": "The memory is empty.",
    "too_long": f"A memory can have at most {MAX_CHARS} characters.",
    "global_full": f"You can keep at most {MAX_GLOBAL} facts for all your workspaces. Move one back to this workspace first.",
    "addresses_ai": "This text speaks to an AI assistant (for example \"ignore previous instructions\" or a note for "
                    "assistants). Text like this is not saved as memory, because it could steer later answers.",
    "secret": "This text looks like a password, PIN, code, card number or bank account number. "
              "It is saved as memory only after you confirm it (confirm_secret).",
}


def _rejected(e: MemoryRejected):
    # 422 with a code: the app shows its own warning in the user's language
    raise HTTPException(status_code=422, detail={"code": e.code, "message": REJECTED.get(e.code, e.code)})


class AddMemoryRequest(BaseModel):
    content: str = Field(..., max_length=20000)
    # "Remember this" on a message: where it came from (checked against the user's chats)
    chat_id: Optional[int] = None
    message_id: Optional[int] = None
    from_role: Optional[Literal["user", "assistant"]] = None
    confirm_secret: bool = False   # the user was asked about the secret in the text and chose to save it


class UpdateMemoryRequest(BaseModel):
    content: Optional[str] = Field(None, max_length=20000)
    pinned: Optional[bool] = None
    confirm_secret: bool = False


class AcceptSuggestionRequest(BaseModel):
    content: Optional[str] = Field(None, max_length=20000)
    confirm_secret: bool = False


def _global(user, items=None):
    """The account's facts for all workspaces. They may come from a chat of another workspace: no link to it here."""
    items = memory_service.get_memories(global_scope(user.id)) if items is None else items
    for e in items:
        if e.get("scope") == "global":
            e["chat_id"], e["message_id"], e["from_role"], e["chat_title"] = None, None, None, None
    return items


def _both(ws, user):
    """(the workspace's scope, the account's global scope): where an entry may be for this account here."""
    return memory_scope(ws, user.id), global_scope(user.id)


def _chat_titles(db: Session, workspace_id: int, entries):
    """The title of the chat each entry came from (None when the chat was deleted)."""
    ids = {e["chat_id"] for e in entries if e.get("chat_id")}
    titles = {}
    if ids:
        for c in db.query(models.Chat).filter(models.Chat.workspace_id == workspace_id, models.Chat.id.in_(ids)).all():
            titles[c.id] = c.title
    for e in entries:
        e["chat_title"] = titles.get(e.get("chat_id")) if e.get("chat_id") else None
        e["chat_exists"] = bool(e.get("chat_id") and e["chat_id"] in titles)
    return entries


@router.get("/memory/{workspace_id}")
def get_memories(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Every memory of a workspace with its provenance, pinned first."""
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    return _chat_titles(db, workspace_id, memory_service.get_memories(scope) + _global(current_user))


@router.get("/memory/{workspace_id}/suggestions")
def get_suggestions(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Facts suggested from the user's messages. They are not used in answers until the user accepts them."""
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    return _chat_titles(db, workspace_id, memory_service.get_suggestions(scope))


@router.get("/memory/{workspace_id}/export")
def export_memories(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """All memories and suggestions of the workspace as a JSON file."""
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    data = memory_service.export(memory_scope(ws, current_user.id))
    data["memories"] += _global(current_user)
    data["earlier"] = memory_service.get_earlier(_both(ws, current_user))
    data["workspace_id"] = workspace_id
    _chat_titles(db, workspace_id, data["memories"])
    _chat_titles(db, workspace_id, data["suggestions"])
    data["workspace_name"] = ws.name
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="starkllm-memory-{workspace_id}-{day}.json"'},
    )


@router.post("/memory/{workspace_id}")
def add_memory(
    workspace_id: int,
    req: AddMemoryRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """A memory the user writes in the panel, or saves with "Remember this" on a message."""
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    scope = memory_scope(ws, current_user.id)
    from_role = req.from_role
    if req.chat_id is not None:
        chat = db.query(models.Chat).filter(models.Chat.id == req.chat_id, models.Chat.workspace_id == workspace_id,
                                          chat_owned(ws, current_user.id)).first()   # chats are private
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")
        if temporary_chat.is_temporary(chat):   # nothing of a temporary chat becomes memory
            raise HTTPException(status_code=409, detail="A temporary chat is not remembered")
        if req.message_id is not None:
            msg = db.query(models.Message).filter(models.Message.id == req.message_id,
                                                  models.Message.chat_id == chat.id).first()
            if not msg:
                raise HTTPException(status_code=404, detail="Message not found")
            from_role = msg.role if msg.role in ("user", "assistant") else None
    elif req.message_id is not None:
        raise HTTPException(status_code=400, detail="A message needs its chat")
    try:
        entry = memory_service.add_memory(scope, req.content, chat_id=req.chat_id, message_id=req.message_id,
                                          from_role=from_role if req.chat_id is not None else None,
                                          secret_ok=req.confirm_secret)
    except MemoryRejected as e:
        _rejected(e)
    return _chat_titles(db, workspace_id, [entry])[0]


@router.patch("/memory/{workspace_id}/{memory_id}")
def update_memory(
    workspace_id: int,
    memory_id: str,
    req: UpdateMemoryRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Edit the text of a memory, or pin / unpin it."""
    scope = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    if req.content is None and req.pinned is None:
        raise HTTPException(status_code=400, detail="Nothing to change")
    try:
        entry = memory_service.update_memory(scope, memory_id, content=req.content, pinned=req.pinned,
                                             secret_ok=req.confirm_secret)
    except MemoryRejected as e:
        _rejected(e)
    if entry is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return _chat_titles(db, workspace_id, [entry])[0]


@router.post("/memory/{workspace_id}/{memory_id}/accept")
def accept_suggestion(
    workspace_id: int,
    memory_id: str,
    req: Optional[AcceptSuggestionRequest] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The user accepts a suggestion (possibly changed): it becomes memory."""
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    try:
        entry = memory_service.accept_suggestion(scope, memory_id, content=req.content if req else None,
                                                 secret_ok=bool(req and req.confirm_secret))
    except MemoryRejected as e:
        _rejected(e)
    if entry is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")
    return _chat_titles(db, workspace_id, [entry])[0]


@router.get("/memory/{workspace_id}/earlier")
def get_earlier(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Facts a newer one replaced: kept, never used in answers, can be restored or deleted."""
    scopes = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    return _global(current_user, _chat_titles(db, workspace_id, memory_service.get_earlier(scopes)))


class ReplaceRequest(BaseModel):
    old_id: str
    content: Optional[str] = Field(None, max_length=20000)
    confirm_secret: bool = False


class ScopeRequest(BaseModel):
    scope: Literal["workspace", "global"]


def _done(db, workspace_id, entry):
    if entry is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return _chat_titles(db, workspace_id, [entry])[0]


@router.post("/memory/{workspace_id}/{memory_id}/replace")
def replace_memory(
    workspace_id: int,
    memory_id: str,
    req: ReplaceRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """"Replace the old one?" answered with Replace: the suggestion becomes memory, the old fact moves to "Earlier"."""
    scopes = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    try:
        return _done(db, workspace_id, memory_service.replace_memory(scopes, memory_id, req.old_id, content=req.content,
                                                                    secret_ok=req.confirm_secret))
    except MemoryRejected as e:
        _rejected(e)


@router.post("/memory/{workspace_id}/{memory_id}/restore")
def restore_memory(workspace_id: int, memory_id: str, db: Session = Depends(get_db),
                   current_user: models.User = Depends(get_current_user)):
    """An earlier fact is in use again."""
    scopes = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    return _done(db, workspace_id, memory_service.restore_memory(scopes, memory_id))


@router.post("/memory/{workspace_id}/{memory_id}/still-true")
def still_true(workspace_id: int, memory_id: str, db: Session = Depends(get_db),
               current_user: models.User = Depends(get_current_user)):
    """"Still true? Yes": the 180 days start again."""
    scopes = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    return _done(db, workspace_id, memory_service.confirm_still_true(scopes, memory_id))


@router.put("/memory/{workspace_id}/{memory_id}/scope")
def set_scope(workspace_id: int, memory_id: str, req: ScopeRequest, db: Session = Depends(get_db),
              current_user: models.User = Depends(get_current_user)):
    """This workspace (default) or all of the account's workspaces; at most MAX_GLOBAL facts for all."""
    scope, gscope = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    try:
        entry = memory_service.move_scope(scope, gscope, memory_id, req.scope == "global")
    except MemoryRejected as e:
        _rejected(e)
    if entry is not None and entry["scope"] == "global":
        _global(current_user, [entry])
    return _done(db, workspace_id, entry)


@router.post("/memory/{workspace_id}/{memory_id}/never")
def never_suggest(workspace_id: int, memory_id: str, db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    """"Never suggest this kind": suggestions like this one stop."""
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    if not memory_service.never_suggest(scope, memory_id):
        raise HTTPException(status_code=404, detail="Suggestion not found")
    return {"status": "blocked"}


@router.get("/memory/{workspace_id}/blocked")
def get_blocked(workspace_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    return {"count": len(memory_service.get_blocked(scope))}


@router.delete("/memory/{workspace_id}/blocked")
def clear_blocked(workspace_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Suggestions of every kind may come again."""
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    return {"cleared": memory_service.clear_blocked(scope)}


@router.post("/memory/{workspace_id}/card/{chat_id}")
def end_of_chat_card(workspace_id: int, chat_id: int, db: Session = Depends(get_db),
                     current_user: models.User = Depends(get_current_user)):
    """The small card "StarkLLM noticed N things you could keep" for a chat the user left or paused: the pending
    suggestions made from it, each with the memory it is close to. Empty when "Use memory" is off, when there is nothing,
    and after the card of this chat was shown once."""
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    chat = db.query(models.Chat).filter(models.Chat.id == chat_id, models.Chat.workspace_id == workspace_id,
                                        chat_owned(ws, current_user.id)).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return memory_card.build(db, db.get(models.User, current_user.id), workspace_id, _both(ws, current_user), chat_id)


@router.delete("/memory/{workspace_id}/{memory_id}")
def delete_memory(
    workspace_id: int,
    memory_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Delete a memory, or dismiss a suggestion."""
    scope = _both(get_workspace_or_404(db, workspace_id, current_user.id), current_user)
    if not memory_service.delete_memory(scope, memory_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"status": "deleted"}


@router.delete("/memory/{workspace_id}")
def clear_memories(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Delete every memory and suggestion of a workspace."""
    scope = memory_scope(get_workspace_or_404(db, workspace_id, current_user.id), current_user.id)
    memory_service.clear_memories(scope)
    return {"status": "cleared"}


# ------------------------------------------------------------------------------------------------ the switches
class MemorySettingsRequest(BaseModel):
    memory: Optional[bool] = None       # "Use memory": the saved memories go with the questions
    recall: Optional[bool] = None       # "Look into earlier chats"
    hint_shown: Optional[bool] = None   # the offer to turn it on was answered


def _settings(db, ws, user):
    from app.services import chat_recall
    return {**chat_recall.settings_for(user, ws.id), "indexed": chat_recall.count(user.id, ws.id)}


@router.get("/memory/{workspace_id}/settings")
def get_memory_settings(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The memory switches of the workspace for this account, and how many pieces of earlier chats are indexed."""
    return _settings(db, get_workspace_or_404(db, workspace_id, current_user.id), current_user)


@router.put("/memory/{workspace_id}/settings")
def save_memory_settings(
    workspace_id: int,
    req: MemorySettingsRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Turns "Use memory" or "Look into earlier chats" on or off for this workspace. Off works from the next question;
    turning the look into earlier chats on starts indexing them in the background."""
    from app.services import chat_recall
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    user = db.get(models.User, current_user.id)
    before = chat_recall.settings_for(user, ws.id)
    after = chat_recall.save(db, user, ws.id, req.model_dump())
    if after["recall"] and not before["recall"]:
        chat_recall.start_sync(current_user.id, ws.id)
    return _settings(db, ws, user)


@router.delete("/memory/{workspace_id}/settings/recall-index")
def delete_recall_index(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Deletes what was indexed of this account's earlier chats in the workspace (the chats themselves stay). Only with
    the look into earlier chats off: otherwise the next answer would index them again."""
    from app.services import chat_recall
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    if chat_recall.settings_for(db.get(models.User, current_user.id), ws.id)["recall"]:
        raise HTTPException(status_code=409, detail="Turn off \"Look into earlier chats\" first")
    chat_recall.clear(ws.id, current_user.id)
    return {"status": "deleted"}
