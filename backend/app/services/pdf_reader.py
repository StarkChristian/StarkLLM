"""Reading PDF files with PDFium (pypdfium2): text in lines, page images for OCR, outline, filled areas and tables.

PDFium gives the characters of a page with their place; the lines are built here. A line ends where the text moves away
from its baseline or jumps by more than 0.8 of the font size, so the cells of a table are lines of their own: the rules
that read senders, amounts and dates (facts_service, dates_service) are written for that. A gap of 0.15 to 0.8 of the
font size without a space in the file is a space. Right-to-left rows are collected and put from right to left.

PDFium must not be used by two threads at once: every call into it is made under one lock (_LOCK). OCR and everything
else that takes long happens outside of it.

    with pdf_reader.open(path) as doc:
        for page in doc:
            page.text()           # the text, one line per line
            page.lines()          # the same as dicts: lines -> spans (size, color, alpha, bbox) -> chars (c, bbox)
            page.image(300)       # a PIL image
"""
import builtins
import ctypes
import itertools
import math
import re
import threading
from typing import Dict, Iterator, List, Optional, Tuple

import pypdfium2 as pdfium
import pypdfium2.raw as c

# ---- limits for files that come from strangers (a page that is beyond one is left out, and the document says so)
MAX_PAGES = 20_000
MAX_SCANNED = 3_000            # pages of one file that are turned into pictures and read
MAX_OBJECTS = 200_000          # objects of a page, those in forms counted each time they are drawn
MAX_CHARS = 400_000            # characters of a page
MAX_SEGMENTS = 400_000         # parts of the paths of a page
MAX_ACTUAL_TEXT = 2_000        # bytes of what an object says it stands for
MAX_SPACES = 200               # spaces put into one gap
MAX_CROSSINGS = 6_000          # of lines, when tables are looked for
MAX_FILLS = 2_000              # filled areas looked at behind white text
MAX_OUTLINE = 10_000
MAX_PICTURE = 178_956_970      # pixels of one picture on a page (ocr_service.py has the same for picture files)
MAX_AREA = 40_000_000          # pixels of the picture made of a page
LOCK_SECONDS = 300


class _Lock:
    """One thread at a time in PDFium. A page that takes very long does not stop everything else for good: who waits for
    it longer than LOCK_SECONDS gets an error instead."""

    def __init__(self):
        self._lock = threading.RLock()

    def __enter__(self):
        if not self._lock.acquire(timeout=LOCK_SECONDS):
            raise PdfBusy("Another PDF file is being read and takes very long. Please try again later.")

    def __exit__(self, *_):
        self._lock.release()


_LOCK = _Lock()

SPACE = 0.15      # a gap from here (in font sizes) is a space
LINE_GAP = 0.8    # ... and from here another line (the next column of a table)
RTL_LINE_GAP = 2.4  # the same in right-to-left text, where label and value of a row stay together
BASELINE = 0.8    # text this far off the baseline is another line
_RTL = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_RTL_LETTER = re.compile("[\u05d0-\u05f4\u0620-\u064a\u066e-\u06ef\u06fa-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
_LTR = re.compile("[A-Za-z\u00c0-\u02b8\u0370-\u0587\u3040-\u9fff]")
_MAX_FORM_DEPTH = 12
_IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


class PdfError(Exception):
    """The file could not be opened as a PDF, or a page of it could not be read."""


class PdfBusy(PdfError):
    """Another file holds PDFium."""


class TooComplex(PdfError):
    """A page beyond one of the limits above."""


# what the user reads next to a file that lost its end (a broken download, a copy that was cut): what can still be found
# in such a file is often one line and unreadable characters, and nothing says which pages are missing
INCOMPLETE = "This PDF file is incomplete or damaged: its end is missing. Please get the file again."


def _has_end(path: str) -> bool:
    """A PDF file ends with %%EOF (looked for in its last part, as other readers do)."""
    try:
        with builtins.open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 2048))
            return b"%%EOF" in f.read()
    except OSError:
        return True


def left_out_note(number: int) -> str:
    return f"[Page {number} of this file was left out: it is too large or too complex to be read.]"


def open(path: str) -> "Document":  # noqa: A001 - pdf_reader.open(path)
    return Document(path)


