"""What a backup counts in the search index to test its copy later (backup_service.py). The counts are taken at the
moment of the copy, so that a collection made or deleted meanwhile (a workspace opened for the first time) is in both
or in neither."""
import contextlib


def collection_counts(chroma_client) -> dict:
    if chroma_client is None:
        return {}
    return {getattr(c, "name", c): chroma_client.get_collection(getattr(c, "name", c)).count()
            for c in chroma_client.list_collections()}


def secure_counts(secure_client) -> dict:
    if secure_client is None:
        return {}
    return {n: secure_client.get_collection(n).count() for n in secure_client.store.list_names()}


def secure_writes_held(secure_client):
    """Nothing is written to the encrypted search index inside the block (its store does all under one lock)."""
    lock = getattr(getattr(secure_client, "store", None), "_lock", None)
    return lock if lock is not None else contextlib.nullcontext()
