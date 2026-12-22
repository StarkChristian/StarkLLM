"""Stranger test of 2.8.4: 100 scanned pages were read for almost eight minutes without a sign of life, and a question
asked meanwhile was answered as if the document had no text. The page being read is kept (read_progress.py) and shown
in the document list; a question about documents gets a line, by rule and in its language, that names the document that
is not included yet, and the model is told never to call it empty. A failed document is not "still being read"."""
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.models import DocStatus  # noqa: E402
from app.services import read_progress, reading_notice, replaced_notice  # noqa: E402

LANGUAGES = ["en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa"]


class _Query:
    def __init__(self, rows):
        self.rows = rows

    def filter(self, *a):
        return self

    def order_by(self, *a):
        return self

    def all(self):
        return self.rows


class _Db:
    """Stands for the documents table: reading() asks for the documents of a workspace that are being read."""
    def __init__(self, *docs):
        self.docs = docs

    def query(self, *a):
        return _Query([d for d in self.docs if d.status in read_progress.IN_PROGRESS])


def doc(doc_id, name, status=DocStatus.EMBEDDING):
    return SimpleNamespace(id=doc_id, filename=name, status=status)


@pytest.fixture(autouse=True)
def _clean():
    for i in range(1, 6):
        read_progress.forget(i)
    yield
    for i in range(1, 6):
        read_progress.forget(i)


# ---- the page being read ----

def test_the_page_is_known_while_the_document_is_read_and_forgotten_after_it():
    with read_progress.track(1):
        assert read_progress.of(1) is None
        read_progress.page(12, 100)
        assert read_progress.of(1) == (12, 100)
    assert read_progress.of(1) is None


def test_pages_counts_from_one_and_gives_every_page_index():
    seen = []
    with read_progress.track(2):
        for i in read_progress.pages(3):
            seen.append((i, read_progress.of(2)))
    assert seen == [(0, (1, 3)), (1, (2, 3)), (2, (3, 3))]


def test_a_reading_that_ends_with_an_error_is_forgotten_too():
    with pytest.raises(RuntimeError):
        with read_progress.track(3):
            read_progress.page(4, 9)
            raise RuntimeError("boom")
    assert read_progress.of(3) is None


def test_outside_a_tracked_reading_nothing_is_noted():  # counter case: the KB reader and tests have no document
    read_progress.page(5, 10)
    assert all(read_progress.of(i) is None for i in range(1, 6))


def test_the_background_indexing_tracks_the_document(monkeypatch):
    from app.api import documents as D
    seen = []
    monkeypatch.setattr(D, "_set_doc_status", lambda *a, **k: None)
    monkeypatch.setattr(D, "_display_name", lambda i: "scan.pdf")
    monkeypatch.setattr(D, "_by_phone", lambda i: False)
    monkeypatch.setattr(D, "_document_exists", lambda i: True)
    monkeypatch.setattr(D, "_pages_left_out", lambda *a: None)
    monkeypatch.setenv("STARKLLM_SUMMARIES", "off")

    def add_document(*a, **k):
        for _ in read_progress.pages(4):
            pass
        seen.append(read_progress.of(4))

    monkeypatch.setattr(D.rag_service, "add_document", add_document)
    D._index_document_background(4, 1, 1, "x.pdf")
    assert seen == [(4, 4)] and read_progress.of(4) is None


def test_the_pdf_reader_notes_every_page(monkeypatch, tmp_path):
    from app.services import pdf_reader, untrusted
    from app.services.rag_service import rag_service

    class FakePdf:
        def whole_pages(self):
            return 3

        def __len__(self):
            return 3

        def __getitem__(self, n):
            return n

        def close(self):
            pass

    monkeypatch.setattr(pdf_reader, "open", lambda path: FakePdf())
    monkeypatch.setattr(untrusted, "pdf_page_text", lambda page: (f"Page {page} talks about the roof of the house and its tiles.", 0))
    seen = []
    real = read_progress.page
    monkeypatch.setattr(read_progress, "page", lambda n, total: (seen.append((n, total)), real(n, total)))
    path = tmp_path / "three.pdf"
    path.write_bytes(b"%PDF-1.4")
    with read_progress.track(5):
        rag_service._process_file_to_chunks_impl(str(path), str(path), ".pdf")
    assert seen == [(1, 3), (2, 3), (3, 3)]


