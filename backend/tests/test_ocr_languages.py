"""OCR languages chosen by the user, and language packs downloaded on request, without touching the bundled English
and German data."""
import os
import shutil

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.api.auth import get_current_user
from app.main import app
from app.db.session import get_db
from app.services import ocr_languages as L
from app.services.ocr_service import OcrService, ocr_service

from test_ocr_documents import LETTER, letter_image, _font

client = TestClient(app)
needs_tesseract = pytest.mark.skipif(not ocr_service.status()["available"] and not os.getenv("STARKLLM_REQUIRE_OCR"),
                                     reason="Tesseract is not installed here")


@pytest.fixture()
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("OCR_DATA_DIR", str(tmp_path / "data" / "tessdata"))
    ocr_service.reset()
    yield tmp_path / "data" / "tessdata"
    ocr_service.reset()


def _pack(size=200_000):
    return b"\0" * size


def test_the_default_is_english_and_german(folder):
    assert L.configured() == ["eng", "deu"]


def test_only_known_codes_are_taken_and_a_path_is_never_one(folder):
    assert L.clean(["FRA", "fra", "../../etc/passwd", "xx", "", "chi_sim", "eng/../deu"]) == ["fra", "chi_sim"]
    assert not L.valid_code("../x") and not L.valid_code("fra.traineddata") and not L.valid_code("zzz")


def test_the_choice_is_kept_and_limited(folder):
    assert L.save(["tur", "eng"]) == ["tur", "eng"]
    assert L.configured() == ["tur", "eng"]
    assert len(L.save(["eng", "deu", "fra", "spa", "ita", "tur"])) == L.MAX_LANGUAGES
    with pytest.raises(ValueError):
        L.save(["nonsense"])


def test_a_pack_is_downloaded_only_when_asked_and_checked(folder):
    asked = []
    assert L.install("fra", lambda url: (asked.append(url), _pack())[1]) == "fra"
    assert asked == ["https://github.com/tesseract-ocr/tessdata_fast/raw/main/fra.traineddata"]
    assert L.downloaded() == ["fra"] and (folder / "fra.traineddata").exists()
    with pytest.raises(RuntimeError):
        L.install("spa", lambda url: b"<html>not found</html>")  # an error page is not a language file
    with pytest.raises(ValueError):
        L.install("../evil", lambda url: _pack())
    assert not (folder / "spa.traineddata").exists() and L.downloaded() == ["fra"]


def test_a_removed_pack_leaves_the_choice_valid(folder):
    L.install("tur", lambda url: _pack())
    L.save(["tur", "eng"])
    L.remove("tur")
    assert L.downloaded() == [] and L.configured() == ["eng"]
    with pytest.raises(ValueError):
        L.remove("eng")  # bundled data is not the user's to remove


@needs_tesseract
def test_a_downloaded_pack_does_not_break_the_bundled_languages(folder):
    base = L.bundled_dir(ocr_service_cmd())
    assert base and os.path.exists(os.path.join(base, "eng.traineddata"))
    before = os.path.getsize(os.path.join(base, "eng.traineddata"))
    # stand in for a French pack with the English data (a real one is a download of a few MB)
    with open(os.path.join(base, "eng.traineddata"), "rb") as f:
        L.install("fra", lambda url: f.read())
    ocr = OcrService("eng+deu+fra")
    status = ocr.status()
    assert {"eng", "deu", "fra"} <= set(status["languages"]) and status["orientation"]
    text = ocr.read_image(letter_image()).text
    assert "Einkommensteuer" in text and "1.234,56" in text  # German still read
    assert os.path.getsize(os.path.join(base, "eng.traineddata")) == before  # the bundled file is untouched
    L.remove("fra")
    ocr.reset()
    assert OcrService("eng+deu").status()["languages"] == ["eng", "deu"]


def ocr_service_cmd():
    from app.services.ocr_service import _tesseract
    return _tesseract().pytesseract.tesseract_cmd


# ---- the API

