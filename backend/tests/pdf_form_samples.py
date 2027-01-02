"""Small PDF forms written by hand for the tests of services/pdf_form.py (no library writes them, so the tests need
nothing beyond the engine)."""
import re
from typing import List, Optional


def _pdf(objects: List[str]) -> bytes:
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + body.encode("latin-1") + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _text(lines) -> str:
    """Content stream: (x, y, text) in Helvetica 10."""
    parts = ["BT /F1 10 Tf"]
    for x, y, text in lines:
        parts.append(f"1 0 0 1 {x} {y} Tm ({text}) Tj")
    parts.append("ET")
    return "\n".join(parts)


def form(fields: Optional[List[str]] = None, lines=None, xfa: bool = False) -> bytes:
    """A one-page A4 form. `fields` are the dictionaries of the widgets (without /Type, /Subtype and /P)."""
    if fields is None:
        fields = [
            "/FT /Tx /T (street) /Rect [200 700 400 718] /Ff 2 /MaxLen 40 /V (Hauptstr. 1)",
            "/FT /Tx /T (tax_no) /TU (Your tax number) /Rect [200 660 400 678]",
            "/FT /Btn /T (married) /Rect [200 620 214 634] /AS /Off /AP << /N << /Yes 9 0 R /Off 9 0 R >> >>",
            "/FT /Ch /T (status) /Ff 131072 /Opt [(single) (married) (widowed)] /Rect [200 580 400 598]",
            "/FT /Sig /T (sign) /Rect [200 500 400 540]",
            "/FT /Tx /T (fixed) /Ff 1 /Rect [200 460 400 478] /V (12345)",
        ]
    if lines is None:
        lines = [(50, 800, "Application for a parking permit"), (50, 705, "Street and number"),
                 (50, 665, "Tax"), (50, 625, "Married"), (200, 602, "Family status"), (50, 545, "Signature"),
                 (50, 465, "Office use only")]
    first = 10  # objects 1..9 are fixed, the widgets follow
    refs = " ".join(f"{first + i} 0 R" for i in range(len(fields)))
    content = _text(lines)
    xfa_entry = " /XFA 8 0 R" if xfa else ""
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [{refs}] /DA (/Helv 0 Tf 0 g) "
        f"/DR << /Font << /Helv 5 0 R >> >>{xfa_entry} >> >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        f"/Resources << /Font << /F1 5 0 R >> >> /Annots [{refs}] >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        "<< >>",
        "<< >>",
        "<< /Length 20 >>\nstream\n<xdp:xdp></xdp:xdp>\nendstream",
        "<< /Type /XObject /Subtype /Form /BBox [0 0 14 14] /Length 0 >>\nstream\n\nendstream",
    ]
    for body in fields:
        shown = "" if re.search(r"/F \d", body) else "/F 4 "   # a field may bring its own flags (hidden: /F 2)
        objects.append(f"<< /Type /Annot /Subtype /Widget /P 3 0 R {shown}/DA (/Helv 10 Tf 0 g) {body} >>")
    return _pdf(objects)


def plain() -> bytes:
    """A PDF without a form."""
    content = _text([(50, 800, "Just a letter")])
    return _pdf([
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ])


def radio_form(options=("cash", "bank")) -> bytes:
    """A one-page form with one radio group "pay" (a parent field whose kids are the buttons)."""
    content = _text([(50, 705, "Payment")])
    kids = " ".join(f"{8 + i} 0 R" for i in range(len(options)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [7 0 R] /DA (/Helv 0 Tf 0 g) "
        "/DR << /Font << /Helv 5 0 R >> >> >> >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        f"/Resources << /Font << /F1 5 0 R >> >> /Annots [{kids}] >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        "<< /Type /XObject /Subtype /Form /BBox [0 0 14 14] /Length 0 >>\nstream\n\nendstream",
        f"<< /FT /Btn /Ff 49152 /T (pay) /V /Off /Kids [{kids}] >>",
    ]
    for i, value in enumerate(options):
        x = 200 + 100 * i
        objects.append(f"<< /Type /Annot /Subtype /Widget /P 3 0 R /Parent 7 0 R /F 4 /Rect [{x} 700 {x + 14} 714] "
                       f"/AS /Off /AP << /N << /{value} 6 0 R /Off 6 0 R >> >> >>")
    return _pdf(objects)


def parent_form(fields) -> bytes:
    """A one-page form whose text fields keep their entries (/T, /Ff, /MaxLen ...) on a parent field, each with one
    kid widget that has only its place: as in Anmeldung München. `fields`: (parent entries, rect) pairs."""
    content = _text([(50, 800, "Anmeldung")])
    first = 6  # objects 1..5 are fixed; then the parents, then their widgets
    count = len(fields)
    parents = " ".join(f"{first + i} 0 R" for i in range(count))
    kids = " ".join(f"{first + count + i} 0 R" for i in range(count))
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [{parents}] /DA (/Helv 0 Tf 0 g) "
        "/DR << /Font << /Helv 5 0 R >> >> >> >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        f"/Resources << /Font << /F1 5 0 R >> >> /Annots [{kids}] >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for i, (entries, _rect) in enumerate(fields):
        objects.append(f"<< /FT /Tx {entries} /DA (/Helv 10 Tf 0 g) /Kids [{first + count + i} 0 R] >>")
    for i, (_entries, rect) in enumerate(fields):
        x0, y0, x1, y1 = rect
        objects.append(f"<< /Type /Annot /Subtype /Widget /P 3 0 R /Parent {first + i} 0 R /F 4 "
                       f"/Rect [{x0} {y0} {x1} {y1}] >>")
    return _pdf(objects)
