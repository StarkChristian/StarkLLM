"""E-books (EPUB) and slide decks (PPTX): their text in reading order, by chapter and by slide (roadmap phase 2).

Read with the standard library only (zipfile and XML/HTML parsers), so the engine needs no new package. Both formats
are zip files that often come from strangers: the number of entries and the unpacked sizes are limited, copy-protected
(DRM) e-books are refused with a clear message, and text that is not shown (hidden elements of an e-book page, hidden
slides) is left out and counted, like on web pages (untrusted.py).
"""
import posixpath
import re
import zipfile
from xml.parsers import expat
from html.parser import HTMLParser
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from app.services import untrusted

MAX_ENTRIES = 10000
MAX_UNPACKED = 400 * 1024 * 1024     # all entries together
MAX_PART = 40 * 1024 * 1024          # one chapter or slide
MAX_NAV = 4 * 1024 * 1024            # the navigation page of an e-book (a book without one is read all the same)
MAX_XML = 80 * 1024 * 1024           # all XML parts of a Word or Excel file together (without the sheets, which are streamed)
# elements and attributes of these parts together: what memory and time are needed for (a Word file of 300 pages has about
# 200,000; the texts of an Excel file are read one after the other)
MAX_ITEMS = {"docx": 2_000_000, "xlsx": 6_000_000}
MAX_SHEET_ITEMS = 3_000_000          # rows and whatever else stands outside of the rows of one sheet
MAX_ROW_ITEMS = 200_000              # elements and attributes of one row (Excel has 16,384 columns)
MAX_ROW_TEXT = 20_000_000            # characters of one row
MAX_CELLS = 20_000_000               # cells of an Excel file, empty ones in between included
MAX_TEXT = 60_000_000                # characters read from the cells of one file, repeated ones counted each time


class BookFormatError(ValueError):
    """A file that cannot be read; the message is shown to the user."""


TOO_LARGE = "The file is too large when unpacked."
DAMAGED = "The file is damaged or not a real Office file."


def _open(path):
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise BookFormatError("The file is damaged or not a real e-book / presentation (it is not a valid zip file).")
    infos = z.infolist()
    if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_UNPACKED:
        z.close()
        raise BookFormatError(TOO_LARGE)
    return z


def _content_types(z):
    """What [Content_Types].xml says about the parts: ({name: {types}}, {extension: {types}}), all in small letters."""
    parts, extensions = {}, {}
    for info in z.infolist():
        if info.filename.lower() != "[content_types].xml":
            continue
        if info.file_size > MAX_NAV:
            raise BookFormatError(TOO_LARGE)

        def start(tag, attrs):
            kind = attrs.get("ContentType", "").lower()
            if tag.rsplit(":", 1)[-1] == "Override":
                parts.setdefault(attrs.get("PartName", "").lower().lstrip("/"), set()).add(kind)
            elif tag.rsplit(":", 1)[-1] == "Default":
                extensions.setdefault(attrs.get("Extension", "").lower(), set()).add(kind)
        parser = expat.ParserCreate()
        parser.StartElementHandler = start
        try:
            parser.Parse(z.read(info), True)
        except expat.ExpatError:
            raise BookFormatError(DAMAGED)
    return parts, extensions


