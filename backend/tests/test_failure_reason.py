"""Why an upload was refused or a document could not be read, as a code for the phone apps (services/failure_reason.py).
The phones said only "The computer cannot read this file", also when the search index was made with another embedding
model and Re-index on the computer would have helped."""
import errno
import io

import pytest
import requests

from app.db import models
from app.db.session import SessionLocal
from app.services import failure_reason
from app.services.llm_service import DAMAGED_FILE, LOCKED_FILE, describe_indexing_error
from app.services.rag_service import EmbeddingModelChanged
from test_household import API, _account, _private_workspace, client


@pytest.mark.parametrize("error, code", [
    (EmbeddingModelChanged(768, 384), "index_model_mismatch"),
    (ValueError("No text content could be extracted from 'scan.pdf'"), "no_text"),
    (ValueError("Package not found at 'letter.docx'"), "damaged_file"),
    (ValueError("document closed or encrypted"), "password_protected"),
    (requests.exceptions.ConnectionError("refused"), "embedding_unavailable"),
    (requests.exceptions.Timeout("slow"), "embedding_unavailable"),
    (OSError(errno.ENOSPC, "No space left on device"), "disk_full"),
    (RuntimeError("something else"), "unknown"),
])
def test_the_text_next_to_a_failed_document_gives_its_code(error, code):
    """The way the text is made when indexing fails (documents._index_document_background)."""
    assert failure_reason.of_text(describe_indexing_error(error)) == code


def test_the_engines_own_texts_keep_their_codes():
    assert failure_reason.of_text(DAMAGED_FILE) == "damaged_file"
    assert failure_reason.of_text(LOCKED_FILE) == "password_protected"
    assert failure_reason.of_status("indexed", None) is None
    assert failure_reason.of_status("missing", None) == "missing"
    assert failure_reason.of_save_error(OSError(errno.ENOSPC, "full")) == "disk_full"
    assert failure_reason.of_save_error(PermissionError("denied")) == "save_failed"


def _failed_document(ws_id, acc, message):
    db = SessionLocal()
    try:
        doc = models.Document(workspace_id=ws_id, filename="letter.pdf", filepath="", file_type="pdf",
                              status="failed", error_message=message, added_by=acc.id)
        db.add(doc)
        db.commit()
        return doc.id
    finally:
        db.close()


def test_the_status_of_a_document_says_why_and_whether_re_index_helps():
    acc = _account()
    ws_id = _private_workspace(acc)
    other_model = _failed_document(ws_id, acc, str(EmbeddingModelChanged(768, 384)))
    damaged = _failed_document(ws_id, acc, DAMAGED_FILE)
    body = client.get(f"{API}/documents/{ws_id}/documents/{other_model}/status", headers=acc.h).json()
    assert (body["status"], body["reason"], body["reindex_helps"]) == ("failed", "index_model_mismatch", True)
    body = client.get(f"{API}/documents/{ws_id}/documents/{damaged}/status", headers=acc.h).json()
    assert (body["reason"], body["reindex_helps"]) == ("damaged_file", False)


def test_a_refused_upload_says_why():
    acc = _account()
    ws_id = _private_workspace(acc)
    r = client.post(f"{API}/documents/{ws_id}/upload", headers=acc.h,
                    files={"file": ("program.exe", io.BytesIO(b"MZ"), "application/octet-stream")})
    assert r.status_code == 400 and r.json()["reason"] == "unsupported_type"
    assert isinstance(r.json()["detail"], str), "older apps read the text as before"
    r = client.post(f"{API}/documents/{ws_id}/upload", headers=acc.h,
                    files={"file": ("empty.txt", io.BytesIO(b""), "text/plain")})
    assert r.status_code == 400 and r.json()["reason"] == "empty_file"
    r = client.get(f"{API}/documents/{ws_id}/documents/999999/status", headers=acc.h)
    assert r.status_code == 404 and "reason" not in r.json(), "other errors stay as they were"


def test_a_full_disk_while_saving_an_upload(monkeypatch):
    from app.services import vault

    def full(path, workspace_id=None):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(vault, "open_write", full)
    acc = _account()
    ws_id = _private_workspace(acc)
    r = client.post(f"{API}/documents/{ws_id}/upload", headers=acc.h,
                    files={"file": ("note.txt", io.BytesIO(b"hello"), "text/plain")})
    assert r.status_code == 500 and r.json()["reason"] == "disk_full"
