"""Why a document could not be taken or read, as a code for the phone apps and other programs (`reason`).

The text next to a document (error_message) is for people and may change; the code stays. An upload that is refused
answers with an HTTP error whose body carries the code ({"detail": text, "reason": code}). A document that was taken
and then could not be read has status "failed" and the code in the status answer.

Codes of a refused upload:   unsupported_type, too_large, empty_file, disk_full, save_failed
Codes of a failed reading:   index_model_mismatch, no_text, damaged_file, password_protected,
                             embedding_unavailable, disk_full, unknown
Code of a document whose file is gone from the PC: missing
"""
import errno
import re
from typing import Optional

from fastapi import HTTPException

INDEX_MODEL_MISMATCH = "index_model_mismatch"
DISK_FULL = "disk_full"

# The texts the engine writes next to a document (rag_service.EmbeddingModelChanged, llm_service.describe_indexing_error)
_BY_TEXT = [
    (INDEX_MODEL_MISMATCH, re.compile(r"^The search index was made with another embedding model")),
    (DISK_FULL, re.compile(r"No space left on device|Errno 28\b|disk is full|database or disk is full", re.IGNORECASE)),
    ("no_text", re.compile(r"^No text content could be extracted")),
    ("password_protected", re.compile(r"^The file is protected with a password")),
    ("damaged_file", re.compile(r"^This file could not be opened")),
    ("embedding_unavailable", re.compile(r"^Ollama is not reachable|^Ollama took too long to embed|"
                                         r"^The embedding model is not installed")),
]


def of_text(error_message: Optional[str]) -> str:
    """The code of a failed reading, from the text the engine wrote next to the document."""
    text = str(error_message or "")
    for code, pattern in _BY_TEXT:
        if pattern.search(text):
            return code
    return "unknown"


def of_status(status: str, error_message: Optional[str]) -> Optional[str]:
    """The code for a document's status answer: only when it failed or its file is gone."""
    if status == "missing":
        return "missing"
    if status == "failed":
        return of_text(error_message)
    return None


def of_save_error(e: BaseException) -> str:
    """The code of an upload that could not be written to disk."""
    if isinstance(e, OSError) and e.errno == errno.ENOSPC:
        return DISK_FULL
    return DISK_FULL if of_text(str(e)) == DISK_FULL else "save_failed"


def reindex_helps(reason: Optional[str]) -> bool:
    """Re-index on the computer moves the workspace's search index to the current embedding model."""
    return reason == INDEX_MODEL_MISMATCH


def answer(status: str, error_message: Optional[str]) -> dict:
    """The fields added to a document's answer: reason (or none) and whether Re-index on the computer helps."""
    reason = of_status(status, error_message)
    return {"reason": reason, "reindex_helps": reindex_helps(reason)}


class Refused(HTTPException):
    """The HTTP error of a refused upload, with its code (main.py puts it into the answer)."""

    def __init__(self, status_code: int, detail: str, reason: str):
        super().__init__(status_code=status_code, detail=detail)
        self.reason = reason
