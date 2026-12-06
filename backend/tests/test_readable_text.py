"""Signs instead of letters are not announced as a ready document: OCR, else left out, else failed with a reason."""
import uuid

import pytest

from app.api import documents as D
from app.db import models
from app.db.session import SessionLocal
from app.main import app  # noqa: F401  (creates the database)
from app.services import readable_text as T
from app.services.llm_service import describe_indexing_error
from app.services.ocr_service import ocr_service
from app.services.rag_service import rag_service

GOOD = "Please pay the invoice of 84.20 EUR by 5 December 2027. "

READABLE = [
    GOOD, "", "  ", "84,20", "1.234,56 EUR  2.345,00 EUR  12.12.2026  4711-0815  " * 3,
    "Inhalt ............................................ 3\nAnhang ................................. 17\n" * 4,
    "Name: ______________________  Ort: ____________________  Datum: ______________",
    "\u0641\u0627\u06a9\u062a\u0648\u0631 \u0628\u0631\u0642 \u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u06f1\u06f4\u06f0\u06f5/\u06f9/\u06f1\u06f5 " * 5,
    "\u0645\u064e\u0631\u0652\u062d\u064e\u0628\u064b\u0627 \u0628\u0650\u0643\u064f\u0645\u0652 " * 8, "\u8bf7\u5728\u5341\u4e8c\u6708\u4e94\u65e5\u4e4b\u524d\u652f\u4ed8\u8d26\u5355\u3002" * 8,
    "\u3053\u306e\u8acb\u6c42\u66f8\u306f\u5341\u4e8c\u6708\u307e\u3067\u306b" * 6, "\u0939\u0940\u0902\u0926\u0940 \u092e\u0947\u0902 \u092a\u0924\u094d\u0930 " * 8,
    "def f(x):\n    return {k: v for k, v in x.items() if k != '#'}\n" * 6, "x\u00ady\u00adz " * 40, "Line\x0cnext page\x0c" * 20,
    "\u2022 one\n\u2022 two\n\u2713 three\n\u2610 four \u20ac\n" * 5, "| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\n" * 10,
    GOOD * 10 + "\x00", "one logo \ue001 in a letter. " + GOOD * 3]
UNREADABLE = [
    "\x00\x03\x00\x10\x00\x11\x00\x24" * 20, "\ue001\ue002\ue003 \ue004\ue005" * 10, "\ufffd\ufffd \ufffd\ufffd\ufffd" * 10,
    "(cid:12)(cid:45)(cid:3)(cid:77) " * 12, "/g12/g45/g3 /g77/g8 " * 12, "$%&'()*+,-./:;<=>?@[]^_`{|}~!\"# " * 8,
    "Rechnung \x01\x02\x03\x04 \x05\x06\x07\x08 x\x0e\x0f\x10\x11\x12\x13"]


@pytest.mark.parametrize("text", READABLE, ids=range(len(READABLE)))
def test_readable(text):
    assert T.unreadable(text) is False


@pytest.mark.parametrize("text", UNREADABLE, ids=range(len(UNREADABLE)))
def test_unreadable(text):
    assert T.unreadable(text) is True


def test_the_letters_of_the_test_set_are_readable():
    import os
    here = os.path.join(os.path.dirname(__file__), "fixtures")
    seen = 0
    for base, _d, files in os.walk(here):
        for f in files:
            if f.endswith((".txt", ".md")):
                with open(os.path.join(base, f), encoding="utf-8", errors="ignore") as fh:
                    text = fh.read()
                seen += 1
                assert not T.unreadable(text), os.path.join(base, f)
    assert seen > 20


class Page:
    """What OCR gives for a page."""
    def __init__(self, text):
        self.text, self.method, self.confidence, self.page = text, "ocr", 90, 0
        self.script = None  # PageText.script: no foreign script was seen


@pytest.fixture()
def pdf(tmp_path, monkeypatch):
    """A PDF whose pages give these texts, and what OCR reads from each."""
    def make(texts, ocr):
        path = tmp_path / "letter.pdf"
        path.write_bytes(pages(len(texts)))
        numbers = iter(range(len(texts)))
        monkeypatch.setattr("app.services.untrusted.pdf_page_text", lambda page: (texts[next(numbers)], 0))
        asked = []

        def read(page, number, **k):
            asked.append(number)
            return Page(ocr[number]) if ocr[number] else None
        monkeypatch.setattr(ocr_service, "text_of_scanned_pdf_page", read)
        return str(path), asked
    return make


def pages(n):
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % (3 + i) for i in range(n)) + b"] /Count %d >>" % n]
    objects += [b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>"] * n
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objects, 1):
        at.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)


BROKEN = UNREADABLE[0]


