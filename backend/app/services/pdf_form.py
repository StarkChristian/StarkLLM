"""The fields of a PDF form (docs/design/pdf-forms.md, part 1): read with PDFium, nothing written, nothing sent.

For every field of an AcroForm: its kind (text, check, radio, choice, signature), its name, the tooltip the
form gives it, the label printed next to it on the page, its options, its value, where it is on the page, and whether
it is read-only or must be filled in. The label is what the user reads on paper: the tooltip if the form has one, else
the nearest line of text left of the field on its row, else the nearest line above it (in a table: the column heading
and the row). The technical name is only the last resort and is never shown as a label when one of the others is
there. When the tooltip and the printed label share no word, `label_unsure` says that it is not sure which box this is.

Forms only in XFA (an older kind of form that PDFium here cannot show) and files with a password have no fields to
read: `unsupported` says which. Push buttons (print, reset, send) ask nothing of the user: they are left out and
do not count toward MAX_FIELDS; so are hidden helper boxes of form programs (never on paper). Everything happens under the PDFium lock of pdf_reader and within its limits.

    form = pdf_form.read(path)  # {"fields": [...], "pages": 3, "left_out": False, "unsupported": None, "title": "..."}
"""
import ctypes
import re
from typing import Dict, List, Optional, Tuple

import pypdfium2.raw as c

from app.services import pdf_form_legend, pdf_form_question, pdf_reader

MAX_FIELDS = 1000         # fields listed from one file (a 13-page Wohngeld form has 722); more are read in part
MAX_WIDGETS = 5000        # widgets looked at in one file, push buttons included
MAX_PAGES = 200           # pages of a form looked at
MAX_TEXT = 300            # characters kept of a name, tooltip, label, value or option
MAX_OPTIONS = 100
LABEL_ROW = 0.6           # a line is on the field's row when it overlaps this much of the field's height
LABEL_ABOVE = 3.0         # a line above the field counts up to this many field heights away
COLUMN_ABOVE = 220.0      # a column heading over a box in a table counts up to this far above it (points)
_WEAK = re.compile(r"^\W*[0-9A-Za-z]{1,2}[.)]?\W*$")   # a row number or letter: "1", "5.", "e)"
_LETTERS = re.compile(r"[^\W\d_]{2,}")    # a word after a box to tick: "ja", "no"
_HEADING = re.compile(r"[^\W\d_]{3,}")   # a column heading has a word, not only numbers ("1 2 3 4 5")
_WORD = re.compile(r"[^\W\d_]{4,}")
_HIDDEN = c.FPDF_ANNOT_FLAG_HIDDEN | c.FPDF_ANNOT_FLAG_NOVIEW   # helper boxes of form programs, never on paper
_BREAK = ("-", "\u2010", "\u00ad")    # a word broken at the end of a line: "persecu-" / "tion"
_ROW_NUMBER = re.compile(r"\s*\(\d+\)$")

_KINDS = {
    c.FPDF_FORMFIELD_TEXTFIELD: "text",
    c.FPDF_FORMFIELD_CHECKBOX: "check",
    c.FPDF_FORMFIELD_RADIOBUTTON: "radio",
    c.FPDF_FORMFIELD_COMBOBOX: "choice",
    c.FPDF_FORMFIELD_LISTBOX: "choice",
    c.FPDF_FORMFIELD_SIGNATURE: "signature",
    c.FPDF_FORMFIELD_PUSHBUTTON: "button",
}


def _clip(text) -> str:
    text = " ".join(str(text or "").replace("\x00", "").split())
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 1].rstrip() + "…"


def _wide(call, *args) -> str:
    """A UTF-16 string of PDFium: first the size, then the text."""
    size = call(*args, None, 0)
    if not size or size <= 2:
        return ""
    size = min(int(size), 64 * 1024)
    buffer = ctypes.create_string_buffer(size)
    call(*args, ctypes.cast(buffer, ctypes.POINTER(c.FPDF_WCHAR)), size)
    return _clip(buffer.raw[: size - 2].decode("utf-16-le", errors="replace"))


