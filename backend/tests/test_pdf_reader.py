"""Reading PDF files with PDFium (services/pdf_reader.py): lines, columns, turned pages, hidden layers, form values,
passwords, broken files, outline, tables and page images. The letters of the scenario kit are read in test_release55*."""
import os
import threading

import pytest

from app.services import document_health, pdf_reader, untrusted
from app.services.llm_service import describe_indexing_error
from app.services.rag_service import rag_service
from app.services.summaries import _pdf_toc
from tools.pdf_writer import Pdf

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
PDF = os.path.join(FIXTURES, "pdf")


def made(tmp_path, build, name="a.pdf") -> str:
    doc = Pdf()
    build(doc)
    path = str(tmp_path / name)
    doc.save(path)
    return path


def text(path, page=0) -> str:
    with pdf_reader.open(path) as doc:
        return doc[page].text()


def test_every_cell_of_a_table_row_is_a_line_and_words_stay_together(tmp_path):
    def build(doc):
        p = doc.page()
        p.text(72, 72, "Grundpreis Strom")
        p.text(300, 72, "63,40 EUR")
        p.text(72, 90, "Summe")
        p.text(300, 90, "63,40 EUR")
        p.text(72, 130, "Zahlbar bis")
        p.text(72 + 60, 130, "15.12.2026")  # a gap of a space: one line
    assert text(made(tmp_path, build)).splitlines() == [
        "Grundpreis Strom", "63,40 EUR", "Summe", "63,40 EUR", "Zahlbar bis 15.12.2026"]


def test_two_columns_are_read_one_after_the_other(tmp_path):
    def build(doc):
        p = doc.page()
        for x, word in ((60, "links"), (320, "rechts")):
            for i in range(5):
                p.text(x, 80 + 16 * i, f"{word} {i}")
    assert text(made(tmp_path, build)).splitlines() == [f"{w} {i}" for w in ("links", "rechts") for i in range(5)]


def test_a_row_of_spaces_keeps_one_line(tmp_path):
    path = made(tmp_path, lambda doc: doc.page().text(72, 72, "Lohnsteuer          512,33 EUR"))
    line = text(path).splitlines()
    assert len(line) == 1 and line[0].split() == ["Lohnsteuer", "512,33", "EUR"] and "   " in line[0]


@pytest.mark.parametrize("turn", [90, 180, 270])
def test_a_turned_page_is_read_in_the_order_it_was_written(tmp_path, turn):
    import pypdfium2

    path = made(tmp_path, lambda doc: [p.text(72, 72 + 20 * i, f"Zeile {i}") for p in [doc.page(300, 500)] for i in range(4)])
    pdf = pypdfium2.PdfDocument(path)
    pdf[0].set_rotation(turn)
    turned = str(tmp_path / "turned.pdf")
    pdf.save(turned)
    pdf.close()
    assert text(turned).splitlines() == [f"Zeile {i}" for i in range(4)]
    with pdf_reader.open(turned) as doc:
        assert doc[0].image(72).size == ((500, 300) if turn in (90, 270) else (300, 500))


def test_text_nobody_sees_is_left_out_and_counted(tmp_path):
    def build(doc):
        p = doc.page()
        p.text(72, 72, "Rechnung 63,40 EUR")
        p.text(72, 100, "white words", color=(1, 1, 1))
        p.text(72, 130, "tiny words", 1)
        p.text(72, 160, "transparent words", alpha=0.02)
        p.text(72, 190, "invisible words", invisible=True)
        p.text(72, 2000, "far below the page")
        p.rect(60, 240, 400, 280, fill=(0, 0, 0.4))
        p.text(72, 262, "white on blue", color=(1, 1, 1))
    with pdf_reader.open(made(tmp_path, build)) as doc:
        assert untrusted.pdf_page_text(doc[0]) == ("Rechnung 63,40 EUR\nwhite on blue", 4)
        assert "far below" not in doc[0].text()


def test_the_invisible_text_layer_of_a_scan_is_not_trusted(tmp_path):
    from PIL import Image

    def build(doc):
        p = doc.page()
        p.image(Image.new("L", (200, 280), 255))
        p.text(72, 72, "what another program read", invisible=True)
    with pdf_reader.open(made(tmp_path, build)) as doc:
        assert untrusted.pdf_page_text(doc[0]) == ("", 1)  # OCR of our own reads the page


def test_form_values_and_notes_are_read():
    assert text(os.path.join(PDF, "form.pdf")).split("\n")[:3] == ["Antrag", "Christian Muster", "1.234,56"]
    assert "Notiz im Freitext" in text(os.path.join(PDF, "form.pdf"))


