"""A picture of one page of a form with the values the user is about to save, drawn by PDFium from a filled copy that
is kept in memory only: nothing is written to disk and the original file is never changed."""
import io
import math
from typing import Dict

import pypdfium2 as pdfium

from app.services import pdf_form_write, pdf_reader

LONGEST = 1400   # pixels of the long side of the picture: readable on screen, small enough to send quickly
PRINT_LONGEST = 2400   # for paper: about 200 dots per inch on an A4 page


def preview(path: str, values: Dict, page: int, longest: int = LONGEST) -> bytes:
    """The page `page` (from 1) of the form in `path`, filled with `values`, as a PNG picture whose long side is at
    most `longest` pixels (PRINT_LONGEST for printing). ValueError for a page the form does not have or a form that
    cannot be filled in here."""
    data, _ = pdf_form_write.fill(path, values)
    with pdf_reader._LOCK:
        pdf = pdfium.PdfDocument(data)
        try:
            if not 1 <= page <= len(pdf):
                raise ValueError("no such page")
            pdf.init_forms()
            sheet = pdf[page - 1]
            try:
                width, height = (abs(float(x)) for x in sheet.get_size())
                if not (0 < width < 1e7 and 0 < height < 1e7):
                    raise ValueError("page has no size that can be drawn")
                scale = min(longest / max(width, height), math.sqrt(pdf_reader.MAX_AREA / (width * height)))
                pdf_reader._check_pictures(sheet.raw)
                picture = sheet.render(scale=scale, may_draw_forms=True).to_pil().convert("RGB")
            finally:
                sheet.close()
        finally:
            pdf.close()
    out = io.BytesIO()
    picture.save(out, format="PNG", optimize=True)
    return out.getvalue()
