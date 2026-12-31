"""The routes of chat sessions and their messages: list, open, make, rename, pin, delete and cut a chat, its summary,
and a message's feedback and text. Moved from api/chat.py unchanged (split plan for 2.11, step 1); served under /chat."""
import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.deps import get_chat_or_404, get_message_or_404, get_workspace_or_404
from app.core import netguard
from app.core.config import settings
from app.core.protection import protection
from app.db import models
from app.db.session import get_db
from app.services import answer_reports, answer_runs, chat_rewind, household, label_search, replaced_notice, temporary_chat, trash
from app.services.llm_service import llm_service
from app.services.memory_service import memory_service

router = APIRouter()
logger = logging.getLogger("app.api.chat")


class TruncateRequest(BaseModel):
    chat_id: int
    # the first message that goes (the page knows its id), or how many stay: the page shows lines that are no messages
    # of the chat (a greeting, an upload), so its count was wrong (S03: the question was stored twice)
    from_message_id: Optional[int] = None
    keep_count: Optional[int] = Field(None, ge=0)


class RenameChatRequest(BaseModel):
    title: str


class PinChatRequest(BaseModel):
    is_pinned: bool



class ChatSummarizeRequest(BaseModel):
    model: Optional[str] = None


@router.post("/session/{chat_id}/summarize")
async def summarize_chat(
    chat_id: int,
    req: ChatSummarizeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Generate a concise on-demand summary of a chat session using the LLM."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(
            models.Chat.id == chat_id,
            household.chat_visible(current_user.id),
        )
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    history = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id)
        .order_by(models.Message.created_at.asc())
        .all()
    )
    if not history:
        return {"summary": "This chat has no messages to summarize."}

    # Build a compact transcript (skip empty content)
    lines = []
    for msg in history:
        content = replaced_notice.strip(msg.content or "").strip()
        if content:
            role_label = "User" if msg.role == "user" else "Assistant"
            # Truncate very long messages to keep context manageable
            lines.append(f"{role_label}: {content[:800]}")

    transcript = "\n".join(lines)

    summarize_messages = [
        {
            "role": "system",
            "content": (
                "You are a summarization assistant. "
                "When given a conversation transcript, produce a concise summary "
                "of 3–6 bullet points covering the main topics, decisions, and outcomes. "
                "Be factual. Do not add opinions or filler."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Please summarize the following conversation:\n\n{transcript}"
            ),
        },
    ]

    model_name = req.model if req.model else settings.DEFAULT_TEXT_MODEL
    try:
        result = await asyncio.to_thread(
            llm_service.generate_chat,
            model_name,
            summarize_messages,
            False,
            {}, allow_cloud=bool(req.model),   # the chat's own model; without one only a model on this PC
        )
        summary = result.get("message", {}).get("content", "").strip()
    except Exception as e:
        logger.error(f"Summarize chat error: {e}")
        raise HTTPException(status_code=500, detail=f"LLM summarization failed: {str(e)}")

    if not summary:
        raise HTTPException(status_code=500, detail="LLM returned an empty summary.")

    return {"summary": summary, "chat_id": chat_id, "title": chat_obj.title}


