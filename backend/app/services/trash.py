"""The trash: what the user deletes can be brought back, or deleted for good.

Deleting a chat or a document marks its row (chats.trashed_at, documents.trashed_at). From then on no query of the
engine sees it (db/models.py, WITH_TRASH): it is in no list, search, answer, deadline, export or phone. Everything the
user decided about it (title, case, reminders, done marks) stays with the row and is there again after "Restore".

A document's passages leave the search index at once, so no search path can find them. They are kept beside the file
(<file>.trash.json, written through the vault: encrypted while protection is on, in the backup like the file), so
restoring does not read and embed the document again. A chat's memory suggestions are hidden with it.

"For good" removes the same things deleting removed before there was a trash: the file, its summaries, its passages, the
messages and the decisions. Only the user does that, nothing is ever deleted from the trash by itself. What the user
saved to the memory from a chat is theirs: the app asks then whether it is kept (forget_memories).

An older version knows no trash and shows these rows again. So nothing is lost there, a document waits in the status of
one that was being read: the older version reads it again by itself. settle() sorts that out after the next update.
"""
import base64
import json
import logging
import os
import threading
from datetime import datetime, timedelta

import numpy as np

from app.core import text_cache
from app.core.config import settings
from app.core.index_retry import IndexBusy, IndexDamaged, answer, is_locked, retry_locked
from app.core.protection import ProtectionLocked, protection
from app.db import models
from app.db.models import WITH_TRASH, DocStatus

logger = logging.getLogger(__name__)

WAITS = DocStatus.EMBEDDING     # a document's status in the trash (see above)
KEPT = ".trash.json"
TRY_AGAIN_S = 600
_LOCK = threading.RLock()       # one change of the trash at a time: a restore and a deletion can meet


class TrashProblem(RuntimeError):
    """It could not be done and the entry is still there. detail: a code and a text for the app."""

    def __init__(self, detail: dict, status: int = 503):
        super().__init__(detail.get("message") or detail.get("code"))
        self.detail, self.status = detail, status


def _gone() -> TrashProblem:
    return TrashProblem({"code": "not_in_trash", "message": "This is no longer in the trash."}, 404)


# ------------------------------------------------------------------------------------------------------ the files

def kept_path(filepath: str) -> str:
    return filepath + KEPT


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def remove_files(filepath: str) -> None:
    """The document's file and what is kept beside it. Raises OSError when one of them is still there."""
    if not filepath:
        return
    from app.services import summaries
    summaries.remove(filepath)
    for path in (filepath, kept_path(filepath), kept_path(filepath) + ".part", summaries.summary_path(filepath)):
        _remove(path)


def _keep_passages(collection, filepath: str) -> None:
    """Write the passages of a document, as they are in the index, beside its file."""
    from app.services import vault
    from app.services.rag_service import rag_service
    got = collection.get(where={"source": filepath}, include=["embeddings", "documents", "metadatas"])
    ids = list(got.get("ids") or [])
    if not ids:
        return
    vectors = np.asarray(got["embeddings"], dtype="<f4")
    data = {"version": 1, "model": rag_service.embedding_model, "ids": ids, "documents": list(got["documents"]),
            "metadatas": list(got["metadatas"]), "dim": int(vectors.shape[1]),
            "vectors": base64.b64encode(vectors.tobytes()).decode("ascii")}
    part = kept_path(filepath) + ".part"
    vault.write_text(part, json.dumps(data, ensure_ascii=False))
    os.replace(part, kept_path(filepath))


def _put_back_passages(workspace_id: int, user_id: int, filepath: str) -> bool:
    """The kept passages into the index again. False: the document has to be read again (nothing is kept, or the index
    uses another embedding model by now)."""
    from app.services import vault
    from app.services.rag_service import rag_service
    if not filepath or not os.path.exists(kept_path(filepath)):
        return False
    try:
        data = json.loads(vault.read_text(kept_path(filepath), encoding="utf-8"))
        vectors = np.frombuffer(base64.b64decode(data["vectors"]), dtype="<f4").reshape(len(data["ids"]), int(data["dim"]))
        if data.get("model") != rag_service.embedding_model:
            return False
        collection = rag_service.get_or_create_collection(workspace_id, user_id)
        metadatas = [{**(m or {}), "source": filepath} for m in data["metadatas"]]   # a restored backup may have moved it
        retry_locked(lambda: rag_service.replace_passages(collection, {"source": filepath}, data["documents"],
                                                          vectors.tolist(), metadatas, data["ids"]))
        return True
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.warning("Trash: the kept passages could not be used, the document is read again: %s", e)
        return False