class Document:
    """A PDF file. A file with a password opens too, but has no pages to read: needs_pass is True."""

    def __init__(self, path: str):
        self.needs_pass = False
        self.incomplete = False   # the file lost its end: pages can be read by chance, the document as a whole cannot
        self._pdf = None
        self.scanned = 0
        with _LOCK:
            try:
                self._pdf = pdfium.PdfDocument(str(path))
            except FileNotFoundError:
                raise
            except pdfium.PdfiumError as e:
                if getattr(e, "err_code", None) == c.FPDF_ERR_PASSWORD:
                    self.needs_pass = True
                    return
                self._pdf = _repaired(path)
                if self._pdf is None:
                    raise PdfError(f"Failed to open file '{path}' as type pdf.") from e
                self.incomplete = True
            if not self.incomplete and not _has_end(str(path)):
                self.incomplete = True
            try:
                if self._pdf.get_formtype() != c.FORMTYPE_NONE:
                    self._pdf.init_forms()  # the values of form fields get their look
            except Exception:  # a broken form does not hide the pages
                pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with _LOCK:
            if self._pdf is not None:
                self._pdf.close()  # and its pages
                self._pdf = None

    def __del__(self):
        if getattr(self, "_pdf", None) is not None:
            self.close()  # under the lock too: pypdfium2 would do it whenever Python cleans up

    def __len__(self) -> int:
        if self._pdf is None:
            return 0
        with _LOCK:
            return len(self._pdf)

    def readable_pages(self) -> int:
        """The number of pages; a file that needs a password is an error, not an empty document."""
        if self.needs_pass:
            raise PdfError("document closed or encrypted")
        pages = len(self)
        if pages > MAX_PAGES:
            raise PdfError(f"The file has more than {MAX_PAGES} pages.")
        return pages

    def whole_pages(self) -> int:
        """readable_pages() for a document that is taken into the search: a file without its end is an error there, not
        a document that "is ready" with a part of its text."""
        pages = self.readable_pages()
        if self.incomplete:
            raise PdfError(INCOMPLETE)
        return pages

    def __getitem__(self, number: int) -> "Page":
        if self._pdf is None:
            raise PdfError("document closed or encrypted")
        if not 0 <= number < len(self):
            raise IndexError("page not in document")
        return Page(self, number)

    def __iter__(self) -> Iterator["Page"]:
        for number in range(len(self)):
            yield self[number]

    def outline(self) -> List[Tuple[int, str, int]]:
        """(level from 1, title, page from 1; -1 when the entry leads to no page)"""
        if self._pdf is None:
            raise PdfError("document closed or encrypted")
        out = []
        with _LOCK:
            for mark in itertools.islice(self._pdf.get_toc(), MAX_OUTLINE):
                dest = mark.get_dest()
                index = dest.get_index() if dest else None
                out.append((mark.level + 1, mark.get_title(), index + 1 if index is not None else -1))
        return out


_OBJECT = re.compile(rb"(\d{1,9})\s+(\d{1,5})\s+obj\b")
_TYPE = re.compile(rb"/Type\s*\Z")


def _catalogs(data: bytes) -> Iterator[Tuple[int, int]]:
    """(number, generation) of the catalogs of a file, the last one first."""
    end = len(data)
    for _ in range(50):
        end = data.rfind(b"/Catalog", 0, end)
        if end < 0:
            return
        before = data[max(0, end - 2100):end]
        start = before.rfind(b"endobj") + 1
        found = list(_OBJECT.finditer(before, max(0, start)))
        if found and _TYPE.search(before[-40:]):
            yield int(found[-1].group(1)), int(found[-1].group(2))


def _repaired(path: str):
    """A file that lost its end (a broken download) has no trailer, and PDFium finds the pages only through one."""
    with builtins.open(path, "rb") as f:
        data = f.read()
    if b"%PDF-" not in data[:1024]:
        return None
    for number, generation in _catalogs(data):
        end = f"\nendobj\ntrailer\n<< /Root {number} {generation} R /Size 1 >>\nstartxref\n0\n%%EOF\n".encode()
        try:
            pdf = pdfium.PdfDocument(data + end)
            return pdf if len(pdf) else None
        except pdfium.PdfiumError:
            return None
    return None


