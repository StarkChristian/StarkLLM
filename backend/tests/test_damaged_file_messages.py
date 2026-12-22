"""A cut off, damaged or renamed file is named as such, not with the words of the library that could not open it."""
import io
import os
import zipfile

import pytest

from app.services.llm_service import DAMAGED_FILE, LOCKED_FILE, describe_indexing_error
from app.services.rag_service import rag_service


def docx(tmp_path):
    import docx as d
    doc = d.Document()
    for i in range(60):
        doc.add_paragraph(f"Paragraph {i}: please pay 84.20 EUR by 5 December 2027. " * 6)
    path = tmp_path / "ok.docx"
    doc.save(path)
    return path.read_bytes()


def xlsx(tmp_path):
    import openpyxl
    wb = openpyxl.Workbook()
    for i in range(400):
        wb.active.append([f"row {i}", i, "text " * 5])
    path = tmp_path / "ok.xlsx"
    wb.save(path)
    return path.read_bytes()


def without(data, name):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for item in src.namelist():
            if item != name:
                dst.writestr(item, src.read(item))
    return out.getvalue()


def flipped(data, at=0.5):
    """The same length, some bytes in the middle changed."""
    i = int(len(data) * at)
    return data[:i] + bytes(b ^ 0xFF for b in data[i:i + 400]) + data[i + 400:]


def message(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    with pytest.raises(Exception) as e:
        rag_service._process_file_to_chunks(str(path))
    return describe_indexing_error(e.value)


CASES = {
    "cut.docx": lambda t: docx(t)[:5000], "text.docx": lambda t: bytes(range(256)) * 4, "empty.docx": lambda t: b"",
    "no-content.docx": lambda t: without(docx(t), "word/document.xml"), "no-types.docx": lambda t: without(docx(t), "[Content_Types].xml"),
    "cut.xlsx": lambda t: xlsx(t)[:4000], "text.xlsx": lambda t: bytes(range(256)) * 4, "no-book.xlsx": lambda t: without(xlsx(t), "xl/workbook.xml"),
    "flipped.xlsx": lambda t: flipped(xlsx(t)), "cut.pptx": lambda t: b"PK\x03\x04" + b"x" * 300, "cut.epub": lambda t: b"PK\x03\x04" + b"x" * 300,
    "text.png": lambda t: bytes(range(256)) * 4,
}


@pytest.mark.parametrize("name", CASES)
def test_damaged_files(tmp_path, name):
    assert message(tmp_path, name, CASES[name](tmp_path)) == DAMAGED_FILE


def test_the_messages_seen_in_the_test():
    for text in ("Package not found at 'data/uploads/426583b5_letter.docx'", "\"There is no item named 'word/document.xml' in the archive\"",
                 "Truncated File Read", "Error -3 while decompressing data: invalid block type", "Bad CRC-32 for file 'xl/workbook.xml'"):
        assert describe_indexing_error(Exception(text)) == DAMAGED_FILE, text
    assert describe_indexing_error(ValueError("document closed or encrypted")) == LOCKED_FILE
    assert describe_indexing_error(ValueError("something else")) == "something else"


def test_a_pdf_with_a_password(tmp_path):
    try:
        import pymupdf as fitz
    except ImportError:
        pytest.skip("another PDF reader")
    path = tmp_path / "locked.pdf"
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "secret")
    doc.save(path, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    with pytest.raises(Exception) as e:
        rag_service._process_file_to_chunks(str(path))
    assert describe_indexing_error(e.value) == LOCKED_FILE
    assert os.path.exists(path)