def _option(form, annot, index: int) -> str:
    size = c.FPDFAnnot_GetOptionLabel(form, annot, index, None, 0)
    if not size or size <= 2:
        return ""
    buffer = ctypes.create_string_buffer(min(int(size), 64 * 1024))
    c.FPDFAnnot_GetOptionLabel(form, annot, index, ctypes.cast(buffer, ctypes.POINTER(c.FPDF_WCHAR)), len(buffer))
    return _clip(buffer.raw[: len(buffer) - 2].decode("utf-16-le", errors="replace"))


def _max_len(annot) -> Optional[int]:
    value = ctypes.c_float()
    if c.FPDFAnnot_HasKey(annot, b"MaxLen") and c.FPDFAnnot_GetNumberValue(annot, b"MaxLen", ctypes.byref(value)):
        return int(value.value) if 0 < value.value < 100_000 else None
    return None


def _widget(form, annot, page_number: int) -> Optional[Dict]:
    kind = _KINDS.get(c.FPDFAnnot_GetFormFieldType(form, annot))
    if kind is None:
        return None
    rect = c.FS_RECTF()
    if not c.FPDFAnnot_GetRect(annot, rect):
        return None
    flags = c.FPDFAnnot_GetFormFieldFlags(form, annot)
    field = {
        "page": page_number + 1,
        "name": _wide(c.FPDFAnnot_GetFormFieldName, form, annot),
        "kind": kind,
        "tooltip": _wide(c.FPDFAnnot_GetFormFieldAlternateName, form, annot),
        "value": "" if kind == "signature" else _wide(c.FPDFAnnot_GetFormFieldValue, form, annot),
        "rect": [round(min(rect.left, rect.right), 1), round(min(rect.bottom, rect.top), 1),
                 round(max(rect.left, rect.right), 1), round(max(rect.bottom, rect.top), 1)],
        "read_only": bool(flags & c.FPDF_FORMFLAG_READONLY),
        "required": bool(flags & c.FPDF_FORMFLAG_REQUIRED),
        "options": [],
        "max_len": _max_len(annot) if kind == "text" else None,
        # one cell per character (comb, flag bit 25): "Tag | Monat | Jahr" as 8 cells takes the digits of a date only
        "comb": kind == "text" and bool(flags & (1 << 24)),
    }
    if kind == "choice":
        count = max(0, min(c.FPDFAnnot_GetOptionCount(form, annot), MAX_OPTIONS))
        field["options"] = [o for o in (_option(form, annot, i) for i in range(count)) if o]
    elif kind in ("check", "radio"):
        field["value"] = _wide(c.FPDFAnnot_GetFormFieldExportValue, form, annot) if c.FPDFAnnot_IsChecked(form, annot) else ""
        field["option"] = _wide(c.FPDFAnnot_GetFormFieldExportValue, form, annot)
    return field


def _inside(box, rect) -> bool:
    left, b, r, t = box
    return left >= rect[0] - 1 and r <= rect[2] + 1 and b >= rect[1] - 1 and t <= rect[3] + 1


def _page_lines(doc, number: int, rects) -> List[Tuple[str, Tuple[float, float, float, float]]]:
    """The printed lines of a page with their box: (text, (left, bottom, right, top)). The values of the fields are
    drawn into the page when it is read; what stands inside a field is left out."""
    from app.services import untrusted
    out = []
    try:
        page = doc[number]
        lines = page.lines()
    except pdf_reader.PdfError:
        return out
    for line in lines:
        chars = [ch for s in line["spans"] for ch in s["chars"]]
        if not chars:
            continue
        text = "".join(ch["c"] for ch in chars)
        if pdf_reader._RTL_LETTER.search(text):
            text = untrusted.rtl_line(line["spans"])
        text = _clip(text)
        box = (min(ch["bbox"][0] for ch in chars), min(ch["bbox"][1] for ch in chars),
               max(ch["bbox"][2] for ch in chars), max(ch["bbox"][3] for ch in chars))
        if text and not any(_inside(box, rect) for rect in rects):
            out.append((text, box))
    return out


def _weak(text: str) -> bool:
    return bool(_WEAK.match(text))


