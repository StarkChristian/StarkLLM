"""The numbers of a workspace recipe, calculated in code (services/recipes.py, docs/workspace-recipes.md).

A step file may name calculations under "## Numbers", one per line:

    - sum(amount) from expenses.csv
    - average(amount) from expenses.csv where date in {period}
    - count() from expenses.xlsx where category = travel
    - sum(amount) from expenses.csv where date in 2026-10 by category
    - days from 2026-01-01 to today

Only these forms exist: sum, average, min, max and count over one column of a CSV or XLSX table of the workspace, with
"where <column> = <value>" or "where <column> in <month or year>" (several joined by "and"), grouped "by <column>",
and the days between two dates. Nothing here runs code of the user or of a file: a line that is not one of these forms
is reported as not understood. The model gets the results and writes the text around them; it never calculates.
"""
import csv
import io
import re
import unicodedata
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Callable, List, Optional, Tuple

MAX_ROWS = 200_000       # rows of one table that are read
MAX_GROUPS = 40          # groups of one "by" that are listed
MAX_LINES = 12           # calculations of one step file
FUNCTIONS = {"sum": "sum", "average": "average", "avg": "average", "mean": "average", "min": "min", "max": "max",
             "count": "count"}

_CALC = re.compile(r"^(?P<fn>[a-z]+)\s*\(\s*(?P<col>[^()]*?)\s*\)\s+from\s+(?P<rest>.+)$", re.IGNORECASE)
_DAYS = re.compile(r"^days\s+from\s+(?P<a>\S+)\s+to\s+(?P<b>\S+)$", re.IGNORECASE)
_BY = re.compile(r"\s+by\s+(?P<by>[^=]+)$", re.IGNORECASE)
_WHERE = re.compile(r"\s+where\s+", re.IGNORECASE)
_AND = re.compile(r"\s+and\s+", re.IGNORECASE)
_COND = re.compile(r"^(?P<col>.+?)(?:\s*=\s*|\s+(?P<op>in)\s+)(?P<val>.+)$", re.IGNORECASE)
_MONTH = re.compile(r"^(\d{4})-(\d{1,2})$")
_YEAR = re.compile(r"^(\d{4})$")


class NumbersError(Exception):
    """A calculation that cannot be made; code is one of the words the app translates."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _fold(text) -> str:
    text = unicodedata.normalize("NFKC", str(text if text is not None else "")).strip().lower()
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in text)


def _unquote(text: str) -> str:
    text = (text or "").strip()
    return text[1:-1].strip() if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`" else text


def parse_line(line: str) -> dict:
    """One line of "## Numbers" as a calculation, or {"kind": "error"} when it is not one of the forms."""
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s*", "", line or "").strip()
    days = _DAYS.match(text)
    if days:
        return {"kind": "days", "text": text, "a": days.group("a"), "b": days.group("b")}
    m = _CALC.match(text)
    if not m or m.group("fn").lower() not in FUNCTIONS:
        return {"kind": "error", "text": text, "error": "not_understood"}
    rest, by = m.group("rest").strip(), None
    by_m = _BY.search(rest)
    if by_m:
        by, rest = _unquote(by_m.group("by")), rest[:by_m.start()]
    parts = _WHERE.split(rest, 1)
    conditions = []
    if len(parts) == 2:
        for cond in _AND.split(parts[1].strip()):
            c = _COND.match(cond.strip())
            if not c:
                return {"kind": "error", "text": text, "error": "not_understood"}
            conditions.append((_unquote(c.group("col")), "in" if c.group("op") else "=", _unquote(c.group("val"))))
    file, sheet = _unquote(parts[0]), None
    if "#" in file and file.lower().rsplit("#", 1)[0].endswith(".xlsx"):
        file, sheet = file.rsplit("#", 1)
    fn, column = FUNCTIONS[m.group("fn").lower()], _unquote(m.group("col"))
    if column in ("", "*"):
        column = None
    if not file or (fn != "count" and not column):
        return {"kind": "error", "text": text, "error": "not_understood"}
    return {"kind": "calc", "text": text, "fn": fn, "column": column, "file": file.strip(), "sheet": sheet,
            "where": conditions, "by": by}


def parse(lines) -> List[dict]:
    return [parse_line(l) for l in lines if (l or "").strip()][:MAX_LINES]


def files_named(specs) -> List[str]:
    return list(dict.fromkeys(s["file"] for s in specs if s.get("kind") == "calc"))


# ---------------------------------------------------------------------------------------------------- reading cells
def number(value) -> Optional[Decimal]:
    """A cell as a number: 1234.5, "1,234.50", "1.234,50", "12,5", "€ 1 200,00", "(45.00)" (negative), other digits
    than 0-9. With one comma and exactly three digits after it ("1,234") the comma groups thousands; one dot is the
    decimal point. None when the cell is empty or no number."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            d = Decimal(str(value))
            return d if d.is_finite() else None
        except InvalidOperation:
            return None
    # the minus sign, and the decimal and thousands signs of Persian and Arabic tables
    text = _fold(value).replace("−", "-").replace("\u066b", ".").replace("\u066c", "")
    negative = text.startswith("(") and text.endswith(")")
    text = re.sub(r"[^\d,.\-]", "", text)
    if not re.search(r"\d", text):
        return None
    negative = negative or text.startswith("-") or text.endswith("-")
    text = text.replace("-", "")
    if "," in text and "." in text:
        dec = "," if text.rfind(",") > text.rfind(".") else "."
        text = text.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in text:
        head, _, tail = text.rpartition(",")
        thousands = text.count(",") > 1 or (len(tail) == 3 and 1 <= len(head) <= 3)
        text = text.replace(",", "") if thousands else text.replace(",", ".")
    elif text.count(".") > 1:
        text = text.replace(".", "")
    try:
        d = Decimal(text)
    except InvalidOperation:
        return None
    return -d if negative else d


