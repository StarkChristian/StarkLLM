"""Go back in a chat ("Rewind to here") and start a new chat from a point of it ("New chat from here").

Rewind: the messages after the chosen point leave the chat, but nothing is lost. They move into a chat of their own that
is put straight into the trash (services/trash.py): the user can bring it back from there as a chat, delete it for good,
or press "Undo" while the chat has not gone on since. Nothing is ever deleted from the trash by itself.

What belongs to the removed turns goes with them, and comes back with "Undo":
- the side questions asked from the first removed message on (side_questions),
- the pins of the removed messages (Chat.pins),
- what the memory learned from them: suggestions made from that time on, and saved facts that name a removed message.
A running summary that covers a removed message is no longer used (chat_compaction._summary_valid), and is used again
after "Undo". "Look into earlier chats" never finds the removed messages (a chat in the trash is not searched).

The plain cut of "Edit" and "Regenerate" (api/chat.py, truncate) deletes the later messages; delete_after() also drops
their pins, so a pin never points at a message that is gone (or at a new one that got its number).

Fork: a new chat in the same workspace with copies of the messages up to the chosen one, with their sources, the pins
among them and the running summary if it covers only copied messages. Documents are the workspace's, so the copies
name the same files. The original chat stays as it is.

STARKLLM_CHAT_REWIND=0 turns both off (the endpoints answer 404).
"""
import json
import logging
import os
from datetime import datetime, timezone

from app.db import models
from app.db.models import WITH_TRASH

logger = logging.getLogger(__name__)


class RewindProblem(Exception):
    """code: 'gone' (the removed part or its chat is no longer there) or 'chat_changed' (the chat went on since)."""

    def __init__(self, code: str, status: int):
        super().__init__(code)
        self.code, self.status = code, status


def enabled() -> bool:
    return os.environ.get("STARKLLM_CHAT_REWIND", "1").strip().lower() not in ("0", "false", "off", "no")


def ordered(db, chat_id: int) -> list:
    return (db.query(models.Message).filter(models.Message.chat_id == chat_id)
            .order_by(models.Message.created_at.asc(), models.Message.id.asc()).all())


def keep_count(messages: list, from_message_id=None, keep=None) -> int:
    """How many of the ordered messages stay: those before from_message_id (all when it is not there), else keep."""
    if from_message_id is not None:
        return next((i for i, m in enumerate(messages) if m.id == from_message_id), len(messages))
    return max(0, min(int(keep or 0), len(messages)))


# ------------------------------------------------------------------------------------------------ pins

def _read_pins(chat) -> dict:
    from app.services import chat_pins
    return chat_pins.read(chat)


def _write_pins(chat, pins: dict) -> None:
    chat.pins = json.dumps(pins) if (pins["messages"] or pins["documents"]) else None


def _take_pins(chat, ids: set) -> list:
    """Drop the pins of these messages from the chat; returns them."""
    pins = _read_pins(chat)
    taken = [m for m in pins["messages"] if m in ids]
    if taken:
        pins["messages"] = [m for m in pins["messages"] if m not in ids]
        _write_pins(chat, pins)
    return taken


def _add_pins(chat, message_ids: list) -> None:
    from app.services import chat_pins
    if not message_ids:
        return
    pins = _read_pins(chat)
    pins["messages"] = (pins["messages"] + [m for m in message_ids if m not in pins["messages"]])[:chat_pins.MAX_MESSAGES]
    _write_pins(chat, pins)


# ------------------------------------------------------------------------------------------------ the memory

def _iso(when) -> str:
    """A message's time as the memory writes its times (memory_service._now); a message without one: only now on."""
    return (when or datetime.utcnow()).replace(tzinfo=timezone.utc).isoformat(timespec="seconds")


def _move_memories(ws, owner_id: int, from_chat: int, to_chat: int, message_ids: set, since=None) -> int:
    """What the memory learned from the moved turns follows them: suggestions made from `since` on (all of them when
    since is None), and saved facts that name a moved message. Never raises (the memory may be locked or busy; then it
    stays where it was)."""
    from app.services import household
    from app.services.memory_service import memory_service
    try:
        coll = memory_service.memory_collection
        scope = household.memory_scope(ws, owner_id)
        found = coll.get(where={"$and": [{"workspace_id": scope}, {"chat_id": int(from_chat)}]}, include=["metadatas"]) or {}
        ids, metas = [], []
        for id_, meta in zip(found.get("ids") or [], found.get("metadatas") or []):
            meta = dict(meta or {})
            ours = meta.get("message_id") in message_ids
            later = meta.get("status") == "suggested" and (since is None or str(meta.get("created_at") or "") >= since)
            if ours or later:
                meta["chat_id"] = int(to_chat)
                ids.append(id_)
                metas.append(meta)
        if ids:
            coll.update(ids=ids, metadatas=metas)
        return len(ids)
    except Exception as e:
        logger.warning("Rewind: the memory could not follow the moved messages: %s", e)
        return 0


# ------------------------------------------------------------------------------------------------ rewind

def delete_after(db, chat, gone: list) -> None:
    """The plain cut (Edit, Regenerate): these messages are deleted, with their pins."""
    from app.services import answer_runs, chat_recall
    ids = {m.id for m in gone}
    if not ids:
        return
    answer_runs.discard(chat.id, ids)
    chat_recall.forget_messages(list(ids))     # never quoted again in another chat
    _take_pins(chat, ids)
    for msg in gone:
        db.delete(msg)
    db.commit()


