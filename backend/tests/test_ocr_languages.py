"""OCR languages chosen by the user, and language packs downloaded on request, without touching the bundled English
and German data."""
import os
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.api.auth import get_current_user
from app.main import app
from app.db.session import get_db
from app.services import ocr_languages as L
from app.services import ocr_service as O
from app.services.ocr_service import OcrService, OcrResult, ocr_service

from test_ocr_documents import letter_image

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


@pytest.fixture(autouse=True)
def pinned(monkeypatch):
    """The stand-in packs of these tests are the pinned files (the real pins are checked in the test below)."""
    def pin(code, data):
        monkeypatch.setitem(L.ocr_pack_pins.PINS, code, (len(data), L.ocr_pack_pins.git_object_id(data)))
        monkeypatch.delitem(L.ocr_pack_pins.SHA256, code, raising=False)
        return data
    for code in ("fra", "tur"):
        pin(code, _pack())
    return pin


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
    assert asked == ["https://github.com/tesseract-ocr/tessdata_fast/raw/87416418657359cb625c412a48b6e1d6d41c29bd/fra.traineddata"]
    assert L.downloaded() == ["fra"] and (folder / "fra.traineddata").exists()
    with pytest.raises(RuntimeError):
        L.install("spa", lambda url: b"<html>not found</html>")  # an error page is not a language file
    with pytest.raises(ValueError):
        L.install("../evil", lambda url: _pack())
    assert not (folder / "spa.traineddata").exists() and L.downloaded() == ["fra"]


def test_a_pack_that_is_not_the_pinned_file_is_never_put_in_place(folder):
    other = b"\1" * 200_000                                   # right size range, other bytes (a changed or swapped file)
    for data in (other, _pack(200_001), _pack()[:-1]):
        with pytest.raises(RuntimeError, match="expected language file"):
            L.install("fra", lambda url: data)
    assert not (folder / "fra.traineddata").exists() and L.downloaded() == []
    with pytest.raises(RuntimeError):
        L.install("spa", lambda url: _pack())                  # the real pin of Spanish is not this file


def test_a_pack_on_the_disk_is_checked_before_every_use(folder):
    """A pack already in the folder (from an older version, or changed later) is used only when it is the pinned file."""
    L.install("fra", lambda url: _pack())
    L.install("tur", lambda url: _pack())
    assert L.downloaded() == ["fra", "tur"]
    (folder / "tur.traineddata").write_bytes(b"\1" * 200_000)   # same size, other bytes
    assert L.downloaded() == ["fra"]
    assert not (folder / "tur.traineddata").exists(), "Tesseract cannot read it from the folder either"
    (folder / "fra.traineddata").write_bytes(_pack(200_001))
    assert L.downloaded() == []


def test_every_offered_language_has_a_pin_at_a_fixed_commit():
    pins = L.ocr_pack_pins
    assert set(L.CATALOG) <= set(pins.PINS) and re.fullmatch(r"[0-9a-f]{40}", pins.COMMIT)
    assert "/main/" not in L.PACK_URL and pins.COMMIT in L.PACK_URL
    assert all(L.MIN_PACK_BYTES <= size <= L.MAX_PACK_BYTES and re.fullmatch(r"[0-9a-f]{40}", oid)
               for size, oid in pins.PINS.values())
    assert pins.git_object_id(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"   # what git hash-object says
    assert set(pins.SHA256) <= set(pins.PINS) and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in pins.SHA256.values())


def test_a_known_sha256_is_checked_too(folder, pinned, monkeypatch):
    data = pinned("fra", _pack())
    monkeypatch.setitem(L.ocr_pack_pins.SHA256, "fra", "0" * 64)
    with pytest.raises(RuntimeError, match="expected language file"):
        L.install("fra", lambda url: data)