class _Items:
    """Counts what an XML part would need memory for, without building it. sheet: the rows are read one after the other,
    so each row is counted for itself; everything else of the part stays in memory."""

    def __init__(self, sheet, limit):
        self.sheet, self.limit = sheet, limit
        self.items = 0            # that stay in memory
        self.chartsheet = False
        self.depth, self.row_depth, self.row_items, self.row_text = 0, 0, 0, 0

    def start(self, tag, attrs):
        self.depth += 1
        local = tag.rsplit(":", 1)[-1]
        weight = 1 + len(attrs)
        if local in ("gridSpan", "gridBefore", "gridAfter"):   # a table cell of Word is read once for each column it covers
            for key, value in attrs.items():
                if key.rsplit(":", 1)[-1] == "val" and value.strip().lstrip("+").isdigit():
                    weight += min(int(value), self.limit + 1) if len(value) < 12 else self.limit + 1
        elif local == "Relationship" and "chartsheet" in attrs.get("Type", "").lower():
            self.chartsheet = True
        if self.row_depth:
            self.row_items += weight
            if self.row_items > MAX_ROW_ITEMS:
                raise BookFormatError(TOO_LARGE)
            return
        self.items += weight
        if self.items > self.limit:
            raise BookFormatError(TOO_LARGE)
        if self.sheet and local == "row":
            self.row_depth, self.row_items, self.row_text = self.depth, 0, 0

    def end(self, tag):
        if self.row_depth == self.depth:
            self.row_depth = 0
        self.depth -= 1

    def text(self, data):
        if self.row_depth:
            self.row_text += len(data)
            if self.row_text > MAX_ROW_TEXT:
                raise BookFormatError(TOO_LARGE)

    def doctype(self, *_):
        raise BookFormatError(DAMAGED)     # no Office program writes one; entities could make a small part large

    def read(self, f, size):
        parser = expat.ParserCreate()
        parser.buffer_text = False
        parser.StartElementHandler, parser.EndElementHandler = self.start, self.end
        parser.StartDoctypeDeclHandler = self.doctype
        if self.sheet:
            parser.CharacterDataHandler = self.text
        try:
            while True:
                data = f.read(1024 * 1024)
                parser.Parse(data, not data)
                if not data:
                    return
        except expat.ExpatError:
            self.items += size // 4        # it cannot be counted: as many as there can be ("<a/>")
            if self.items > self.limit:
                raise BookFormatError(TOO_LARGE)


WORKSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"


def check_office(path, kind):
    """Word ("docx") and Excel ("xlsx") files are zip files too: refused before they are read when they are too large. The
    limits hold for all parts that are kept in memory together: their size, and the number of their elements. (zipfile
    never gives more bytes of an entry than its directory says, so the sizes there can be trusted.) Where a part lies and
    what it is called is up to the file: what counts is what it is declared as. Only the sheets of an Excel file are read
    row by row."""
    if not zipfile.is_zipfile(path):
        return   # the reader itself says what is wrong
    z = _open(path)
    try:
        types, extensions = _content_types(z)
        size, items, sheets = 0, 0, []
        chartsheet = False
        for i in z.infolist():
            name = i.filename.lower()
            declared = types.get(name) or extensions.get(name.rsplit(".", 1)[-1], set())
            xml = name.endswith((".xml", ".rels")) or any("xml" in c and not c.startswith("image/") for c in declared)
            if not xml:
                continue
            if kind == "xlsx" and name.startswith("xl/worksheets/") and types.get(name) == {WORKSHEET}:
                sheets.append(i)
                continue
            size += i.file_size
            if size > MAX_XML:
                raise BookFormatError(TOO_LARGE)
            part = _Items(False, MAX_ITEMS[kind] - items)
            with z.open(i) as f:
                part.read(f, i.file_size)
            items += part.items
            chartsheet = chartsheet or part.chartsheet
        for i in sheets:
            if chartsheet:       # the sheet of a diagram is read as a whole, and it can be any part
                size += i.file_size
                if size > MAX_XML:
                    raise BookFormatError(TOO_LARGE)
            part = _Items(not chartsheet, MAX_SHEET_ITEMS if not chartsheet else MAX_ITEMS[kind] - items)
            with z.open(i) as f:
                part.read(f, i.file_size)
            items += part.items if chartsheet else 0
    except (zipfile.BadZipFile, NotImplementedError, EOFError, RuntimeError, OSError) as e:
        if isinstance(e, BookFormatError):
            raise
        raise BookFormatError(DAMAGED)
    finally:
        z.close()


class TextBudget:
    """The cells and characters that may be read from one file. A short file can name a long text many times."""

    def __init__(self):
        self.cells, self.chars = 0, 0

    def add(self, chars, cells=0):
        self.cells += cells
        self.chars += chars
        if self.cells > MAX_CELLS or self.chars > MAX_TEXT:
            raise BookFormatError(TOO_LARGE)


