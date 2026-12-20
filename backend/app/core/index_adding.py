"""Rebuilding the search index before passages are added when most of what it holds was deleted.

A passage is added to the index by linking it to its neighbours. When nearly all of them are deleted ones, that is not
reliable in ChromaDB 1.5.9. So an index that holds more deleted than live passages is rebuilt before passages are added
(protected_collection), the same way as a file that has grown too big (chroma_store, rag_service.compact_collection), and
not only some time after a deletion. Each rebuild takes more deletions than it copies passages, so documents that come
and go cost little. ChromaDB does not tell how many deleted places an index has. They are counted once per collection from
its files (saved places, and the log after them), and then with every deletion (chroma_store._GatedBindings)."""
import contextlib
import logging
import os
import sqlite3
import time
from typing import Optional

from app.core import chroma_store

logger = logging.getLogger(__name__)

LOCK_WAIT = 3.0               # the longest an addition waits for another write of the index (a "Re-index" takes minutes)
PAUSE_WAIT = 600.0            # the longest the count of deleted places waits for a backup that is being made
_not_again = {}               # collection id -> when a rebuild before adding may be tried again (it was not possible)

# An index of up to this many places, deleted ones included, needs no rebuild: a passage links to up to 16 neighbours
# (ChromaDB's max_neighbors), so none of the links between so few is ever left out, and every live one is found.
ALWAYS_LINKED = 16


def _path_of_collection(collection) -> Optional[str]:
    return chroma_store._path_of(getattr(collection, "_client", None))


def _count_places(con, real: str, collection_id: str) -> int:
    """How many places the index of a collection uses, deleted passages included: those saved in its files and those
    that came after that (they are in ChromaDB's log). Never too few; a replaced passage can count twice."""
    row = con.execute("SELECT s.id, m.seq_id FROM segments s LEFT JOIN max_seq_id m ON m.segment_id = s.id "
                      "WHERE s.collection = ? AND s.scope = 'VECTOR'", (collection_id,)).fetchone()
    if row is None:
        raise sqlite3.DatabaseError("the collection has no index")
    segment, saved_to = row
    places, there = 0, set()
    if saved_to is not None:
        places = chroma_store._persisted_elements(os.path.join(real, str(segment))) or 0
    # a topic is "persistent://tenant/database/" and the id of the collection
    for operation, id_ in con.execute("SELECT operation, id FROM embeddings_queue WHERE seq_id > ? AND "
                                      "substr(topic, -36) = ? ORDER BY seq_id", (saved_to or 0, collection_id)):
        if operation == 3:                            # deleted; 0 added, 1 changed, 2 added or changed
            there.discard(id_)
        elif operation != 1 and id_ not in there:
            there.add(id_)
            places += 1
    return places


def deleted_places(collection) -> Optional[int]:
    """How many places in the index of `collection` belong to deleted passages (None: not known now). WRITE_LOCK is held."""
    key = str(collection.id)
    if key in chroma_store._dead:
        return chroma_store._dead[key]
    real = _path_of_collection(collection)
    if real is None or not os.path.isfile(os.path.join(real, "chroma.sqlite3")):
        return None
    live = collection.count()
    closed = []
    try:
        # the file is read while nothing is written (chroma_pause.py says why); searches go on. A backup that is being
        # made holds the passages back anyway, so it is waited for here.
        for gate in [api.bindings.writes for api in chroma_store._open_engines(real)]:
            if not gate.close(PAUSE_WAIT):
                return None
            closed.append(gate)
        con = chroma_store._read_only(real)
        try:
            chroma_store._dead[key] = max(0, _count_places(con, real, key) - live)
        finally:
            con.close()
    finally:
        for gate in closed:
            gate.open()
    return chroma_store._dead[key]


def mostly_deleted(collection, adding: int) -> bool:
    """Whether `collection` has to be rebuilt before `adding` passages are added. WRITE_LOCK is held."""
    try:
        key = str(collection.id)
        if chroma_store._compactor is None or _path_of_collection(collection) not in chroma_store._maintained:
            return False
        if _not_again.get(key, 0) > time.monotonic():
            return False
        dead = deleted_places(collection)
        if not dead:
            return False
        live = collection.count()
        return dead > live and live + dead + adding > ALWAYS_LINKED
    except Exception as e:                            # a layout we do not know: added as before
        logger.warning("Search index: deleted passages could not be counted: %s", e)
        return False


@contextlib.contextmanager
def adding_to(collection, adding: int):
    """with adding_to(collection, 5) as collection: the collection to add 5 passages to, with WRITE_LOCK held. An index
    that is mostly deleted passages was rebuilt before; if that is not possible now (disk full, protection at rest being
    turned on or off, a workspace being moved to another embedding model), the passages are added as they were before this step existed."""
    while True:
        with chroma_store.WRITE_LOCK:
            collection = chroma_store.current(collection)
            if not mostly_deleted(collection, adding):
                yield collection
                return
        # not under WRITE_LOCK: the rebuild takes the lock of rag_service first. What changes meanwhile is seen above.
        key, name, started = str(collection.id), collection.name, time.monotonic()
        try:
            done = chroma_store._compactor(name, key, LOCK_WAIT)
        except Exception as e:
            logger.warning("Search index: '%s' could not be rebuilt before adding: %s", name, e)
            done = False
        if done:
            logger.info("Search index: '%s' was rebuilt without its deleted passages before adding (%.1f s).", name,
                        time.monotonic() - started)
        if chroma_store.current(collection) is collection:         # else it was rebuilt, here or by another thread
            _not_again[key] = time.monotonic() + chroma_store.RETRY_DELAY
