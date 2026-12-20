"""One lock for the names of ChromaDB collections.

ChromaDB makes a collection that is opened by name and does not exist (get_or_create_collection). Every place that
exchanges two collections under one name (protection at rest, a rebuild, a move to another embedding model: the old one
is deleted or renamed, the new one gets its name) leaves a moment in which the name is free. A search, the summaries
worker or a document being indexed that opened the collection in that moment made a new, empty one, and the rename
failed with "UNIQUE constraint failed: collections.name, collections.database_id" (seen in the Windows end-to-end test
on 12 Dec 2026: the summaries worker read the note that had just been indexed while protection at rest was turned on).
So opening by name (rag_service, memory_service) and exchanging hold the same lock."""
import contextlib
import threading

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
    """`old` is renamed to `aside` and `new` takes the name `name`; no one can open the name in between."""
    with NAMES_LOCK:
        old.modify(name=aside)
        new.modify(name=name)


def put_back(client, name: str, aside: str) -> None:
    """Before `name` is opened: when an exchange was cut off between the two renames of swap() (power cut), the old
    collection, which is complete, gets its name back. Opening would make an empty one otherwise."""
    with NAMES_LOCK:
        for wanted in (name, aside):
            try:
                found = client.get_collection(wanted)
            except Exception:
                continue
            if wanted == aside:
                found.modify(name=name)
            return