class Page:
    def __init__(self, doc: Document, number: int):
        self.number = number
        self._doc, pdf = doc, doc._pdf  # the document stays open as long as one of its pages is used
        self._page = None
        with _LOCK:
            try:
                self._page = pdf[number]
                # Form values, stamps and comments are annotations: put into the page, they are read and drawn with it
                # (only in memory)
                if c.FPDFPage_GetAnnotCount(self._page) > 0 and c.FPDFPage_Flatten(self._page, c.FLAT_NORMALDISPLAY) == c.FLATTEN_SUCCESS:
                    self._page = pdf[number]
            except pdfium.PdfiumError as e:
                raise PdfError(f"page {number + 1} could not be read") from e
            self.box = self._page.get_bbox()  # left, bottom, right, top: what is shown of the page
        self._lines: Optional[List[Dict]] = None
        self._shapes: Optional[List[Dict]] = None

    def __del__(self):
        if self._page is not None:
            with _LOCK:
                self._page.close()

    # ------------------------------------------------------------------------------------------------- text

    def text(self) -> str:
        from app.services import untrusted
        out = []
        for line in self.lines():
            text = "".join(ch["c"] for s in line["spans"] for ch in s["chars"])
            out.append((untrusted.rtl_line(line["spans"]) if _RTL_LETTER.search(text) else text) + "\n")
        return "".join(out)

    def lines(self) -> List[Dict]:
        if self._lines is None:
            self._lines = _lines(self._chars())
        return self._lines

    def _chars(self) -> List[Dict]:
        out: List[Dict] = []
        objects: Dict[int, Dict] = {}
        order: Dict[int, Dict] = {}
        x, y, rect = ctypes.c_double(), ctypes.c_double(), c.FS_RECTF()
        with _LOCK:
            _text_objects(self._page.raw, c.FPDFPage_CountObjects, c.FPDFPage_GetObject, _IDENTITY, 0, order)
            textpage = self._page.get_textpage()
            try:
                raw = textpage.raw
                high = 0
                if textpage.count_chars() > MAX_CHARS:
                    raise TooComplex(f"page {self.number + 1} has too many characters")
                for i in range(textpage.count_chars()):
                    if c.FPDFText_IsGenerated(raw, i) == 1:
                        continue  # PDFium's own spaces and line ends: ours are made from the places
                    obj = c.FPDFText_GetTextObject(raw, i)
                    key = ctypes.cast(obj, ctypes.c_void_p).value or 0
                    if not key:
                        continue  # the same in right-to-left text
                    code = c.FPDFText_GetUnicode(raw, i)
                    if 0xD800 <= code < 0xDC00:  # the first half of a character
                        high = code
                        continue
                    if 0xDC00 <= code < 0xE000:
                        code = 0x10000 + ((high - 0xD800) << 10) + (code - 0xDC00) if high else 0xFFFD
                    high = 0
                    if code in (0x02, 0xFFFE, 0xFFFF) or c.FPDFText_IsHyphen(raw, i) == 1:
                        code = 0x2D
                    if code == 0:
                        code = 0xFFFD
                    look = objects.get(key)
                    if look is None:
                        place = order.get(key)
                        look = objects[key] = {**_look(raw, i, obj), "object": place["n"] if place else len(order)}
                    if not c.FPDFText_GetCharOrigin(raw, i, x, y) or not c.FPDFText_GetLooseCharBox(raw, i, rect):
                        continue
                    box = (rect.left, rect.bottom, rect.right, rect.top)
                    out.append({"c": chr(code), "origin": (x.value, y.value), "bbox": box, **look})
            finally:
                textpage.close()
            if any(_RTL.match(ch["c"]) for ch in out):
                out = _right_to_left(out, order)
            out += _left_out(order, objects)
        # text outside the page is never seen and never printed
        l, b, r, t = self.box
        out = [ch for ch in out if ch["bbox"][2] > l and ch["bbox"][0] < r and ch["bbox"][3] > b and ch["bbox"][1] < t]
        # PDFium sorts what it takes for one line from left to right, which goes wrong on turned text: the order of the
        # text in the file is the order it was written in
        return sorted(out, key=lambda ch: ch["object"])

    # ------------------------------------------------------------------------------------------------- picture

    def image(self, dpi: int, longest: int = 6000):
        """The page as a PIL image (RGB), turned the way the page is shown; a large page with fewer dots, so that its long
        side has at most `longest` pixels."""
        with _LOCK:
            width, height = (abs(float(x)) for x in self._page.get_size())
            if not (0 < width < 1e7 and 0 < height < 1e7):
                raise TooComplex(f"page {self.number + 1} has no size that can be drawn")
            scale = min(dpi / 72, longest / max(width, height), math.sqrt(MAX_AREA / (width * height)))
            _check_pictures(self._page.raw)
            return self._page.render(scale=scale, may_draw_forms=True).to_pil().convert("RGB")

    def blank(self) -> bool:
        """Nothing is drawn on the page."""
        with _LOCK:
            return c.FPDFPage_CountObjects(self._page.raw) == 0

    def may_scan(self) -> bool:
        """Counted for the whole file."""
        self._doc.scanned += 1
        return self._doc.scanned <= MAX_SCANNED

    def scan_note(self):
        """Once, for the first page that is not read any more."""
        from app.services.ocr_service import PageText
        if self._doc.scanned != MAX_SCANNED + 1:
            return None
        return PageText(text=f"[Only the first {MAX_SCANNED} scanned pages of this file were read.]", method="ocr", page=self.number)

    # ------------------------------------------------------------------------------------------------- drawings

    def shapes(self) -> List[Dict]:
        """The paths of the page: bbox, fill (r, g, b, alpha) or None, and their straight lines."""
        if self._shapes is None:
            with _LOCK:
                found: List[Dict] = []
                _walk(self._page.raw, c.FPDFPage_CountObjects, c.FPDFPage_GetObject, _IDENTITY, 0, found, _Budget())
                self._shapes = found
        return self._shapes

    def fills(self) -> List[Tuple[Tuple[float, float, float, float], Tuple[int, int, int, int]]]:
        out = [(s["bbox"], s["fill"]) for s in self.shapes() if s["fill"]]
        if len(out) > MAX_FILLS:      # the largest ones: text stands on them
            out = sorted(out, key=lambda f: (f[0][2] - f[0][0]) * (f[0][3] - f[0][1]), reverse=True)[:MAX_FILLS]
        return out

    def has_table(self) -> bool:
        """Whether lines on the page form a grid of at least two columns with text in it."""
        tables = _tables([e for s in self.shapes() for e in s["edges"]])
        if not tables:
            return False
        middles = [((x0 + x1) / 2, (y0 + y1) / 2) for line in self.lines() for s in line["spans"] for ch in s["chars"]
                   if not ch["c"].isspace() for x0, y0, x1, y1 in [ch["bbox"]]]
        return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in tables for x, y in middles)

    def table_grids(self) -> List[Dict]:
        """The ruled tables of the page: bbox, column lines (x, left to right), row lines (y, top to bottom)."""
        return _grids([e for s in self.shapes() for e in s["edges"]])


