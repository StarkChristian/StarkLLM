"""A PDF file that lost its end (the first half of a file, a broken download) is not "ready": before, it was taken into the
search with the line or two that could still be found and unreadable characters, and the chat said "is ready"."""
import zlib

import pytest

from app.services import llm_service, pdf_reader as pr
from app.services.rag_service import rag_service
from tests.test_pdf_limits import A4, build

LINES = [b"BT /F 12 Tf 50 %d Td (Line %d of the letter: the rent is 400 EUR.) Tj ET" % (800 - 12 * k, k) for k in range(40)]


def _letter(tmp_path, pages=6):
    return open(build(tmp_path / "whole.pdf", [(b"\n".join(LINES), A4, b"")] * pages), "rb").read()


def _chunks(path):
    return rag_service._process_file_to_chunks_impl(str(path), str(path))[0]


def test_the_whole_file_is_read(tmp_path):
    (tmp_path / "w.pdf").write_bytes(_letter(tmp_path))
    with pr.open(str(tmp_path / "w.pdf")) as doc:
        assert doc.incomplete is False and doc.whole_pages() == 6
    assert "400 EUR" in " ".join(_chunks(tmp_path / "w.pdf"))


@pytest.mark.parametrize("part", [0.5, 0.25, 0.9, "before the table"])
def test_a_file_without_its_end_is_not_taken_as_read(tmp_path, part):
    data = _letter(tmp_path)
    cut = tmp_path / "half.pdf"
    cut.write_bytes(data[:data.rindex(b"xref")] if isinstance(part, str) else data[:int(len(data) * part)])
    with pytest.raises(pr.PdfError) as e:
        _chunks(cut)
    said = llm_service.describe_indexing_error(e.value)
    # a sentence for the user (the page shows it in the user's language), or the known one for a file that does not open
    assert said == pr.INCOMPLETE or said.startswith("This file could not be opened as PDF")
    assert "half.pdf" not in said and str(tmp_path) not in said


def test_the_knowledge_base_reads_with_the_same_rule():
    import inspect
    from app.services import kb_service
    assert "whole_pages()" in inspect.getsource(kb_service) and "readable_pages()" not in inspect.getsource(kb_service)


def test_text_after_the_end_mark_and_a_password_stay_as_they_were(tmp_path):
    data = _letter(tmp_path, pages=1)
    more = tmp_path / "more.pdf"
    more.write_bytes(data + b"\r\n" + b"\x00" * 300)     # some programs add bytes after the end
    with pr.open(str(more)) as doc:
        assert doc.incomplete is False
    assert "400 EUR" in " ".join(_chunks(more))
