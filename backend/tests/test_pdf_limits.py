"""Hostile PDF files: what a page may cost is limited, a page beyond it is left out and the document says so."""
import threading
import time
import zlib

import pytest

from app.services import ocr_service as ocr_module
from app.services import pdf_reader as pr
from app.services import untrusted
from app.services.ocr_service import OcrService
from app.services.rag_service import rag_service


def build(path, pages, extra=(), head=b""):
    """pages: [(content, box, resources)]; extra: [object bytes] from number 100 on."""
    objects = {1: b"<< /Type /Catalog /Pages 2 0 R >>", 3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"}
    kids, n = [], 10
    for content, box, resources in pages:
        data = zlib.compress(content)
        objects[n] = b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %s %s] /Contents %d 0 R /Resources << /Font << /F 3 0 R >> %s >> >>" % (str(box[0]).encode(), str(box[1]).encode(), n + 1, resources)
        objects[n + 1] = b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(data) + data + b"\nendstream"
        kids.append(b"%d 0 R" % n)
        n += 2
    base = 100_000
    for k, o in enumerate(extra):
        objects[base + k] = o
    objects[2] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(kids))
    out, places = bytearray(b"%PDF-1.7\n" + head), {}
    for number, body in sorted(objects.items()):
        places[number] = len(out)
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 1\n0000000000 65535 f \n" + b"".join(b"%d 1\n%010d 00000 n \n" % (k, v) for k, v in sorted(places.items()))
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (max(objects) + 1, xref)
    path.write_bytes(bytes(out))
    return str(path)


def stream(dictionary, data):
    z = zlib.compress(data)
    return b"<< %s /Length %d /Filter /FlateDecode >>\nstream\n" % (dictionary, len(z)) + z + b"\nendstream"


A4 = (595, 842)
TEXT = b"BT /F 12 Tf 72 700 Td (The rent is 400 EUR.) Tj ET\n"


def _read(path):
    return "\n".join(rag_service._process_file_to_chunks(path)[0])


@pytest.fixture(autouse=True)
def plain(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "RAG_CHUNKING_STRATEGY", "recursive")


def test_a_page_of_any_size_is_drawn_small(tmp_path):
    for box, most in ((A4, 3600), ((14400, 14400), 6000), ((200000, 10), 6000), ((1000000, 1000000), 6000), ((3, 3), 20)):
        with pr.open(build(tmp_path / "a.pdf", [(TEXT, box, b"")])) as doc:
            im = doc[0].image(300, 6000)
            assert max(im.size) <= most and im.size[0] * im.size[1] <= pr.MAX_AREA + 10_000, (box, im.size)
            assert min(im.size) >= 1
    with pr.open(build(tmp_path / "a4.pdf", [(TEXT, A4, b"")])) as doc:
        assert max(doc[0].image(300, 6000).size) > 3400, "A4 as before (300 dpi)"
        assert doc[0].image(300).size == doc[0].image(300, 6000).size


def test_a_picture_that_needs_too_much_memory_is_not_drawn(tmp_path, monkeypatch):
    rendered = []
    real = pr.pdfium.PdfPage.render
    monkeypatch.setattr(pr.pdfium.PdfPage, "render", lambda self, *a, **k: rendered.append(1) or real(self, *a, **k))
    big = stream(b"/Type /XObject /Subtype /Image /Width 40000 /Height 40000 /ColorSpace /DeviceRGB /BitsPerComponent 8", b"\0" * 100_000)
    small = stream(b"/Type /XObject /Subtype /Image /Width 100 /Height 100 /ColorSpace /DeviceRGB /BitsPerComponent 8", b"\0" * 30_000)
    for image, ok in ((big, False), (small, True)):
        with pr.open(build(tmp_path / "p.pdf", [(b"q 500 0 0 500 0 0 cm /I Do Q", A4, b"/XObject << /I 100000 0 R >>")], [image])) as doc:
            if ok:
                doc[0].image(100)
            else:
                with pytest.raises(pr.TooComplex):
                    doc[0].image(100)
    assert rendered == [1]
    # in a form, and many of them
    form = stream(b"/Type /XObject /Subtype /Form /BBox [0 0 600 900] /Resources << /XObject << /I 100000 0 R >> >>", b"q 500 0 0 500 0 0 cm /I Do Q")
    with pr.open(build(tmp_path / "f.pdf", [(b"/G Do", A4, b"/XObject << /G 100001 0 R >>")], [big, form])) as doc:
        with pytest.raises(pr.TooComplex):
            doc[0].image(100)


