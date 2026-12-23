"""Tables of documents: which file types have a table reader, export as CSV and XLSX, passages for answers.

A small registry: a reader takes the path of a readable (decrypted) file and gives
[{"number": 1, "page": 1, "rows": [["Item", "Price"], ...]}, ...]. PDF is the first one (pdf_tables.py); another format
plugs in with register(".ext", reader) and gets the preview, the export and the answers with cell names for free.

Cells are named like in a spreadsheet: column letter and row number (B3). The same names stand in the preview of the
document viewer, in the exported XLSX and in the passages the answers are written from, so "Table 2, B3" in an answer
can be found in all three places.
"""
import csv
import io
from typing import Callable, Dict, List, Optional

TableReader = Callable[[str], List[Dict]]
_READERS: Dict[str, TableReader] = {}


def register(ext: str, reader: TableReader) -> None:
    _READERS[ext.lower() if ext.startswith(".") else "." + ext.lower()] = reader


def reader_for(ext: str) -> Optional[TableReader]:
    ext = (ext or "").lower()
    return _READERS.get(ext if ext.startswith(".") else "." + ext)


def supported() -> List[str]:
    return sorted(_READERS)


def tables_of(path: str, ext: str) -> List[Dict]:
    reader = reader_for(ext)
    return reader(path) if reader else []


def _pdf_reader(path: str) -> List[Dict]:
    from app.services import pdf_tables
    return pdf_tables.document_tables(path)


register(".pdf", _pdf_reader)


# ----------------------------------------------------------------------------------------------------- names

def column_name(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def cell_name(row: int, col: int) -> str:
    """0-based row and column -> "B3"."""
    return f"{column_name(col)}{row + 1}"


# ----------------------------------------------------------------------------------------------------- export

def _as_text(value: str) -> str:
    """A cell that a spreadsheet program would take for a formula is kept as the text it is."""
    value = value or ""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") and not _is_number(value) else value


def _is_number(value: str) -> bool:
    try:
        float(value.replace(",", "."))
        return True
    except ValueError:
        return False


def to_csv(rows: List[List[str]]) -> bytes:
    """UTF-8 with a byte order mark, so that Excel shows umlauts, Persian and Chinese right."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    for row in rows:
        writer.writerow([_as_text(c) for c in row])
    return buf.getvalue().encode("utf-8-sig")


def sheet_title(table: Dict) -> str:
    return f"Table {table['number']} (p. {table['page']})"[:31]


def to_xlsx(tables: List[Dict]) -> bytes:
    """One sheet per table; every cell is written as text, never as a formula."""
    from openpyxl import Workbook
    from openpyxl.cell.cell import TYPE_STRING

    wb = Workbook()
    wb.remove(wb.active)
    for table in tables:
        ws = wb.create_sheet(sheet_title(table))
        for r, row in enumerate(table["rows"], start=1):
            for c, value in enumerate(row, start=1):
                if value:
                    cell = ws.cell(row=r, column=c)
                    cell.value = value
                    cell.data_type = TYPE_STRING
    if not tables:
        wb.create_sheet("Tables")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ----------------------------------------------------------------------------------------------------- answers

MAX_PASSAGE_CHARS = 1_800


def passages(table: Dict) -> List[str]:
    """The table as passages for the index: every cell with its name, so an answer can say which cell a value is from.
    Long tables are cut into several passages; each one repeats the header row."""
    rows = table["rows"]
    head = (f"Table {table['number']} on page {table['page']} ({len(rows)} rows, {max(len(r) for r in rows)} columns). "
            "Cells are named by column letter and row number, like B3.")

    def line(r: int) -> str:
        return f"Row {r + 1}: " + " | ".join(f"{cell_name(r, c)} {v}" for c, v in enumerate(rows[r]) if v)

    first = line(0)
    out, current = [], [head, first]
    for r in range(1, len(rows)):
        text = line(r)
        if sum(len(t) + 1 for t in current) + len(text) > MAX_PASSAGE_CHARS and len(current) > 2:
            out.append("\n".join(current))
            current = [head, first]
        current.append(text)
    out.append("\n".join(current))
    return out
