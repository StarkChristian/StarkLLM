"""Writes the made-up forms of forms.py as PDF files with real form boxes (AcroForm), for run_forms.py.

    python3 backend/scenarios/make_forms.py <folder>

Standard library only: the PDF is written by hand (Helvetica, one page, the label left of each box).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scenarios.forms import FORMS  # noqa: E402

TOP, STEP, BOX_LEFT, BOX_RIGHT = 740, 42, 300, 545


def _literal(text: str) -> str:
    """A PDF string in parentheses (Latin-1: the German letters of these forms)."""
    return "(" + text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


def _widget(name, kind, extra, rect) -> str:
    x0, y0, x1, y1 = rect
    parts = [f"/T {_literal(name)}", f"/Rect [{x0} {y0} {x1} {y1}]"]
    if extra.get("tooltip"):
        parts.append(f"/TU {_literal(extra['tooltip'])}")
    if kind in ("text", "readonly"):
        parts.append("/FT /Tx")
        if kind == "readonly":
            parts.append("/Ff 1")
        if extra.get("max_len"):
            parts.append(f"/MaxLen {extra['max_len']}")
    elif kind == "check":
        parts.append("/FT /Btn /AS /Off")
    elif kind == "choice":
        parts.append("/FT /Ch /Ff 131072 /Opt [" + " ".join(_literal(o) for o in extra.get("options", [])) + "]")
    elif kind == "signature":
        parts.append("/FT /Sig")
    return " ".join(parts)


def form_pdf(spec) -> bytes:
    lines = [(50, 800, 14, spec["title"]), (50, 782, 9, spec.get("subtitle", ""))]
    widgets = []
    y = TOP
    for name, label, kind, extra in spec["fields"]:
        height = 30 if kind == "signature" else 14 if kind == "check" else 16
        right = BOX_LEFT + 14 if kind == "check" else BOX_RIGHT
        widgets.append(_widget(name, kind, extra, (BOX_LEFT, y - height, right, y)))
        lines.append((50, y - 12, 9, label))
        y -= STEP + (14 if kind == "signature" else 0)
    content = "BT\n" + "\n".join(f"/F1 {size} Tf 1 0 0 1 {x} {yy} Tm {_literal(text)} Tj" for x, yy, size, text in lines if text) + "\nET"
    data = content.encode("latin-1")
    first = 6
    refs = " ".join(f"{first + i} 0 R" for i in range(len(widgets)))
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [{refs}] /DA (/Helv 0 Tf 0 g) /DR << /Font << /Helv 5 0 R >> >> >> >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> /Annots [{refs}] >>",
        None,  # the content stream, as bytes
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ] + [f"<< /Type /Annot /Subtype /Widget /P 3 0 R /F 4 /DA (/Helv 10 Tf 0 g) {w} >>" for w in widgets]
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode()
        if body is None:
            out += f"<< /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"
        else:
            out += body.encode("latin-1")
        out += b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def main(folder: str) -> None:
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    for file_name, spec in FORMS.items():
        (target / file_name).write_bytes(form_pdf(spec))
        print(target / file_name)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "scenario-forms")
