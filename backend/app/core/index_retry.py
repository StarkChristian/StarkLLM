"""Deleting from the search index while something else writes to it. ChromaDB answers "database is locked" then; it goes
away by itself, so it is tried again before anything is given up."""
import logging
import time

logger = logging.getLogger(__name__)
PAUSES = (0.2, 0.5, 1.0, 2.0, 4.0)


def is_locked(e: Exception) -> bool:
    text = str(e).lower()
    return "database is locked" in text or "database table is locked" in text or "database is busy" in text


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