# ----------------------------------------------------------------------------------------------------- text lines

class _Budget:
    """What may be looked at on one page."""

    def __init__(self):
        self.objects, self.segments, self.pixels = 0, 0, 0

    def object(self) -> None:
        self.objects += 1
        if self.objects > MAX_OBJECTS:
            raise TooComplex("the page has too many objects")

    def path(self, parts: int) -> None:
        self.segments += parts
        if self.segments > MAX_SEGMENTS:
            raise TooComplex("the page has too many lines")


def _check_pictures(page) -> None:
    """Raises TooComplex for a page with a picture that needs too much memory to be drawn."""
    budget = _Budget()

    def look(holder, count, get, depth):
        for i in range(max(count(holder), 0)):
            obj = get(holder, i)
            budget.object()
            kind = c.FPDFPageObj_GetType(obj)
            if kind == c.FPDF_PAGEOBJ_IMAGE:
                w, h = ctypes.c_uint(), ctypes.c_uint()
                if c.FPDFImageObj_GetImagePixelSize(obj, w, h):
                    budget.pixels += w.value * h.value
                    if w.value * h.value > MAX_PICTURE or budget.pixels > 4 * MAX_PICTURE:
                        raise TooComplex("the page has a picture that is too large")
            elif kind == c.FPDF_PAGEOBJ_FORM and depth < _MAX_FORM_DEPTH:
                look(obj, c.FPDFFormObj_CountObjects, c.FPDFFormObj_GetObject, depth + 1)
    look(page, c.FPDFPage_CountObjects, c.FPDFPage_GetObject, 0)


def _text_objects(holder, count, get, outer, depth: int, out: Dict[int, Dict], budget: Optional[_Budget] = None) -> None:
    """The text objects of a page in the order of its content."""
    budget = budget or _Budget()
    for i in range(max(count(holder), 0)):
        obj = get(holder, i)
        budget.object()
        kind = c.FPDFPageObj_GetType(obj)
        if kind == c.FPDF_PAGEOBJ_TEXT:
            out[ctypes.cast(obj, ctypes.c_void_p).value or 0] = {"n": len(out), "outer": outer}
        elif kind == c.FPDF_PAGEOBJ_FORM and depth < _MAX_FORM_DEPTH:
            _text_objects(obj, c.FPDFFormObj_CountObjects, c.FPDFFormObj_GetObject, _times(_matrix(obj), outer), depth + 1, out, budget)


def _actual_text(obj) -> Optional[str]:
    """What the PDF says the object stands for (ActualText), if it says so."""
    for i in range(max(c.FPDFPageObj_CountMarks(obj), 0)):
        mark = c.FPDFPageObj_GetMark(obj, i)
        size = ctypes.c_ulong()
        if not c.FPDFPageObjMark_GetParamBlobValue(mark, b"ActualText", None, 0, size) or not size.value:
            continue
        if size.value > MAX_ACTUAL_TEXT:     # it is asked for at every object it stands around
            continue
        data = (ctypes.c_ubyte * size.value)()
        if c.FPDFPageObjMark_GetParamBlobValue(mark, b"ActualText", data, size.value, size):
            raw = bytes(data)[:size.value]
            if raw.startswith(b"\xfe\xff"):
                return raw[2:].decode("utf-16-be", "replace")
            return raw[3:].decode("utf-8", "replace") if raw.startswith(b"\xef\xbb\xbf") else raw.decode("latin-1")
    return None


_BRACKETS = "()[]{}<>\u00ab\u00bb\u2039\u203a"
_TURNED = str.maketrans(_BRACKETS, ")(][}{><\u00bb\u00ab\u203a\u2039")


