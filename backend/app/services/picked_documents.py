"""Letters the user picked from the documents for one question ("+" > "From my documents").

2.9.0-beta.2 test: the only way to hold a question to one letter was to upload it in the chat (this_document.py: the
uploads since the last answer count as "this letter"). A letter already in the workspace could not be attached at all:
uploading the same file again is refused as a duplicate. Now the page can name letters of the workspace for the next
question (attached_document_ids): they count exactly like an upload of this chat, also when they were added long ago.

The server keeps only ids of documents of this workspace that are read (indexed) and not in the trash; at most
this_document.MAX_FRESH. No name from the text is trusted, no model call, no new search.
Off-switch: STARKLLM_ATTACH_FROM_DOCS=0 (the ids are ignored, as before).
"""
import os
from typing import Iterable, List, Optional, Tuple

MAX_PICKED = 5


def enabled() -> bool:
    return os.environ.get("STARKLLM_ATTACH_FROM_DOCS", "1").strip().lower() not in ("0", "false", "off", "no")


def clean_ids(ids: Optional[Iterable]) -> List[int]:
    """Whole numbers only (not True/False), each once, in the given order, at most MAX_PICKED."""
    out: List[int] = []
    for i in ids or []:
        if isinstance(i, int) and not isinstance(i, bool) and i > 0 and i not in out:
            out.append(i)
    return out[:MAX_PICKED]


def rows(db, workspace_id: int, ids: Optional[Iterable]) -> List[Tuple[str, str]]:
    """[(filename, filepath)] of the picked documents of this workspace that can be read, in the order picked."""
    ids = clean_ids(ids)
    if not ids or not enabled():
        return []
    from app.db import models
    found = {d_id: (name, path) for d_id, name, path in db.query(
        models.Document.id, models.Document.filename, models.Document.filepath).filter(
        models.Document.workspace_id == workspace_id, models.Document.id.in_(ids),
        models.Document.status == models.DocStatus.INDEXED, models.Document.trashed_at.is_(None)).all()
        if name and path}
    return [found[i] for i in ids if i in found]