def test_a_removed_pack_leaves_the_choice_valid(folder):
    L.install("tur", lambda url: _pack())
    L.save(["tur", "eng"])
    L.remove("tur")
    assert L.downloaded() == [] and L.configured() == ["eng"]
    with pytest.raises(ValueError):
        L.remove("eng")  # bundled data is not the user's to remove


@needs_tesseract
def test_a_downloaded_pack_does_not_break_the_bundled_languages(folder, pinned):
    base = L.bundled_dir(ocr_service_cmd())
    assert base and os.path.exists(os.path.join(base, "eng.traineddata"))
    before = os.path.getsize(os.path.join(base, "eng.traineddata"))
    # stand in for a Dutch pack with the English data (a real one is a download of a few MB)
    with open(os.path.join(base, "eng.traineddata"), "rb") as f:
        L.install("nld", lambda url: pinned("nld", f.read()))
    ocr = OcrService("eng+deu+nld")
    status = ocr.status()
    assert {"eng", "deu", "nld"} <= set(status["languages"]) and status["orientation"]
    text = ocr.read_image(letter_image()).text
    assert "Einkommensteuer" in text and "1.234,56" in text  # German still read
    assert os.path.getsize(os.path.join(base, "eng.traineddata")) == before  # the bundled file is untouched
    L.remove("nld")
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


def test_the_languages_can_be_listed_chosen_and_downloaded(admin, folder, monkeypatch, pinned):
    listing = client.get("/api/v1/ocr/languages").json()
    codes = {c["code"]: c for c in listing["catalog"]}
    assert listing["wanted"] == ["eng", "deu"] and codes["nld"]["installed"] is False and codes["eng"]["bundled"] is True
    # a language that is not installed cannot be chosen before it is downloaded
    r = client.put("/api/v1/ocr/languages", json={"languages": ["eng", "pol"]})
    assert r.status_code == 409 and "Download" in r.json()["detail"]
    assert client.put("/api/v1/ocr/languages", json={"languages": []}).status_code == 400
    assert client.post("/api/v1/ocr/languages/../install").status_code in (404, 405)
    assert client.post("/api/v1/ocr/languages/klingon/install").status_code == 404
    if ocr_service.available:
        monkeypatch.setattr(L, "fetch", lambda url: pinned("pol", _pack()))   # the stand-in is the pinned Polish pack
        assert client.post("/api/v1/ocr/languages/pol/install").status_code == 200
        r = client.put("/api/v1/ocr/languages", json={"languages": ["eng", "pol"]})
        assert r.status_code == 200 and r.json()["wanted"] == ["eng", "pol"]
        assert client.delete("/api/v1/ocr/languages/pol").json()["wanted"] == ["eng"]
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
    monkeypatch.setattr("app.api.ocr.ocr_service", type("S", (), {"available": True, "status": lambda self: {"installed": ["eng", "deu"]}})())
    monkeypatch.setattr("app.core.netguard.is_offline", lambda: True)
    monkeypatch.setattr(L, "fetch", lambda url: pytest.fail("asked although fully offline"))
    r = client.post("/api/v1/ocr/languages/por/install")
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


# ---- the languages of the app come with it (2.8.0 on Windows: a Persian water bill went to the vision model, which
# described it in English; its amount, 751,000, never reached the index)

ROOT = Path(__file__).resolve().parents[2]
UI_TO_OCR = {"en": "eng", "de": "deu", "fr": "fra", "es": "spa", "it": "ita", "pt": "por", "ru": "rus", "hi": "hin", "id": "ind", "tr": "tur", "ar": "ara", "fa": "fas",
             "zh": "chi_sim", "ja": "jpn"}
# Russian, Hindi and Indonesian are pinned by the id git gives their file in that commit and by its size (the file list of the commit), until
# a build has printed its SHA-256
GIT_PINNED = {"rus": ("b146cb2263acbc6383f8e92ea0ce759537687bb8", 3861738), "hin": ("a8f0aaec09378115b12a2c6287c57695d082aea2", 1122751),
              "ind": ("3013f50cd2af9aceca00e865ed889144865f0848", 1122661)}
