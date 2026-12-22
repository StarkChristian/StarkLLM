"""The ruled tables of a PDF as rows of cells (PDF tables -> CSV/XLSX, owner's choice of 29 Nov).

pdf_reader already finds the grids that horizontal and vertical lines form (Page.has_table, document health); here the
text of the page is put into the cells of such a grid, character by character, by the middle of each character. No
extra library: pdfplumber and PyMuPDF are not part of StarkLLM, PDFium (pypdfium2) gives everything needed.

What is read and what not:

* tables with lines (a grid): yes. Tables that only line up text in columns without lines are left as text, they are
  still in the passages of the page;
* a cell that spans several columns or rows: its text stands in the first cell it covers, the others stay empty;
* hidden text (white, tiny, outside the page, transparent: untrusted.pdf_hidden_test) is not put into cells, the same
  as in the text of the page;
* right-to-left cells (Arabic, Persian) are put in reading order (untrusted.rtl_line).

All of it happens on this PC; nothing is sent anywhere.
"""
import bisect
import logging
from typing import Dict, List

from app.services import pdf_reader, readable_text, untrusted

logger = logging.getLogger(__name__)

# limits for files that come from strangers
MAX_TABLES = 200          # per document
MAX_ROWS = 2_000          # per table
MAX_COLUMNS = 60          # per table
MAX_CELL_CHARS = 2_000


def _slot(lines: List[float], value: float, descending: bool = False) -> int:
    """The index of the cell between two neighbouring lines that holds value, or -1 outside."""
    if descending:
        lines = [-v for v in lines]
        value = -value
    i = bisect.bisect_right(lines, value) - 1
    return i if 0 <= i < len(lines) - 1 else -1


def _cell_text(parts: List[List[Dict]]) -> str:
    out = []
    for chars in parts:
        text = readable_text.cleaned("".join(ch["c"] for ch in chars))   # no control signs, as in the text of the page
        if untrusted._RTL_LETTER.search(text):
            text = untrusted.rtl_line([{"chars": chars}])
        text = " ".join(text.split())
        if text:
            out.append(text)
    return " ".join(out)[:MAX_CELL_CHARS]


def page_tables(page) -> List[List[List[str]]]:
    """The tables of one page (pdf_reader.Page), each a list of rows from top to bottom, each row a list of cell texts
    from left to right. Rows without any text are left out."""
    grids = page.table_grids()
    if not grids:
        return []
    hidden = untrusted.pdf_hidden_test(page)
    # cells[(grid, row, col)] = [chars of one line, chars of the next line, ...]
    cells: Dict[tuple, List[List[Dict]]] = {}
    for n_line, line in enumerate(page.lines()):
        for span in line["spans"]:
            if hidden(span):
                continue
            for ch in span["chars"]:
                x0, y0, x1, y1 = ch["bbox"]
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                for g, grid in enumerate(grids):
                    bx0, by0, bx1, by1 = grid["bbox"]
                    if not (bx0 <= cx <= bx1 and by0 <= cy <= by1):
                        continue
                    col, row = _slot(grid["cols"], cx), _slot(grid["rows"], cy, descending=True)
                    if col < 0 or row < 0:
                        break
                    parts = cells.setdefault((g, row, col), [])
                    if not parts or parts[-1][0].get("_line") != n_line:
                        parts.append([])
                    parts[-1].append({**ch, "_line": n_line})
                    break
    tables = []
    for g, grid in enumerate(grids):
        n_rows = min(len(grid["rows"]) - 1, MAX_ROWS)
        n_cols = min(len(grid["cols"]) - 1, MAX_COLUMNS)
        rows = []
        for r in range(n_rows):
            row = [_cell_text(cells.get((g, r, c), [])) for c in range(n_cols)]
            if any(row):
                rows.append(row)
        if rows and sum(1 for row in rows for cell in row if cell) >= 2:
            tables.append(rows)
    return tables


def document_tables(path: str) -> List[Dict]:
    """The tables of a PDF file: [{"number": 1, "page": 1, "rows": [[...], ...]}, ...]; numbers count through the
    whole document, pages are 1-based. A page that cannot be read is skipped."""
    out: List[Dict] = []
    with pdf_reader.open(path) as doc:
        if getattr(doc, "needs_pass", False):
            return out
        for n in range(doc.whole_pages()):
            if len(out) >= MAX_TABLES:
                break
            try:
                found = page_tables(doc[n])
            except Exception as e:   # one odd page must not hide the tables of the others
                logger.info("tables of page %d not read: %s", n + 1, e)
                continue
            for rows in found[:MAX_TABLES - len(out)]:
                out.append({"number": len(out) + 1, "page": n + 1, "rows": rows})
    return out


def add_passages(page, page_num: int, file_path: str, prefix: str, basename: str,
                 chunks: List[str], metadatas: List[Dict], ids: List[str]) -> int:
    """The ruled tables of a PDF page once more, as passages with cell names (document_tables.passages), so answers
    can cite cells (B3). Tables are numbered through the document (metadatas holds the earlier pages' passages). A
    table that cannot be read never stops the reading of the document. Returns the number of passages added."""
    from app.services import document_tables
    before = len({m.get("table") for m in metadatas if m.get("type") == "table"})
    try:
        found = page_tables(page)[:max(0, MAX_TABLES - before)]
    except Exception as e:
        logger.info(f"RAG: tables of page {page_num + 1} not read ({e})")
        return 0
    added = 0
    for k, rows in enumerate(found):
        number = before + k + 1
        for idx, text in enumerate(document_tables.passages({"number": number, "page": page_num + 1, "rows": rows})):
            chunks.append(text)
            metadatas.append({
                "source": file_path,
                "page": page_num,
                "type": "table",
                "table": number,
                "locator": f"Page {page_num + 1}, table {number}",
                "chunk": 10_000 + number * 100 + idx,
            })
            ids.append(f"{prefix}_{basename}_p{page_num}_t{number}_{idx}")
            added += 1
    return added
