"""What the report of a backup counts (backup_service.py)."""

# Files that lie beside a document and belong to it: the note of a document in the trash (trash.kept_path) and the
# summaries of a long document (summaries.summary_path), each also while it is being written (".part").
NOTES_BESIDE_A_DOCUMENT = (".trash.json", ".summaries.json")


def counts_as_document(rel: str) -> int:
    """1 for what a person names a document, 0 for a note beside a document (NOTES_BESIDE_A_DOCUMENT) and for a part
    of a live recording (uploads/meetings/): those are saved and tested like all files, but not named "documents"."""
    name = rel[:-len(".part")] if rel.endswith(".part") else rel
    return 0 if rel.startswith("uploads/meetings/") or name.endswith(NOTES_BESIDE_A_DOCUMENT) else 1