TESSDATA_COMMIT = "87416418657359cb625c412a48b6e1d6d41c29bd"


def test_the_languages_of_the_interface_are_the_bundled_ones():
    i18n = ROOT / "frontend" / "src" / "i18n"
    if not i18n.is_dir():
        pytest.skip("the web UI's sources are not next to the engine here")
    assert {p.stem for p in i18n.glob("*.json")} | {"en"} == set(UI_TO_OCR)
    assert L.OF_APP == UI_TO_OCR
    assert set(L.BUNDLED) == set(UI_TO_OCR.values()) and all(L.valid_code(c) for c in L.BUNDLED)


def test_the_packages_pin_every_bundled_reading_file_to_one_hash():
    windows, mac = ROOT / ".github" / "workflows" / "native-engine-package.yml", ROOT / "packaging" / "macos" / "build-tesseract.sh"
    if not (windows.exists() and mac.exists()):
        pytest.skip("the packaging files are not next to the engine here")
    windows, mac = windows.read_text(encoding="utf-8"), mac.read_text(encoding="utf-8")
    assert TESSDATA_COMMIT in windows and TESSDATA_COMMIT in mac
    for code, (blob, size) in GIT_PINNED.items():
        assert code in L.BUNDLED and f'"{code} git:{blob}:{size}"' in mac
        assert f"TESSDATA_{code.upper()}_GIT_BLOB: {blob}\n" in windows and f"TESSDATA_{code.upper()}_SIZE: {size}\n" in windows
        assert f"'{code}'" in windows.split("$bundled = ", 1)[1].splitlines()[0], code
    for code in L.BUNDLED:
        if code in GIT_PINNED:
            continue
        on_mac = re.search(rf'"{code} ([0-9a-f]{{64}})"', mac)
        assert on_mac, code
        if code != "eng":  # English comes with the Tesseract setup on Windows
            on_windows = re.search(rf"TESSDATA_{code.upper()}_SHA256: ([0-9a-f]{{64}})", windows)
            assert on_windows and on_windows.group(1) == on_mac.group(1), code
            assert f"'{code}'" in windows.split("$bundled = ", 1)[1].splitlines()[0], code


def _all_bundled():
    return {"available": True, "version": "5", "languages": ["deu", "eng"], "missing": [],
            "installed": sorted(L.BUNDLED), "orientation": True}


def test_a_bundled_language_is_installed_and_never_downloaded(admin, folder, monkeypatch):
    monkeypatch.setattr(ocr_service, "status", _all_bundled)
    monkeypatch.setattr(L, "fetch", lambda url: pytest.fail("downloaded a language that came with StarkLLM"))
    r = client.post("/api/v1/ocr/languages/fas/install")
    assert r.status_code == 200
    fas = next(c for c in r.json()["catalog"] if c["code"] == "fas")
    assert fas["installed"] and fas["bundled"] and not fas["downloaded"] and L.downloaded() == []


def _reader(monkeypatch, script, installed, texts, confidence=88.0, languages=("deu", "eng")):
    """An OcrService whose osd names this script and whose reading gives texts[languages read with] ("" else)."""
    svc = OcrService()
    status = {**_all_bundled(), "languages": list(languages), "installed": list(installed)}
    monkeypatch.setattr(svc, "status", lambda: status)
    reads = []

    def read(img, languages=None):
        reads.append(languages)
        text = texts.get(tuple(languages or ()), texts.get(None, ""))
        return OcrResult(text=text, confidence=confidence, box=(10, 10, 500, 300), languages=languages)
    monkeypatch.setattr(svc, "_read", read)

    class FakeTess:
        class Output:
            DICT = "dict"

        @staticmethod
        def image_to_osd(img, config, output_type):
            return {"rotate": 0, "orientation_conf": 9.0, "script": script, "script_conf": 5.0}
    monkeypatch.setattr(O, "_tesseract", lambda: FakeTess)
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description",
                        lambda path, prompt=None: pytest.fail("asked the vision model for a page OCR can read"))
    return svc, reads