@pytest.fixture()
def accounts():
    """The administrator and a second account of one installation; acting(user) is who asks."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from app.db.models import Base, User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    owner, guest = User(username="owner", hashed_password="x"), User(username="guest", hashed_password="x")
    for user in (owner, guest):
        db.add(user)
        db.commit()

    def acting(user):
        app.dependency_overrides[get_current_user] = lambda: user
        app.dependency_overrides[get_db] = lambda: db
    yield acting, owner, guest
    app.dependency_overrides.clear()
    db.close()


@pytest.fixture()
def admin(accounts):
    acting, owner, _ = accounts
    acting(owner)


def test_the_languages_can_be_listed_chosen_and_downloaded(admin, folder, monkeypatch):
    listing = client.get("/api/v1/ocr/languages").json()
    codes = {c["code"]: c for c in listing["catalog"]}
    assert listing["wanted"] == ["eng", "deu"] and codes["fra"]["installed"] is False and codes["eng"]["bundled"] is True
    # a language that is not installed cannot be chosen before it is downloaded
    r = client.put("/api/v1/ocr/languages", json={"languages": ["eng", "tur"]})
    assert r.status_code == 409 and "Download" in r.json()["detail"]
    assert client.put("/api/v1/ocr/languages", json={"languages": []}).status_code == 400
    assert client.post("/api/v1/ocr/languages/../install").status_code in (404, 405)
    assert client.post("/api/v1/ocr/languages/klingon/install").status_code == 404
    if ocr_service.available:
        monkeypatch.setattr(L, "fetch", lambda url: _pack())
        assert client.post("/api/v1/ocr/languages/tur/install").status_code == 200
        r = client.put("/api/v1/ocr/languages", json={"languages": ["eng", "tur"]})
        assert r.status_code == 200 and r.json()["wanted"] == ["eng", "tur"]
        assert client.delete("/api/v1/ocr/languages/tur").json()["wanted"] == ["eng"]
        assert client.delete("/api/v1/ocr/languages/eng").status_code == 400


def test_changing_the_languages_needs_the_administrator(folder):
    assert client.put("/api/v1/ocr/languages", json={"languages": ["eng"]}).status_code in (401, 403)
    assert client.post("/api/v1/ocr/languages/fra/install").status_code in (401, 403)


def test_another_account_is_told_about_languages_not_about_backups(accounts, folder):
    acting, owner, guest = accounts
    acting(guest)
    for method, path in (("post", "/api/v1/ocr/languages/fas/install"), ("delete", "/api/v1/ocr/languages/fas")):
        r = getattr(client, method)(path)
        assert r.status_code == 403
        assert r.json()["detail"] == "Only the administrator of this StarkLLM can add languages."
    r = client.put("/api/v1/ocr/languages", json={"languages": ["eng"]})
    assert r.status_code == 403 and "backup" not in r.json()["detail"]
    # and the page knows before the click
    assert client.get("/api/v1/ocr/languages").json()["can_manage"] is False
    acting(owner)
    assert client.get("/api/v1/ocr/languages").json()["can_manage"] is True


def test_another_account_is_told_about_the_protection_not_about_backups(accounts):
    acting, owner, guest = accounts
    acting(guest)
    for path, body in (("plan", {"direction": "enable"}), ("migrate", {"direction": "enable"}), ("finalize", {}),
                       ("vectors/plan", {"mode": "secure"}), ("vectors/migrate", {"mode": "secure"})):
        r = client.post(f"/api/v1/system/protection/{path}", json=body)
        assert r.status_code == 403, (path, r.text)
        assert "protection" in r.json()["detail"] and "backup" not in r.json()["detail"]


def test_fully_offline_is_named_instead_of_a_bad_connection(admin, folder, monkeypatch):
    monkeypatch.setattr("app.api.ocr.ocr_service", type("S", (), {"available": True})())
    monkeypatch.setattr("app.core.netguard.is_offline", lambda: True)
    monkeypatch.setattr(L, "fetch", lambda url: pytest.fail("asked although fully offline"))
    r = client.post("/api/v1/ocr/languages/fas/install")
    assert r.status_code == 409 and r.json()["detail"].startswith("Fully offline")


def test_english_is_read_last_so_umlauts_survive():
    """With "eng+deu" Tesseract read "Bescheid über" as "Bescheid Uber" (English is the main language then)."""
    from app.services.ocr_service import tesseract_lang
    assert tesseract_lang(["eng", "deu"]) == "deu+eng"
    assert tesseract_lang(["eng", "fra", "deu"]) == "fra+deu+eng"
    assert tesseract_lang(["deu", "tur"]) == "deu+tur"
    assert tesseract_lang(["eng"]) == "eng"
    assert tesseract_lang([]) == ""


def test_the_catalog_is_ordered_by_total_speakers_then_by_english_name():
    """Owner's decision of 2 Dec 2026: languages with a figure by total speakers, largest first; the others by name."""
    speakers = L.TOTAL_SPEAKERS_MILLIONS
    codes = list(L.CATALOG)
    known = [c for c in codes if c in speakers]
    others = [c for c in codes if c not in speakers]
    assert codes == known + others
    assert set(speakers) <= set(codes)
    assert [speakers[c] for c in known] == sorted((speakers[c] for c in known), reverse=True)
    assert [L.CATALOG[c] for c in others] == sorted(L.CATALOG[c] for c in others)
    assert codes[:6] == ["eng", "chi_sim", "chi_tra", "hin", "spa", "ara"]
    assert len(codes) == 43
