"""Scan sessions: pages in memory, turned, removed, ordered, one PDF into the inbox (docs/design/eyes.md, 1.5 and 2.2).
Against the mock eSCL scanner of tests/escl_mock.py on 127.0.0.1: no network, no real device."""
import io

import pytest
from PIL import Image, ImageDraw

from app.core import netguard
from app.services import escl_client as C
from app.services import scan_session as S
from app.services.escl_client import Scanner, ScannerError
from tests.escl_mock import MockScanner


def _page(text_rows: int = 12, size=(850, 1100), mode="L") -> Image.Image:
    img = Image.new(mode, size, 255 if mode == "L" else (255, 255, 255))
    d = ImageDraw.Draw(img)
    for i in range(text_rows):
        d.rectangle([80, 100 + i * 60, 700, 120 + i * 60], fill=0 if mode == "L" else (0, 0, 0))
    return img


def _jpeg(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG")
    return out.getvalue()


def _session(**options) -> S.Session:
    return S.start(1, 7, "abc", Scanner(host="192.168.1.40"), options)


@pytest.fixture()
def mock(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path / "net"))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    monkeypatch.setattr(C, "ALLOW_THIS_PC", True)
    monkeypatch.setattr(C, "RETRY_SECONDS", 0.01)
    made = []

    def make(**kw):
        m = MockScanner(**kw)
        made.append(m)
        return m
    yield make
    for m in made:
        m.close()
    netguard.reset_for_tests()


def test_options_are_cleaned():
    assert S.clean_options({"source": "Camera", "color": "Neon", "dpi": 9999, "paper": "A0", "duplex": True}) == {
        "source": "Platen", "color": "Grayscale8", "paper": "A4", "dpi": 300, "duplex": False}
    assert S.clean_options({"source": "Feeder", "duplex": True, "dpi": 200})["duplex"] is True


def test_one_session_per_user_and_only_for_that_user():
    a = _session()
    assert S.get(a.id, 1) is a and S.get(a.id, 2) is None
    b = _session()
    assert S.get(a.id, 1) is None and a.ended and S.get(b.id, 1) is b
    assert not S.end(b.id, 2) and S.end(b.id, 1) and S.get(b.id, 1) is None


def test_a_session_ends_by_itself(monkeypatch):
    s = _session()
    monkeypatch.setattr(S, "SESSION_SECONDS", -1)
    assert S.get(s.id, 1) is None


def test_pages_are_saved_again_upright_without_metadata():
    s = _session()
    exif = Image.Exif()
    exif[0x0112] = 6                    # "turn 90 degrees clockwise to show"
    exif[0x010F] = "Scanner maker"
    img = _page(size=(1100, 850))
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    assert S.add_pages(s, [("image/jpeg", out.getvalue())]) == 1
    page = s.pages[0]
    assert page.image.size == (850, 1100) and not page.image.getexif()
    assert page.preview.startswith("data:image/jpeg;base64,")


def test_a_page_that_is_no_picture_is_refused():
    with pytest.raises(ScannerError) as e:
        S.add_pages(_session(), [("image/jpeg", b"not a picture")])
    assert e.value.code == "bad_answer"


def test_blank_back_pages_are_left_out_when_two_sided():
    s = _session(source="Feeder", duplex=True)
    front, back = _jpeg(_page()), _jpeg(Image.new("L", (850, 1100), 250))
    assert S.blank(Image.new("L", (850, 1100), 250)) and not S.blank(_page(text_rows=1))
    assert S.add_pages(s, [("image/jpeg", front), ("image/jpeg", back), ("image/jpeg", front)], duplex=True) == 2
    assert S.add_pages(s, [("image/jpeg", back)], duplex=False) == 1     # one-sided: a white page is the user's choice