def _forget_passages(workspace_id: int, user_id: int, filepath: str) -> None:
    """Take a document's passages out of the search index; TrashProblem when that is not possible now."""
    from app.services.rag_service import rag_service
    if not filepath:
        return
    try:
        retry_locked(lambda: rag_service.get_or_create_collection(workspace_id, user_id).delete(where={"source": filepath}))
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.error("A document's text could not be removed from the search index, it was not deleted: %s", e)
        raise TrashProblem(answer(IndexBusy() if is_locked(e) else IndexDamaged()))


# ------------------------------------------------------------------------------------------------------ documents

def move_document(db, ws, doc, user_id: int) -> None:
    """Into the trash of this account. If the search index cannot be changed, nothing changes."""
    from app.services import household
    from app.services.rag_service import rag_service
    with _LOCK:
        db.refresh(doc)
        before, path = doc.status, doc.filepath
        if doc.trashed_at is not None:
            return
        try:
            if path:
                _keep_passages(rag_service.get_or_create_collection(ws.id, user_id), path)
        except ProtectionLocked:
            raise
        except Exception as e:     # without them the document is read again when it is restored
            logger.warning("Trash: the passages of document %s could not be kept: %s", doc.id, e)
        doc.trashed_at, doc.trashed_by, doc.trashed_status, doc.status = datetime.utcnow(), user_id, before, WAITS
        db.commit()
        try:
            _forget_passages(ws.id, user_id, path)
        except Exception:
            doc.trashed_at = doc.trashed_by = doc.trashed_status = None
            doc.status = before
            db.commit()
            if path:
                _remove(kept_path(path))
            raise
        if ws.shared:
            household.log(db, ws.id, user_id, "document_deleted", document_id=doc.id, detail=doc.filename)
            db.commit()


def restore_document(db, ws, doc, user_id: int) -> bool:
    """Back where it was. Returns True when the file has to be read again (the caller starts that)."""
    from app.services import household
    with _LOCK:
        db.refresh(doc)
        if doc.trashed_at is None:
            raise _gone()
        before, path = doc.trashed_status or DocStatus.INDEXED, doc.filepath
        in_index = before == DocStatus.INDEXED and _put_back_passages(ws.id, user_id, path)
        read_again = not in_index and before != DocStatus.FAILED
        doc.status = WAITS if read_again else before
        doc.trashed_at = doc.trashed_by = doc.trashed_status = None
        if ws.shared:
            household.log(db, ws.id, user_id, "document_restored", document_id=doc.id, detail=doc.filename)
        db.commit()
        if path:
            try:
                _remove(kept_path(path))
            except OSError as e:            # settle() removes it at the next start
                logger.warning("Trash: the kept passages could not be removed: %s", e)
        if in_index and doc.summary_status not in ("done", "small", "failed", None):
            from app.services import summaries
            summaries.enqueue(doc.id)       # its summaries were being written
        return read_again


def delete_document_for_good(db, ws, doc, user_id: int) -> None:
    """File, summaries, passages, the row and every decision about it. TrashProblem: something is still there, and so is
    the row (it is what would delete it); when it is the file, the document waits in the trash for the next try."""
    with _LOCK:
        _forget_passages(ws.id, ws.user_id, doc.filepath)
        try:
            remove_files(doc.filepath)
        except OSError as e:
            logger.warning("A deleted document's file is still there: %s", e)
            if doc.trashed_at is None:
                doc.trashed_at, doc.trashed_by, doc.trashed_status = datetime.utcnow(), user_id, doc.status
                doc.status = WAITS
                db.commit()
            raise TrashProblem({"code": "file_in_use", "message": "The file is open in another program, so it was not "
                                "deleted. It is in the trash. Close the file there and try again."})
        # the attachments of a saved mail stay as documents of their own (services/mail_files.py)
        db.query(models.Document).filter(models.Document.parent_id == doc.id).update(
            {models.Document.parent_id: None}, synchronize_session=False)
        db.delete(doc)
        db.commit()
    text_cache.forget_all()


