"""Holding ChromaDB back while its chroma.sqlite3 is used with Python's SQLite.

ChromaDB brings an SQLite of its own. On Linux and macOS two of them in one process do not see each other's locks (POSIX
gives them to the process, not to the one who asked): a copy made during a write mixes old and new pages, and a VACUUM
during a write damages the store. Windows keeps such locks apart. So whatever opens the file of a store that is in use
does it inside paused()."""
import contextlib
import os
import time

from app.core import chroma_store
from app.core.index_space import StoreBusy

TRIES = 5


def is_open(path: str) -> bool:
    return bool(chroma_store._open_engines(os.path.realpath(path)))


@contextlib.contextmanager
def paused(path: str, reads: bool = False):
    """No writing call is under way in the store, and new ones wait until the block ends. Reading goes on, so nobody waits
    for an answer, unless `reads`: that is for rewriting the file. The block must not write with ChromaDB (reads: not
    call it at all). Raises StoreBusy when a call takes too long."""
    closed = []

    def close(gate, wait, tries=1):
        for _ in range(tries):
            if gate.close(wait):
                closed.append(gate)
                return
            time.sleep(0.1)                                   # the calls that waited go first
        raise StoreBusy()

    if not chroma_store._release_lock.acquire(timeout=chroma_store.WRITE_WAIT):      # the engine is being opened anew
        raise StoreBusy()
    try:
        bindings = [api.bindings for api in chroma_store._open_engines(os.path.realpath(path))]
        for b in bindings:
            close(b.writes, chroma_store.WRITE_WAIT)
        for b in bindings if reads else ():
            close(b.gate, chroma_store.GATE_WAIT, TRIES)
        yield
    finally:
        for gate in reversed(closed):
            gate.open()
        chroma_store._release_lock.release()