def open_workbook(path):
    """An .xlsx file, checked, to be read row by row (values only; nothing of other files it links to)."""
    import openpyxl
    check_office(path, "xlsx")
    return openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)


def sheet_rows(sheet, budget):
    """The rows of a worksheet (openpyxl, read-only) as lists of texts. The size the file states for the sheet is not
    used; the cells and characters are counted, in one budget for all sheets of the file."""
    sheet.reset_dimensions()
    for row in sheet.iter_rows(values_only=True):
        budget.add(0, len(row) + 1)
        texts = ["" if c is None else str(c) for c in row]
        chars = sum(map(len, texts))
        if chars:
            budget.add(chars + 3 * len(texts))
        yield texts


def _read(z, name):
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.file_size > MAX_PART:
        raise BookFormatError(f"A part of the file is too large ({name}).")
    return z.read(info)


def _xml(data):
    return ET.fromstring(data) if data else None


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _join(base_dir, href):
    href = unquote(href.split("#", 1)[0])
    return posixpath.normpath(posixpath.join(base_dir, href)) if href else ""


# ------------------------------------------------------------------------------------------------------------------ EPUB
class _PageText(HTMLParser):
    """Text of an e-book page (XHTML): paragraphs on their own lines, hidden elements left out and counted. A page
    can hold several chapters: it is split where the table of contents points into it (anchors: {element id: title})."""
    SKIP = {"script", "style", "head", "title"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section", "pre"}
    VOID = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "source", "track", "wbr"}

    def __init__(self, anchors=None):
        super().__init__(convert_charrefs=True)
        self.anchors = anchors or {}
        self.used = set()                     # anchors found on the page
        self.sections = [[None, []]]          # [title from the table of contents or None, text parts]
        self.skip = 0
        self.shown = untrusted.HtmlVisibility()
        self.heading, self._in_heading = "", False

    @property
    def parts(self):
        return self.sections[-1][1]

    @property
    def hidden(self):
        return self.shown.hidden

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("id", "name") and value in self.anchors:
                self.used.add(value)
                if "".join(self.parts).strip():
                    self.sections.append([self.anchors[value], []])
                else:
                    self.sections[-1][0] = self.anchors[value]
                break
        self.shown.start(tag, attrs)
        if tag in self.VOID:
            if tag == "br":
                self.parts.append("\n")
            return
        if tag in self.SKIP:
            self.skip += 1
        if tag in {"h1", "h2", "h3"} and not self.heading:
            self._in_heading = True

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        self.shown.end(tag)
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in {"h1", "h2", "h3"}:
            self._in_heading = False
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.skip:
            if self.lasttag == "style":
                self.shown.style_text(data)
            return
        if self.shown.left_out(data):
            return
        self.parts.append(data)
        if self._in_heading:
            self.heading = (self.heading + " " + data).strip()

    def texts(self):
        """[(title or None, text)] of the chapters on this page."""
        out = []
        for title, parts in self.sections:
            lines = (" ".join(l.split()) for l in "".join(parts).split("\n"))
            out.append((title, "\n".join(l for l in lines if l)))
        return out


def _split(base_dir, href):
    """(part name in the zip, fragment) of a link."""
    href, _, fragment = href.partition("#")
    return _join(base_dir, href), unquote(fragment)