def test_a_password_to_open_is_found_and_a_password_for_changes_does_not_matter(monkeypatch):
    with pdf_reader.open(os.path.join(PDF, "locked.pdf")) as doc:
        assert doc.needs_pass and len(doc) == 0
        with pytest.raises(pdf_reader.PdfError):
            doc.readable_pages()
        with pytest.raises(pdf_reader.PdfError):
            doc[0]
    with pytest.raises(Exception, match="document closed or encrypted"):  # indexing fails, the document is not "empty"
        rag_service._process_file_to_chunks(os.path.join(PDF, "locked.pdf"))
    assert document_health.inspect_pdf(os.path.join(PDF, "locked.pdf"))["encrypted"] is True
    with pdf_reader.open(os.path.join(PDF, "owner.pdf")) as doc:
        assert not doc.needs_pass and "1.234,56 EUR" in doc[0].text()


@pytest.mark.parametrize("data", [b"", b"just text", b"%PDF-1.7\nnothing more", b"\x89PNG\r\n\x1a\n" + b"\0" * 500])
def test_what_is_no_pdf_is_an_error_people_understand(tmp_path, data):
    path = tmp_path / "uploads" / "426583b5_fake.pdf"
    path.parent.mkdir()
    path.write_bytes(data)
    with pytest.raises(pdf_reader.PdfError) as e:
        pdf_reader.open(str(path))
    said = describe_indexing_error(e.value)
    assert said.startswith("This file could not be opened as PDF") and "uploads" not in said


def test_a_damaged_index_table_is_repaired(tmp_path):
    path = made(tmp_path, lambda doc: doc.page().text(72, 72, "Rechnung 4711"))
    data = open(path, "rb").read()
    for broken in (data[:data.rfind(b"xref\n0")], b"\n junk before\n" + data, data + b"\0" * 2000):
        with open(path, "wb") as f:
            f.write(broken)
        assert text(path) == "Rechnung 4711\n"


def test_the_outline_gives_the_chapters(tmp_path):
    def build(doc):
        for _ in range(3):
            doc.page()
        doc.outline = [(1, "Erstes Kapitel", 1), (2, "Unterpunkt", 2), (1, "Zweites Kapitel", 3)]
    path = made(tmp_path, build)
    with pdf_reader.open(path) as doc:
        assert doc.outline() == [(1, "Erstes Kapitel", 1), (2, "Unterpunkt", 2), (1, "Zweites Kapitel", 3)]
    assert _pdf_toc(path) == [("Erstes Kapitel", 1), ("Zweites Kapitel", 3)]


def test_a_frame_or_one_column_is_no_table(tmp_path):
    def build(doc):
        p = doc.page()
        p.rect(50, 50, 500, 700)
        p.text(72, 100, "ein Rahmen")
        q = doc.page()
        for i in range(4):
            q.rect(50, 50 + 30 * i, 500, 80 + 30 * i)
            q.text(60, 70 + 30 * i, f"Zeile {i}")
        r = doc.page()
        for i in range(2):
            for k in range(2):
                r.rect(50 + 100 * k, 50 + 30 * i, 150 + 100 * k, 80 + 30 * i)
                r.text(60 + 100 * k, 70 + 30 * i, f"Z{i}S{k}")
        s = doc.page()  # a grid without text: a form to fill in by hand, or a drawing
        for k in range(3):
            s.rect(50 + 100 * k, 50, 150 + 100 * k, 80)
    assert document_health.inspect_pdf(made(tmp_path, build))["table_pages"] == [3]


def test_persian_and_arabic_lines_are_in_reading_order_with_their_joiners_and_marks():
    with pdf_reader.open(os.path.join(FIXTURES, "pdf", "fa.pdf")) as doc:
        lines = untrusted.pdf_page_text(doc[0])[0].splitlines()
        assert doc[0].text().splitlines() == lines  # the document view shows the same
    assert "\u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628 (\u0646\u0645\u0648\u0646\u0647)" in lines[0]  # "surat-hesab (nemune)", with the joiner
    assert any("\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644" in x for x in lines)  # 751,000 rial: one ligature glyph
    assert any("\u0628\u0631\u0646\u0627\u0645\u0647\u0654" in x for x in lines)  # "barname-ye": the mark behind its letter
    kit = os.path.join(FIXTURES, "scenario_kit_261", "ar_pdf", "02-shabakat-al-ufuq-tadhkir-thani.pdf")
    with pdf_reader.open(kit) as doc:
        page = untrusted.pdf_page_text(doc[0])[0]
    assert "\u0627\u0644\u062d\u062f\u0651\u0627\u062f" in page  # "al-Haddad": all its letters
    assert "\u0622\u062e\u0631 \u0645\u0648\u0639\u062f" in page and "\u0622\u0622" not in page  # a letter of two glyphs comes once


def test_several_threads_read_at_once():
    path = os.path.join(FIXTURES, "scenario_kit_261", "ar_pdf", "02-shabakat-al-ufuq-tadhkir-thani.pdf")
    expected, seen, errors = text(path), [], []

    def read():
        try:
            for _ in range(5):
                with pdf_reader.open(path) as doc:
                    seen.append(doc[0].text() == expected and doc[0].image(40).size[0] > 0)
        except Exception as e:  # pragma: no cover
            errors.append(e)
    threads = [threading.Thread(target=read) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and len(seen) == 30 and all(seen)