def day(value) -> Optional[date]:
    """A cell as a date: a date of the table program, 2026-10-03, 03.10.2026, 03/10/2026 (day first unless that
    cannot be), 2026/10/03."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _fold(value)
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
    try:
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", text)
        if m:
            d, mo = int(m.group(1)), int(m.group(2))
            if mo > 12 >= d:
                d, mo = mo, d
            return date(int(m.group(3)), mo, d)
    except ValueError:
        return None
    return None


def table_from_csv(text: str) -> Tuple[List[str], List[list]]:
    text = (text or "").lstrip("﻿")
    first = next((l for l in text.splitlines() if l.strip()), "")
    delimiter = max(",;\t|", key=lambda d: first.count(d))
    rows = []
    for i, row in enumerate(csv.reader(io.StringIO(text), delimiter=delimiter)):
        if i > MAX_ROWS:
            raise NumbersError("too_many_rows")
        if any((c or "").strip() for c in row):
            rows.append(row)
    if not rows:
        raise NumbersError("empty_table")
    return [str(c).strip() for c in rows[0]], rows[1:]


def table_from_xlsx(path: str, sheet: Optional[str] = None) -> Tuple[List[str], List[list]]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet:
            names = {_fold(n): n for n in wb.sheetnames}
            if _fold(sheet) not in names:
                raise NumbersError("sheet_not_found", sheet)
            ws = wb[names[_fold(sheet)]]
        else:
            ws = wb[wb.sheetnames[0]]
        rows = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i > MAX_ROWS:
                raise NumbersError("too_many_rows")
            if any(c is not None and str(c).strip() for c in row):
                rows.append(list(row))
    finally:
        wb.close()
    if not rows:
        raise NumbersError("empty_table")
    return [str(c).strip() if c is not None else "" for c in rows[0]], rows[1:]


# ------------------------------------------------------------------------------------------------------ calculating
def _column(header: List[str], name: str) -> int:
    wanted = _fold(name)
    for i, h in enumerate(header):
        if _fold(h) == wanted:
            return i
    raise NumbersError("column_not_found", name)


def _span(value: str, period) -> Tuple[date, date, str]:
    """The days a "where <column> in ..." means: {period} (the month or year the question names), 2026-10, 2026."""
    v = (value or "").strip()
    if v.lower() in ("{period}", "{month}"):
        if not period:
            raise NumbersError("no_period")
        return period[0], period[1], f"{period[0].isoformat()} to {period[1].isoformat()}"
    m = _MONTH.match(v)
    if m and 1 <= int(m.group(2)) <= 12:
        y, mo = int(m.group(1)), int(m.group(2))
        last = date(y + (mo == 12), mo % 12 + 1, 1).toordinal() - 1
        return date(y, mo, 1), date.fromordinal(last), f"{y}-{mo:02d}"
    m = _YEAR.match(v)
    if m:
        return date(int(v), 1, 1), date(int(v), 12, 31), v
    raise NumbersError("not_understood", value)


def _plain(d: Decimal) -> str:
    """As many decimal places as the cells had ("1340.00", "12.5", "62")."""
    text = format(d, "f")
    return text[1:] if text.startswith("-") and not text.strip("-0.") else text


def _reduce(fn: str, values: List[Decimal], rows: int) -> Optional[str]:
    if fn == "count":
        return str(rows)
    if not values:
        return None
    if fn == "sum":
        return _plain(sum(values, Decimal(0)))
    if fn == "average":
        return _plain((sum(values, Decimal(0)) / len(values)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return _plain(min(values) if fn == "min" else max(values))


def _days_point(text: str, today: date, period) -> date:
    t = (text or "").strip().lower()
    if t == "today":
        return today
    if t in ("{period_start}", "{period_end}"):
        if not period:
            raise NumbersError("no_period")
        return period[0] if t == "{period_start}" else period[1]
    d = day(t)
    if not d:
        raise NumbersError("not_understood", text)
    return d


def _label(spec: dict, spans: List[str]) -> str:
    what = "Number of rows" if spec["fn"] == "count" and not spec["column"] else \
        {"sum": "Sum", "average": "Average", "min": "Smallest value", "max": "Largest value",
         "count": "Number of values"}[spec["fn"]] + f" of \"{spec['column']}\""
    conds = [f"{c} = {v}" for c, op, v in spec["where"] if op == "="] + spans
    return f"{what} in {spec['file']}" + (f" ({', '.join(conds)})" if conds else "")


def evaluate(specs: List[dict], load: Callable[[str, Optional[str]], Tuple[List[str], List[list]]], today: date,
             period=None) -> List[dict]:
    """The results, one per calculation: {"text", "label", "value", "rows", "skipped", "file", "groups", "error",
    "detail"}. load(file, sheet) gives (header, rows) of a table of the workspace or raises NumbersError. A
    calculation that cannot be made has "error" and no value; it never stops the others."""
    out, tables = [], {}
    for spec in specs:
        res = {"text": spec.get("text", ""), "label": spec.get("text", ""), "value": None, "rows": 0, "skipped": 0,
               "file": spec.get("file"), "groups": [], "error": None, "detail": ""}
        try:
            if spec["kind"] == "error":
                raise NumbersError(spec.get("error") or "not_understood")
            if spec["kind"] == "days":
                a, b = _days_point(spec["a"], today, period), _days_point(spec["b"], today, period)
                res.update(label=f"Days from {a.isoformat()} to {b.isoformat()}", value=str((b - a).days))
                out.append(res)
                continue
            key = (spec["file"], spec["sheet"])
            if key not in tables:
                tables[key] = load(spec["file"], spec["sheet"])
            header, rows = tables[key]
            col = _column(header, spec["column"]) if spec["column"] else None
            by = _column(header, spec["by"]) if spec["by"] else None
            tests, spans = [], []
            for c, op, v in spec["where"]:
                i = _column(header, c)
                if op == "in":
                    first, last, shown = _span(v, period)
                    spans.append(f"{c} in {shown}")
                    tests.append((i, "in", (first, last)))
                else:
                    tests.append((i, "=", _fold(v)))
            groups, values, used, skipped = {}, [], 0, 0
            for row in rows:
                cell = lambda i: row[i] if i < len(row) else None   # noqa: E731
                ok = True
                for i, op, wanted in tests:
                    if op == "=":
                        ok = _fold(cell(i)) == wanted
                    else:
                        d = day(cell(i))
                        ok = bool(d and wanted[0] <= d <= wanted[1])
                    if not ok:
                        break
                if not ok:
                    continue
                value = None
                if col is not None:
                    raw = cell(col)
                    if raw is None or not str(raw).strip():
                        continue
                    value = number(raw)
                    if value is None and spec["fn"] != "count":
                        skipped += 1
                        continue
                used += 1
                if value is not None:
                    values.append(value)
                if by is not None:
                    name = str(cell(by)).strip() if cell(by) is not None and str(cell(by)).strip() else "-"
                    g = groups.setdefault(name, [[], 0])
                    g[1] += 1
                    if value is not None:
                        g[0].append(value)
            res.update(label=_label(spec, spans), rows=used, skipped=skipped,
                       value=_reduce(spec["fn"], values, used))
            if by is not None:
                if len(groups) > MAX_GROUPS:
                    raise NumbersError("too_many_groups", spec["by"])
                res["label"] += f", by \"{spec['by']}\""
                res["groups"] = [{"key": k, "value": _reduce(spec["fn"], v, n), "rows": n}
                                 for k, (v, n) in sorted(groups.items())]
            if res["value"] is None:
                raise NumbersError("no_values")
        except NumbersError as e:
            res.update(value=None, groups=[], error=e.code, detail=e.detail)
        except Exception as e:   # a damaged table is a calculation that could not be made, not a failed answer
            res.update(value=None, groups=[], error="unreadable", detail=type(e).__name__)
        out.append(res)
    return out


REASONS = {
    "not_understood": "this line is not one of the calculations StarkLLM knows",
    "file_not_found": "the table is not in this workspace",
    "file_excluded": "the recipe says that this file is not read",
    "not_a_table": "the file is not a CSV or XLSX table",
    "sheet_not_found": "the sheet is not in the file",
    "column_not_found": "the column is not in the table",
    "no_period": "the question names no month or year",
    "no_values": "no row with a number matches",
    "empty_table": "the table is empty",
    "too_many_rows": "the table is too large",
    "too_many_groups": "there are too many groups",
    "unreadable": "the table could not be read",
}


def block(results: List[dict]) -> str:
    """The results as the model reads them."""
    lines = []
    for r in results:
        if r["error"]:
            why = REASONS.get(r["error"], "it could not be calculated")
            lines.append(f"- {r['text']}: COULD NOT BE CALCULATED ({why}{': ' + r['detail'] if r['detail'] else ''}).")
            continue
        note = f"; {r['skipped']} cell(s) without a number were left out" if r["skipped"] else ""
        if r["groups"]:
            lines.append(f"- {r['label']} ({r['rows']} row(s){note}):")
            lines += [f"    - {g['key']}: {g['value'] if g['value'] is not None else '-'} ({g['rows']} row(s))"
                      for g in r["groups"]]
            lines.append(f"    - all together: {r['value']}")
        elif r["file"]:
            lines.append(f"- {r['label']}: {r['value']} ({r['rows']} row(s){note})")
        else:
            lines.append(f"- {r['label']}: {r['value']}")
    return "\n".join(lines)
