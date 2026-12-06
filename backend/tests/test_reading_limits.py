"""Files from strangers: limits that hold for a file as a whole, and normal large files that are read as before."""
import io
import time
import zipfile

import pytest

from app.services import book_formats as bf
from app.services import ocr_service as ocr_module
from app.services.ocr_service import OcrService
from app.services.rag_service import HTMLTextExtractor, rag_service

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


@pytest.fixture(autouse=True)
def plain_chunks(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "RAG_CHUNKING_STRATEGY", "recursive")     # no embeddings needed to cut the text


def _read(path):
    return rag_service._process_file_to_chunks(str(path))[0]


def _docx(path, main="word/document.xml", body="", extra=()):
    import docx
    buf = io.BytesIO()
    docx.Document().save(buf)
    src = zipfile.ZipFile(buf)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n in src.namelist():
            if n == "word/document.xml":
                continue
            d = src.read(n).replace(b"/word/document.xml", b"/" + main.encode()).replace(b'"word/document.xml', b'"' + main.encode())
            z.writestr(n, d)
        z.writestr(main, f'<?xml version="1.0"?><w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>')
        for n, d in extra:
            z.writestr(n, d)
    return path


TEXT = "<w:p><w:r><w:t>The rent is 400 EUR and is due on 1 March.</w:t></w:r></w:p>"


def test_the_parts_of_a_word_file_count_together_wherever_they_lie(tmp_path, monkeypatch):
    with zipfile.ZipFile(_docx(tmp_path / "plain.docx", body=TEXT)) as z:
        plain = sum(i.file_size for i in z.infolist())
    for main in ("word/document.xml", "word/worksheets/document.xml", "xl/worksheets/sheet1.xml", "word/media.png", "word/a.bin"):
        assert "400 EUR" in _read(_docx(tmp_path / "ok.docx", main, TEXT))[0], main
        with monkeypatch.context() as m:
            m.setitem(bf.MAX_ITEMS, "docx", 20_000)
            with pytest.raises(bf.BookFormatError, match="too large"):
                _read(_docx(tmp_path / "many.docx", main, TEXT + "<w:p/>" * 20_000))
        with monkeypatch.context() as m:
            m.setattr(bf, "MAX_XML", plain + 100_000)
            with pytest.raises(bf.BookFormatError, match="too large"):
                _read(_docx(tmp_path / "long.docx", main, TEXT + f"<w:p><w:r><w:t>{'x' * 200_000}</w:t></w:r></w:p>"))
    # several parts, each of them small enough
    with monkeypatch.context() as m:
        m.setattr(bf, "MAX_XML", plain + 400_000)
        pad = "<!--" + "x" * 150_000 + "--><a/>"
        _read(_docx(tmp_path / "one.docx", body=TEXT, extra=[("word/one.xml", pad)]))
        with pytest.raises(bf.BookFormatError, match="too large"):
            _read(_docx(tmp_path / "three.docx", body=TEXT, extra=[(f"word/p{i}.xml", pad) for i in range(3)]))


def test_what_a_short_word_file_names_many_times_is_counted(tmp_path, monkeypatch):
    cell = "<w:tc><w:tcPr>{}</w:tcPr>" + TEXT + "</w:tc>"
    for n in ("300000000", "+300000000", "9" * 30):
        with pytest.raises(bf.BookFormatError, match="too large"):
            _read(_docx(tmp_path / "span.docx", body="<w:tbl><w:tr>" + cell.format(f'<w:gridSpan w:val="{n}"/>') + "</w:tr></w:tbl>"))
    assert "400 EUR" in _read(_docx(tmp_path / "span.docx", body="<w:tbl><w:tr>" + cell.format('<w:gridSpan w:val="3"/>') + "</w:tr></w:tbl>"))[0]
    monkeypatch.setattr(bf, "MAX_TEXT", 100_000)
    rows = '<w:tr><w:tc><w:tcPr><w:vMerge w:val="restart"/></w:tcPr><w:p><w:r><w:t>' + "word " * 1000 + "</w:t></w:r></w:p></w:tc></w:tr>"
    rows += '<w:tr><w:tc><w:tcPr><w:vMerge/></w:tcPr><w:p/></w:tc></w:tr>' * 60
    with pytest.raises(bf.BookFormatError, match="too large"):
        _read(_docx(tmp_path / "merge.docx", body=f"<w:tbl>{rows}</w:tbl>"))


