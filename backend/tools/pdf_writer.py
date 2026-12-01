"""Writes small PDFs for tests, scenarios and evaluations (not part of the engine): text in Helvetica, lines, filled boxes,
pictures, outline and metadata. Places are points from the upper left corner.

    doc = Pdf()
    page = doc.page()
    page.text(72, 72, "Total 63.40 GBP")
    doc.save(path)
"""
import io
import zlib
from typing import List, Tuple

# widths of Helvetica, characters 32 to 126 (Adobe's font metrics), in thousandths of the font size
_WIDTHS = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556,
           556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667,
           556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556,
           556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722,
           500, 500, 500, 334, 260, 334, 584]


def width(text: str, size: float) -> float:
    return sum(_WIDTHS[ord(c) - 32] if 32 <= ord(c) <= 126 else 556 for c in text) * size / 1000


def _name(char: str) -> str:
    """A glyph name every PDF reader knows: uniXXXX for what is not ASCII."""
    return f"uni{ord(char):04X}"


class Page:
    def __init__(self, doc: "Pdf", w: float, h: float):
        self.doc, self.w, self.h = doc, w, h
        self.ops: List[bytes] = []
        self.images: List[Tuple[str, int]] = []
        self.alphas = set()

    def _op(self, text: str) -> None:
        self.ops.append(text.encode("latin-1"))

    def text(self, x: float, y: float, text: str, size: float = 11, color=(0, 0, 0), invisible: bool = False, alpha: float = 1.0) -> None:
        self._op("q")
        if alpha < 1:
            self.alphas.add(alpha)
            self._op(f"/A{round(alpha * 1000)} gs")
        r, g, b = color
        codes = "".join(f"{self.doc.code(c):02x}" for c in text)
        self._op(f"BT {3 if invisible else 0} Tr {r} {g} {b} rg /F1 {size} Tf 1 0 0 1 {x:.3f} {self.h - y:.3f} Tm <{codes}> Tj ET Q")

    def box(self, x0: float, y0: float, x1: float, y1: float, text: str, size: float = 11) -> bool:
        """Text in a box, with line breaks between words. Writes nothing and returns False when it does not fit."""
        lines = []
        for line in text.split("\n"):
            current = ""
            for word in line.split(" "):
                longer = f"{current} {word}" if current else word
                if current and width(longer, size) > x1 - x0:
                    lines.append(current)
                    current = word
                else:
                    current = longer
            lines.append(current)
        if len(lines) * size * 1.2 > y1 - y0:
            return False
        for i, line in enumerate(lines):
            if line.strip():
                self.text(x0, y0 + size + i * size * 1.2, line, size)
        return True

    def line(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self._op(f"{x0} {self.h - y0} m {x1} {self.h - y1} l S")

    def rect(self, x0: float, y0: float, x1: float, y1: float, fill=None) -> None:
        r, g, b = fill or (0, 0, 0)
        self._op(f"q {r} {g} {b} rg {x0} {self.h - y1} {x1 - x0} {y1 - y0} re {'B' if fill else 'S'} Q")

    def image(self, picture) -> None:
        """A PIL image or the path of one, over the whole page."""
        from PIL import Image
        picture = picture if hasattr(picture, "tobytes") else Image.open(picture)
        picture = picture.convert("L" if picture.mode in ("L", "1") else "RGB")
        space = "/DeviceGray" if picture.mode == "L" else "/DeviceRGB"
        head = (f"<< /Type /XObject /Subtype /Image /Width {picture.width} /Height {picture.height} /ColorSpace {space} "
                f"/BitsPerComponent 8 /Filter /FlateDecode")
        name = f"Im{len(self.images) + 1}"
        self.images.append((name, self.doc.stream(head, zlib.compress(picture.tobytes()))))
        self._op(f"q {self.w} 0 0 {self.h} 0 0 cm /{name} Do Q")


class Pdf:
    def __init__(self):
        self.pages: List[Page] = []
        self.outline: List[Tuple[int, str, int]] = []  # (level from 1, title, page from 1)
        self.metadata = {}  # title, author, subject, keywords
        self._objects: List[bytes] = [b""]  # number 1 is the catalog
        self._codes = {chr(n): n for n in range(32, 127)}

    def page(self, w: float = 595, h: float = 842) -> Page:
        self.pages.append(Page(self, w, h))
        return self.pages[-1]

    def code(self, char: str) -> int:
        if char not in self._codes:
            free = [n for n in range(127, 256) if n not in self._codes.values()]
            if not free:
                raise ValueError("more than 224 different characters in one PDF")
            self._codes[char] = free[0]
        return self._codes[char]

    def add(self, body: str) -> int:
        self._objects.append(body.encode("latin-1"))
        return len(self._objects)

    def stream(self, head: str, data: bytes) -> int:
        self._objects.append(f"{head} /Length {len(data)} >>\nstream\n".encode("latin-1") + data + b"\nendstream")
        return len(self._objects)

    @staticmethod
    def _string(text: str) -> str:
        return "<" + (b"\xfe\xff" + text.encode("utf-16-be")).hex() + ">"

    def _font(self) -> int:
        extra = sorted((n, c) for c, n in self._codes.items() if n > 126)
        differences = " ".join(f"{n} /{_name(c)}" for n, c in extra)
        rows = [f"<{n:02x}> <{c.encode('utf-16-be').hex()}>" for c, n in sorted(self._codes.items(), key=lambda kv: kv[1])]
        blocks = "\n".join(f"{len(rows[i:i + 100])} beginbfchar\n" + "\n".join(rows[i:i + 100]) + "\nendbfchar" for i in range(0, len(rows), 100))
        cmap = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Adobe-Identity-UCS def /CMapType 2 def\n"
                f"1 begincodespacerange <00> <ff> endcodespacerange\n{blocks}\nendcmap end end")
        unicode_map = self.stream("<<", cmap.encode("ascii"))
        widths = " ".join(str(_WIDTHS[n - 32] if n <= 126 else 556) for n in range(32, 256))
        encoding = f"<< /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [ {differences} ] >>"
        return self.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding {encoding} /FirstChar 32 /LastChar 255 "
                        f"/Widths [ {widths} ] /ToUnicode {unicode_map} 0 R >>")

    def _outline(self, kids: List[int]) -> int:
        """The outline as PDF wants it: every entry knows its parent, its neighbours and its first and last child."""
        root = self.add("")
        numbers = [self.add("") for _ in self.outline]
        parents, open_ = [], []
        for i, (level, _, _) in enumerate(self.outline):
            while open_ and self.outline[open_[-1]][0] >= level:
                open_.pop()
            parents.append(open_[-1] if open_ else -1)
            open_.append(i)
        for i, (_, title, page) in enumerate(self.outline):
            around = [k for k in range(len(parents)) if parents[k] == parents[i]]
            children = [k for k in range(len(parents)) if parents[k] == i]
            at = around.index(i)
            body = f"<< /Title {self._string(title)} /Parent {root if parents[i] < 0 else numbers[parents[i]]} 0 R /Dest [ {kids[page - 1]} 0 R /Fit ]"
            body += f" /Prev {numbers[around[at - 1]]} 0 R" if at else ""
            body += f" /Next {numbers[around[at + 1]]} 0 R" if at + 1 < len(around) else ""
            body += f" /First {numbers[children[0]]} 0 R /Last {numbers[children[-1]]} 0 R /Count {len(children)}" if children else ""
            self._objects[numbers[i] - 1] = (body + " >>").encode("latin-1")
        top = [numbers[k] for k in range(len(parents)) if parents[k] < 0]
        self._objects[root - 1] = f"<< /Type /Outlines /First {top[0]} 0 R /Last {top[-1]} 0 R /Count {len(top)} >>".encode("latin-1")
        return root

    def tobytes(self) -> bytes:
        font, tree, kids = self._font(), self.add(""), []
        for p in self.pages:
            content = self.stream("<< /Filter /FlateDecode", zlib.compress(b"\n".join(p.ops)))
            pictures = " ".join(f"/{name} {number} 0 R" for name, number in p.images)
            states = " ".join(f"/A{round(a * 1000)} << /ca {a} >>" for a in sorted(p.alphas))
            kids.append(self.add(f"<< /Type /Page /Parent {tree} 0 R /MediaBox [ 0 0 {p.w} {p.h} ] /Contents {content} 0 R /Resources "
                                 f"<< /Font << /F1 {font} 0 R >> /XObject << {pictures} >> /ExtGState << {states} >> >> >>"))
        self._objects[tree - 1] = f"<< /Type /Pages /Count {len(kids)} /Kids [ {' '.join(f'{k} 0 R' for k in kids)} ] >>".encode("latin-1")
        outline = f" /Outlines {self._outline(kids)} 0 R" if self.outline else ""
        self._objects[0] = f"<< /Type /Catalog /Pages {tree} 0 R{outline} >>".encode("latin-1")
        info = self.add("<< " + " ".join(f"/{k.capitalize()} {self._string(v)}" for k, v in self.metadata.items()) + " >>")
        out, places = io.BytesIO(), []
        out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        for number, body in enumerate(self._objects, 1):
            places.append(out.tell())
            out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
        start = out.tell()
        out.write(f"xref\n0 {len(places) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{p:010d} 00000 n \n".encode() for p in places))
        out.write(f"trailer\n<< /Size {len(places) + 1} /Root 1 0 R /Info {info} 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
        return out.getvalue()

    def save(self, path) -> None:
        with open(path, "wb") as f:
            f.write(self.tobytes())