@router.post("/summarize/{workspace_id}")
async def trigger_summarization(
    workspace_id: int,
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        ws = get_workspace_or_404(db, workspace_id, current_user.id)
        chat_obj = (
            db.query(models.Chat)
            .filter(
                models.Chat.id == chat_id,
                models.Chat.workspace_id == workspace_id, household.chat_owned(ws, current_user.id),
            )
            .first()
        )
        if not chat_obj:
            raise HTTPException(status_code=404, detail="Chat not found")

        history = (
            db.query(models.Message)
            .filter(models.Message.chat_id == chat_obj.id)
            .order_by(models.Message.created_at.asc())
            .all()
        )
        if not history or temporary_chat.is_temporary(chat_obj):   # nothing of a temporary chat becomes memory
            return {"status": "No history to summarize"}

        # suggestions only (from the user's own messages): nothing becomes memory before the user accepts it
        added = memory_service.suggest_from_conversation([(m.role, replaced_notice.strip(m.content)) for m in history],
                                                     household.memory_scope(ws, current_user.id), chat_obj.id,
                                                     owner=(current_user.id, ws.id if ws else 0))
        return {"status": "Memory suggestions updated", "suggestions": added}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("trigger_summarization error", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{workspace_id}")
def list_chats(
    workspace_id: int,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return all chat sessions for a workspace, newest first. Optionally search by title or message content."""
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    own = and_(household.chat_owned(ws, current_user.id), temporary_chat.listed())   # private chats; a temporary one in no list

    query = db.query(models.Chat).filter(models.Chat.workspace_id == workspace_id, own)

    if q:
        search_pattern = f"%{q}%"
        
        if protection.enabled:
            # Message text is stored protected: SQL cannot search it, so it is read (decrypted) and searched here.
            needle = q.lower()
            matched_chat_ids = {
                chat_id for chat_id, content in
                db.query(models.Message.chat_id, models.Message.content)
                .join(models.Chat, models.Message.chat_id == models.Chat.id)
                .filter(models.Chat.workspace_id == workspace_id, own)
                if needle in (content or "").lower()
            }
            ordered = (db.query(models.Chat.id, models.Chat.title)
                       .filter(models.Chat.workspace_id == workspace_id, own)
                       .order_by(models.Chat.is_pinned.desc(), models.Chat.created_at.desc()))
            hit_ids = [i for i, title in ordered if i in matched_chat_ids or label_search.contains(title, q)]   # titles are protected too
            found = label_search.load_in_order(db.query(models.Chat), models.Chat, hit_ids)
            chats_with_match = [
                type("Hit", (), {"Chat": c, "content_match": c.id in matched_chat_ids}) for c in found
            ]
        else:
            # Subquery to check if there is a matching message
            content_match_exists = select(1).where(
                and_(
                    models.Message.chat_id == models.Chat.id,
                    models.Message.content.ilike(search_pattern)
                )
            ).exists()

            chats_with_match = (
                db.query(models.Chat, content_match_exists.label("content_match"))
                .filter(models.Chat.workspace_id == workspace_id, own)
                .filter(
                    or_(
                        models.Chat.title.ilike(search_pattern),
                        content_match_exists
                    )
                )
                .order_by(models.Chat.is_pinned.desc(), models.Chat.created_at.desc())
                .all()
            )
        
        return [
            {
                "id": c.Chat.id,
                "title": c.Chat.title or "Untitled Chat",
                "created_at": c.Chat.created_at,
                "is_pinned": bool(c.Chat.is_pinned),
                "folder_id": c.Chat.folder_id,
                "content_match": bool(c.content_match)
            }
            for c in chats_with_match
        ]

    chats = query.order_by(models.Chat.is_pinned.desc(), models.Chat.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "title": c.title or "Untitled Chat",
            "created_at": c.created_at,
            "is_pinned": bool(c.is_pinned),
            "folder_id": c.folder_id,
            "content_match": False
        }
        for c in chats
    ]


@router.get("/session/{chat_id}")
def get_session(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return messages for a specific chat (ownership enforced via workspace)."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(
            models.Chat.id == chat_id,
            household.chat_visible(current_user.id),
        )
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    messages = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id)
        .order_by(models.Message.created_at.asc())
        .all()
    )
    writing = {r.question_id for r in answer_runs.of_chat(chat_obj.id) if not r.done and not r.compare}
    return {
        "chat_id": chat_obj.id,
        "title": chat_obj.title or "Untitled Chat",
        "messages": [{"role": m.role, "content": m.content, "timestamp": m.created_at.isoformat(), "id": m.id, "feedback": m.feedback,
                      "sources": json.loads(m.sources) if m.sources else None, "question_id": m.question_id,
                      "report": answer_reports.of(m),   # "Report this answer" (services/answer_reports.py)
                      # an answer being written now is not an incomplete one (messages.status)
                      "status": "generating" if m.status == answer_runs.INCOMPLETE and m.question_id in writing else m.status}
                     for m in messages],
    }


@router.post("/sessions/{workspace_id}")
def create_chat(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Create a new empty chat session in the given workspace."""
    get_workspace_or_404(db, workspace_id, current_user.id)
    chat_obj = models.Chat(workspace_id=workspace_id, user_id=current_user.id, title="New Chat")
    db.add(chat_obj)
    db.commit()
    db.refresh(chat_obj)
    return {"id": chat_obj.id, "title": chat_obj.title, "created_at": chat_obj.created_at}


@router.delete("/session/{chat_id}")
def delete_chat(
    chat_id: int,
    forever: bool = False,
    forget_memories: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Put a chat into the trash; with forever=true delete it and all its messages for good (not from a phone);
    forget_memories: with what the user saved to the memory from it."""
    chat_obj = get_chat_or_404(db, chat_id, current_user.id)
    if temporary_chat.is_temporary(chat_obj):   # never into the trash: gone for good
        return {"status": "deleted", "in_trash": False, "removed": temporary_chat.wipe(db, [chat_obj])}
    for_good = forever and not netguard.is_phone_request()
    if for_good:
        try:
            trash.delete_chat_for_good(db, chat_obj.workspace, chat_obj, forget_memories)
        except trash.TrashProblem as e:
            raise HTTPException(status_code=e.status, detail=e.detail)
    else:
        trash.move_chat(db, chat_obj)
    return {"status": "deleted", "in_trash": not for_good}


@router.patch("/session/{chat_id}")
def rename_chat(
    chat_id: int,
    req: RenameChatRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Rename a chat session (ownership enforced)."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(
            models.Chat.id == chat_id,
            household.chat_visible(current_user.id),
        )
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    if not req.title.strip():
        raise HTTPException(status_code=400, detail="Title cannot be empty")

    chat_obj.title = req.title.strip()
    db.commit()
    return {"status": "success", "title": chat_obj.title}


@router.patch("/session/{chat_id}/pin")
def pin_chat(
    chat_id: int,
    req: PinChatRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Toggle the pinned state of a chat session."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(
            models.Chat.id == chat_id,
            household.chat_visible(current_user.id),
        )
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    chat_obj.is_pinned = 1 if req.is_pinned else 0
    db.commit()
    return {"status": "success", "is_pinned": bool(chat_obj.is_pinned)}


@router.post("/truncate")
def truncate_chat(
    req: TruncateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Retains the first `keep_count` messages and deletes the rest."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(
            models.Chat.id == req.chat_id,
            household.chat_visible(current_user.id),
        )
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    messages = (
        db.query(models.Message)
        .filter(models.Message.chat_id == req.chat_id)
        .order_by(models.Message.created_at.asc(), models.Message.id.asc())
        .all()
    )

    if req.from_message_id is not None:
        keep = next((i for i, m in enumerate(messages) if m.id == req.from_message_id), len(messages))
    elif req.keep_count is not None:
        keep = req.keep_count
    else:
        raise HTTPException(status_code=422, detail="from_message_id or keep_count is needed")
    chat_rewind.delete_after(db, chat_obj, messages[keep:])   # with their pins (services/chat_rewind.py)

    return {"status": "success", "kept": keep, "deleted": max(0, len(messages) - keep)}

# Memory CRUD routes moved to memory_router.py


# --- Message Feedback (Reactions) ---

class DirectMessageCreate(BaseModel):
    chat_id: int
    content: str
    role: Optional[str] = "user"


@router.post("/message")
def create_direct_message(
    req: DirectMessageCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    chat_obj = get_chat_or_404(db, req.chat_id, current_user.id)
    msg = models.Message(
        chat_id=chat_obj.id,
        role=req.role or "user",
        content=req.content,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return {
        "id": msg.id,
        "chat_id": msg.chat_id,
        "role": msg.role,
        "content": msg.content,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
        "feedback": msg.feedback,
    }


@router.get("/messages/{chat_id}")
def get_chat_messages(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    chat_obj = get_chat_or_404(db, chat_id, current_user.id)
    messages = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_obj.id)
        .order_by(models.Message.created_at.asc())
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "created_at": m.created_at.isoformat() if m.created_at else None,
            "feedback": m.feedback,
            "report": answer_reports.of(m),
        }
        for m in messages
    ]


class MessageFeedbackRequest(BaseModel):
    feedback: Optional[str] = None  # 'positive', 'negative', or None to clear


@router.patch("/message/{message_id}/feedback")
@router.post("/message/{message_id}/feedback", include_in_schema=False)
@router.patch("/messages/{message_id}/feedback", include_in_schema=False)
@router.post("/messages/{message_id}/feedback", include_in_schema=False)
def set_message_feedback(
    message_id: int,
    req: MessageFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Set or clear feedback (thumbs up/down) for a message (ownership enforced)."""
    msg = get_message_or_404(db, message_id, current_user.id)
    if req.feedback not in (None, "positive", "negative"):
        raise HTTPException(status_code=400, detail="feedback must be 'positive', 'negative', or null")
    msg.feedback = req.feedback
    db.commit()
    return {"message_id": message_id, "feedback": msg.feedback}


# --- Message Edit ---

class MessageEditRequest(BaseModel):
    content: str


@router.patch("/message/{message_id}/content")
@router.put("/message/{message_id}/content", include_in_schema=False)
@router.post("/message/{message_id}/content", include_in_schema=False)
@router.patch("/messages/{message_id}/content", include_in_schema=False)
@router.put("/messages/{message_id}/content", include_in_schema=False)
@router.post("/messages/{message_id}/content", include_in_schema=False)
@router.patch("/message/{message_id}/edit", include_in_schema=False)
@router.post("/message/{message_id}/edit", include_in_schema=False)
@router.patch("/messages/{message_id}/edit", include_in_schema=False)
@router.post("/messages/{message_id}/edit", include_in_schema=False)
def edit_message_content(
    message_id: int,
    req: MessageEditRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Edit the text content of a user message (ownership enforced)."""
    msg = get_message_or_404(db, message_id, current_user.id)
    if not req.content.strip():
        raise HTTPException(status_code=400, detail="Content cannot be empty")
    msg.content = req.content.strip()
    db.commit()
    return {"message_id": message_id, "content": msg.content}