def label_for(rect, lines, right_to_left: bool = False, tick: bool = False) -> str:
    """The printed label of a field: the nearest line before it on its row (left of it; right of it in a right-to-left
    form), else the nearest line above it (also one that starts further left, as a heading over a box). In a table,
    where the line before the box is only a row number or letter, the meaning of that letter from the table's key
    ("c) Vorname/n", see pdf_form_legend), else the heading of the box's own column (the nearest line above that stands
    over the box) and the row: "Family name (2)". A box to tick is labelled by the words just
    after it, as in "[ ] yes  [ ] no", when there are any."""
    x0, y0, x1, y1 = rect
    height = max(y1 - y0, 1.0)
    row, after, above, column = [], [], [], []
    for text, (left, b, r, t) in lines:
        overlap = min(t, y1) - max(b, y0)
        if overlap >= LABEL_ROW * min(height, t - b):
            gap = (left - x1) if right_to_left else (x0 - r)
            if gap >= -2:
                row.append((gap, text, (left, b, r, t)))
            behind = (x0 - r) if right_to_left else (left - x1)
            if tick and -2 <= behind <= max(2 * height, 12.0) and _LETTERS.search(text):
                after.append((behind, text))
        elif b >= y1 - 1:
            over = min(r, x1) - max(left, x0) >= 0.5 * max(min(r - left, x1 - x0), 1.0)
            if over and b - y1 <= COLUMN_ABOVE and _HEADING.search(text):
                column.append((b - y1, text))
            if b - y1 <= LABEL_ABOVE * height and left < x1 + height:
                above.append((b - y1, 0 if over else 1, abs(left - x0), text))
    if after:
        return min(after)[1]
    near_row = min(row)[1] if row else ""
    if near_row and not _weak(near_row):
        return near_row
    if near_row:
        keyed = pdf_form_legend.label(rect, near_row, min(row)[2], lines)
        if keyed:
            return keyed
    if near_row and column:
        return f"{min(column)[1]} ({near_row.strip(' .)')})"
    if near_row:
        return near_row
    if above:   # of the lines at about the same height, the one over the box wins
        nearest = min(a[0] for a in above)
        return min((a for a in above if a[0] <= nearest + 3), key=lambda a: (a[1], a[0], a[2]))[3]
    return ""


def whole_words(label: str, lines) -> str:
    """A label printed over two lines with a word broken between them ("persecu-" / "tion and ...") is put back
    together: the line just above it when the label starts in the middle of a word, the line just below it when the
    label ends with the first half of one."""
    box = next((b for text, b in lines if text == label), None)
    if box is None:
        return label
    left, b, r, t = box
    height = max(t - b, 1.0)

    def touching(text, other, below):
        ol, ob, orr, ot = other
        gap = (b - ot) if below else (ob - t)
        return text != label and -0.5 * height <= gap <= 0.6 * height and min(r, orr) - max(left, ol) > 0

    if label[:1].islower():
        before = [text for text, other in lines if touching(text, other, False) and text.endswith(_BREAK)]
        if before:
            label = before[0][:-1] + label
    if label.endswith(_BREAK):
        after = [text for text, other in lines if touching(text, other, True) and text[:1].islower()]
        if after:
            label = label[:-1] + after[0]
    return _clip(label)


def _from_column(found: List[Dict]) -> None:
    """A box of a table with no label of its own, far below the column headings (the lower rows), takes the label of
    the nearest box above it in the same column, with its row counted from the top of the column: "Name (5)"."""
    by_top = sorted(found, key=lambda f: -f["rect"][3])
    for n, field in enumerate(by_top):
        if field["tooltip"] or field["printed"]:
            continue
        x0, y0, x1, y1 = field["rect"]
        chain, bottom = [], y0
        for f in reversed(by_top[:n]):   # from the nearest box up, as long as the rows follow each other closely
            fx0, fy0, fx1, _ = f["rect"]
            if abs(fx0 - x0) > 3 or abs(fx1 - x1) > 3 or fy0 < bottom:
                continue
            if fy0 - bottom > 3 * max(y1 - y0, 12.0):
                break
            chain.append(f)
            bottom = fy0
        named = next((f for f in chain if f["tooltip"] or f["printed"]), None)
        if named is not None:
            field["printed"] = f"{_ROW_NUMBER.sub('', named['tooltip'] or named['printed'])} ({len(chain) + 1})"


