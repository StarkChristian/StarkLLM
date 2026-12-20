"""One lock for the names of ChromaDB collections.

ChromaDB makes a collection that is opened by name and does not exist (get_or_create_collection). Every place that
exchanges two collections under one name (protection at rest, a rebuild, a move to another embedding model: the old one
is deleted or renamed, the new one gets its name) leaves a moment in which the name is free. A search, the summaries
worker or a document being indexed that opened the collection in that moment made a new, empty one, and the rename
failed with "UNIQUE constraint failed: collections.name, collections.database_id" (seen in the Windows end-to-end test
on 12 Dec 2026: the summaries worker read the note that had just been indexed while protection at rest was turned on).
So opening by name (rag_service, memory_service) and exchanging hold the same lock."""
import contextlib
import logging
import threading

from app.core import chroma_clean
from app.core.config import settings
from app.core.index_retry import not_there

logger = logging.getLogger(__name__)

NAMES_LOCK = threading.RLock()

# Collections besides those of rag_service that it may rebuild without their deleted passages. The service they belong to
# puts their name here; the rebuild copies them as they are and reads nothing in them.
ALSO_REBUILT = set()


@contextlib.contextmanager
def exchanging(*locks):
    """Hold `locks` (None is skipped; e.g. the write lock of the index, taken first) and then NAMES_LOCK."""
    with contextlib.ExitStack() as stack:
        for lock in locks:
            if lock is not None:
                stack.enter_context(lock)
        stack.enter_context(NAMES_LOCK)
        yield


def recreate(client, name: str, metadata=None):
    """Delete the collection `name` and make a new one in its place; no one can open the name in between."""
    with NAMES_LOCK:
        client.delete_collection(name)
        return client.create_collection(name=name, metadata=metadata)


def swap(old, new, name: str, aside: str) -> None:
    """`old` is renamed to `aside` and `new` takes the name `name`; no one can open the name in between. When the second
    name cannot be written (disk full), `old` gets its name back and the error is raised: nothing has changed then."""
    with NAMES_LOCK:
        old.modify(name=aside)
        try:
            new.modify(name=name)
        except Exception:
            try:
                old.modify(name=name)
            except Exception as e:                    # put_back does it before the name is opened
                logger.error("Search index: '%s' could not get its name back yet: %s", name, e)
            raise


def find(client, name: str):
    """The collection, or None when there is none. Any other error is raised: it does not say that there is none."""
    try:
        return client.get_collection(name)
    except Exception as e:
        if not_there(e):
            return None
        raise


def drop(client, aside: str) -> bool:
    """Delete the collection an exchange has replaced. False: not possible now; put_back tries again."""
    try:
        chroma_clean.note_deleted(settings.CHROMA_PERSIST_DIRECTORY)
        client.delete_collection(aside)
        return True
    except Exception as e:
        logger.warning("Search index: '%s' could not be removed yet: %s", aside, e)
        return False


def put_back(client, name: str, aside: str) -> bool:
    """Before `name` is opened or exchanged: what an exchange that was cut off has left. Between the two renames of swap()
    the old collection, which is complete, gets its name back; opening would make an empty one otherwise. After them the
    new one is in its place, and it was complete before it got the name: the old one goes, however many passages were
    deleted since. Returns whether nothing is left under `aside`."""
    with NAMES_LOCK:
        old = find(client, aside)
        if old is None:
            return True
        if find(client, name) is None:
            old.modify(name=name)
            return True
        return drop(client, aside)
