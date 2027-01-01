"""One scan in the Scan window: the pages stay in memory until the user adds them as one PDF, or drop when the window
is closed (docs/design/eyes.md, 1.5 and 2.2).

* A session belongs to one user and one workspace; a user has one session at a time (a new one ends the old one).
* "Scan" runs in the background (a feeder with many pages takes minutes); the window asks for the state.
* Every page is opened and saved again as a plain JPEG (no metadata of the scanner, turned upright); a page from a
  scanner that only sends PDF is drawn as a picture. With two-sided scanning, blank back pages are left out.
* Pages can be turned, removed and put in another order. "Add" makes one PDF of them (Pillow); the API hands it to the
  upload pipeline, where it is stored like an upload (encrypted while protection is on) and read with OCR.
* A session ends by itself SESSION_SECONDS after its last use. Nothing of it is written to disk.
"""
import base64
import io
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from PIL import Image, ImageOps

from app.services import escl_client
from app.services.escl_client import Scanner, ScannerError

SESSION_SECONDS = 15 * 60
PREVIEW_PX = 360
MAX_PAGES = escl_client.MAX_PAGES
BLANK_INK = 0.003         # share of dark pixels below which a back page counts as blank
OPTIONS = {"source": ("Platen", "Feeder"), "color": ("Grayscale8", "RGB24"), "paper": ("A4", "Letter")}


@dataclass
class Page:
    id: str
    image: Image.Image
    rotation: int = 0          # degrees clockwise: 0, 90, 180, 270
    preview: str = ""


@dataclass
class Session:
    id: str
    user_id: int
    workspace_id: int
    scanner_id: str
    scanner: Scanner
    options: Dict
    pages: List[Page] = field(default_factory=list)
    state: str = "ready"       # ready | scanning | error
    error: str = ""
    used: float = field(default_factory=time.monotonic)
    ended: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)


_sessions: Dict[str, Session] = {}
_lock = threading.Lock()


def clean_options(raw: Dict) -> Dict:
    out = {k: (raw.get(k) if raw.get(k) in allowed else allowed[0]) for k, allowed in OPTIONS.items()}
    dpi = raw.get("dpi")
    out["dpi"] = dpi if isinstance(dpi, int) and dpi in (150, 200, 300, 400, 600) else 300
    out["duplex"] = bool(raw.get("duplex")) and out["source"] == "Feeder"
    return out


def _expire() -> None:
    now = time.monotonic()
    for sid, s in list(_sessions.items()):
        if now - s.used > SESSION_SECONDS:
            s.ended = True
            _sessions.pop(sid, None)


def start(user_id: int, workspace_id: int, scanner_id: str, scanner: Scanner, options: Dict) -> Session:
    with _lock:
        _expire()
        for sid, s in list(_sessions.items()):
            if s.user_id == user_id:
                s.ended = True
                _sessions.pop(sid)
        s = Session(id=secrets.token_urlsafe(12), user_id=user_id, workspace_id=workspace_id, scanner_id=scanner_id,
                    scanner=scanner, options=clean_options(options))
        _sessions[s.id] = s
        return s


def get(session_id: str, user_id: int) -> Optional[Session]:
    with _lock:
        _expire()
        s = _sessions.get(session_id)
        if s is None or s.user_id != user_id:
            return None
        s.used = time.monotonic()
        return s


def end(session_id: str, user_id: int) -> bool:
    with _lock:
        s = _sessions.get(session_id)
        if s is None or s.user_id != user_id:
            return False
        s.ended = True
        _sessions.pop(session_id)
        return True


# ---------------------------------------------------------------------------------------------------------------
# pages
# ---------------------------------------------------------------------------------------------------------------
def _pdf_pictures(data: bytes, limit: int) -> List[Image.Image]:
    """The pages of a PDF the scanner sent, at 300 dpi, at most `limit`. Under the one PDFium lock of pdf_reader (PDFium
    must not be used by two threads at once, and documents are read meanwhile) and within its page size: a larger page
    is drawn smaller."""
    import pypdfium2
    from app.services import pdf_reader
    with pdf_reader._LOCK:
        try:
            pdf = pypdfium2.PdfDocument(data)
        except pypdfium2.PdfiumError as e:
            raise ScannerError("bad_answer", f"page is no PDF: {e}") from None
        try:
            out = []
            for i in range(min(len(pdf), max(0, limit))):
                page = pdf[i]
                try:
                    width, height = page.get_size()
                    scale = 300 / 72
                    if width * height * scale * scale > pdf_reader.MAX_AREA:
                        scale = 0.999 * (pdf_reader.MAX_AREA / max(1.0, width * height)) ** 0.5   # drawn pixels round up
                    out.append(page.render(scale=scale).to_pil().convert("RGB"))
                finally:
                    page.close()
            return out
        finally:
            pdf.close()


