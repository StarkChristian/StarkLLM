"""Photos of a letter with several pages become one PDF (services/page_pdf.py, api/document_pages.py)."""
import io
import re

import pytest
from PIL import Image, ImageDraw

from app.services import page_pdf as P


def _photo(w=600, h=800, fmt="JPEG", mode="RGB", orientation=None, text="Page"):
    img = Image.new(mode, (w, h), "white")
    ImageDraw.Draw(img).rectangle([40, 40, w // 2, 120], fill="black")
    out = io.BytesIO()
    kwargs = {}
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        exif[0x8825] = {2: (52.0, 31.0, 0.0)}      # a GPS position that must not reach the PDF
        kwargs["exif"] = exif.tobytes()
    img.save(out, fmt, **kwargs)
    return out.getvalue()


def test_a_photo_is_turned_upright_and_loses_its_camera_details():
    page = P.prepare(_photo(600, 800, orientation=6), 0)       # 6: the camera was held turned; upright it is 800 x 600
    assert (page.width, page.height) == (800, 600)
    assert b"Exif" not in page.jpeg[:200] and not Image.open(io.BytesIO(page.jpeg)).getexif()
    assert page.blank is False and page.grey is False


def test_png_webp_and_grey_pictures_are_pages():
    assert P.prepare(_photo(fmt="PNG"), 0).width == 600
    assert P.prepare(_photo(fmt="WEBP"), 1).height == 800
    assert P.prepare(_photo(mode="L"), 2).grey is True


def test_a_white_page_is_marked_blank():
    out = io.BytesIO()
    Image.new("RGB", (400, 500), "white").save(out, "JPEG")
    assert P.prepare(out.getvalue(), 0).blank is True


def test_a_large_photo_is_made_at_most_a4_at_300_dpi():
    page = P.prepare(_photo(4000, 6000), 0)
    assert max(page.width, page.height) <= P.LONG_SIDE
    assert abs(page.width / page.height - 4000 / 6000) < 0.01


def test_what_is_no_picture_is_refused_with_its_page():
    for data in (b"hello", b"%PDF-1.4\n...", b"GIF89a" + b"\x00" * 20):
        with pytest.raises(P.PageError) as e:
            P.prepare(data, 3)
        assert e.value.code == "not_a_picture" and e.value.page == 3
    gif = io.BytesIO()
    Image.new("RGB", (10, 10)).save(gif, "GIF")
    with pytest.raises(P.PageError):
        P.prepare(gif.getvalue(), 0)


def test_too_many_pixels_are_refused_before_decoding(monkeypatch):
    monkeypatch.setattr(P, "MAX_PIXELS", 1000)
    with pytest.raises(P.PageError) as e:
        P.prepare(_photo(100, 100), 0)
    assert e.value.code == "too_large"


def test_the_pdf_has_one_page_per_picture_in_order():
    pages = [P.prepare(_photo(600, 800), 0), P.prepare(_photo(800, 600, mode="L"), 1)]
    pdf = P.to_pdf(pages)
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    assert b"/Count 2" in pdf and b"/DeviceGray" in pdf and b"/DeviceRGB" in pdf
    # the cross-reference table points at each object
    xref = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
    table = pdf[xref:].split(b"\n")
    count = int(table[1].split()[1])
    for number in range(1, count):
        offset = int(table[2 + number].split()[0])
        assert pdf[offset:].startswith(b"%d 0 obj" % number)
    # 600 px at 300 dpi = 2 inches = 144 points
    assert b"/MediaBox [0 0 144.00 192.00]" in pdf


def test_the_pdf_opens_as_a_document_with_its_pages():
    pypdfium2 = pytest.importorskip("pypdfium2")
    pdf = pypdfium2.PdfDocument(P.to_pdf([P.prepare(_photo(), i) for i in range(3)]))
    try:
        assert len(pdf) == 3
        w, h = pdf[0].get_size()
        assert (round(w), round(h)) == (144, 192)
        img = pdf[0].render(scale=1).to_pil().convert("L")
        assert img.getpixel((20, 15)) < 80          # the black bar of the photo is on the page
    finally:
        pdf.close()


def test_no_pages_is_no_pdf():
    with pytest.raises(ValueError):
        P.to_pdf([])


# ---------------------------------------------------------------------------------------------------------------
# the route
# ---------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(tmp_path, monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import documents as docs_api
    from app.api.auth import create_access_token, get_password_hash
    from app.core.config import settings
    from app.db import models
    from app.db.session import SessionLocal

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(uploads))
    indexed = []
    monkeypatch.setattr(docs_api, "_start_indexing", lambda db, doc, ws, user, path, rebuild=False: indexed.append((doc.id, path)))
    name = f"pages_{uuid.uuid4().hex[:8]}"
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


def _files(*photos):
    return [("page", (f"p{i}.jpg", data, "image/jpeg")) for i, data in enumerate(photos)]


def test_three_photos_become_one_letter(api):
    white = io.BytesIO()
    Image.new("RGB", (300, 400), "white").save(white, "JPEG")
    r = api.client.post(f"/api/v1/documents/{api.ws_id}/upload-pages", headers=api.headers,
                        files=_files(_photo(), _photo(orientation=6), white.getvalue()),
                        data={"name": "Brief vom Amt", "source": "phone"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"] == "Brief vom Amt.pdf" and body["duplicate"] is False
    assert [p["blank"] for p in body["pages"]] == [False, False, True]
    assert (body["pages"][1]["width"], body["pages"][1]["height"]) == (800, 600)
    assert len(api.indexed) == 1
    # the same photos again: the document that is already there
    again = api.client.post(f"/api/v1/documents/{api.ws_id}/upload-pages", headers=api.headers,
                            files=_files(_photo(), _photo(orientation=6), white.getvalue()), data={"name": "Brief vom Amt"})
    assert again.json()["duplicate"] is True and again.json()["document_id"] == body["document_id"]


def test_a_page_that_is_no_picture_is_named(api):
    r = api.client.post(f"/api/v1/documents/{api.ws_id}/upload-pages", headers=api.headers,
                        files=_files(_photo(), b"not a picture"))
    assert r.status_code == 415
    assert r.json()["detail"] == {"code": "not_a_picture", "page": 1}
    assert not list(api.uploads.iterdir()) and not api.indexed


def test_too_many_pages_or_bytes_are_refused(api, monkeypatch):
    monkeypatch.setattr(P, "MAX_PAGES", 2)
    r = api.client.post(f"/api/v1/documents/{api.ws_id}/upload-pages", headers=api.headers, files=_files(*[_photo()] * 3))
    assert r.status_code == 400 and r.json()["detail"]["code"] == "page_count"
    monkeypatch.setattr(P, "MAX_PAGES", 50)
    monkeypatch.setattr(P, "MAX_TOTAL_BYTES", len(_photo()) + 10)
    r = api.client.post(f"/api/v1/documents/{api.ws_id}/upload-pages", headers=api.headers, files=_files(_photo(), _photo()))
    assert r.status_code == 413 and r.json()["detail"] == {"code": "too_large", "page": 1}


def test_another_accounts_workspace_is_not_found(api):
    r = api.client.post("/api/v1/documents/999999/upload-pages", headers=api.headers, files=_files(_photo()))
    assert r.status_code == 404


def test_without_sign_in_nothing_is_stored(api):
    r = api.client.post(f"/api/v1/documents/{api.ws_id}/upload-pages", files=_files(_photo()))
    assert r.status_code == 401 and not list(api.uploads.iterdir())
