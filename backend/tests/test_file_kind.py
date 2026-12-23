"""A file is read as what it is, whatever its name says; one that is no document is refused with a reason."""
import io
import os
import uuid
import zipfile

import pytest

from app.api import documents as D
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal
from app.main import app  # noqa: F401  (creates the database)
from app.services import file_kind as K
from app.services.llm_service import describe_indexing_error, llm_service
from app.services.rag_service import rag_service

SENTENCE = "Please pay the invoice of 84.20 EUR by 5 December 2027."


def pdf():
    """A small real PDF with one line of text."""
    stream = b"BT /F1 12 Tf 72 720 Td (" + SENTENCE.encode() + b") Tj ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objects, 1):
        at.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n" + str(xref).encode() + b"\n%%EOF\n"


def docx():
    import docx as d
    doc, out = d.Document(), io.BytesIO()
    doc.add_paragraph(SENTENCE)
    doc.save(out)
    return out.getvalue()


def xlsx():
    import openpyxl
    wb, out = openpyxl.Workbook(), io.BytesIO()
    wb.active.append(["Invoice", SENTENCE])
    wb.save(out)
    return out.getvalue()


def archive():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("letter.txt", SENTENCE)
    return out.getvalue()


def png():
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(out, "PNG")
    return out.getvalue()


EXE = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00" + b"\x00" * 200 + b"PE\x00\x00" + bytes(range(256)) * 4
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600


def short(value):
    return value if isinstance(value, str) and len(value) < 20 else "-"


@pytest.fixture()
def file(tmp_path):
    def make(name, data):
        path = tmp_path / name
        path.write_bytes(data if isinstance(data, bytes) else data())
        return str(path)
    return make


@pytest.mark.parametrize("name,data,ext", [
    ("letter.txt", pdf, ".pdf"), ("letter.docx", pdf, ".pdf"), ("letter.png", pdf, ".pdf"), ("letter.md", docx, ".docx"),
    ("letter.pdf", docx, ".docx"), ("table.csv", xlsx, ".xlsx"), ("table.docx", xlsx, ".xlsx"), ("scan.txt", png, ".png"),
    ("scan.jpg", png, ".png"), ("page.pdf", b"<!DOCTYPE html><html><body><p>" + SENTENCE.encode() + b"</p></body></html>", ".html"),
    ("note.pdf", SENTENCE.encode() * 3, ".txt"), ("ok.pdf", pdf, ".pdf"), ("front.pdf", lambda: b"sent by a scanner " + pdf(), ".pdf"), ("ok.txt", SENTENCE.encode(), ".txt"), ("ok.html", b"<html>x</html>", ".html"),
    ("ok.md", b"<html> in a text", ".md"), ("umlaut.txt", "K\u00fcndigung, 84,20 \u20ac".encode("cp1252"), ".txt"), ("bom.txt", b"\xef\xbb\xbf%PDF-1.4", ".pdf"),
    ("fa.txt", "\u0641\u0627\u06a9\u062a\u0648\u0631 \u0628\u0631\u0642".encode() * 900, ".txt"), ("mz.txt", b"MZ is the code of a road.", ".txt"),
    ("song.mp3", b"ID3\x03" + b"\x00" * 100, ".mp3"), ("half.pdf", b"\x00\x01garbage\x02\x03" * 50, ".pdf"), ("empty.txt", b"", ".txt")], ids=short)
def test_read_as_what_it_is(file, name, data, ext):
    assert K.extension_of(file(name, data), os.path.splitext(name)[1]) == ext


@pytest.mark.parametrize("name,data,reason", [
    ("letter.txt", EXE, K.PROGRAM), ("letter.pdf", EXE, K.PROGRAM), ("letter.docx", EXE, K.PROGRAM), ("run.txt", b"\x7fELF\x02\x01\x01" + b"\x00" * 90, K.PROGRAM),
    ("letter.txt", archive, K.ARCHIVE), ("letter.docx", archive, K.ARCHIVE), ("letter.csv", b"\x1f\x8b\x08" + b"\x00" * 60, K.ARCHIVE),
    ("letter.docx", OLE, K.OLD_OFFICE), ("letter.txt", OLE, K.OLD_OFFICE), ("photo.png", b"GIF89a" + b"\x00" * 60, K.PICTURE),
    ("photo.jpg", b"\x00\x00\x00\x18ftypheic" + b"\x00" * 60, K.PICTURE), ("data.txt", bytes(range(256)) * 20, K.NO_TEXT), ("data.csv", b"\x00" * 900, K.NO_TEXT)], ids=short)
def test_no_document(file, name, data, reason):
    path = file(name, data)
    with pytest.raises(K.NotADocument) as e:
        K.extension_of(path, os.path.splitext(name)[1])
    assert str(e.value) == reason
    with pytest.raises(Exception) as e:                     # and the app is told the same
        rag_service._process_file_to_chunks(path)
    assert describe_indexing_error(e.value) == reason