def test_an_unreadable_page_is_read_like_a_scan(pdf):
    path, asked = pdf([GOOD * 3, BROKEN], [None, "Read by OCR: the amount is 12 EUR. "])
    chunks, metas, _ = rag_service._process_file_to_chunks(path)
    text = " ".join(chunks)
    assert asked == [1] and "84.20 EUR" in text and "Read by OCR" in text and "\x00" not in text
    assert not any(m.get("unreadable_pages") for m in metas)


def test_a_page_that_stays_unreadable_is_left_out_and_named(pdf):
    path, asked = pdf([GOOD * 3, BROKEN, BROKEN], [None, None, UNREADABLE[1]])
    chunks, metas, _ = rag_service._process_file_to_chunks(path)
    assert asked == [1, 2] and len(chunks) == 1 and "\x00" not in chunks[0] and "\ue001" not in chunks[0]
    assert {m["unreadable_pages"] for m in metas} == {"2,3"}
    from app.services import document_health
    health = document_health.health(status="indexed", error_message=None, file_type="pdf", passages=list(zip(chunks, metas)), file_info={"pages": 3})
    kinds = {w["kind"]: w for w in health["warnings"]}
    assert kinds["unreadable_pages"]["pages"] == [2, 3] and "empty_pages" not in kinds


def test_a_document_with_nothing_readable_fails_with_a_reason(pdf):
    path, _ = pdf([BROKEN, BROKEN], [None, None])
    with pytest.raises(Exception) as e:
        rag_service._process_file_to_chunks(path)
    assert describe_indexing_error(e.value) == T.UNREADABLE


def test_a_few_control_characters_are_taken_out(pdf):
    path, asked = pdf(["Please\x00 pay " + GOOD * 4], [None])
    chunks, _, _ = rag_service._process_file_to_chunks(path)
    assert asked == [] and "\x00" not in chunks[0] and "Please pay" in chunks[0]


def test_other_files_too(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text(UNREADABLE[1] * 3, encoding="utf-8")
    with pytest.raises(T.UnreadableText):
        rag_service._process_file_to_chunks(str(path))


def test_the_document_is_ready_and_says_which_pages_are_missing(pdf, tmp_path, monkeypatch):
    from app.core.chroma_store import open_chroma
    from app.core.protection import protection
    from app.services.llm_service import llm_service
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts: [[1.0] * 4 for _ in texts])
    monkeypatch.setattr(rag_service, "chroma_client", open_chroma(str(tmp_path / "chroma")))
    monkeypatch.setattr(protection, "vector_mode", lambda: "chroma")
    monkeypatch.setattr("app.services.household.storage_owner", lambda ws, user: user)
    monkeypatch.setenv("STARKLLM_SUMMARIES", "off")
    db = SessionLocal()
    user = models.User(username="pages" + uuid.uuid4().hex[:8], hashed_password="x")
    db.add(user); db.flush()
    ws = models.Workspace(name="w", user_id=user.id)
    db.add(ws); db.flush()
    for texts, status, words in (([GOOD * 3, BROKEN], "indexed", "left out: 2"), ([BROKEN, BROKEN], "failed", "cannot be read"), ([GOOD * 3, GOOD * 3], "indexed", None)):
        path, _ = pdf(texts, [None, None])
        doc = models.Document(filename="letter.pdf", filepath=path, workspace_id=ws.id, file_type="pdf", status="uploading")
        db.add(doc); db.commit()
        D._index_document_background(doc.id, ws.id, user.id, path)
        db.refresh(doc)
        assert doc.status == status and (words in doc.error_message if words else not doc.error_message), doc.error_message
    db.close()


def test_the_knowledge_base(pdf, tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.chroma_store import open_chroma
    from app.core.protection import protection
    from app.db.session import Base
    from app.services.kb_service import kb_service
    from app.services.llm_service import llm_service
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts: [[1.0] * 4 for _ in texts])
    monkeypatch.setattr(rag_service, "chroma_client", open_chroma(str(tmp_path / "chroma")))
    monkeypatch.setattr(protection, "vector_mode", lambda: "chroma")
    engine = create_engine(f"sqlite:///{tmp_path / 'kb.db'}")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = models.User(username="owner", hashed_password="x")
    db.add(user); db.commit()
    pdf([BROKEN], [None])
    folder = kb_service.add_folder(db, user.id, str(tmp_path / "kb"))
    (tmp_path / "kb").mkdir()
    (tmp_path / "letter.pdf").rename(tmp_path / "kb" / "letter.pdf")
    kb_service.sync_folder(db, folder.id)
    doc = db.query(models.KnowledgeBaseDocument).one()
    assert (doc.status, doc.error_message) == ("failed", T.UNREADABLE)
    db.close()