def test_an_office_file_with_entities_is_refused(tmp_path):
    p = _docx(tmp_path / "e.docx", body=TEXT, extra=[("word/styles2.xml", '<!DOCTYPE a [<!ENTITY b "bbbb">]><a>&b;</a>')])
    with pytest.raises(bf.BookFormatError, match="damaged"):
        _read(p)
    # a part that cannot be counted counts as many as it can hold; a small one does not disturb
    assert "400 EUR" in _read(_docx(tmp_path / "broken.docx", body=TEXT, extra=[("word/other.xml", "<a><b>")]))[0]


def _xlsx(path, rows, shared="<si><t>x</t></si>", sheets=1, types="", rels=""):
    names = range(1, sheets + 1)
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                   f'<Override PartName="/xl/workbook.xml" ContentType="{ct}sheet.main+xml"/><Override PartName="/xl/sharedStrings.xml" ContentType="{ct}sharedStrings+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{ct}worksheet+xml"/>' for i in names) + types + "</Types>")
        z.writestr("_rels/.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{r}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{S}" xmlns:r="{r}"><sheets>' + "".join(f'<sheet name="S{i}" sheetId="{i}" r:id="rId{i}"/>' for i in names) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{i}" Type="{r}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in names)
                   + f'<Relationship Id="rId90" Type="{r}/sharedStrings" Target="sharedStrings.xml"/>{rels}</Relationships>')
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{S}">{shared}</sst>')
        for i in names:
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'<worksheet xmlns="{S}"><sheetData>{rows}</sheetData></worksheet>')
    return path


def _rows(n, cols=2):
    return "".join(f'<row r="{i}">' + "".join(f'<c r="{"ABCDEF"[k]}{i}" t="s"><v>0</v></c>' for k in range(cols)) + "</row>" for i in range(1, n + 1))


def test_the_characters_of_an_excel_file_are_counted_over_all_sheets(tmp_path, monkeypatch):
    text = "<si><t>" + "A" * 1000 + "</t></si>"
    monkeypatch.setattr(bf, "MAX_TEXT", 100_000)
    assert _read(_xlsx(tmp_path / "ok.xlsx", _rows(40), text))
    with pytest.raises(bf.BookFormatError, match="too large"):
        _read(_xlsx(tmp_path / "rows.xlsx", _rows(60), text))
    with pytest.raises(bf.BookFormatError, match="too large"):           # each sheet would be small enough
        _read(_xlsx(tmp_path / "sheets.xlsx", _rows(40), text, sheets=2))
    monkeypatch.setattr(bf, "MAX_TEXT", 10_000_000)
    monkeypatch.setattr(bf, "MAX_CELLS", 100)
    with pytest.raises(bf.BookFormatError, match="too large"):
        _read(_xlsx(tmp_path / "cells.xlsx", _rows(20), sheets=2))


def test_the_knowledge_base_counts_them_too(tmp_path, monkeypatch):
    from app.services import kb_service
    seen = []
    real = bf.sheet_rows
    monkeypatch.setattr(bf, "sheet_rows", lambda sheet, budget: seen.append(budget) or real(sheet, budget))
    monkeypatch.setattr(bf, "MAX_TEXT", 50_000)
    from kb_index import kb_chunks
    ok, _text, error = kb_chunks(_xlsx(tmp_path / "s.xlsx", _rows(40), "<si><t>" + "A" * 1000 + "</t></si>", sheets=2), "xlsx", monkeypatch)
    assert not ok and "too large" in error and len(set(map(id, seen))) == 1
    assert kb_service.HTMLTextExtractor is HTMLTextExtractor