def rewind(db, chat, ws, from_message_id=None, keep=None, part_title: str = "") -> dict:
    """Move the messages from the chosen one on into a chat in the trash. {"part_id", "moved", "kept"}."""
    from app.services import answer_runs, chat_recall
    messages = ordered(db, chat.id)
    kept = keep_count(messages, from_message_id, keep)
    moved = messages[kept:]
    if not moved:
        return {"part_id": None, "moved": 0, "kept": kept}
    ids = {m.id for m in moved}
    answer_runs.discard(chat.id, ids)          # an answer that is still written there ends
    since = moved[0].created_at
    title = (part_title or "").strip()[:200] or f"{chat.title or ''} (removed part)".strip()
    part = models.Chat(workspace_id=chat.workspace_id, user_id=chat.user_id, title=title,
                       trashed_at=datetime.utcnow(), rewound_from=chat.id,
                       rewound_after=messages[kept - 1].id if kept else 0)
    db.add(part)
    db.flush()
    for m in moved:
        m.chat_id = part.id
    if since is not None:
        db.query(models.SideQuestion).filter(models.SideQuestion.chat_id == chat.id,
                                             models.SideQuestion.created_at >= since) \
            .update({models.SideQuestion.chat_id: part.id}, synchronize_session=False)
    pins = _take_pins(chat, ids)
    if pins:
        _write_pins(part, {"messages": pins, "documents": []})
    db.commit()
    _move_memories(ws, chat.user_id or ws.user_id, chat.id, part.id, ids, _iso(since))
    chat_recall.forget_messages(list(ids))
    return {"part_id": part.id, "moved": len(moved), "kept": kept}


def _part_of(db, user_id: int, part_id: int):
    from app.services import household
    return (db.query(models.Chat, models.Workspace)
            .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
            .filter(models.Chat.id == part_id, models.Chat.rewound_from.isnot(None),
                    models.Chat.trashed_at.isnot(None), household.chat_visible(user_id))
            .execution_options(**WITH_TRASH).first())


def undo(db, user_id: int, part_id: int) -> dict:
    """The removed part back into its chat, while the chat has not gone on since. RewindProblem otherwise."""
    from app.services import household
    found = _part_of(db, user_id, part_id)
    if not found:
        raise RewindProblem("gone", 404)
    part, ws = found
    chat = (db.query(models.Chat).join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
            .filter(models.Chat.id == part.rewound_from, household.chat_visible(user_id)).first())
    if chat is None:
        raise RewindProblem("gone", 404)
    now = ordered(db, chat.id)
    if (now[-1].id if now else 0) != (part.rewound_after or 0):
        raise RewindProblem("chat_changed", 409)
    back = ordered(db, part.id)
    for m in back:
        m.chat_id = chat.id
    db.query(models.SideQuestion).filter(models.SideQuestion.chat_id == part.id) \
        .update({models.SideQuestion.chat_id: chat.id}, synchronize_session=False)
    _add_pins(chat, _read_pins(part)["messages"])
    back_ids, part_id, owner = {m.id for m in back}, part.id, chat.user_id or ws.user_id
    db.flush()                                  # the messages are the chat's again before the part goes
    db.delete(part)
    db.commit()
    _move_memories(ws, owner, part_id, chat.id, back_ids)
    return {"chat_id": chat.id, "restored": len(back)}


# ------------------------------------------------------------------------------------------------ fork

def fork(db, chat, upto_message_id, user_id: int, title: str = "", keep=None) -> dict:
    """A new chat with copies of the messages up to and including upto_message_id (or of the first `keep` of them, for
    a message the page knows no id of yet). {"chat_id", "title", "copied"}."""
    messages = ordered(db, chat.id)
    if upto_message_id is not None:
        end = next((i + 1 for i, m in enumerate(messages) if m.id == upto_message_id), 0)
    else:
        end = keep_count(messages, None, keep)
    if end <= 0:
        raise RewindProblem("gone", 404)
    copied, rest = messages[:end], messages[end:]
    name = (title or "").strip()[:200] or f"{chat.title or ''} (copy)".strip()
    new = models.Chat(workspace_id=chat.workspace_id, folder_id=chat.folder_id, user_id=user_id, title=name)
    db.add(new)
    db.flush()
    ids = {}
    for m in copied:
        c = models.Message(chat_id=new.id, role=m.role, content=m.content, sources=m.sources, status=m.status,
                           created_at=m.created_at)
        db.add(c)
        db.flush()
        ids[m.id] = c
    for old, c in ids.items():
        q = next((m.question_id for m in copied if m.id == old), None)
        c.question_id = ids[q].id if q in ids else None
    until = rest[0].created_at if rest else None
    sides = db.query(models.SideQuestion).filter(models.SideQuestion.chat_id == chat.id)
    if until is not None:
        sides = sides.filter(models.SideQuestion.created_at < until)
    for s in sides.all():
        db.add(models.SideQuestion(chat_id=new.id, selection=s.selection, source=s.source, question=s.question,
                                   answer=s.answer, created_at=s.created_at))
    pins = _read_pins(chat)
    _write_pins(new, {"messages": [ids[m].id for m in pins["messages"] if m in ids], "documents": pins["documents"]})
    upto = chat.summary_upto
    if (chat.summary or "").strip() and upto is not None and (upto == 0 or upto in ids):
        new.summary, new.summary_at, new.summary_auto = chat.summary, chat.summary_at, chat.summary_auto
        new.summary_upto = ids[upto].id if upto else 0
    db.commit()
    return {"chat_id": new.id, "title": new.title, "copied": len(copied)}