# ------------------------------------------------------------------------------------------------------ chats

def chats_in_trash(chat_ids) -> set:
    """Which of these chats are in the trash."""
    ids = [i for i in chat_ids or () if i]
    if not ids:
        return set()
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        return {i for (i,) in db.query(models.Chat.id).filter(models.Chat.id.in_(ids), models.Chat.trashed_at.isnot(None))
                .execution_options(**WITH_TRASH)}
    finally:
        db.close()


def move_chat(db, chat) -> None:
    from app.services import answer_runs
    answer_runs.discard(chat.id)           # an answer being written ends; it belongs to a chat that is put away
    chat.trashed_at = datetime.utcnow()
    db.commit()


def restore_chat(db, chat) -> None:
    with _LOCK:
        if chat.folder_id and not db.query(models.ChatFolder.id).filter(
                models.ChatFolder.id == chat.folder_id, models.ChatFolder.workspace_id == chat.workspace_id).first():
            chat.folder_id = None           # its folder was deleted meanwhile
        chat.trashed_at = None
        db.commit()


def delete_chat_for_good(db, ws, chat, forget_memories: bool = False) -> None:
    """The chat, its messages and the memory suggestions from it. forget_memories: also what the user saved to the memory
    from it; when the memory cannot be changed now, nothing is deleted (TrashProblem)."""
    from app.services import answer_runs, household
    from app.services.memory_service import memory_service
    with _LOCK:
        answer_runs.discard(chat.id)
        try:
            memory_service.forget_chat(household.memory_scope(ws, chat.user_id or ws.user_id), chat.id, saved=forget_memories)
        except ProtectionLocked:
            raise
        except Exception as e:
            if forget_memories:
                logger.error("What was saved to the memory from a chat could not be removed, the chat was not deleted: %s", e)
                raise TrashProblem(answer(IndexBusy() if is_locked(e) else IndexDamaged()))
            # as before the trash: a chat can be deleted while the index cannot be changed
            logger.warning("The memory suggestions of a deleted chat could not be removed: %s", e)
        from app.services import chat_recall
        chat_recall.forget_chat(chat.id)            # "Look into earlier chats" never finds it again
        db.query(models.Message).filter(models.Message.chat_id == chat.id).delete()
        db.query(models.SideQuestion).filter(models.SideQuestion.chat_id == chat.id).delete()
        db.delete(chat)
        db.commit()


# ------------------------------------------------------------------------------------------------------ the trash

def _documents(db):
    """(document, workspace) of everything in the trash, of every account."""
    return (db.query(models.Document, models.Workspace)
            .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
            .filter(models.Document.trashed_at.isnot(None)).execution_options(**WITH_TRASH))


def _chats(db):
    return (db.query(models.Chat, models.Workspace)
            .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
            .filter(models.Chat.trashed_at.isnot(None)).execution_options(**WITH_TRASH))


def rows(db, user_id: int) -> list:
    """(kind, row, workspace) of what this account deleted, the last one first."""
    from app.services import household
    found = [("document", d, w) for d, w in _documents(db).filter(models.Document.trashed_by == user_id,
                                                                  household.ws_visible(user_id))]
    found += [("chat", c, w) for c, w in _chats(db).filter(household.chat_visible(user_id))]
    return sorted(found, key=lambda r: r[1].trashed_at, reverse=True)


def find(db, user_id: int, kind: str, item_id: int):
    """(row, workspace) of an entry of this account's trash, or None."""
    return next(((row, ws) for k, row, ws in rows(db, user_id) if k == kind and row.id == item_id), None)