BILL = "\u0642\u0628\u0636 \u0622\u0628\n\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: \u06f7\u06f5\u06f1\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f0\n\u0634\u0645\u0627\u0631\u0647 \u0627\u0634\u062a\u0631\u0627\u06a9: \u06f4\u06f5\u06f2\u06f1\u06f8\u06f7"


def test_a_page_in_another_script_is_read_with_its_installed_languages(folder, monkeypatch, tmp_path):
    path = tmp_path / "bill.png"
    Image.new("RGB", (800, 600), "white").save(path)
    svc, reads = _reader(monkeypatch, "Arabic", sorted(L.BUNDLED), {("ara", "fas", "eng"): BILL})
    page = svc.text_of_picture(str(path))[0]
    assert reads == [["ara", "fas", "eng"]]
    assert page.method == "ocr" and "\u06f7\u06f5\u06f1\u06f0\u06f0\u06f0" in page.text and page.script is None


def test_ticking_persian_beside_german_does_not_spoil_the_persian_page(folder, monkeypatch, tmp_path):
    path = tmp_path / "bill.png"
    Image.new("RGB", (800, 600), "white").save(path)
    L.save(["fas", "eng", "deu"])
    svc, reads = _reader(monkeypatch, "Arabic", sorted(L.BUNDLED), {("ara", "fas", "eng"): BILL},
                         languages=("fas", "ara", "eng", "deu"))
    svc.text_of_picture(str(path))
    assert reads == [["ara", "fas", "eng"]]


# a Chinese page that osd took for Japanese, as the Japanese data reads it, and as the Chinese data reads it
ZH_AS_JA = "C) 2s wEssRaa\n\u7fe0 \u6e56 \u82d1 3 \u682a 1202 \u5ba4\n\u4e0a \u6d77 \u5e02 \u793a\u4f8b \u533a \u7d46 \u6e56 \u8def 18 \u53f7\n\u65e5 \u671f : 2027-01-12\nWAS: 1,716.007\u00a2\n\u7279 \u6295 \u898f\u5b9a \u53ce \u53d6 \u6ede \u925b \u91d1 \u3002 \u9069 \u81f4 \u7533 021-5555-0142 (\u5468\u4e00 \u81f3 \u5468 \u4e94)"
ZH = "\u7fe0\u6e56\u82d1\u7269\u4e1a\u670d\u52a1\u6709\u9650\u516c\u53f8\n\u65e5\u671f\uff1a2027-01-12\n\u672c\u671f\u5e94\u7f34\u91d1\u989d\uff1a1,716.00\u5143\n\u54a8\u8be2\u7535\u8bdd 021-5555-0142\uff08\u5468\u4e00\u81f3\u5468\u4e94\uff09"
JA = "\u3044\u3064\u3082\u3054\u5229\u7528\u3044\u305f\u3060\u304d\u3042\u308a\u304c\u3068\u3046\u3054\u3056\u3044\u307e\u3059\u3002\u4eca\u6708\u306e\u96fb\u6c17\u6599\u91d1\u306e\u304a\u652f\u6255\u3044\u304c\u78ba\u8a8d\u3067\u304d\u3066\u304a\u308a\u307e\u305b\u3093\u3002\u304a\u652f\u6255\u3044\u671f\u9650\u307e\u3067\u306b\u304a\u632f\u8fbc\u307f\u304f\u3060\u3055\u3044\u3002\u91d1\u984d 8,420\u5186"