def disagree(tooltip: str, printed: str) -> bool:
    """True when the form's help text shares no word at all with the text printed close to the box: then it is not
    sure which box this is. Words are compared by their first five letters, so "ledig" and "Ledigen" agree."""
    a = {w[:5].lower() for w in _WORD.findall(tooltip or "")}
    b = {w[:5].lower() for w in _WORD.findall(printed or "")}
    return bool(a and b and not a & b)


def _shared(a: str, b: str) -> int:
    return len({w[:5].lower() for w in _WORD.findall(a or "")} & {w[:5].lower() for w in _WORD.findall(b or "")})


def _copied_answers(found: List[Dict], lines, rtl: bool) -> None:
    """Boxes to tick printed "Ja"/"Nein" on several rows (several questions) that all carry one help text: it belongs
    to the row whose question shares the most words with it ("Ja, mein letzter Antrag war ein Kurzantrag." and "Mein
    letzter Antrag ... war ein Kurzantrag?"). On the other rows it was copied there by the form program and says
    something else, so it is left out; the box is then labelled by what is printed ("Ja") and its question."""
    groups: Dict[str, List[Dict]] = {}
    for field in found:
        if field["kind"] in ("check", "radio") and field["tooltip"] and pdf_form_question.is_answer(field["printed"]):
            groups.setdefault(field["tooltip"], []).append(field)
    taken = {f["printed"] for f in found if f["kind"] in ("text", "choice") and f["printed"]}
    for tooltip, group in groups.items():
        rows = {round(f["rect"][1] / 4) for f in group}
        if len(rows) < 2:
            continue
        score = {}
        for field in group:
            asked = pdf_form_question.question(field["rect"], lines, rtl, taken) or ""
            row = round(field["rect"][1] / 4)
            score[row] = max(score.get(row, 0), _shared(tooltip, asked))
        best = max(score.values())
        if best < 2:
            continue
        for field in group:
            if score[round(field["rect"][1] / 4)] < best:
                field["tooltip"] = ""
                field["label"] = field["printed"]


def _mark_unsure(found: List[Dict], lines) -> None:
    """`label_unsure`: the form gives one help text to several boxes of this page; on one of them it matches the text
    printed around it, and this box has a printed label of its own that shares no word with it. Then the help text
    was copied onto the wrong box and it is not sure which box this is. A help text in another language, a short form
    ("Lfd. Nr.") or the same help text for every row of a table is not enough: many forms do that and are right."""
    agree: Dict[str, List[bool]] = {}
    for field in found:
        if field["tooltip"] and field["kind"] != "radio":
            around = _close(field["rect"], lines, field["printed"]) + " " + field["near"]
            field["_agrees"] = not disagree(field["tooltip"], around)
            agree.setdefault(field["tooltip"], []).append(field["_agrees"])
    for field in found:
        agrees = field.pop("_agrees", True)
        others = agree.get(field["tooltip"], [])
        field["label_unsure"] = bool(not agrees and len(others) > 1 and any(others)
                                     and _LETTERS.search(field["printed"] or ""))


def _with_question(found: List[Dict], lines, rtl: bool) -> None:
    """A box to tick labelled only "Ja" or "Nein" gets the question it answers before its label."""
    taken = {field["printed"] for field in found if field["kind"] in ("text", "choice") and field["printed"]}
    for field in found:
        if field["kind"] in ("check", "radio") and pdf_form_question.is_answer(field["label"]):
            asked = pdf_form_question.question(field["rect"], lines, rtl, taken)
            if asked:
                field["label"] = _clip(f"{whole_words(asked, lines)}: {field['label'].strip()}")