def _right_to_left(chars: List[Dict], order: Dict[int, Dict]) -> List[Dict]:
    """What PDFium does to right-to-left text is undone: it turns brackets around, gives the characters of one glyph (a
    ligature, a letter with its marks) in the order they are drawn, and knows only one of the glyphs a letter is drawn
    with (body and dots). Expects the characters in PDFium's order."""
    start = 0
    while start < len(chars):
        end = start + 1
        while end < len(chars) and abs(chars[end]["origin"][1] - chars[end - 1]["origin"][1]) < 0.5 * chars[end]["size"]:
            end += 1
        row, start = chars[start:end], end
        # PDFium turns a bracket when the text before it is right-to-left (at the start of a row: when most of the row is)
        right = sum(1 for ch in row if _RTL.match(ch["c"])) > sum(1 for ch in row if _LTR.match(ch["c"]))
        for ch in row:
            if _RTL_LETTER.match(ch["c"]):
                right = True
            elif _LTR.match(ch["c"]):
                right = False
            elif right and ch["c"] in _BRACKETS:
                ch["c"] = ch["c"].translate(_TURNED)

    drawn: Dict[int, List[Dict]] = {}
    for ch in chars:
        drawn.setdefault(ch["object"], []).append(ch)
    out: List[Dict] = []
    group: List[Dict] = []  # the glyphs of one letter: objects that follow each other, over each other, same ActualText
    for key, place in order.items():
        obj = ctypes.cast(key, c.FPDF_PAGEOBJECT)
        glyph = {"n": place["n"], "text": _actual_text(obj), "box": _bounds(obj, place["outer"])}
        if group and (len(group) >= 32 or not _same_letter(glyph, group, drawn)):
            out += _letter(group, drawn)
            group = []
        group.append(glyph)
    if group:
        out += _letter(group, drawn)
    known = {place["n"] for place in order.values()}
    return out + [ch for ch in chars if ch["object"] not in known]


def _bounds(obj, outer):
    left, bottom, right, top = (ctypes.c_float() for _ in range(4))
    c.FPDFPageObj_GetBounds(obj, left, bottom, right, top)
    corners = [_apply(outer, x, y) for x in (left.value, right.value) for y in (bottom.value, top.value)]
    return _around([(x, y, x, y) for x, y in corners])


def _same_letter(glyph: Dict, group: List[Dict], drawn: Dict[int, List[Dict]]) -> bool:
    """Glyphs that stand for one letter: same ActualText, one over the other, not beside it."""
    if not glyph["text"] or glyph["text"] != group[0]["text"]:
        return False
    a, b = glyph["box"], _around([g["box"] for g in group])
    if min(a[2], b[2]) - max(a[0], b[0]) <= 0.35 * min(a[2] - a[0], b[2] - b[0]):
        return False
    if glyph["n"] in drawn and any(g["n"] in drawn for g in group):
        return min(a[3], b[3]) <= max(a[1], b[1])  # a character each: the same letter twice, unless dots over a body
    return True


def _letter(group: List[Dict], drawn: Dict[int, List[Dict]]) -> List[Dict]:
    chars = [ch for g in group for ch in drawn.get(g["n"], [])]
    text = group[0]["text"]
    if not any(_RTL.match(ch["c"]) for ch in chars):
        return chars
    if text and (len(group) > 1 or len(chars) > 1) and len(text) <= len(chars) and set(text) == {ch["c"] for ch in chars}:
        chars = chars[:len(text)]  # a letter of two glyphs can come twice
        x0, y0, x1, y1 = _around([ch["bbox"] for ch in chars] + [g["box"] for g in group])
        width = (x1 - x0) / len(text)
        for k, ch in enumerate(chars):
            ch["c"], ch["bbox"] = text[k], (x1 - (k + 1) * width, y0, x1 - k * width, y1)
    elif len(chars) == 1:
        # the box of a character that came as ActualText ends at its ink: the same space as on its left side
        x0, y0, x1, y1 = chars[0]["bbox"]
        chars[0]["bbox"] = (x0, y0, x1 + max(0.0, x0 - chars[0]["origin"][0]), y1)
    return chars


def _left_out(order: Dict[int, Dict], seen: Dict[int, Dict]) -> List[Dict]:
    """The characters of text objects PDFium gave none for: spaces drawn on their own, the zero-width joiners of Persian
    words, and letters that stand in the ActualText of a glyph without ink."""
    out: List[Dict] = []
    keys = list(order)
    for i, key in enumerate(keys):
        if key in seen:
            continue
        obj, place = ctypes.cast(key, c.FPDF_PAGEOBJECT), order[key]
        size = ctypes.c_float()
        c.FPDFTextObj_GetFontSize(obj, size)
        m = _times(_matrix(obj), place["outer"])
        size = size.value * math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))
        if size <= 0:
            continue
        x0, y0, x1, y1 = _bounds(obj, place["outer"])
        ink = min(x1 - x0, y1 - y0) > 0.02 * size
        text = _actual_text(obj)
        if text is None and not ink:
            text = " "
        if not text or (text.strip(" \u00a0\u200c\u200d") and not _RTL.search(text)):
            continue  # a letter drawn twice (bold), or a part of one that has its character
        if text.strip(" \u00a0\u200c\u200d") and _has_its_letter(keys, i, text, seen, out, order):
            continue
        ux, uy = _direction(m)
        color, alpha = _ink(obj)
        width = max(x1 - x0, y1 - y0) if ink else 0.25 * size if text == " " else 0.0
        for k, char in enumerate(text):
            from_right = len(text) - 1 - k
            start, end = from_right * width / len(text), (from_right + 1) * width / len(text)
            box = (x0 + ux * start, y0 + uy * start, x0 + ux * end, y0 + uy * end)
            box = (min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3]))
            out.append({"c": char, "origin": (x0, y0), "bbox": box, "size": size, "dir": (ux, uy), "color": color, "alpha": alpha,
                        "object": place["n"], "blank": not ink or char == " "})
    return out


