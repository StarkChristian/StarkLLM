"""What the report of a backup counts (backup_service.py)."""
import contextlib


def counts_as_document(rel: str) -> int:
    """1 for what a person names a document, 0 for the note beside a document in the trash ("<file>.trash.json") and for a
    part of a live recording (uploads/meetings/): those are saved and tested like all files, but not named "documents"."""
    return 0 if rel.startswith("uploads/meetings/") or rel.endswith((".trash.json", ".trash.json.part")) else 1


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
    """Nothing is written to the encrypted search index inside the block (its store does all under one lock), so its
    counts are those of a copy made in the same block, also when a new workspace is opened meanwhile."""
    lock = getattr(getattr(secure_client, "store", None), "_lock", None)
    return lock if lock is not None else contextlib.nullcontext()
