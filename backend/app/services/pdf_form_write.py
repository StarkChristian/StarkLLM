"""Writing the values the user confirmed into a copy of a PDF form (docs/design/pdf-forms.md, part 2).

PDFium (already in the engine) sets each value through its form layer, the same way a person types into the box, so
the box also gets the look of its new value and the copy looks right in every PDF program and on paper. No new
library is needed. The copy is saved as an addition to the original bytes (an incremental save): the original part
stays byte for byte as it was, so a signature of the office on the form stays valid. The original file is only read.

What is never written: signature boxes, push buttons, boxes the form marks read-only, a choice that is not one of the
box's options, text longer than the box allows, and letters the form's look cannot draw well (right-to-left and
other scripts that need joined letters: see `drawable`). Each box left out comes back with the reason.

    data, skipped = pdf_form_write.fill(path, {"p1-f1": "Lindenweg 7", "p1-f3": True})
"""
import ctypes
import io
import os
import re
from typing import Dict, List, Tuple

import pypdfium2 as pdfium
import pypdfium2.raw as c

from app.services import pdf_form, pdf_reader

MAX_VALUE = 500
# Latin, Greek and Cyrillic draw well with the fonts PDFium adds; scripts from Hebrew on (right-to-left, joined or
# complex letters) would be drawn unjoined or in the wrong order.
_NOT_DRAWABLE = re.compile(r"[\u0590-\u1dff\u2e80-\uffff]")
_SPACE = 0x20


def drawable(text: str) -> bool:
    return not _NOT_DRAWABLE.search(str(text or ""))


def filled_name(name: str) -> str:
    """"Antrag.pdf" -> "Antrag (filled).pdf"."""
    base = os.path.basename(str(name or "form").replace("\\", "/"))
    stem = base[:-4] if base.lower().endswith(".pdf") else base
    return f"{stem or 'form'} (filled).pdf"


def _wide(text: str):
    data = (text + "\0").encode("utf-16-le")
    return ctypes.cast(ctypes.create_string_buffer(data, len(data)), c.FPDF_WIDESTRING)


_DATE = re.compile(r"\s*(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4})\s*")


def for_box_choices(field: Dict, value) -> List:
    """What to type into the box, best first. A date typed with its dots ("01.02.2027", "1.2.2027") for a box of single
    cells (comb), one per digit: the digits in the order typed, day and month with two each, the year with four digits
    in 8 cells ("01022027"), with its last two only in 6 cells (that form asks for a two-digit year: "010227"). When
    the number of cells is set on the field above the box and not on the box itself (Anmeldung München: "einzug"),
    PDFium does not show it here: then both, and the box itself shows which one it takes (_write). Never cut
    silently: anything else stays as it is, and a value still too long is left out with the reason "too_long"."""
    if not (field.get("comb") and isinstance(value, str)):
        return [value]
    m = _DATE.fullmatch(value)
    if not m:
        return [value]
    day, month, year = m.group(1).zfill(2), m.group(2).zfill(2), m.group(3)
    whole, short = day + month + year, day + month + year[2:]
    cells = field.get("max_len")
    if not cells:
        return [whole, short]
    return [whole] if cells == 8 else [short] if cells == 6 else [value]


def for_box(field: Dict, value):
    """The first choice of for_box_choices: what is checked before the form is touched."""
    return for_box_choices(field, value)[0]


def _problem(field: Dict, value) -> str:
    """Why this value cannot go into this box, or ""."""
    kind = field["kind"]
    if kind in ("signature", "button"):
        return "never"
    if field.get("read_only"):
        return "read_only"
    if kind == "check":
        return "" if isinstance(value, bool) else "invalid"
    text = str(value if value is not None else "")
    if len(text) > MAX_VALUE or "\x00" in text:
        return "too_long" if len(text) > MAX_VALUE else "invalid"
    if kind in ("choice", "radio"):
        if text and text not in (field.get("options") or [field.get("option")]):
            return "not_an_option"
        return ""
    if field.get("max_len") and len(text) > field["max_len"]:
        return "too_long"
    if not drawable(text):
        return "letters"
    return ""


def _click(form, page, annot):
    rect = c.FS_RECTF()
    c.FPDFAnnot_GetRect(annot, rect)
    x, y = (rect.left + rect.right) / 2, (rect.top + rect.bottom) / 2
    c.FORM_OnLButtonDown(form, page, 0, x, y)
    c.FORM_OnLButtonUp(form, page, 0, x, y)


def _option_index(form, annot, text: str) -> int:
    """The box's own number of the option shown as `text`, or -1. Not the place in the field's list of options: blank
    options are left out of that list, so the places after one differ."""
    count = max(0, min(c.FPDFAnnot_GetOptionCount(form, annot), pdf_form.MAX_OPTIONS))
    return next((i for i in range(count) if pdf_form._option(form, annot, i) == text), -1)


def _set(form, page, annot, field: Dict, value) -> bool:
    """One value into one widget, as typing or clicking would; True when the box took it."""
    kind = field["kind"]
    if not c.FORM_SetFocusedAnnot(form, annot):
        return False
    try:
        if kind == "text":
            c.FORM_SelectAllText(form, page)
            c.FORM_ReplaceSelection(form, page, _wide(str(value)))
        elif kind == "choice":
            text = str(value)
            if text:
                index = _option_index(form, annot, text)
                if index < 0:
                    return False
                c.FORM_SetIndexSelected(form, page, index, True)
        elif kind == "check":
            if bool(c.FPDFAnnot_IsChecked(form, annot)) != bool(value):
                _click(form, page, annot)
        elif kind == "radio":
            if str(value) == field.get("option") and not c.FPDFAnnot_IsChecked(form, annot):
                _click(form, page, annot)
    finally:
        c.FORM_ForceToKillFocus(form)
    return True