@pytest.mark.parametrize("name,data", [("letter.txt", pdf), ("letter.csv", pdf), ("letter.pdf", docx), ("letter.txt", docx), ("letter.txt", xlsx),
                                       ("page.pdf", b"<html><body><p>" + SENTENCE.encode() + b"</p></body></html>"),
                                       ("utf16.txt", SENTENCE.encode("utf-16")), ("utf16.csv", ("a;b\n" + SENTENCE).encode("utf-16"))], ids=short)
def test_the_text_is_read_not_the_bytes(file, name, data):
    path = file(name, data)
    chunks, metas, ids = rag_service._process_file_to_chunks(path)
    text = " ".join(chunks)
    assert SENTENCE in " ".join(text.split()) and "%PDF" not in text and "endobj" not in text and "\x00" not in text
    assert {m["source"] for m in metas} == {path} and os.path.exists(path)


@pytest.fixture()
def space(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(D, "_index_document_background", lambda *a, **k: None)
    db = SessionLocal()
    user = models.User(username="kind" + uuid.uuid4().hex[:8], hashed_password="x")
    db.add(user)
    db.flush()
    ws = models.Workspace(name="w", user_id=user.id)
    db.add(ws)
    db.commit()
    yield type("Space", (), {"db": db, "ws": ws.id, "user": user.id})
    db.close()


def test_a_stored_pdf_named_txt_is_a_pdf(space):
    doc, dup = D.store_document_bytes(space.db, space.ws, space.user, "letter.txt", pdf())
    assert not dup and doc.file_type == "pdf" and doc.filepath.endswith(".pdf") and os.path.exists(doc.filepath)
    assert doc.filename == "letter.txt"                     # the name the user gave it
    same, dup = D.store_document_bytes(space.db, space.ws, space.user, "letter.pdf", pdf())
    assert dup and same.id == doc.id                        # the same letter, read: once
    assert len(os.listdir(settings.UPLOAD_DIR)) == 1


def test_a_letter_that_was_read_as_raw_bytes_does_not_block_the_real_one(space):
    """As an older version left it: stored and indexed as text."""
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    path = os.path.join(settings.UPLOAD_DIR, "0a1b2c3d_letter.txt")
    with open(path, "wb") as f:
        f.write(pdf())
    space.db.add(models.Document(workspace_id=space.ws, filename="letter.txt", filepath=path, file_type="txt", status="indexed"))
    space.db.commit()
    doc, dup = D.store_document_bytes(space.db, space.ws, space.user, "letter.pdf", pdf())
    assert not dup and doc.file_type == "pdf"
    again, dup = D.store_document_bytes(space.db, space.ws, space.user, "letter-2.pdf", pdf())
    assert dup and again.id == doc.id                       # the one that was read stands for the file


def test_a_program_named_txt_is_kept_as_failed_and_blocks_nothing(space):
    doc, dup = D.store_document_bytes(space.db, space.ws, space.user, "letter.txt", EXE)
    assert not dup and doc.file_type == "txt"


def test_protected_files_too(space, tmp_path):
    from app.core import crypto
    from app.core.protection import protection
    protection.set_directory(str(tmp_path / "protection"))
    protection.clear_key(); protection.set_key(crypto.new_key()); protection.mark_enabled(True)
    try:
        doc, _ = D.store_document_bytes(space.db, space.ws, space.user, "letter.txt", pdf())
        assert doc.file_type == "pdf" and crypto.is_encrypted_file(doc.filepath)
        assert D.store_document_bytes(space.db, space.ws, space.user, "letter.pdf", pdf())[1] is True
        chunks, metas, _ = rag_service._process_file_to_chunks(doc.filepath)
        assert SENTENCE in " ".join(" ".join(chunks).split())
    finally:
        protection.set_directory(None); protection.clear_key(); protection._state_cache = None


def test_the_knowledge_base(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.chroma_store import open_chroma
    from app.core.protection import protection
    from app.db.session import Base
    from app.services.kb_service import kb_service
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts: [[1.0] * 4 for _ in texts])
    monkeypatch.setattr(rag_service, "chroma_client", open_chroma(str(tmp_path / "chroma")))
    monkeypatch.setattr(protection, "vector_mode", lambda: "chroma")
    engine = create_engine(f"sqlite:///{tmp_path / 'kb.db'}")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = models.User(username="owner", hashed_password="x")
    db.add(user)
    db.commit()
    (tmp_path / "kb").mkdir()
    (tmp_path / "kb" / "letter.txt").write_bytes(pdf())
    (tmp_path / "kb" / "run.txt").write_bytes(EXE)
    folder = kb_service.add_folder(db, user.id, str(tmp_path / "kb"))
    kb_service.sync_folder(db, folder.id)
    docs = {d.file_name: d for d in db.query(models.KnowledgeBaseDocument).all()}
    assert docs["letter.txt"].status == "indexed" and (docs["run.txt"].status, docs["run.txt"].error_message) == ("failed", K.PROGRAM)
    got = rag_service.get_or_create_kb_collection(user.id).get(include=["documents", "metadatas"])
    assert SENTENCE in " ".join(" ".join(got["documents"]).split())
    assert {m["file_path"] for m in got["metadatas"]} == {str(tmp_path / "kb" / "letter.txt")}
    db.close()