def _close(rect, lines, label: str) -> str:
    """The printed label and every line on the box's row or just above or below it."""
    x0, y0, x1, y1 = rect
    band = 1.5 * max(y1 - y0, 12.0)
    middle = (y0 + y1) / 2
    return " ".join([label] + [text for text, (_l, b, _r, t) in lines if abs((b + t) / 2 - middle) <= band])


def _right_to_left(lines) -> bool:
    text = "".join(t for t, _ in lines)
    return len(pdf_reader._RTL_LETTER.findall(text)) > len(pdf_reader._LTR.findall(text))


def read(path: str) -> Dict:
    """The fields of the form in `path`, in the order of the pages, top to bottom, then in reading direction."""
    result = {"fields": [], "pages": 0, "left_out": False, "unsupported": None, "title": ""}
    with pdf_reader.open(path) as doc:
        if doc.needs_pass:
            result["unsupported"] = "password"
            return result
        pdf = doc._pdf
        with pdf_reader._LOCK:
            pages = len(pdf)
            form = getattr(pdf, "formenv", None)
            xfa = c.FPDF_GetXFAPacketCount(pdf.raw) > 0
        result["pages"] = pages
        if form is None:
            result["unsupported"] = "xfa" if xfa else None
            return result
        fields: List[Dict] = []
        widgets = 0
        for number in range(min(pages, MAX_PAGES)):
            found = []
            with pdf_reader._LOCK:
                page = c.FPDF_LoadPage(pdf.raw, number)
                if not page:
                    continue
                c.FORM_OnAfterLoadPage(page, form.raw)   # without it, ticked boxes and their values are not seen
                try:
                    for i in range(c.FPDFPage_GetAnnotCount(page)):
                        if len(fields) + len(found) >= MAX_FIELDS or widgets >= MAX_WIDGETS:
                            result["left_out"] = True
                            break
                        annot = c.FPDFPage_GetAnnot(page, i)
                        if not annot:
                            continue
                        try:
                            if c.FPDFAnnot_GetSubtype(annot) == c.FPDF_ANNOT_WIDGET:
                                widgets += 1
                                field = None if c.FPDFAnnot_GetFlags(annot) & _HIDDEN else _widget(form.raw, annot, number)
                                if field and field["kind"] != "button":
                                    found.append(field)
                        finally:
                            c.FPDFPage_CloseAnnot(annot)
                finally:
                    c.FORM_OnBeforeClosePage(page, form.raw)
                    c.FPDF_ClosePage(page)
            if found:
                lines = _page_lines(doc, number, [f["rect"] for f in found])
                rtl = _right_to_left(lines)
                for field in found:
                    field["near"] = _near(field["rect"], lines)
                    printed = whole_words(label_for(field["rect"], lines, rtl, field["kind"] in ("check", "radio")), lines)
                    field["printed"] = printed
                _from_column(found)
                for field in found:
                    field["label"] = field["tooltip"] or field["printed"] or field["name"]
                _copied_answers(found, lines, rtl)
                _mark_unsure(found, lines)
                _with_question(found, lines, rtl)
                found.sort(key=lambda f: (-round(f["rect"][3] / 4), f["rect"][2] * -1 if rtl else f["rect"][0]))
                fields += found
                if not result.get("title"):
                    result["title"] = _clip(" / ".join(t for t, _ in sorted(lines, key=lambda item: -item[1][3])[:2]))
            if result["left_out"]:
                break
        if pages > MAX_PAGES:
            result["left_out"] = True
        if not fields and xfa:
            result["unsupported"] = "xfa"
    for n, field in enumerate(fields, 1):
        field["id"] = f"p{field['page']}-f{n}"
    result["fields"] = fields
    return result


def _near(rect, lines, rows: int = 4) -> str:
    """The text around a field (a few lines above, on and below its row): what the explanation may look at."""
    x0, y0, x1, y1 = rect
    height = max(y1 - y0, 10.0)
    close = [(abs((b + t) / 2 - (y0 + y1) / 2), text) for text, (_left, b, _right, t) in lines
             if abs((b + t) / 2 - (y0 + y1) / 2) <= rows * height]
    return _clip(" / ".join(text for _, text in sorted(close)[: rows * 2]))

