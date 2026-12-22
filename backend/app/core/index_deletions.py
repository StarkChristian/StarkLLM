"""What still has to be deleted from the search index.

A workspace or a knowledge base folder can be deleted although its part of the index cannot be changed now (it may be
damaged). What is left is noted here first, on the disk, so no text is forgotten; it is deleted at the next start, and
before its name is used again: SQLite gives the number of a deleted workspace to the next one, which must not find the
old text. The note lies in the folder of the index and goes with it when a restore replaces it; a backup leaves it out."""
import json
import logging
import os
import threading

from app.core import chroma_clean, collection_names
from app.core.index_retry import not_there, retry_locked

logger = logging.getLogger(__name__)
FILE = ".index-deletions.json"
_lock = threading.RLock()


class NotDeletedYet(RuntimeError):
    pass


def _path(chroma_dir: str) -> str:
    return os.path.join(chroma_dir, FILE)


def entries(chroma_dir: str) -> list:
    """The note. A note that cannot be read is an error, not an empty one."""
    try:
        with open(_path(chroma_dir), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def _save(chroma_dir: str, items: list) -> None:
    path = _path(chroma_dir)
    if not items:
        if os.path.exists(path):
            os.remove(path)
        return
    os.makedirs(chroma_dir, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(items, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


def note(chroma_dir: str, collection: str, field: str = None, values: list = None) -> None:
    """The whole collection, or the passages of it whose metadata field has one of the values. Raises when it cannot be
    written: then nothing may be deleted."""
    entry = {"collection": collection} if field is None else {"collection": collection, "field": field, "values": sorted(values)}
    with _lock:
        items = entries(chroma_dir)
        if entry not in items:
            _save(chroma_dir, items + [entry])


def _forget(chroma_dir: str, entry: dict) -> None:
    with _lock:
        _save(chroma_dir, [e for e in entries(chroma_dir) if e != entry])


def _delete(chroma_dir: str, client, entry: dict) -> None:
    chroma_clean.note_deleted(chroma_dir)                # its text leaves the index files at the start after this
    # not while a collection is rebuilt (rag_service.compact_collection holds the lock while it copies): a deletion
    # that landed on the old collection then would be undone by the copy
    from app.core import chroma_store
    with chroma_store.WRITE_LOCK:
        _delete_now(client, entry)


def _delete_now(client, entry: dict) -> None:
    try:
        if "field" not in entry:
            retry_locked(lambda: collection_names.delete(client, entry["collection"]))
        elif entry["values"]:
            collection = client.get_collection(entry["collection"])
            retry_locked(lambda: collection.delete(where={entry["field"]: {"$in": entry["values"]}}))
    except Exception as e:
        if not not_there(e):
            raise


def before_use(chroma_dir: str, name: str, client) -> None:
    """Called before a collection is opened or made: if it is to be deleted, now, or it cannot be used."""
    if not os.path.exists(_path(chroma_dir)):
        return
    with _lock:
        entry = {"collection": name}
        if entry not in entries(chroma_dir):
            return
        try:
            _delete(chroma_dir, client, entry)
        except Exception as e:
            raise NotDeletedYet("The search index still holds the text of something that was deleted and cannot be changed "
                                f"now ({e}). Close StarkLLM and open it again; if this stays, restore a backup.") from e
        _forget(chroma_dir, entry)


def settle(chroma_dir: str, client, db) -> int:
    """At the start: delete what is noted. Returns how many entries are left."""
    from app.db import models
    for entry in entries(chroma_dir):
        try:
            todo = entry
            if entry.get("field") == "document_id":
                # the number of a deleted document that a new one has got: its passages were replaced when it was read
                used = {i for (i,) in db.query(models.KnowledgeBaseDocument.id)
                        .filter(models.KnowledgeBaseDocument.id.in_(entry["values"])).all()}
                todo = {**entry, "values": [v for v in entry["values"] if v not in used]}
            elif entry.get("field") == "workspace_id" and db.query(models.Workspace.id).filter(
                    models.Workspace.id.in_(entry["values"])).first():
                raise NotDeletedYet("a new workspace has the same number")
            _delete(chroma_dir, client, todo)
            _forget(chroma_dir, entry)
            logger.info("Deleted what was left in the search index: %s", entry["collection"])
        except Exception as e:
            logger.error("Still not deleted from the search index: %s (%s)", entry.get("collection"), e)
    return len(entries(chroma_dir))