def _has_its_letter(keys: List[int], i: int, text: str, seen: Dict[int, Dict], out: List[Dict], order) -> bool:
    """Whether one of the glyphs around, with the same ActualText, has brought the letter already."""
    done = {ch["object"] for ch in out[-16:]}
    for step in (-1, 1):
        k = i + step
        while 0 <= k < len(keys) and abs(k - i) <= 6 and _actual_text(ctypes.cast(keys[k], c.FPDF_PAGEOBJECT)) == text:
            if keys[k] in seen or order[keys[k]]["n"] in done:
                return True
            k += step
    return False


def _direction(m):
    along = math.hypot(m[0], m[1])
    return (m[0] / along, m[1] / along) if along > 1e-9 else (1.0, 0.0)


def _ink(obj) -> Tuple[int, int]:
    """The colour of a text object and how much of it covers the page."""
    r, g, b, a = (ctypes.c_uint() for _ in range(4))
    color, alpha = 0, 255
    if c.FPDFPageObj_GetFillColor(obj, r, g, b, a):
        color, alpha = (r.value << 16) | (g.value << 8) | b.value, a.value
    if c.FPDFTextObj_GetTextRenderMode(obj) == c.FPDF_TEXTRENDERMODE_INVISIBLE:
        alpha = 0  # drawn without fill and without outline: the text layer under a scan
    return color, alpha


def _look(raw, i: int, obj) -> Dict:
    """Font size on the page, writing direction and colour of the text object a character belongs to."""
    m = c.FS_MATRIX()
    if not c.FPDFText_GetMatrix(raw, i, m):
        m.a, m.b, m.c, m.d = 1, 0, 0, 1
    size = c.FPDFText_GetFontSize(raw, i) or 1.0
    scale = math.sqrt(abs(m.a * m.d - m.b * m.c))
    direction = _direction((m.a, m.b))
    color, alpha = _ink(obj)
    return {"size": size * scale if scale > 1e-9 else size, "dir": direction, "color": color, "alpha": alpha}


def _place(ch: Dict) -> Tuple[float, float, float]:
    """Start and end along the writing direction, and the distance of the baseline from it."""
    ux, uy = ch["dir"]
    x, y = ch["origin"]
    x0, y0, x1, y1 = ch["bbox"]
    start = x * ux + y * uy
    if abs(uy) < 0.02 or abs(ux) < 0.02:  # along the page's edges: the box ends where the next character starts
        end = max(x0 * ux + y0 * uy, x1 * ux + y1 * uy)
    else:
        end = start + 0.5 * ch["size"]
    return start, max(start, end), y * ux - x * uy


def _may_follow_space(char: str) -> bool:
    """No space is made up behind Chinese, Japanese and similar characters, which are written without spaces."""
    return char != " " and (char < "\u0700" or "\u2000" <= char <= "\u20cf")


def _space(before: Dict, start: float, end: float, box, text: str = " ") -> Dict:
    return {**before, "c": text, "bbox": box, "synthetic": True, "place": (start, end, before["place"][2])}


def _lines(chars: List[Dict]) -> List[Dict]:
    for ch in chars:
        ch["place"] = _place(ch)
    rows: List[List[Dict]] = []  # characters that follow each other on one baseline
    for ch in chars:
        prev = rows[-1][-1] if rows else None
        if prev and prev["dir"][0] * ch["dir"][0] + prev["dir"][1] * ch["dir"][1] > 0.999 \
                and abs(ch["place"][2] - prev["place"][2]) < BASELINE * max(ch["size"], 0.1):
            rows[-1].append(ch)
        else:
            rows.append([ch])
    out = []
    for row in rows:
        split = _split_rtl(row) if any(_RTL.match(ch["c"]) for ch in row) else _split_ltr(row)
        out += [_line(part) for part in split if part]
    return out