# ---- the line in front of the answer ----

def test_a_question_about_documents_names_every_document_being_read():
    db = _Db(doc(1, "book.pdf"), doc(2, "scan.pdf", DocStatus.EXTRACTING))
    read_progress._pages[2] = (12, 100)
    assert reading_notice.reading(db, 1, "What is in the documents?", True) == [("book.pdf", None, None), ("scan.pdf", 12, 100)]


def test_a_failed_or_finished_document_is_not_still_being_read():  # counter case
    db = _Db(doc(1, "bad.pdf", DocStatus.FAILED), doc(2, "ok.pdf", DocStatus.INDEXED))
    assert reading_notice.reading(db, 1, "What is in the documents?", True) == []
    assert reading_notice.notice([], "en") == ""


def test_another_question_gets_no_line_unless_it_names_the_document():  # counter case
    db = _Db(doc(1, "lease-2026.pdf"))
    assert reading_notice.reading(db, 1, "How is the weather in Berlin?", False) == []
    assert reading_notice.reading(db, 1, "What does lease-2026.pdf say about the deposit?", False) == [("lease-2026.pdf", None, None)]


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_line_has_all_three_forms_in_every_language(code):
    one = reading_notice.notice([("scan.pdf", None, None)], code)
    paged = reading_notice.notice([("scan.pdf", 12, 100)], code)
    many = reading_notice.notice([("a.pdf", 1, 5), ("b.pdf", None, None)], code)
    assert "scan.pdf" in one and "12" not in one and one.endswith("\n\n")
    assert "scan.pdf" in paged and "12" in paged and "100" in paged
    assert "a.pdf" in many and "b.pdf" in many and "2" in many
    for line in (one, paged, many):
        assert "{" not in line and "}" not in line
    assert len({one, paged, many}) == 3


def test_english_wording_and_german_and_persian():
    assert reading_notice.notice([("scan.pdf", 12, 100)], "en") == \
        "\u201cscan.pdf\u201d is still being read (page 12 of 100) and is not included in this answer yet.\n\n"
    assert reading_notice.notice([("a.pdf", None, None), ("b.pdf", None, None)], "de-DE").startswith("2 Dokumente werden noch gelesen")
    assert "\u0647\u0646\u0648\u0632 \u062f\u0631 \u062d\u0627\u0644 \u062e\u0648\u0627\u0646\u062f\u0647" in reading_notice.notice([("a.pdf", None, None)], "fa")


def test_many_documents_show_three_names_and_the_count():
    items = [(f"{c}.pdf", None, None) for c in "abcde"]
    line = reading_notice.notice(items, "en")
    assert line.startswith("5 documents") and "c.pdf" in line and "d.pdf" not in line and "\u2026" in line


def test_an_unknown_language_falls_back_to_english():
    assert reading_notice.notice([("a.pdf", None, None)], "xx").startswith("\u201ca.pdf\u201d is still being read")


@pytest.mark.parametrize("code", LANGUAGES)
def test_an_earlier_answer_is_read_again_without_the_line(code):
    for items in ([("scan.pdf", 12, 100)], [("scan.pdf", None, None)], [("a.pdf", 1, 2), ("b.pdf", 3, 4)]):
        answer = reading_notice.notice(items, code) + "The roof is red."
        assert reading_notice.strip(answer) == "The roof is red."
        assert replaced_notice.strip(answer) == "The roof is red."
    assert reading_notice.strip("The roof is red.") == "The roof is red."  # counter case: nothing else is cut


def test_the_model_is_told_never_to_call_the_document_empty():
    note = reading_notice.prompt_note([("scan.pdf", 3, 9)])
    assert "scan.pdf" in note and "NEVER say" in note and "no text" in note
    assert reading_notice.prompt_note([]) == ""