def _pictures(kind: str, data: bytes, limit: int = MAX_PAGES) -> List[Image.Image]:
    """The page(s) of one answer of the scanner as upright pictures (L or RGB)."""
    if kind == "application/pdf" or data[:5] == b"%PDF-":
        return _pdf_pictures(data, limit)
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise ScannerError("bad_answer", f"page is no picture: {e}") from None
    img = ImageOps.exif_transpose(img)
    img = img.convert("L" if img.mode in ("1", "L", "LA", "I;16") else "RGB")
    return [Image.frombytes(img.mode, img.size, img.tobytes())]   # the pixels only: no metadata of the scanner


def blank(img: Image.Image) -> bool:
    small = img.convert("L")
    small.thumbnail((200, 200))
    hist = small.histogram()
    dark = sum(hist[:160])
    return dark / max(1, small.width * small.height) < BLANK_INK


def _preview(img: Image.Image, rotation: int) -> str:
    small = img.copy()
    small.thumbnail((PREVIEW_PX, PREVIEW_PX))
    if rotation:
        small = small.rotate(-rotation, expand=True)
    out = io.BytesIO()
    small.convert("RGB").save(out, "JPEG", quality=70)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()


def add_pages(s: Session, answers: List, duplex: bool = False) -> int:
    """The scanner's answers as pages of the session; returns how many were added."""
    added = 0
    for kind, data in answers:
        for img in _pictures(kind, data, MAX_PAGES - len(s.pages)):
            if len(s.pages) >= MAX_PAGES:
                return added
            if duplex and blank(img):
                continue
            s.pages.append(Page(id=secrets.token_hex(4), image=img, preview=_preview(img, 0)))
            added += 1
    return added


def run_scan(s: Session, *, capabilities: Callable = escl_client.capabilities, scan: Callable = escl_client.scan) -> None:
    """Scans into the session (in a background thread). The result is in s.state / s.error / s.pages."""
    try:
        caps = capabilities(s.scanner)
        o = s.options
        settings = escl_client.scan_settings(caps, source=o["source"], color=o["color"], dpi=o["dpi"],
                                             paper=o["paper"], duplex=o["duplex"])
        answers = scan(s.scanner, settings, max_pages=MAX_PAGES - len(s.pages))
        with s.lock:
            if s.ended:
                return
            if not add_pages(s, answers, duplex=o["duplex"]):
                raise ScannerError("no_pages", "only blank pages")
            s.state, s.error = "ready", ""
    except ScannerError as e:
        with s.lock:
            s.state, s.error = "error", e.code
    except Exception:
        with s.lock:
            s.state, s.error = "error", "bad_answer"
    finally:
        s.used = time.monotonic()


def begin_scan(s: Session, start_thread: Callable) -> bool:
    with s.lock:
        if s.state == "scanning" or len(s.pages) >= MAX_PAGES:
            return False
        s.state, s.error = "scanning", ""
    start_thread(run_scan, s)
    return True


def edit(s: Session, order: Optional[List[str]] = None, rotate: Optional[Dict[str, int]] = None,
         remove: Optional[List[str]] = None) -> None:
    with s.lock:
        if remove:
            s.pages = [p for p in s.pages if p.id not in set(remove)]
        if order:
            by_id = {p.id: p for p in s.pages}
            first = [by_id[i] for i in dict.fromkeys(order) if i in by_id]
            s.pages = first + [p for p in s.pages if p not in first]
        for pid, degrees in (rotate or {}).items():
            page = next((p for p in s.pages if p.id == pid), None)
            if page is not None and isinstance(degrees, int) and degrees % 90 == 0:
                page.rotation = (page.rotation + degrees) % 360
                page.preview = _preview(page.image, page.rotation)


def to_pdf(s: Session) -> bytes:
    with s.lock:
        images = [p.image.rotate(-p.rotation, expand=True) if p.rotation else p.image for p in s.pages]
    if not images:
        raise ScannerError("no_pages", "nothing to add")
    images = [i if i.mode in ("L", "RGB") else i.convert("RGB") for i in images]
    out = io.BytesIO()
    images[0].save(out, "PDF", save_all=True, append_images=images[1:], resolution=float(s.options.get("dpi", 300)))
    return out.getvalue()


def public(s: Session) -> Dict:
    with s.lock:
        return {
            "id": s.id, "state": s.state, "error": s.error, "workspace_id": s.workspace_id, "scanner_id": s.scanner_id,
            "options": s.options, "max_pages": MAX_PAGES,
            "pages": [{"id": p.id, "rotation": p.rotation, "preview": p.preview} for p in s.pages],
        }