def test_turn_remove_and_order():
    s = _session()
    S.add_pages(s, [("image/jpeg", _jpeg(_page(text_rows=n))) for n in (1, 2, 3)])
    a, b, c = (p.id for p in s.pages)
    S.edit(s, rotate={b: 90, a: 45}, remove=[c], order=[b, "unknown", b])
    assert [p.id for p in s.pages] == [b, a]
    assert [p.rotation for p in s.pages] == [90, 0]
    S.edit(s, rotate={b: 270})
    assert s.pages[0].rotation == 0


def test_the_pdf_has_every_page_in_order_and_turned():
    s = _session(dpi=200)
    S.add_pages(s, [("image/jpeg", _jpeg(_page())), ("image/jpeg", _jpeg(_page(mode="RGB")))])
    S.edit(s, rotate={s.pages[1].id: 90})
    pdf = S.to_pdf(s)
    assert pdf.startswith(b"%PDF-")
    assert pdf.count(b"/Subtype /Image") == 2
    # the turned page lies on its side: 1100 x 850 pixels
    assert b"/Width 1100" in pdf and b"/Height 850" in pdf
    with pytest.raises(ScannerError):
        S.to_pdf(_session())


def test_scan_from_the_mock_scanner_in_the_background(mock):
    m = mock(feeder_pages=2)
    s = S.start(1, 7, "abc", m.scanner(), {"source": "Feeder", "duplex": True})
    started = []
    assert S.begin_scan(s, lambda fn, *a: started.append((fn, a)))
    assert s.state == "scanning" and not S.begin_scan(s, lambda *a: None)   # one scan at a time
    fn, args = started[0]
    fn(*args)
    # the mock's pages are plain grey: with two sides they all count as blank, and the scan says so
    assert s.state == "error" and s.error == "no_pages"
    s.options["duplex"] = False
    S.begin_scan(s, lambda fn, *a: fn(*a))
    assert s.state == "ready" and len(s.pages) == 2


def test_a_scanner_error_is_kept_for_the_window(mock):
    m = mock(feeder_state="empty")
    s = S.start(1, 7, "abc", m.scanner(), {"source": "Feeder"})
    S.begin_scan(s, lambda fn, *a: fn(*a))
    assert (s.state, s.error, s.pages) == ("error", "empty", [])


def test_a_scan_that_ends_after_the_window_closed_adds_nothing(mock):
    m = mock()
    s = S.start(1, 7, "abc", m.scanner(), {})
    S.end(s.id, 1)
    S.run_scan(s)
    assert s.pages == []


def test_public_view():
    s = _session()
    S.add_pages(s, [("image/jpeg", _jpeg(_page()))])
    view = S.public(s)
    assert set(view) == {"id", "state", "error", "workspace_id", "scanner_id", "options", "max_pages", "pages"}
    assert set(view["pages"][0]) == {"id", "rotation", "preview"}


# --- routes ---------------------------------------------------------------------------------------------------
def test_file_name():
    from app.api.scanner import file_name
    assert file_name("Scan 25.12.2026 14.30") == "Scan 25.12.2026 14.30.pdf"
    assert file_name("..\\..\\x/Brief: Miete?.PDF") == "Brief  Miete.pdf"
    assert file_name("") .startswith("Scan ") and file_name(None).endswith(".pdf")
    assert len(file_name("a" * 300)) == 124


@pytest.fixture()
def api(mock, tmp_path, monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import documents as docs_api, system
    from app.api.auth import create_access_token, get_password_hash
    from app.core.config import settings
    from app.db import models
    from app.db.session import SessionLocal

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(uploads))
    monkeypatch.setattr(system, "is_admin", lambda user, db: True)
    indexed = []
    monkeypatch.setattr(docs_api, "_start_indexing", lambda db, doc, ws, user, path, rebuild=False: indexed.append((doc.id, path)))
    monkeypatch.setattr(netguard, "start_thread", lambda fn, *a, **k: fn(*a))
    name = f"scan_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Post", user_id=user.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()

    class Api:
        pass
    Api.client = TestClient(app)
    Api.headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    Api.ws_id, Api.indexed, Api.uploads = ws_id, indexed, uploads
    return Api