def test_a_chinese_page_osd_takes_for_japanese_is_read_again_as_chinese(folder, monkeypatch, tmp_path):
    path = tmp_path / "letter.png"
    Image.new("RGB", (800, 600), "white").save(path)
    svc, reads = _reader(monkeypatch, "Japanese", sorted(L.BUNDLED), {("jpn", "eng"): ZH_AS_JA, ("chi_sim", "eng"): ZH})
    page = svc.text_of_picture(str(path))[0]
    assert reads == [["jpn", "eng"], ["chi_sim", "eng"]]
    assert page.text == ZH


def test_a_japanese_page_is_read_once(folder, monkeypatch, tmp_path):
    path = tmp_path / "letter.png"
    Image.new("RGB", (800, 600), "white").save(path)
    svc, reads = _reader(monkeypatch, "Japanese", sorted(L.BUNDLED), {("jpn", "eng"): JA})
    page = svc.text_of_picture(str(path))[0]
    assert reads == [["jpn", "eng"]] and page.text == JA


def test_the_language_of_the_app_is_read_until_the_user_chooses(admin, folder, monkeypatch):
    monkeypatch.delenv("OCR_LANGUAGES", raising=False)
    monkeypatch.setattr(ocr_service, "_check", _all_bundled)
    tell = lambda code: client.put("/api/v1/ocr/app-language", json={"language": code}).json()["wanted"]
    assert tell("tr") == ["tur", "eng", "deu"]             # German stays: German letters need it
    assert tell("fa-IR") == ["fas", "eng", "deu"]          # the app's language changed
    assert tell("de") == ["eng", "deu"] and tell("xx") == ["eng", "deu"]
    assert client.put("/api/v1/ocr/languages", json={"languages": ["eng", "fra"]}).status_code == 200
    assert tell("tr") == ["eng", "fra"]                    # the user's choice stays
    assert L.configured() == ["eng", "fra"]


def test_an_updated_installation_keeps_its_choice(folder):
    L.save(["deu"])
    assert L.follow_app("tr") is False and L.configured() == ["deu"]


def test_the_list_of_the_environment_is_a_choice_too(folder, monkeypatch):
    monkeypatch.setenv("OCR_LANGUAGES", "eng+deu")
    L.follow_app("tr")
    assert L.configured() == ["eng", "deu"]


def test_every_language_of_the_app_has_a_bundled_reading_language():
    assert sorted(L.OF_APP.values()) == sorted(L.BUNDLED)


def test_another_account_does_not_set_the_reading_language(accounts, folder):
    acting, _, guest = accounts
    acting(guest)
    assert client.put("/api/v1/ocr/app-language", json={"language": "tr"}).status_code == 403


def test_which_languages_a_script_is_read_with(folder):
    svc = OcrService()
    status = _all_bundled()
    svc.status = lambda: status
    assert svc.script_languages("Arabic") == ["ara", "fas", "eng"]
    assert svc.script_languages("Han") == ["chi_sim", "jpn", "eng"]
    assert svc.script_languages("Japanese") == ["jpn", "eng"]
    assert svc.script_languages("Latin") == [] and svc.script_languages(None) == []
    assert svc.script_languages("Cyrillic") == ["rus", "eng"]  # a Cyrillic page is read with the Russian file that comes along
    assert svc.script_languages("Devanagari") == ["hin", "eng"]  # and a Devanagari page with the Hindi file
    assert svc.script_languages("Greek") == []              # nothing of it installed: the vision model and the hint
    status["languages"] = ["ara", "fas", "eng"]
    assert svc.script_languages("Arabic") == []            # read with these anyway
    status["languages"] = ["fas", "ara", "eng", "deu"]     # Persian is ticked beside German: German spoils the page
    assert svc.script_languages("Arabic") == ["ara", "fas", "eng"]
    status.update(languages=["deu", "eng"], installed=["deu", "eng"])
    assert svc.script_languages("Arabic") == []            # no reading file (the Docker engine of 2.7, a pack not yet downloaded)


