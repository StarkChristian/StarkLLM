"""What the report of a backup counts (backup_service.py)."""


def counts_as_document(rel: str) -> int:
    """1 for what a person names a document, 0 for the note beside a document in the trash ("<file>.trash.json") and for a
    part of a live recording (uploads/meetings/): those are saved and tested like all files, but not named "documents"."""
    return 0 if rel.startswith("uploads/meetings/") or rel.endswith((".trash.json", ".trash.json.part")) else 1