def test_scan_two_pages_and_add_them_as_one_letter(api, mock):
    m = mock(feeder_pages=2)
    sid = api.client.post("/api/v1/scanner/devices", json={"host": "127.0.0.1", "port": m.port}, headers=api.headers).json()["scanner"]["id"]
    r = api.client.post("/api/v1/scanner/sessions", json={"scanner_id": sid, "workspace_id": api.ws_id, "source": "Feeder"}, headers=api.headers)
    assert r.status_code == 200, r.text
    session = r.json()["id"]
    r = api.client.post(f"/api/v1/scanner/sessions/{session}/scan", headers=api.headers)
    assert r.status_code == 200, r.text
    state = api.client.get(f"/api/v1/scanner/sessions/{session}", headers=api.headers).json()
    assert state["state"] == "ready" and len(state["pages"]) == 2
    first = state["pages"][0]["id"]
    api.client.patch(f"/api/v1/scanner/sessions/{session}", json={"rotate": {first: 180}}, headers=api.headers)
    r = api.client.post(f"/api/v1/scanner/sessions/{session}/finish", json={"name": "Scan 25.12.2026"}, headers=api.headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"] == "Scan 25.12.2026.pdf" and body["pages"] == 2 and body["duplicate"] is False
    assert len(api.indexed) == 1
    assert api.client.get(f"/api/v1/scanner/sessions/{session}", headers=api.headers).status_code == 404


def test_a_workspace_of_another_account_cannot_be_scanned_into(api, mock):
    m = mock()
    sid = api.client.post("/api/v1/scanner/devices", json={"host": "127.0.0.1", "port": m.port}, headers=api.headers).json()["scanner"]["id"]
    r = api.client.post("/api/v1/scanner/sessions", json={"scanner_id": sid, "workspace_id": 999_999}, headers=api.headers)
    assert r.status_code == 404


def test_a_pdf_page_of_the_pretend_scanner_becomes_a_page():
    """A scanner that sends PDF (as tools/escl_mock_server.py does): the page is drawn as a picture."""
    from tools.escl_mock_server import pdf_page
    s = _session()
    assert S.add_pages(s, [("application/pdf", pdf_page(1))]) == 1
    assert s.pages[0].image.size[1] > s.pages[0].image.size[0] > 2000     # A4 at 300 dpi, upright
    assert not S.blank(s.pages[0].image)


def _pdf(pages: int, size=(612, 792)) -> bytes:
    import pypdfium2
    pdf = pypdfium2.PdfDocument.new()
    for _ in range(pages):
        pdf.new_page(*size)
    out = io.BytesIO()
    pdf.save(out)
    pdf.close()
    return out.getvalue()


def test_pdf_pages_of_the_scanner_are_drawn_under_the_pdfium_lock_and_within_its_page_size(monkeypatch):
    """2.10 review: drawn outside pdf_reader's lock (documents are read in other threads meanwhile), at any page size
    and up to 50 pages more than the session still takes."""
    from app.services import pdf_reader
    held = []
    real = S._pdf_pictures

    class Lock:
        def __enter__(self):
            held.append(True)

        def __exit__(self, *_):
            held.append(False)
    monkeypatch.setattr(pdf_reader, "_LOCK", Lock())
    s = _session()
    assert S.add_pages(s, [("application/pdf", _pdf(2))]) == 2 and held == [True, False]
    assert abs(s.pages[0].image.width - 2550) <= 1 and abs(s.pages[0].image.height - 3300) <= 1   # 300 dpi
    huge = S._pictures("application/pdf", _pdf(1, size=(14400, 14400)))[0]
    assert huge.width * huge.height <= pdf_reader.MAX_AREA
    s.pages = s.pages * 24                                         # 48 of 50
    asked = []
    monkeypatch.setattr(S, "_pdf_pictures", lambda data, limit: asked.append(limit) or real(data, limit))
    assert S.add_pages(s, [("application/pdf", _pdf(5))]) == 2 and asked == [2]
    with pytest.raises(ScannerError):
        S._pictures("application/pdf", b"%PDF-1.7 not really")
