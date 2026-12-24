"""The fields of a PDF form (docs/design/pdf-forms.md, part 1): read with PDFium, nothing written, nothing sent.

For every field of an AcroForm: its kind (text, check, radio, choice, signature), its name, the tooltip the
form gives it, the label printed next to it on the page, its options, its value, where it is on the page, and whether
it is read-only or must be filled in. The label is what the user reads on paper: the tooltip if the form has one, else
the nearest line of text left of the field on its row, else the nearest line above it. The technical name is only the
last resort and is never shown as a label when one of the others is there.

Forms only in XFA (an older kind of form that PDFium here cannot show) and files with a password have no fields to
read: `unsupported` says which. Push buttons (print, reset, send) ask nothing of the user: they are left out and
do not count toward MAX_FIELDS. Everything happens under the PDFium lock of pdf_reader and within its limits.

    form = pdf_form.read(path)  # {"fields": [...], "pages": 3, "left_out": False, "unsupported": None, "title": "..."}
"""
import ctypes
from typing import Dict, List, Optional, Tuple

import pypdfium2.raw as c

from app.services import pdf_reader

MAX_FIELDS = 1000         # fields listed from one file (a 13-page Wohngeld form has 722); more are read in part
MAX_WIDGETS = 5000        # widgets looked at in one file, push buttons included
MAX_PAGES = 200           # pages of a form looked at
MAX_TEXT = 300            # characters kept of a name, tooltip, label, value or option
MAX_OPTIONS = 100
LABEL_ROW = 0.6           # a line is on the field's row when it overlaps this much of the field's height
LABEL_ABOVE = 3.0         # a line above the field counts up to this many field heights away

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


def label_for(rect, lines, right_to_left: bool = False) -> str:
    """The printed label of a field: the nearest line before it on its row (left of it; right of it in a right-to-left
    form), else the nearest line above it (also one that starts further left, as a heading over a box)."""
    x0, y0, x1, y1 = rect
    height = max(y1 - y0, 1.0)
    row, above = [], []
    for text, (left, b, r, t) in lines:
        overlap = min(t, y1) - max(b, y0)
        if overlap >= LABEL_ROW * min(height, t - b):
            gap = (left - x1) if right_to_left else (x0 - r)
            if gap >= -2:
                row.append((gap, text))
        elif b >= y1 - 1 and b - y1 <= LABEL_ABOVE * height and left < x1 + height:
            above.append((b - y1, abs(left - x0), text))
    if row:
        return min(row)[1]
    if above:
        return min(above)[2]
    return ""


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
                                field = _widget(form.raw, annot, number)
                                if field and field["kind"] != "button":
                                    found.append(field)
                        finally:
                            c.FPDFPage_CloseAnnot(annot)
                finally:
                    c.FPDF_ClosePage(page)
            if found:
                lines = _page_lines(doc, number, [f["rect"] for f in found])
                rtl = _right_to_left(lines)
                for field in found:
                    field["label"] = field["tooltip"] or label_for(field["rect"], lines, rtl) or field["name"]
                    field["near"] = _near(field["rect"], lines)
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

