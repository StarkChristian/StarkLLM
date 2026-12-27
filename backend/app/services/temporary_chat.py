"""A temporary chat (2.10): a chat that is kept only while it is open.

The user turns it on for a new, still empty chat. Its question and answers go through the same steps as every other
chat, so they live in the database while the chat is open, and nowhere else:
* no list, search, dashboard count or "Look into earlier chats" sees it (listed());
* nothing of it becomes a memory or a memory suggestion, and it does not read the memory either (a fresh start);
* the local trace for testers is not written for it;
* it never goes into the trash: closing or deleting it removes the chat, its messages and its side questions for good,
  with SQLite's secure_delete on, so the freed pages are overwritten (wipe());
* a temporary chat that is still there when the engine starts (the app was closed hard) is removed then
  (wipe_leftovers()).

STARKLLM_TEMPORARY_CHAT=off turns the feature off: no new temporary chat can be made (the eval and old behaviour).
"""
import logging
import os

from sqlalchemy import or_, text

from app.db import models

logger = logging.getLogger(__name__)


def enabled() -> bool:
    return os.environ.get("STARKLLM_TEMPORARY_CHAT", "on").strip().lower() != "off"


def is_temporary(chat) -> bool:
    return bool(chat is not None and getattr(chat, "temporary", None))


def listed():
    """Clause on Chat: a chat that lists, search, counts and earlier chats may see (not a temporary one)."""
    return or_(models.Chat.temporary.is_(None), models.Chat.temporary == 0)


def begin(ct) -> None:
    """The chat of an answer is known (api/chat.py, _gather_chat): a temporary one writes no trace."""
    ct.temporary = is_temporary(getattr(ct, "chat_obj", None))
    if ct.temporary:
        ct.trace = None


def can_change(db, chat) -> bool:
    """Only an empty chat is switched: a chat with messages stays what it was when it began."""
    return db.query(models.Message.id).filter(models.Message.chat_id == chat.id).first() is None


def _secure_delete(db) -> None:
    try:
        db.execute(text("PRAGMA secure_delete = ON"))
    except Exception as e:  # not SQLite: nothing to switch
        logger.debug("secure_delete not set: %s", type(e).__name__)


def wipe(db, chats) -> int:
    """Removes these temporary chats for good: their running answers end unsaved, their messages, side questions and
    the chats themselves are deleted. Returns how many chats went. A chat that is not temporary is left alone."""
    from app.services import answer_runs, chat_recall
    ids = [c.id for c in chats if is_temporary(c)]
    if not ids:
        return 0
    for chat_id in ids:
        answer_runs.discard(chat_id)
    _secure_delete(db)
    db.query(models.SideQuestion).filter(models.SideQuestion.chat_id.in_(ids)).delete(synchronize_session=False)
    db.query(models.Message).filter(models.Message.chat_id.in_(ids)).delete(synchronize_session=False)
    db.query(models.Chat).filter(models.Chat.id.in_(ids)).delete(synchronize_session=False)
    db.commit()
    for chat_id in ids:
        try:  # never indexed nor suggested from; this only makes sure
            chat_recall.forget_chat(chat_id)
        except Exception as e:
            logger.debug("earlier chats not changed: %s", type(e).__name__)
    logger.info("Temporary chat(s) removed: %d", len(ids))
    return len(ids)


def wipe_leftovers(db) -> int:
    """At the start of the engine: temporary chats an earlier run left (the app was closed hard), also from the trash."""
    from app.db.models import WITH_TRASH
    rows = (db.query(models.Chat).filter(models.Chat.temporary == 1)
            .execution_options(**WITH_TRASH).all())
    return wipe(db, rows)


def scrub_copy(con) -> int:
    """A copy of the database (a backup, the .zip of the data folder) keeps no temporary chat: they are deleted in the
    copy, with secure_delete, so their pages are overwritten. con: a sqlite3 connection to the copy. Another database
    (a search index) has no such table and is left as it is. Returns how many chats were taken out."""
    import sqlite3
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "chats" not in tables or "temporary" not in {r[1] for r in con.execute("PRAGMA table_info(chats)")}:
            return 0
        ids = [r[0] for r in con.execute("SELECT id FROM chats WHERE temporary = 1")]
    except sqlite3.DatabaseError:
        return 0                                    # not a database SQLite reads as such (an encrypted index file)
    if not ids:
        return 0
    marks = ",".join("?" * len(ids))
    con.execute("PRAGMA secure_delete = ON")
    for table in ("side_questions", "messages"):
        if table in tables:
            con.execute(f"DELETE FROM {table} WHERE chat_id IN ({marks})", ids)
    con.execute(f"DELETE FROM chats WHERE id IN ({marks})", ids)
    con.commit()
    return len(ids)