def _split_ltr(row: List[Dict]) -> List[List[Dict]]:
    parts = [[row[0]]]
    for ch in row[1:]:
        prev = parts[-1][-1]
        size = max(ch["size"], 0.1)
        gap = (ch["place"][0] - prev["place"][1]) / size
        limit = LINE_GAP + (0.25 if prev.get("blank") else 0)  # how wide a space drawn on its own is, is not known
        if abs(gap) < SPACE or (gap < 0 and ch["place"][0] > prev["place"][0] - 0.01):
            parts[-1].append(ch)
        elif 0 < gap < limit:
            if _may_follow_space(prev["c"]) and ch["c"] != " ":
                box = (prev["bbox"][2], prev["bbox"][1], ch["bbox"][0], prev["bbox"][3])
                parts[-1].append(_space(prev, prev["place"][1], ch["place"][0], box))
            parts[-1].append(ch)
        elif gap > 0 and prev["c"] == " " and prev["object"] == ch["object"]:
            # PDFium gives one space of a row of spaces; the others are put back
            width = max(prev["place"][1] - prev["place"][0], 0.15 * size)
            box = (prev["bbox"][2], prev["bbox"][1], ch["bbox"][0], prev["bbox"][3])
            parts[-1] += [_space(prev, prev["place"][1], ch["place"][0], box, " " * max(1, min(MAX_SPACES, round(gap * size / width)))), ch]
        else:
            parts.append([ch])
    return parts


def _split_rtl(row: List[Dict]) -> List[List[Dict]]:
    """The parts of a row with right-to-left text, from right to left; each part from left to right."""
    order = sorted(range(len(row)), key=lambda i: (row[i]["place"][0] + row[i]["place"][1], -i))
    parts: List[List[Dict]] = []
    reached = None
    for i in order:
        ch = row[i]
        start, end, _ = ch["place"]
        size = max(ch["size"], 0.1)
        if reached is None or (start - reached) / size >= RTL_LINE_GAP:
            parts.append([ch])
            reached = end
            continue
        prev = parts[-1][-1]
        if (start - reached) / size >= (LINE_GAP if prev.get("blank") else SPACE) and not ch["c"].isspace() and not prev["c"].isspace():
            parts[-1].append(_space(prev, reached, start, (reached, prev["bbox"][1], start, prev["bbox"][3])))
        parts[-1].append(ch)
        reached = max(reached, end)
    return parts[::-1]


def _line(chars: List[Dict]) -> Dict:
    spans: List[Dict] = []
    for ch in chars:
        look = (round(ch["size"], 2), ch["color"], ch["alpha"])
        if not spans or spans[-1]["look"] != look:
            spans.append({"look": look, "size": ch["size"], "color": ch["color"], "alpha": ch["alpha"], "chars": []})
        spans[-1]["chars"].append({"c": ch["c"], "bbox": ch["bbox"], "synthetic": bool(ch.get("synthetic"))})
    for s in spans:
        s["bbox"] = _around([ch["bbox"] for ch in s["chars"]])
    return {"bbox": _around([s["bbox"] for s in spans]), "spans": spans}


def _around(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


# ----------------------------------------------------------------------------------------------------- drawings

def _times(m, n):
    """The matrix that does m first, then n."""
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5])


def _apply(m, x, y):
    return x * m[0] + y * m[2] + m[4], x * m[1] + y * m[3] + m[5]


def _matrix(obj):
    m = c.FS_MATRIX()
    return (m.a, m.b, m.c, m.d, m.e, m.f) if c.FPDFPageObj_GetMatrix(obj, m) else _IDENTITY


def _walk(holder, count, get, outer, depth: int, out: List[Dict], budget: _Budget) -> None:
    for i in range(max(count(holder), 0)):
        obj = get(holder, i)
        budget.object()
        kind = c.FPDFPageObj_GetType(obj)
        if kind == c.FPDF_PAGEOBJ_FORM and depth < _MAX_FORM_DEPTH:
            _walk(obj, c.FPDFFormObj_CountObjects, c.FPDFFormObj_GetObject, _times(_matrix(obj), outer), depth + 1, out, budget)
        elif kind == c.FPDF_PAGEOBJ_PATH:
            budget.path(max(c.FPDFPath_CountSegments(obj), 0))
            out.append(_shape(obj, _times(_matrix(obj), outer)))


def _shape(obj, m) -> Dict:
    fill_mode, stroke = ctypes.c_int(), c.FPDF_BOOL()
    c.FPDFPath_GetDrawMode(obj, fill_mode, stroke)
    fill = None
    if fill_mode.value != c.FPDF_FILLMODE_NONE:
        r, g, b, a = (ctypes.c_uint() for _ in range(4))
        if c.FPDFPageObj_GetFillColor(obj, r, g, b, a):
            fill = (r.value, g.value, b.value, a.value)
    points, edges, x, y = [], [], ctypes.c_float(), ctypes.c_float()
    start = last = None
    for i in range(max(c.FPDFPath_CountSegments(obj), 0)):
        seg = c.FPDFPath_GetPathSegment(obj, i)
        if not c.FPDFPathSegment_GetPoint(seg, x, y):
            continue
        p = _apply(m, x.value, y.value)
        points.append(p)
        kind = c.FPDFPathSegment_GetType(seg)
        if kind == c.FPDF_SEGMENT_MOVETO:
            start = p
        elif kind == c.FPDF_SEGMENT_LINETO and last:
            edges.append((last, p))
        if c.FPDFPathSegment_GetClose(seg) and start and start != p:
            edges.append((p, start))
        last = p
    if not points:
        return {"bbox": (0, 0, 0, 0), "fill": None, "edges": []}
    box = (min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points))
    seen = (fill and fill[3] > 0) or stroke.value
    return {"bbox": box, "fill": fill, "edges": edges if seen else []}