def test_without_the_reading_file_the_page_still_goes_to_the_vision_model(folder, monkeypatch, tmp_path):
    path = tmp_path / "bill.png"
    Image.new("RGB", (800, 600), "white").save(path)
    nonsense = "ers los W 58V sulk Gob Glad whoeew ox ol obs Vey! wu 69 Vee JE all yas 10000 dla) 5,501 Uda! aS pis"
    svc, reads = _reader(monkeypatch, "Arabic", ["deu", "eng"], {None: nonsense}, confidence=49.0)
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description",
                        lambda path, prompt=None: BILL)
    page = svc.text_of_picture(str(path))[0]
    assert reads == [None] and page.method == "vision" and page.script == "Arabic"


@pytest.mark.parametrize("text, code", [
    ("Madame, nous vous informons que le montant de votre facture est de 84,20 EUR. Merci de le payer avant le 15 "
     "décembre par virement sur le compte indiqué dans cette lettre.", "fra"),
    ("Estimado señor, le informamos que el importe de su factura es de 84,20 EUR. Por favor, pague antes del 15 de "
     "diciembre por transferencia a la cuenta indicada en esta carta.", "spa"),
    ("Gentile cliente, la informiamo che l'importo della sua fattura è di 84,20 EUR. La preghiamo di pagare entro il 15 "
     "dicembre con bonifico sul conto indicato nella presente lettera per il servizio.", "ita"),
    ("Sayın müşterimiz, bu ay için fatura tutarı 84,20 EUR olarak belirlenmiştir. Ödeme son tarihi 15 Aralık olup "
     "ödeme için banka hesabı bu mektupta yer almaktadır ve size bir hatırlatma gönderilecektir.", "tur"),
    ("Sehr geehrte Frau Beispiel, bitte zahlen Sie den Betrag von 84,20 EUR bis zum 15.12.2026 auf das Konto, das "
     "Sie in diesem Brief finden. Mit freundlichen Grüßen", "deu"),
    ("Invoice 4711", None),
])
def test_the_language_of_a_latin_page_is_told_by_its_words(text, code):
    assert O.latin_language(text) == code


def test_a_french_page_is_read_again_in_french_when_the_file_is_here(folder, monkeypatch, tmp_path):
    path = tmp_path / "lettre.png"
    Image.new("RGB", (800, 600), "white").save(path)
    first = ("Madame, nous vous informons que le montant de votre facture est de 84,20 EUR. Merci de le payer avant le "
             "15 decembre par virement sur le compte indique dans cette lettre.")
    again = first.replace("decembre", "décembre").replace("indique", "indiqué")
    svc, reads = _reader(monkeypatch, "Latin", sorted(L.BUNDLED), {None: first, ("fra", "deu", "eng"): again})
    page = svc.text_of_picture(str(path))[0]
    assert reads == [None, ["fra", "deu", "eng"]] and "décembre" in page.text
    # without the French file it stays as it was read
    svc, reads = _reader(monkeypatch, "Latin", ["deu", "eng"], {None: first})
    assert svc.text_of_picture(str(path))[0].text == first and reads == [None]


PERSIAN_FONTS = [os.getenv("STARKLLM_TEST_FONT_FA"), "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "C:\\Windows\\Fonts\\arial.ttf", "C:\\Windows\\Fonts\\tahoma.ttf",
                 "/System/Library/Fonts/Supplemental/Arial.ttf"]


