"""Deleting from the search index while something else writes to it. ChromaDB answers "database is locked" then; it goes
away by itself, so it is tried again before anything is given up."""
import logging
import time

logger = logging.getLogger(__name__)
PAUSES = (0.2, 0.5, 1.0, 2.0, 4.0)


def is_locked(e: Exception) -> bool:
    """The store is in use. Not a locked protection (ProtectionLocked), which has its own answer."""
    text = str(e).lower()
    return "database is locked" in text or "database table is locked" in text or "database is busy" in text


class IndexBusy(RuntimeError):
    """The search index is in use and stayed so: nothing was deleted."""

    def __init__(self):
        super().__init__("The search index is in use right now, so nothing was deleted. Please try again in a moment.")


class IndexDamaged(RuntimeError):
    """The search index cannot be changed, and not because it is in use: nothing was deleted."""

    def __init__(self):
        super().__init__("The search index could not be changed; it may be damaged. Nothing was deleted. Close StarkLLM "
                         "completely and open it again; if this stays, restore a backup or delete the whole workspace.")


def answer(e: Exception) -> dict:
    """What the app is told, with a code for its own text."""
    return {"code": "index_busy" if isinstance(e, IndexBusy) else "index_damaged", "message": str(e)}


def not_there(e: Exception) -> bool:
    """The collection does not exist: there is nothing to delete."""
    return type(e).__name__ in ("NotFoundError", "CollectionNotFound") or "does not exist" in str(e).lower()


def retry_locked(action, pauses=PAUSES):
    """The result of action(); tried again while the store is locked, then its last error."""
    for pause in pauses:
        try:
            return action()
        except Exception as e:
            if not is_locked(e):
                raise
            logger.info("The search index is in use (%s); trying again in %.1f s", e, pause)
            time.sleep(pause)
    return action()
