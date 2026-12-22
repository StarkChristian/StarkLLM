"""Which page of a document is being read right now.

The reading of a long scan takes minutes. The page is kept in memory, by document id (nothing is stored: after a
restart the reading starts again anyway), so the document list can show "page 12 of 100" and a question asked meanwhile
can name the document that is not included yet. The reading thread says where it is with pages() or page(); documents.py opens
the window around the reading with track().
"""
import contextlib
import threading
from typing import Optional, Tuple

from app.db.models import DocStatus

IN_PROGRESS = (DocStatus.UPLOADING, DocStatus.EXTRACTING, DocStatus.CHUNKING, DocStatus.EMBEDDING)  # still being read

_lock = threading.Lock()
_pages: dict = {}  # document id -> (page being read, pages in all)
_here = threading.local()


@contextlib.contextmanager
def track(doc_id: int):
    """The reading in this thread belongs to this document until the block ends."""
    _here.doc_id = doc_id
    try:
        yield
    finally:
        _here.doc_id = None
        forget(doc_id)


def pages(total: int):
    """range(total), and the page being read is noted on the way."""
    for index in range(total):
        page(index + 1, total)
        yield index


def page(number: int, total: int) -> None:
    """The reading thread is at this page (counted from 1). Does nothing outside track()."""
    doc_id = getattr(_here, "doc_id", None)
    if doc_id is not None and total > 0:
        with _lock:
            _pages[doc_id] = (min(number, total), total)


def forget(doc_id: int) -> None:
    with _lock:
        _pages.pop(doc_id, None)


def of(doc_id: int) -> Optional[Tuple[int, int]]:
    """(page being read, pages in all) of a document that is being read, else None."""
    with _lock:
        return _pages.get(doc_id)