_SNAP = 3.0       # lines this close to each other are one line
_MIN_EDGE = 3.0   # shorter strokes are no table lines


def _merge(segments: List[Tuple[float, float, float]]) -> List[Tuple[float, float, float]]:
    """Segments (place, from, to) on one axis: nearly the same place becomes one, touching ones are joined."""
    groups: List[List[Tuple[float, float, float]]] = []
    for s in sorted(segments):
        if groups and s[0] - groups[-1][-1][0] <= _SNAP:
            groups[-1].append(s)
        else:
            groups.append([s])
    out = []
    for group in groups:
        place = sum(s[0] for s in group) / len(group)
        joined: List[List[float]] = []
        for _, a, b in sorted(group, key=lambda s: s[1]):
            if joined and a <= joined[-1][1] + _SNAP:
                joined[-1][1] = max(joined[-1][1], b)
            else:
                joined.append([a, b])
        out += [(place, a, b) for a, b in joined if b - a >= _MIN_EDGE]
    return out


def _axis_lines(edges):
    """The horizontal lines (y, x0, x1) and the vertical lines (x, y0, y1) among the edges, merged."""
    across, upright = [], []
    for (x0, y0), (x1, y1) in edges:
        if abs(y1 - y0) < 1 and abs(x1 - x0) >= 1:
            across.append(((y0 + y1) / 2, min(x0, x1), max(x0, x1)))
        elif abs(x1 - x0) < 1 and abs(y1 - y0) >= 1:
            upright.append(((x0 + x1) / 2, min(y0, y1), max(y0, y1)))
    return _merge(across), _merge(upright)


def _grids(edges) -> List[Dict]:
    """The grids of _tables with their lines: bbox, the x of the column lines from left to right and the y of the row
    lines from top to bottom (pdf_tables.py puts the text into the cells between them)."""
    across, upright = _axis_lines(edges)
    out = []
    for x0, y0, x1, y1 in _tables(edges, (across, upright)):
        cols = sorted({round(x, 1) for x, a, b in upright if x0 - _SNAP <= x <= x1 + _SNAP and b > y0 + _SNAP and a < y1 - _SNAP})
        rows = sorted({round(y, 1) for y, a, b in across if y0 - _SNAP <= y <= y1 + _SNAP and b > x0 + _SNAP and a < x1 - _SNAP},
                      reverse=True)
        if len(cols) >= 2 and len(rows) >= 2:
            out.append({"bbox": (x0, y0, x1, y1), "cols": cols, "rows": rows})
    return out


def _tables(edges, lines=None) -> List[Tuple[float, float, float, float]]:
    """The boxes of the grids that horizontal and vertical lines form: at least two cells in at least two columns."""
    across, upright = lines if lines is not None else _axis_lines(edges)
    if len(across) < 2 or len(upright) < 3 or len(across) * len(upright) > 250_000:
        return []
    corners: Dict[Tuple[int, int], bool] = {}
    for i, (y, x0, x1) in enumerate(across):
        for j, (x, y0, y1) in enumerate(upright):
            if x0 - _SNAP <= x <= x1 + _SNAP and y0 - _SNAP <= y <= y1 + _SNAP:
                corners[(i, j)] = True
    if len(corners) > MAX_CROSSINGS:
        return []
    cells = []
    for i, j in corners:
        # the smallest rectangle up and to the right whose four corners are crossings of the same lines
        rights = [k for k in range(len(upright)) if upright[k][0] > upright[j][0] + _SNAP and (i, k) in corners]
        ups = [k for k in range(len(across)) if across[k][0] > across[i][0] + _SNAP and (k, j) in corners]
        rights.sort(key=lambda k: upright[k][0])
        ups.sort(key=lambda k: across[k][0])
        found = next(((u, r) for u in ups for r in rights if (u, r) in corners), None)
        if found:
            u, r = found
            cells.append((upright[j][0], across[i][0], upright[r][0], across[u][0]))
    tables = []
    left = list(dict.fromkeys(cells))
    while left:
        group, todo = [], [left.pop()]
        while todo:
            cell = todo.pop()
            group.append(cell)
            mine = {(cell[a], cell[b]) for a in (0, 2) for b in (1, 3)}
            near = [o for o in left if any((o[a], o[b]) in mine for a in (0, 2) for b in (1, 3))]
            left = [o for o in left if o not in near]
            todo += near
        if len(group) > 1 and len({cell[0] for cell in group}) > 1:
            tables.append(_around(group))
    return tables