def test_a_page_with_too_much_on_it_is_left_out_and_the_others_are_read(tmp_path, monkeypatch):
    monkeypatch.setattr(pr, "MAX_OBJECTS", 3000)
    monkeypatch.setattr(pr, "MAX_CHARS", 5000)
    many = b"BT /F 12 Tf 72 700 Td (x) Tj ET\n" * 4000
    long = b"BT /F 1 Tf 72 700 Td (" + b"word " * 2000 + b") Tj ET\n"
    started = time.monotonic()
    text = _read(build(tmp_path / "m.pdf", [(TEXT, A4, b""), (many, A4, b""), (long, A4, b""), (TEXT.replace(b"400", b"500"), A4, b"")]))
    assert "400 EUR" in text and "500 EUR" in text and "Page 2 of this file was left out" in text and "Page 3 of this file was left out" in text
    assert time.monotonic() - started < 30


def test_forms_in_forms_count_each_time_they_are_drawn(tmp_path, monkeypatch):
    monkeypatch.setattr(pr, "MAX_OBJECTS", 2000)
    forms = []
    for level in range(6):       # 6 levels of 6: 46,656 texts in a file of a few KB
        inner = b"/N Do " * 6 if level < 5 else TEXT
        res = b"/XObject << /N %d 0 R >>" % (100_001 + level) if level < 5 else b""
        forms.append(stream(b"/Type /XObject /Subtype /Form /BBox [0 0 600 900] /Resources << /Font << /F 3 0 R >> %s >>" % res, inner))
    with pr.open(build(tmp_path / "f.pdf", [(b"/N Do " * 6, A4, b"/XObject << /N 100000 0 R >>")], forms)) as doc:
        with pytest.raises(pr.TooComplex):
            doc[0].text()
        with pytest.raises(pr.TooComplex):
            doc[0].shapes()


def test_a_long_actual_text_is_not_copied_for_every_letter(tmp_path):
    long = b"\\376\\377" + b"\\006\\047" * 100_000
    content = b"/Span << /ActualText (%s) >> BDC BT /F 12 Tf 72 700 Td " % long + b"(a) Tj " * 300 + b"ET EMC " + TEXT
    started = time.monotonic()
    with pr.open(build(tmp_path / "t.pdf", [(content, A4, b"")])) as doc:
        text = doc[0].text()
    assert "400 EUR" in text and len(text) < 70_000 and time.monotonic() - started < 10


def test_a_wide_gap_is_not_filled_with_spaces_without_end(tmp_path):
    content = b"BT /F 1 Tf 1 10 Td (a ) Tj ET\nBT /F 1 Tf 1 0 0 1 1 5 Tm [(a ) -900000000 (b)] TJ ET\n"
    started = time.monotonic()
    with pr.open(build(tmp_path / "g.pdf", [(content, (10_000_000, 100), b"")])) as doc:
        assert len(doc[0].text()) < 5000
    assert time.monotonic() - started < 10


def test_a_grid_and_paths_of_any_size_take_no_minutes(tmp_path, monkeypatch):
    grid = b"".join(b"%d 0 m %d 800 l S\n" % (x, x) for x in range(0, 2400, 4)) + b"".join(b"0 %d m 2400 %d l S\n" % (y, y) for y in range(0, 800, 4))
    started = time.monotonic()
    with pr.open(build(tmp_path / "g.pdf", [(grid + TEXT, (2400, 800), b"")])) as doc:
        doc[0].has_table()
    assert time.monotonic() - started < 25
    normal = b"".join(b"%d 100 m %d 400 l S\n" % (x, x) for x in (100, 200, 300)) + b"".join(b"100 %d m 300 %d l S\n" % (y, y) for y in (100, 200, 300, 400)) + b"BT /F 12 Tf 120 150 Td (Cell) Tj ET\n"
    with pr.open(build(tmp_path / "n.pdf", [(normal, A4, b"")])) as doc:
        assert doc[0].has_table() is True
    monkeypatch.setattr(pr, "MAX_SEGMENTS", 1000)
    with pr.open(build(tmp_path / "s.pdf", [(b"0 0 m " + b"1 1 l 2 2 l " * 2000 + b"S", A4, b"")])) as doc:
        with pytest.raises(pr.TooComplex):
            doc[0].shapes()


