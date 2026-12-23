"""The ruled tables of a PDF page as geometry: the grids that its horizontal and vertical lines form. Used by
pdf_reader (Page.has_table for the document health, Page.table_grids for the cells of pdf_tables.py). Only numbers."""
from typing import Dict, List, Tuple

MAX_CROSSINGS = 6_000          # of lines, when tables are looked for


def around(boxes):
    """The box around boxes (x0, y0, x1, y1)."""
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


_SNAP = 3.0       # lines this close to each other are one line
_MIN_EDGE = 3.0   # shorter strokes are no table lines


def _merge(segments: List[Tuple[float, float, float]]) -> List[Tuple[float, float, float]]:
    """Segments (place, from, to) on one axis: nearly the same place becomes one, touching ones are joined."""
    groups: List[List[Tuple[float, float, float]]] = []
    for s in sorted(segments):
        if groups and s[0] - groups[-1][-1][0] <= _SNAP:
            groups[-1].append(s)
        else:
            groups.append([s])
    out = []
    for group in groups:
        place = sum(s[0] for s in group) / len(group)
        joined: List[List[float]] = []
        for _, a, b in sorted(group, key=lambda s: s[1]):
            if joined and a <= joined[-1][1] + _SNAP:
                joined[-1][1] = max(joined[-1][1], b)
            else:
                joined.append([a, b])
        out += [(place, a, b) for a, b in joined if b - a >= _MIN_EDGE]
    return out


def _axis_lines(edges):
    """The horizontal lines (y, x0, x1) and the vertical lines (x, y0, y1) among the edges, merged."""
    across, upright = [], []
    for (x0, y0), (x1, y1) in edges:
        if abs(y1 - y0) < 1 and abs(x1 - x0) >= 1:
            across.append(((y0 + y1) / 2, min(x0, x1), max(x0, x1)))
        elif abs(x1 - x0) < 1 and abs(y1 - y0) >= 1:
            upright.append(((x0 + x1) / 2, min(y0, y1), max(y0, y1)))
    return _merge(across), _merge(upright)


def grids(edges) -> List[Dict]:
    """The grids of tables() with their lines: bbox, the x of the column lines from left to right and the y of the row
    lines from top to bottom (pdf_tables.py puts the text into the cells between them)."""
    across, upright = _axis_lines(edges)
    out = []
    for x0, y0, x1, y1 in tables(edges, (across, upright)):
        cols = sorted({round(x, 1) for x, a, b in upright if x0 - _SNAP <= x <= x1 + _SNAP and b > y0 + _SNAP and a < y1 - _SNAP})
        rows = sorted({round(y, 1) for y, a, b in across if y0 - _SNAP <= y <= y1 + _SNAP and b > x0 + _SNAP and a < x1 - _SNAP},
                      reverse=True)
        if len(cols) >= 2 and len(rows) >= 2:
            out.append({"bbox": (x0, y0, x1, y1), "cols": cols, "rows": rows})
    return out


def tables(edges, lines=None) -> List[Tuple[float, float, float, float]]:
    """The boxes of the grids that horizontal and vertical lines form: at least two cells in at least two columns."""
    across, upright = lines if lines is not None else _axis_lines(edges)
    if len(across) < 2 or len(upright) < 3 or len(across) * len(upright) > 250_000:
        return []
    corners: Dict[Tuple[int, int], bool] = {}
    for i, (y, x0, x1) in enumerate(across):
        for j, (x, y0, y1) in enumerate(upright):
            if x0 - _SNAP <= x <= x1 + _SNAP and y0 - _SNAP <= y <= y1 + _SNAP:
                corners[(i, j)] = True
    if len(corners) > MAX_CROSSINGS:
        return []
    cells = []
    for i, j in corners:
        # the smallest rectangle up and to the right whose four corners are crossings of the same lines
        rights = [k for k in range(len(upright)) if upright[k][0] > upright[j][0] + _SNAP and (i, k) in corners]
        ups = [k for k in range(len(across)) if across[k][0] > across[i][0] + _SNAP and (k, j) in corners]
        rights.sort(key=lambda k: upright[k][0])
        ups.sort(key=lambda k: across[k][0])
        found = next(((u, r) for u in ups for r in rights if (u, r) in corners), None)
        if found:
            u, r = found
            cells.append((upright[j][0], across[i][0], upright[r][0], across[u][0]))
    found = []
    left = list(dict.fromkeys(cells))
    while left:
        group, todo = [], [left.pop()]
        while todo:
            cell = todo.pop()
            group.append(cell)
            mine = {(cell[a], cell[b]) for a in (0, 2) for b in (1, 3)}
            near = [o for o in left if any((o[a], o[b]) in mine for a in (0, 2) for b in (1, 3))]
            left = [o for o in left if o not in near]
            todo += near
        if len(group) > 1 and len({cell[0] for cell in group}) > 1:
            found.append(around(group))
    return found
