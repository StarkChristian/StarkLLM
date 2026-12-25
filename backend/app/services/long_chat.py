"""When a chat is "long", and the chat a new chat continues (roadmap: Lucy suggests a new chat with a summary).

A chat is long when it has a summary (services/chat_compaction.py) and, at its last answer, older messages no longer
fit in what the AI reads word for word (context_budget "dropped"): from then on the AI knows the start of the chat only
through the summary. The chat window then offers, once, to start a new chat that begins with that summary
(api/chat_context.py new_chat_from_summary). Nothing is sent anywhere and no message is deleted.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def is_long(state: dict) -> bool:
    """state: chat_compaction.state() without these keys. True when the AI reads the older part only as the summary."""
    state = state or {}
    return bool((state.get("summary") or "").strip()) and (state.get("left_out") or 0) > 0


def continued_from(db, chat) -> Optional[dict]:
    """{id, title} of the chat this chat was started from, when the same account can still open it (not deleted)."""
    source = getattr(chat, "continued_from", None)
    if not source or not chat.user_id:
        return None
    from app.db import models
    from app.services.household import chat_visible
    try:
        old = (db.query(models.Chat).join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
               .filter(models.Chat.id == source, models.Chat.trashed_at.is_(None), chat_visible(chat.user_id)).first())
    except Exception as e:   # the link is a help, never a reason for the chat window to fail
        logger.warning(f"source of chat {chat.id} not read: {e}")
        return None
    return {"id": old.id, "title": old.title or ""} if old else None