def test_white_text_before_very_many_areas_is_judged_in_a_moment(tmp_path, monkeypatch):
    monkeypatch.setattr(pr, "MAX_FILLS", 50)
    content = b"0 0 0 rg 0 600 595 200 re f\n" + b"0 0 0 rg 1 1 2 2 re f\n" * 3000 + b"1 1 1 rg " + TEXT
    with pr.open(build(tmp_path / "w.pdf", [(content, A4, b"")])) as doc:
        assert len(doc[0].fills()) == 50
        text, hidden = untrusted.pdf_page_text(doc[0])
    assert "400 EUR" in text and hidden == 0, "the large area behind it is one of those looked at"


def test_pages_with_nothing_on_them_are_not_turned_into_pictures(tmp_path, monkeypatch):
    drawn = []
    monkeypatch.setattr(OcrService, "_text_of_frame", lambda self, img, n, *a: drawn.append(n) or ocr_module.PageText(text=f"scan {n}", method="ocr", page=n))
    monkeypatch.setattr(pr, "MAX_SCANNED", 2)
    mark = b"0 0 0 rg 10 10 50 50 re f"
    path = build(tmp_path / "b.pdf", [(b"", A4, b"")] * 200 + [(mark, A4, b"")] * 5)
    text = _read(path)
    assert drawn == [200, 201] and "scan 200" in text and text.count("Only the first 2 scanned pages") == 1
    monkeypatch.setattr(pr, "MAX_PAGES", 100)
    with pytest.raises(pr.PdfError, match="more than 100 pages"):
        _read(path)


def test_a_file_without_an_end_is_looked_through_once(tmp_path):
    good = build(tmp_path / "g.pdf", [(TEXT, A4, b"")])
    data = open(good, "rb").read()
    cut = tmp_path / "cut.pdf"
    cut.write_bytes(data[:data.rindex(b"xref")])
    with pr.open(str(cut)) as doc:
        assert "400 EUR" in doc[0].text()
    for bad in (b"1 0 obj " * 3_000_000, b"/Type /Catalog " * 1_000_000, b"9 " * 5_000_000 + b"/Type /Catalog"):
        p = tmp_path / "bad.pdf"
        p.write_bytes(b"%PDF-1.7\n" + bad)
        started = time.monotonic()
        with pytest.raises(pr.PdfError):
            pr.open(str(p))
        assert time.monotonic() - started < 15


def test_a_page_that_takes_very_long_does_not_stop_the_others_for_good(tmp_path, monkeypatch):
    path = build(tmp_path / "a.pdf", [(TEXT, A4, b"")])
    monkeypatch.setattr(pr, "LOCK_SECONDS", 0.3)
    held, go = threading.Event(), threading.Event()

    def slow():
        with pr._LOCK:
            held.set()
            go.wait(20)
    t = threading.Thread(target=slow)
    t.start()
    held.wait(5)
    started = time.monotonic()
    try:
        with pytest.raises(pr.PdfBusy, match="takes very long"):
            pr.open(path)
        assert time.monotonic() - started < 5
    finally:
        go.set()
        t.join()
    with pr.open(path) as doc:
        assert "400 EUR" in doc[0].text()
        with pr._LOCK:
            with pr._LOCK:     # the same thread may come again
                assert len(doc) == 1


def test_an_outline_has_an_end(tmp_path, monkeypatch):
    class Mark:
        level = 0

        def get_dest(self):
            return None

        def get_title(self):
            return "x"
    with pr.open(build(tmp_path / "o.pdf", [(TEXT, A4, b"")])) as doc:
        monkeypatch.setattr(doc._pdf, "get_toc", lambda: iter(lambda: Mark(), None), raising=False)
        monkeypatch.setattr(pr, "MAX_OUTLINE", 50)
        assert len(doc.outline()) == 50