def saved_memories(found: list) -> dict:
    """{chat id: how many facts the user saved to the memory from it}, for rows(); {} when the memory cannot be read now
    (then they are kept)."""
    from app.services import household
    from app.services.memory_service import memory_service
    chats = {}
    for kind, row, ws in found:
        if kind == "chat":
            chats.setdefault(household.memory_scope(ws, row.user_id or ws.user_id), set()).add(row.id)
    counts = {}
    try:
        for scope, ids in chats.items():
            for m in memory_service.get_memories(scope):
                if m["chat_id"] in ids:
                    counts[m["chat_id"]] = counts.get(m["chat_id"], 0) + 1
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.warning("Trash: the memory could not be read: %s", e)
        return {}
    return counts


def delete_for_good(db, kind: str, item_id: int, user_id: int, forget_memories: bool = False) -> None:
    """An entry of this account's trash. TrashProblem when it is not there (any more) or cannot be deleted now."""
    with _LOCK:                             # looked up inside: it may have been restored a moment ago
        found = find(db, user_id, kind, item_id)
        if not found:
            raise _gone()
        if kind == "document":
            delete_document_for_good(db, found[1], found[0], user_id)
        else:
            delete_chat_for_good(db, found[1], found[0], forget_memories)


def empty(db, user_id: int, forget_memories: bool = False) -> dict:
    """Delete for good what is in the account's trash."""
    deleted = left = 0
    todo = [(kind, row.id) for kind, row, _ws in rows(db, user_id)]
    for kind, item_id in todo:
        try:
            delete_for_good(db, kind, item_id, user_id, forget_memories)
            deleted += 1
        except ProtectionLocked:
            raise
        except Exception as e:
            db.rollback()
            left += 1
            logger.warning("An entry of the trash could not be deleted for good: %s", e)
    return {"deleted": deleted, "left": left}


# ------------------------------------------------------------------------------------------------------ at the start

def settle(db) -> dict:
    """After a start: what an older version, or a moment when the PC went off, left between trash and lists."""
    with _LOCK:
        back, cleaned, keep = _settle_documents(db)
        for chat, _ws in _chats(db).all():
            newest = db.query(models.Message.created_at).filter(models.Message.chat_id == chat.id) \
                .order_by(models.Message.created_at.desc()).first()
            if newest and newest[0] and newest[0] > chat.trashed_at + timedelta(minutes=1):   # continued in an older version
                chat.trashed_at = None
                db.commit()
                back += 1
        folder = os.path.abspath(settings.UPLOAD_DIR)
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            path = os.path.join(folder, name)
            if name.endswith((KEPT, KEPT + ".part")) and os.path.normcase(path) not in keep:
                try:
                    _remove(path)           # of a document that is no longer in the trash
                    cleaned += 1
                except OSError as e:
                    logger.warning("Trash: a left-over file could not be removed: %s", e)
        return {"back": back, "cleaned": cleaned}


def _settle_documents(db):
    from app.services.rag_service import rag_service
    back = cleaned = 0
    keep = set()
    for doc, ws in _documents(db).all():
        if doc.status != WAITS:             # an older version showed it and read it again: it is in use there
            doc.trashed_at = doc.trashed_by = doc.trashed_status = None
            db.commit()
            back += 1
            continue
        if not doc.filepath:
            continue
        keep.add(os.path.normcase(os.path.abspath(kept_path(doc.filepath))))
        try:
            collection = rag_service.get_or_create_collection(ws.id, ws.user_id)
            if collection.get(where={"source": doc.filepath}, limit=1, include=[]).get("ids"):
                collection.delete(where={"source": doc.filepath})
                cleaned += 1
        except ProtectionLocked:
            raise
        except Exception as e:
            logger.warning("Trash: the search index could not be checked: %s", e)
    return back, cleaned, keep


_stop = threading.Event()


def _run():
    from app.db.session import SessionLocal
    while not _stop.is_set():
        if protection.locked:
            _stop.wait(10)                  # names, files and the encrypted index open with the unlock in the app
            continue
        db = SessionLocal()
        try:
            settle(db)
            return
        except Exception as e:
            logger.error("The trash could not be looked after: %s", e)
        finally:
            db.close()
        _stop.wait(TRY_AGAIN_S)


def start():
    _stop.clear()
    threading.Thread(target=_run, name="trash", daemon=True).start()


def stop():
    _stop.set()