def test_one_row_and_what_stands_outside_of_the_rows_are_limited(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "MAX_ROW_ITEMS", 5000)
    monkeypatch.setattr(bf, "MAX_SHEET_ITEMS", 5000)
    assert _read(_xlsx(tmp_path / "ok.xlsx", _rows(2000)))     # 2000 rows of 5 to 8 items
    for rows in ("<row>" + "<c/>" * 6000 + "</row>", "<row/>" * 6000, "<row>" * 6000 + "</row>" * 6000, "<x/>" * 6000):
        with pytest.raises(bf.BookFormatError, match="too large"):
            bf.check_office(_xlsx(tmp_path / "bad.xlsx", rows), "xlsx")
    monkeypatch.setattr(bf, "MAX_ROW_TEXT", 1000)
    with pytest.raises(bf.BookFormatError, match="too large"):
        bf.check_office(_xlsx(tmp_path / "t.xlsx", f'<row><c t="inlineStr"><is><t>{"a" * 2000}</t></is></c></row>'), "xlsx")


def test_only_a_sheet_is_read_row_by_row(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "MAX_XML", 60_000)
    big = _rows(1500)
    bf.check_office(_xlsx(tmp_path / "ok.xlsx", big), "xlsx")
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    for more in ({"types": f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{ct}sharedStrings+xml"/>'},
                 {"rels": f'<Relationship Id="rId91" Type="{r}/chartsheet" Target="worksheets/sheet1.xml"/>'}):
        with pytest.raises(bf.BookFormatError, match="too large"):
            bf.check_office(_xlsx(tmp_path / "x.xlsx", big, **more), "xlsx")
    with pytest.raises(bf.BookFormatError, match="too large"):     # the texts of the cells are kept
        bf.check_office(_xlsx(tmp_path / "s.xlsx", "", "<si><t>abcdefgh</t></si>" * 4000), "xlsx")
    with pytest.raises(bf.BookFormatError, match="too large"):     # a Word file has no sheets
        bf.check_office(_xlsx(tmp_path / "x.docx", big), "docx")


def test_normal_large_files_are_read_as_before(tmp_path):
    import docx
    import openpyxl
    d = docx.Document()
    for page in range(300):
        d.add_heading(f"Section {page + 1}", 2)
        for k in range(9):
            para = d.add_paragraph()
            for r in range(8):
                run = para.add_run(f"The tenant pays the amount of {page}.{k}{r} EUR on the first of the month. ")
                run.bold = r == 3
        if page % 20 == 0:
            t = d.add_table(rows=6, cols=4)
            for i, row in enumerate(t.rows):
                for j, c in enumerate(row.cells):
                    c.text = f"Item {page}-{i}-{j}"
            t.cell(0, 0).merge(t.cell(0, 2))
    p = tmp_path / "book.docx"
    d.save(p)
    chunks, metas, _ = rag_service._process_file_to_chunks(str(p))
    text = "\n".join(chunks) + str(metas)
    assert [x for x in ("Section 300", "299.87 EUR", "Item 280-5-3", "Item 0-1-3") if x not in text] == []
    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet("Year")
    for i in range(50_000):
        ws.append([i, f"Customer {i}", i * 1.5, "open", f"Invoice number {i}, due in March"])
    p = tmp_path / "table.xlsx"
    wb.save(p)
    started = time.monotonic()
    text = "\n".join(_read(p))
    assert "Customer 49999" in text and "Invoice number 25000" in text
    assert time.monotonic() - started < 120


# ---------------------------------------------------------------------------------------------------- pages
def _html(page):
    e = HTMLTextExtractor()
    e.feed(page)
    return e


@pytest.mark.parametrize("page, shown, gone", [
    # what is left out in HTML: </p>, </li>, </td>, </tr>, </head>, </option>
    ("<div style='display:none'><ul><li>a<li>b</ul><p>preheader</div><p>The invoice is 128 EUR.</p>", ["128 EUR"], ["preheader"]),
    ("<table><tr><td style='display:none'>secret<td>The invoice is 128 EUR.</table>", ["128 EUR"], ["secret"]),
    ("<table><tr style='display:none'><td>secret<td>more<tr><td>The invoice is 128 EUR.</table>", ["128 EUR"], ["secret", "more"]),
    ("<ul><li style='display:none'>secret<p>still<li>The invoice is 128 EUR.</ul>", ["128 EUR"], ["secret", "still"]),
    ("<p style='display:none'>secret<p>The invoice is 128 EUR.", ["128 EUR"], ["secret"]),
    ("<p style='display:none'>secret<div>The invoice is 128 EUR.</div>", ["128 EUR"], ["secret"]),
    ("<dl><dt style='display:none'>secret<dd>The invoice is 128 EUR.</dl>", ["128 EUR"], ["secret"]),
    ("<html><head><title>T</title><body>The invoice is 128 EUR.", ["128 EUR"], []),
    ("<span style='display:none'>secret<b>x</span>The invoice is 128 EUR.", ["128 EUR"], ["secret"]),
    ("<b style='display:none'>secret<i>too</b> more</i> The invoice is 128 EUR.", ["128 EUR"], ["secret"]),
    ("<div style='display:none'><table><tr><td>x</div><p>secret</table></div><p>The invoice is 128 EUR.", ["128 EUR"], ["secret"]),
    ("</p></div></td>The invoice is 128 EUR. 5 < 6", ["128 EUR", "5 < 6"], []),
    # an element inside a hidden one stays hidden
    ("<div style='display:none'>a<p>b<p>c<table><tr><td>d<tr><td>e</table>f</div>The invoice is 128 EUR.", ["128 EUR"], ["a", "b ", "d", "e ", "f"][:1]),
    ("<div hidden><p style='display:block'>secret</p></div>The invoice is 128 EUR.", ["128 EUR"], ["secret"]),
    # white text: what counts is the background
    ("<table bgcolor='#003366'><tr><td style='color:#fff'>The invoice is 128 EUR.</td></tr></table>", ["128 EUR"], []),
    ("<div style='background-color:#003366'><p style='color:white'>The invoice is 128 EUR.</p></div>", ["128 EUR"], []),
    ("<style>.dark, td.x { color: red; background: #036 }</style><div class='dark'><p style='color:#ffffff'>The invoice is 128 EUR.</p></div>", ["128 EUR"], []),
    ("<style>@media screen { #top { background-image: url(a.png) } }</style><div id='top'><p style='color:#ffffff'>The invoice is 128 EUR.</p></div>", ["128 EUR"], []),
    ("<link rel='stylesheet' href='a.css'><div class='dark'><p style='color:#ffffff'>The invoice is 128 EUR.</p></div>", ["128 EUR"], []),
    ("<td style='color:#fff'><span style='color:#000'>The invoice is 128 EUR.</span></td>", ["128 EUR"], []),
    ("<p>The invoice is 128 EUR.</p><p style='color:#fff'>secret</p>", ["128 EUR"], ["secret"]),
    ("<body bgcolor='#ffffff'><p>The invoice is 128 EUR.</p><p style='color:#fff'>secret</p>", ["128 EUR"], ["secret"]),
    ("<p>The invoice is 128 EUR.</p><p style='color:#fff;background:#fefefe'>secret</p>", ["128 EUR"], ["secret"]),
    ("<p>The invoice is 128 EUR.</p><font color='#FFFFFF'>secret</font>", ["128 EUR"], ["secret"]),
    ("<style>body { background: white }</style><body><p>The invoice is 128 EUR.</p><p style='color:rgb(255, 255, 255)'>secret</p>", ["128 EUR"], ["secret"]),
    # newsletters set a size of zero on the table and the real one inside
    ("<table><tr><td style='font-size:0px;padding:10px'><div style='font-size:13px'>The invoice is 128 EUR.</div></td></tr></table>", ["128 EUR"], []),
    ("<div style='font-size:0'><b>secret</b><i style='font-size:200%'>secret</i></div>The invoice is 128 EUR.", ["128 EUR"], ["secret"]),
    ("<div style='visibility:hidden'>secret<p style='visibility:visible'>The invoice is 128 EUR.</p></div>", ["128 EUR"], ["secret"]),
    ("<p style='font-size:small'>The invoice is 128 EUR.</p>", ["128 EUR"], []),
])
def test_a_page_keeps_its_visible_text_and_nothing_else(page, shown, gone):
    e = _html(page)
    text = e.get_data()
    assert all(x in text for x in shown), text
    assert not any(x in text.split() or x == text for x in gone), text
    assert bool(e.hidden) == bool(gone)


def test_a_page_where_everything_is_hidden_says_so(tmp_path, monkeypatch):
    e = _html("<div style='display:none'>The invoice is 128 EUR.</div>")
    assert e.get_data() == "" and "1 hidden text part" in e.text_with_note()
    p = tmp_path / "p.html"
    p.write_text("<div style='display:none'>The invoice is 128 EUR.</div>", encoding="utf-8")
    assert "hidden text part" in _read(p)[0] and "128" not in _read(p)[0]
    from kb_index import kb_chunks
    ok, text, _ = kb_chunks(p, "html", monkeypatch)
    assert ok and "hidden text part" in text and "128" not in text
    p.write_text("<div style='display:none'><ul><li>a<li>b</ul><p>x</div><p>The invoice is 128 EUR.</p>", encoding="utf-8")
    ok, text, _ = kb_chunks(p, "html", monkeypatch)
    assert ok and "128 EUR" in text


@pytest.mark.parametrize("page", ["<div>" * 200_000 + "</p></x>" * 100_000, "<p><table>" + "<div>" * 50_000 + "</p>" * 50_000, "<li>" * 200_000, "<style>" + "a{" * 300_000 + "</style>" + "<p class=x>y" * 1000,
                                  "<b>" * 2000 + "<div>" * 2000 + "</b>" * 2000, "<style>" + "x" * 1_000_000 + "</style>x" * 1])
def test_a_page_with_many_open_elements_is_read_in_seconds(page):
    started = time.monotonic()
    _html(page).get_data()
    assert time.monotonic() - started < 20


def test_an_e_book_page_follows_the_same_rules():
    p = bf._PageText()
    p.feed("<html><body><div style='display:none'><p>secret</div><p>The chapter begins.</p><td style='font-size:0'><span style='font-size:9pt'>And goes on.</span></td></body></html>")
    text = "\n".join(t for _, t in p.texts())
    assert "chapter begins" in text and "goes on" in text and "secret" not in text and p.hidden == 1


# ------------------------------------------------------------------------------------------------- pictures
def _tiff(path, n, size=(40, 30)):
    from PIL import Image
    im = Image.new("L", size, 255)
    im.save(path, save_all=True, append_images=[im] * (n - 1))
    return str(path)


def test_what_was_read_of_a_long_fax_is_kept_and_the_document_says_what_is_missing(tmp_path, monkeypatch):
    svc = OcrService("eng")
    monkeypatch.setattr(OcrService, "_text_of_frame", lambda self, img, number, *a: ocr_module.PageText(text=f"page {number + 1}", method="ocr", page=number))
    monkeypatch.setattr(ocr_module, "MAX_FRAMES", 3)
    pages = svc.text_of_picture(_tiff(tmp_path / "f.tif", 5))
    assert [p.text for p in pages[:3]] == ["page 1", "page 2", "page 3"] and "Only the first 3 pages" in pages[3].text and len(pages) == 4
    assert len({p.page for p in pages}) == 4
    assert len(svc.text_of_picture(_tiff(tmp_path / "g.tif", 3))) == 3
    monkeypatch.setattr(ocr_module, "MAX_PIXELS", 1000)
    with pytest.raises(ValueError, match="too large"):
        svc.text_of_picture(_tiff(tmp_path / "h.tif", 1))


def test_a_very_large_picture_is_read_at_half_its_size(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr_module, "FULL_PIXELS", 1000)
    assert [f.size for f in OcrService("eng").frames(_tiff(tmp_path / "a.tif", 2))] == [(20, 15)] * 2
    from PIL import Image
    Image.new("1", (40, 30)).save(tmp_path / "b.png")
    assert [f.size for f in OcrService("eng").frames(str(tmp_path / "b.png"))] == [(20, 15)]
    assert ocr_module.MAX_PIXELS > 150_000_000     # a panorama that was read before