class _NavLinks(HTMLParser):
    """The links of a navigation page: (href, text). Those of <nav epub:type="toc"> when the page has one."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.toc = [], []
        self._navs, self._link, self._found = [], None, False

    def handle_starttag(self, tag, attrs):
        if tag == "nav":
            kinds = " ".join(v or "" for k, v in attrs if k.split(":")[-1] == "type").lower().split()
            self._navs.append("toc" in kinds)
            self._found = self._found or "toc" in kinds
        elif tag == "a":
            self._close()
            href = next((v for k, v in attrs if k == "href" and v), None)
            if href:
                self._link = [href, []]

    def handle_endtag(self, tag):
        if tag == "a":
            self._close()
        elif tag == "nav" and self._navs:
            self._close()
            self._navs.pop()

    def handle_data(self, data):
        if self._link:
            self._link[1].append(data)

    def _close(self):
        if self._link:
            entry = (self._link[0], " ".join(" ".join(self._link[1]).split()))
            self.links.append(entry)
            if any(self._navs):
                self.toc.append(entry)
        self._link = None

    def result(self):
        self._close()
        return self.toc if self._found else self.links


def _epub_toc(z, opf_dir, manifest, opf):
    """[(chapter file, fragment, title)] in the order of the EPUB 3 navigation page or the EPUB 2 toc.ncx."""
    entries = []
    nav = next((i for i in manifest.values() if "nav" in (i.get("properties") or "").split()), None)
    if nav:
        page = _read(z, _join(opf_dir, nav["href"]))
        if page and len(page) <= MAX_NAV:
            nav_dir = posixpath.dirname(_join(opf_dir, nav["href"]))
            # only the table of contents, not the landmarks or page list of the same page
            links = _NavLinks()
            links.feed(page.decode("utf-8", "replace"))
            for href, title in links.result():
                entries.append((*_split(nav_dir, href), title))
    if not entries:
        spine = opf.find("{*}spine")
        ncx_id = spine.get("toc") if spine is not None else None
        ncx = manifest.get(ncx_id) or next((i for i in manifest.values() if i.get("media-type") == "application/x-dtbncx+xml"), None)
        if ncx:
            root = _xml(_read(z, _join(opf_dir, ncx["href"])))
            ncx_dir = posixpath.dirname(_join(opf_dir, ncx["href"]))
            for point in (root.iter() if root is not None else []):
                if _local(point.tag) != "navPoint":
                    continue
                label = point.find("{*}navLabel/{*}text")
                content = point.find("{*}content")
                if label is not None and content is not None and label.text:
                    entries.append((*_split(ncx_dir, content.get("src", "")), " ".join(label.text.split())))
    seen, out = set(), []
    for file, fragment, title in entries:
        if title and (file, fragment) not in seen:
            seen.add((file, fragment))
            out.append((file, fragment, title))
    return out


def epub_chapters(path):
    """[{title, text, hidden}] in reading order (the spine). Raises BookFormatError for DRM or broken files."""
    z = _open(path)
    try:
        enc = _xml(_read(z, "META-INF/encryption.xml"))
        if enc is not None:
            # font obfuscation is allowed; anything else encrypted is DRM
            for ref in enc.iter():
                if _local(ref.tag) == "CipherReference" and not re.search(r"\.(otf|ttf|woff2?)$", ref.get("URI", ""), re.I):
                    raise BookFormatError("This e-book is copy-protected (DRM). StarkLLM can only read e-books without copy protection.")
        container = _xml(_read(z, "META-INF/container.xml"))
        rootfile = next((e.get("full-path") for e in (container.iter() if container is not None else []) if _local(e.tag) == "rootfile"), None)
        opf_data = _read(z, rootfile) if rootfile else None
        if not opf_data:
            raise BookFormatError("The e-book has no table of contents file (OPF); it may be damaged.")
        opf, opf_dir = _xml(opf_data), posixpath.dirname(rootfile)
        manifest = {i.get("id"): {"href": i.get("href", ""), "media-type": i.get("media-type", ""), "properties": i.get("properties", "")}
                    for i in opf.iter() if _local(i.tag) == "item"}
        toc = _epub_toc(z, opf_dir, manifest, opf)
        # last_title: the chapter title from the table of contents that a following file without one continues
        # (long chapters are often split into several files); a file without any title becomes "Part n"
        chapters, last_title = [], ""
        toc_of, read = {}, set()
        for file, frag, title in toc:
            toc_of.setdefault(file, []).append((frag, title))
        for ref in opf.iter():
            if _local(ref.tag) != "itemref":
                continue
            item = manifest.get(ref.get("idref"))
            if not item or "html" not in item["media-type"]:
                continue
            name = _join(opf_dir, item["href"])
            if name in read:
                continue   # a file is in the reading order once
            read.add(name)
            data = _read(z, name)
            if not data:
                continue
            page = _PageText({frag: title for frag, title in toc_of.get(name, ()) if frag})
            page.feed(data.decode("utf-8", "replace"))
            # the title of the file itself: a table-of-contents entry for it whose anchor is not on the page (or has none)
            file_title = next((title for frag, title in toc_of.get(name, ()) if not frag or frag not in page.used), None)
            hidden = page.hidden
            for i, (title, text) in enumerate(page.texts()):
                if not text and not hidden:
                    continue
                if not title and i == 0:
                    title = file_title
                if title:
                    last_title = title
                else:
                    title = last_title or page.heading[:80] or f"Part {len(chapters) + 1}"
                chapters.append({"title": title, "text": text, "hidden": hidden})
                hidden = 0
        if not any(c["text"] for c in chapters):
            raise BookFormatError("No text was found in the e-book.")
        return chapters
    except ET.ParseError as e:
        raise BookFormatError(f"The e-book could not be read ({e}).")
    finally:
        z.close()


# ------------------------------------------------------------------------------------------------------------------ PPTX
REL_SLIDE = "/relationships/slide"
REL_NOTES = "/relationships/notesSlide"


def _rels(z, part):
    """{relationship id: (type, target part)} of a part."""
    folder, name = posixpath.split(part)
    root = _xml(_read(z, posixpath.join(folder, "_rels", name + ".rels")))
    out = {}
    for r in (root if root is not None else []):
        out[r.get("Id")] = (r.get("Type", ""), _join(folder, r.get("Target", "")))
    return out


def _shape_paragraphs(root):
    """(is title, [paragraph texts]) for every text shape of a slide or notes page."""
    shapes = []
    for sp in root.iter():
        if _local(sp.tag) != "sp":
            continue
        ph = next((e for e in sp.iter() if _local(e.tag) == "ph"), None)
        kind = ph.get("type", "") if ph is not None else ""
        paras = []
        for p in sp.iter():
            if _local(p.tag) == "p":
                t = "".join(e.text or "" for e in p.iter() if _local(e.tag) == "t").strip()
                if t:
                    paras.append(t)
        shapes.append((kind, paras))
    return shapes


def pptx_slides(path):
    """[{number, title, text, hidden}] in the order of the presentation; hidden slides have no text, only hidden=True."""
    z = _open(path)
    try:
        pres = _xml(_read(z, "ppt/presentation.xml"))
        if pres is None:
            raise BookFormatError("The presentation has no slide list; it may be damaged or not a PowerPoint file.")
        rels = _rels(z, "ppt/presentation.xml")
        order = [rels[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")][1]
                 for s in pres.iter() if _local(s.tag) == "sldId"
                 and s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id") in rels]
        slides = []
        for number, part in enumerate(dict.fromkeys(order), 1):
            root = _xml(_read(z, part))
            if root is None:
                continue
            if root.get("show") == "0":
                slides.append({"number": number, "title": "", "text": "", "hidden": True})
                continue
            title, body = "", []
            for kind, paras in _shape_paragraphs(root):
                if kind in ("title", "ctrTitle") and not title:
                    title = " ".join(paras)
                elif kind not in ("sldNum", "dt", "ftr"):
                    body.extend(paras)
            notes_part = next((target for kind, target in _rels(z, part).values() if kind.endswith(REL_NOTES)), None)
            notes = []
            if notes_part:
                notes_root = _xml(_read(z, notes_part))
                for kind, paras in (_shape_paragraphs(notes_root) if notes_root is not None else []):
                    if kind not in ("sldImg", "sldNum", "dt", "ftr", "hdr"):
                        notes.extend(paras)
            text = "\n".join(body) + (("\nSpeaker notes: " + " ".join(notes)) if notes else "")
            slides.append({"number": number, "title": title, "text": text.strip(), "hidden": False})
        if not any(s["title"] or s["text"] for s in slides):
            raise BookFormatError("No text was found in the presentation.")
        return slides
    except ET.ParseError as e:
        raise BookFormatError(f"The presentation could not be read ({e}).")
    finally:
        z.close()