@needs_tesseract
def test_with_tesseract_a_persian_bill_is_read_with_its_digits(folder, monkeypatch, tmp_path):
    """The water bill of the 2.8.0 test (data invented), rendered: read by Tesseract with the bundled Persian file, on a
    PC whose chosen languages are the default English and German, and never by the vision model."""
    from PIL import ImageFont, features
    svc = OcrService()
    if "fas" not in svc.status().get("installed", []):
        pytest.skip("no Persian reading file (fas) here")
    if not features.check("raqm"):
        pytest.skip("Pillow cannot join Persian letters here (no libraqm)")
    font_path = next((p for p in PERSIAN_FONTS if p and os.path.exists(p)), None)
    if not font_path:
        pytest.skip("no font with Persian letters; set STARKLLM_TEST_FONT_FA to a .ttf file")
    font = ImageFont.truetype(font_path, 44)
    img = Image.new("L", (1400, 500), 255)
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(BILL.splitlines()):
        draw.text((1340, 50 + i * 100), line, fill=0, font=font, anchor="ra", direction="rtl", language="fa")
    path = tmp_path / "ctl-fa-01.png"
    img.save(path)
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description",
                        lambda path, prompt=None: pytest.fail("asked the vision model for a Persian page"))
    assert svc.wanted == ["eng", "deu"]
    page = svc.text_of_picture(str(path))[0]
    assert page.method == "ocr", page
    assert "\u06f7\u06f5\u06f1\u06f0\u06f0\u06f0" in page.text and "\u06f4\u06f5\u06f2\u06f1\u06f8\u06f7" in page.text, page.text


LABEL = "\u0634\u0645\u0627\u0631\u0647"     # "number"


def _read(words):
    """[(word, left edge)] in reading order."""
    from app.services.ocr_numbers import Word, in_reading_order
    return " ".join(w.text for w in in_reading_order([Word(text, 95.0, left, 0, 80, 30) for text, left in words]))


@pytest.mark.parametrize("seen, read", [
    # as Tesseract gives a right-to-left line: from the right edge to the left one
    ([LABEL, "3", "8900", "4567", "0010", "0000", "0170", "IR58"], "IR58 0170 0000 0010 4567 8900 3"),
    ([LABEL, "2021", "Office", "Microsoft", LABEL], "Microsoft Office 2021 " + LABEL),
    ([LABEL, "\u06f1\u06f2", "\u06f3\u06f4", LABEL], "\u06f1\u06f2 \u06f3\u06f4 " + LABEL),     # Persian digits: as they came
    ([LABEL, "12", "34", LABEL], "12 34 " + LABEL),                                      # digits alone run from the right
    ([LABEL, "500", "EUR"], "500 EUR"),
    ([LABEL, "500", "EUR", LABEL, "8", "2631", "EG38"], "500 EUR " + LABEL + " EG38 2631 8"),
    ([LABEL, "service@baran-power.example"], "service@baran-power.example"),
])
def test_latin_words_in_a_right_to_left_line_are_read_from_left_to_right(seen, read):
    assert _read((w, 1000 - 90 * i) for i, w in enumerate(seen)) == LABEL + " " + read
    already = [(LABEL, 900), ("IR58", 100), ("0170", 190), ("0000", 280)]           # given from the left: the same
    assert _read(already) == " ".join(w for w, _ in already)


def test_a_latin_line_keeps_the_order_tesseract_gives():
    assert _read([("IBAN", 400), ("DE02", 300), ("1234", 200)]) == "IBAN DE02 1234"
    assert _read([(LABEL, None), ("3", None), ("IR58", None)]) == LABEL + " 3 IR58"


@needs_tesseract
def test_with_tesseract_an_account_number_in_a_persian_letter_is_in_order(folder):
    from PIL import ImageFont, features
    svc = OcrService()
    font_path = next((p for p in PERSIAN_FONTS if p and os.path.exists(p)), None)
    if "fas" not in svc.status().get("installed", []) or not features.check("raqm") or not font_path:
        pytest.skip("no Persian reading file, no libraqm or no font here")
    font = ImageFont.truetype(font_path, 44)
    img = Image.new("L", (1500, 500), 255)
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(BILL.splitlines()[:2] + ["\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628: IR58 0170 0000 0010 4567 8900 3"]):
        draw.text((1440, 50 + i * 100), line, fill=0, font=font, anchor="ra", direction="rtl", language="fa")
    text = svc.read_image(img).text
    assert "0170 0000 0010 4567 8900 3" in text, text