def _stored(form, annot) -> str:
    """The text the box holds now, exactly (not shortened or tidied like pdf_form's reading)."""
    size = c.FPDFAnnot_GetFormFieldValue(form, annot, None, 0)
    if not size or size <= 2:
        return ""
    size = min(int(size), 8 * MAX_VALUE + 2)
    buffer = ctypes.create_string_buffer(size)
    c.FPDFAnnot_GetFormFieldValue(form, annot, ctypes.cast(buffer, ctypes.POINTER(c.FPDF_WCHAR)), size)
    return buffer.raw[: size - 2].decode("utf-16-le", errors="replace")


def _cut(wanted: str, got: str) -> bool:
    """The box kept only the start of the text: it takes fewer characters (MaxLen, also one set above the box)."""
    return len(got) < len(wanted) and wanted.startswith(got)


def _write(form, page, annot, field: Dict, choices: List) -> object:
    """The first of `choices` the box takes whole: True; "too_long" when the box cut every one (it then keeps what it
    held); False when the box cannot be written."""
    if field["kind"] != "text":
        return _set(form, page, annot, field, choices[0])
    for value in choices:
        if not _set(form, page, annot, field, value):
            return False
        if not _cut(str(value), _stored(form, annot)):
            return True
    _set(form, page, annot, field, field.get("value") or "")
    return "too_long"


def _radio_groups(fields: List[Dict]) -> Dict[str, List[Dict]]:
    groups: Dict[str, List[Dict]] = {}
    for f in fields:
        if f["kind"] == "radio":
            groups.setdefault(f["name"], []).append(f)
    return groups


def plan(fields: List[Dict], values: Dict) -> Tuple[Dict[str, object], List[Dict]]:
    """Which widget gets which values (best first, for_box_choices), and the boxes left out with the reason. A value for
    one button of a radio group goes to the button whose option it is."""
    by_id = {f["id"]: f for f in fields}
    groups = _radio_groups(fields)
    todo: Dict[str, object] = {}
    skipped: List[Dict] = []
    for field_id, value in values.items():
        field = by_id.get(field_id)
        if field is None:
            skipped.append({"id": field_id, "reason": "unknown"})
            continue
        if field["kind"] == "radio":
            options = [g.get("option") for g in groups[field["name"]]]
            if value not in options:
                skipped.append({"id": field_id, "reason": "not_an_option"})
                continue
            field = next(g for g in groups[field["name"]] if g.get("option") == value)
        choices = for_box_choices(field, value)
        problem = _problem(field, choices[0])
        if problem:
            skipped.append({"id": field_id, "reason": problem})
        else:
            todo[field["id"]] = choices
    return todo, skipped


def fill(path: str, values: Dict) -> Tuple[bytes, List[Dict]]:
    """The bytes of a filled copy of the form in `path` and the boxes left out."""
    form_info = pdf_form.read(path)
    if form_info["unsupported"]:
        raise ValueError(form_info["unsupported"])
    todo, skipped = plan(form_info["fields"], values)
    by_page: Dict[int, Dict[str, object]] = {}
    for field in form_info["fields"]:
        if field["id"] in todo:
            by_page.setdefault(field["page"], {})[field["id"]] = (field, todo[field["id"]])
    out = io.BytesIO()
    with pdf_reader._LOCK:
        pdf = pdfium.PdfDocument(path)
        try:
            pdf.init_forms()
            form = pdf.formenv.raw
            for number, wanted in by_page.items():
                _fill_page(pdf, form, number, wanted, skipped)
            pdf.save(out, flags=c.FPDF_INCREMENTAL)
        finally:
            pdf.close()
    return out.getvalue(), skipped


def _fill_page(pdf, form, number: int, wanted: Dict, skipped: List[Dict]):
    """The widgets of one page, matched to the ids pdf_form.read gave them (same order, same rect)."""
    page = c.FPDF_LoadPage(pdf.raw, number - 1)
    if not page:
        skipped.extend({"id": i, "reason": "unreadable"} for i in wanted)
        return
    c.FORM_OnAfterLoadPage(page, form)
    done = set()
    try:
        for i in range(c.FPDFPage_GetAnnotCount(page)):
            annot = c.FPDFPage_GetAnnot(page, i)
            if not annot:
                continue
            try:
                widget = pdf_form._widget(form, annot, number - 1) if c.FPDFAnnot_GetSubtype(annot) == c.FPDF_ANNOT_WIDGET else None
                if widget is None:
                    continue
                for field_id, (field, choices) in wanted.items():
                    if field_id not in done and widget["name"] == field["name"] and widget["rect"] == field["rect"]:
                        written = _write(form, page, annot, field, choices)
                        if written:
                            done.add(field_id)
                        if written == "too_long":
                            skipped.append({"id": field_id, "reason": "too_long"})
                        break
            finally:
                c.FPDFPage_CloseAnnot(annot)
    finally:
        c.FORM_OnBeforeClosePage(page, form)
        c.FPDF_ClosePage(page)
    skipped.extend({"id": i, "reason": "unreadable"} for i in wanted if i not in done)
