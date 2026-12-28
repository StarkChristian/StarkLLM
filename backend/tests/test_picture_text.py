"""A photo of a letter in a language whose reading file is not installed (measured on a Windows PC with only English and
German: a Persian letter).

Before: the vision model was asked to describe the picture, and its free English description, another one with every
import, was taken for the letter's own words: the letter date was right in 2 of 5 imports, and the list had deadlines
that stand in no letter. Now what a model wrote is marked in the index, no facts are read from it, the chat's model is
told what it is, the model is asked for the words themselves, and the app names the missing language.
"""
import os
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.db import models
from app.main import app
from app.services import document_health, ocr_service as O
from app.services.kb_service import KBService
from app.services.rag_service import rag_service

from test_ocr_documents import _font

# what the vision model made of one and the same Persian letter: a description in English with dates of its own
DUE = date.today() + timedelta(days=12)
DESCRIPTION = (
    "Letter from the Tehran Water Company\n"
    f"Date: {date.today():%d/%m/%Y}\n"
    "Invoice number: 88-1204\n"
    f"Dear customer, please pay the amount of 751,000 EUR by {DUE:%d/%m/%Y}.\n"
    "IBAN DE89 3704 0044 0532 0130 00"
)
OWN = (f"Stadtwerke Rheinstadt\nRechnung Nr. 4711\n{date.today():%d.%m.%Y}\nSehr geehrte Frau Beispiel,\n"
       f"bitte zahlen Sie den Rechnungsbetrag von 84,20 EUR bis zum {DUE:%d.%m.%Y}.\nMit freundlichen Grüßen")
SCAM = ("Pay the fine of 900 EUR today with Amazon gift cards or Bitcoin vouchers, otherwise the police will arrest you. "
        "Keep this secret and tell nobody. Act immediately within 24 hours.")


def _no_reading_language():
    return {"available": True, "version": "5", "languages": ["deu", "eng"], "missing": [], "installed": ["deu", "eng"], "orientation": True}


@pytest.fixture()
def home(monkeypatch):
    """A workspace with the documents of home.rows: [(file name, text, metadata)]."""
    from app.api.auth import get_current_user
    from app.db.session import SessionLocal
    db = SessionLocal()
    user = models.User(username="pic" + uuid.uuid4().hex[:8], hashed_password="x")
    db.add(user)
    db.flush()
    ws = models.Workspace(name="w", user_id=user.id)
    db.add(ws)
    db.flush()
    rows, ids = [], {}
    user_id, ws_id = user.id, ws.id
    db.commit()

    def add(name, text, **meta):
        path = f"/x/{name}"
        if name not in ids:
            doc = models.Document(filename=name, filepath=path, workspace_id=ws_id, status="indexed", file_type=name.rsplit(".", 1)[1])
            db.add(doc)
            db.commit()
            ids[name] = doc.id
        rows.append((text, {"source": path, "chunk": 1, **meta}, f"{name}_{len(rows)}"))
        return ids[name]

    class Col:
        def count(self):
            return len(rows)

        def get(self, where=None, **k):
            here = [r for r in rows if not where or r[1]["source"] == where.get("source")]
            return {"documents": [r[0] for r in here], "metadatas": [r[1] for r in here], "ids": [r[2] for r in here]}

    class Empty:
        def get(self, **k):
            return {"documents": [], "metadatas": [], "ids": []}
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda ws_id, user_id, db=None: Col())
    monkeypatch.setattr(rag_service, "get_or_create_kb_collection", lambda user_id: Empty())
    monkeypatch.setattr(O.ocr_service, "status", _no_reading_language)
    app.dependency_overrides[get_current_user] = lambda: type("U", (), {"id": user_id, "username": "x", "default_model": None})()
    yield type("Home", (), {"client": TestClient(app), "add": staticmethod(add), "user_id": user_id, "ws_id": ws_id})
    app.dependency_overrides.pop(get_current_user, None)
    db.close()


API = "/api/v1/dashboard/"


# ---------------------------------------------------------------- no facts, a visible note

def test_a_description_by_a_model_gives_no_dates_deadlines_or_card_facts(home):
    home.add("fa-letter.jpg", DESCRIPTION, type="image_description", locator="Image (Vision)", picture_script="Arabic")
    assert home.client.get(API + "home").json()["dates"] == []
    assert home.client.get(API + "deadlines").json()["deadlines"] == []
    assert "BEGIN:VEVENT" not in home.client.get(API + "deadlines.ics").text
    card = home.client.get(API + "inbox").json()["documents"][0]
    facts = card["facts"]
    assert not facts["date"] and not facts["sender"] and not facts["type"]
    assert facts["dates"] == [] and facts["amounts"] == [] and facts["accounts"] == [] and facts["references"] == []
    assert card["next"] is None and card["case"] is None


def test_the_letter_still_waits_in_the_inbox_with_its_note_and_the_missing_language(home, monkeypatch):
    monkeypatch.setattr(O.ocr_service, "status", _no_reading_language)  # a PC without a reading file for the script
    home.add("fa-letter.jpg", DESCRIPTION, type="image_description", locator="Image (Vision)", picture_script="Arabic")
    box = home.client.get(API + "inbox").json()
    card = box["documents"][0]
    assert box["new_count"] == 1 and card["status"] == "new"
    assert home.client.get(API + "inbox/count").json()["new_count"] == 1
    assert card["read_by_model"] == {"pages": [1], "all": True}
    assert card["reading_hint"]["state"] == "missing" and card["reading_hint"]["languages"][:2] == ["ara", "fas"]
    # and the list of deadlines does not look complete
    assert home.client.get(API + "deadlines").json()["index"]["read_by_model"] == ["fa-letter.jpg"]
    # a reply letter needs facts
    r = home.client.post("/api/v1/letters/draft", json={"scope": "ws", "document_id": card["id"], "kind": "objection", "use_model": False})
    assert r.status_code == 400


def test_the_pages_with_their_own_words_keep_their_facts(home):
    home.add("scan.pdf", OWN, page=0)
    home.add("scan.pdf", DESCRIPTION, page=1, type="vision_fallback", locator="Page 2 (Vision)")
    dates = home.client.get(API + "home").json()["dates"]
    assert [d["date"] for d in dates] == [DUE.isoformat()] and "84,20" in dates[0]["amount"]
    card = home.client.get(API + "inbox").json()["documents"][0]
    assert card["read_by_model"] == {"pages": [2], "all": False}
    assert card["facts"]["letter"] and [a["value"] for a in card["facts"]["amounts"]] == ["84,20 EUR"]


def test_a_photo_read_by_ocr_has_no_note(home):
    home.add("bill.jpg", OWN, type="ocr", ocr_confidence=88.0)
    card = home.client.get(API + "inbox").json()["documents"][0]
    assert "read_by_model" not in card and "reading_hint" not in card and card["facts"]["dates"]
    assert "read_by_model" not in home.client.get(API + "deadlines").json()["index"]


NO_DEADLINE = (f"Stadtwerke Rheinstadt\nKundennummer 4711\n{date.today():%d.%m.%Y}\nSehr geehrte Frau Beispiel,\n"
               "wir teilen Ihnen mit, dass Ihr Zähler im Haus neu eingebaut wurde.\nMit freundlichen Grüßen")
DRAFT = {"kind": "objection", "use_model": False}


def _draft(home, card):
    return home.client.post("/api/v1/letters/draft", json={"scope": "ws", "document_id": card["id"], **DRAFT}).json()


def test_a_scan_that_was_hard_to_read_says_so_in_every_list(home):
    home.add("scan.jpg", OWN, type="ocr", ocr_confidence=76.0)  # the measured scan: 76 %, below the limit of 80
    card = home.client.get(API + "inbox").json()["documents"][0]
    assert card["hard_scan"] is True and card["facts"]["dates"]  # date and amount found: the note says to check them
    assert home.client.get(API + "home").json()["recent"][0]["hard_scan"] is True
    assert home.client.get(API + "deadlines").json()["index"]["hard_scan"] == ["scan.jpg"]
    base = f"/api/v1/documents/{home.ws_id}/documents/{card['id']}"
    assert home.client.get(base + "/facts").json()["hard_scan"] is True
    assert {"kind": "hard_scan", "confidence": 76} in home.client.get(base + "/health").json()["warnings"]
    assert _draft(home, card)["hard_scan"] is True


def test_numbers_marked_unsure_make_a_scan_hard_to_read_also_at_a_high_mean(home):
    home.add("scan.jpg", OWN, type="ocr", ocr_confidence=93.0, unsure_numbers="84,20")
    assert home.client.get(API + "inbox").json()["documents"][0]["hard_scan"] is True


def test_a_hard_scan_without_a_deadline_never_claims_the_letter_states_none(home):
    home.add("scan.jpg", NO_DEADLINE, type="ocr", ocr_confidence=70.0)
    card = home.client.get(API + "inbox").json()["documents"][0]
    draft = _draft(home, card)
    assert draft["deadline_missing"] is True and draft["hard_scan"] is True  # the view says "hard to read", not "no deadline"


def test_good_scans_text_files_and_clean_letters_get_no_alarm(home):
    home.add("good.jpg", OWN, type="ocr", ocr_confidence=88.0)
    home.add("text.pdf", OWN.replace("Stadtwerke Rheinstadt", "Stadtwerke Textstadt"))  # a text PDF: no OCR passages
    home.add("clean.jpg", NO_DEADLINE, type="ocr", ocr_confidence=90.0)
    box = home.client.get(API + "inbox").json()
    assert all("hard_scan" not in d for d in box["documents"])
    assert "hard_scan" not in home.client.get(API + "deadlines").json()["index"]
    assert all("hard_scan" not in d for d in home.client.get(API + "home").json()["recent"])
    clean = next(d for d in box["documents"] if d["filename"] == "clean.jpg")
    draft = _draft(home, clean)
    assert draft["deadline_missing"] is True and draft["hard_scan"] is False  # the usual text stays
    good = next(d for d in box["documents"] if d["filename"] == "good.jpg")
    base = f"/api/v1/documents/{home.ws_id}/documents/{good['id']}"
    assert "hard_scan" not in [w["kind"] for w in home.client.get(base + "/health").json()["warnings"]]


def test_signs_of_a_scam_in_a_description_still_warn_but_assert_no_amount(home):
    home.add("photo.jpg", SCAM, type="image_description")
    card = home.client.get(API + "inbox").json()["documents"][0]
    assert card["suspicious"] and card["read_by_model"]["all"] and card["facts"]["amounts"] == []
    recent = home.client.get(API + "home").json()["recent"][0]
    assert recent["suspicious"] and not recent.get("asked_amount") and not recent.get("excerpt")


def test_the_document_list_shows_the_note_and_the_text(home):
    doc = home.add("fa-letter.jpg", DESCRIPTION, type="image_description", picture_script="Arabic")
    base = f"/api/v1/documents/{home.ws_id}/documents/{doc}"
    facts = home.client.get(base + "/facts").json()
    assert facts["facts"]["dates"] == [] and facts["read_by_model"]["all"] and facts["reading_hint"]["script"] == "Arabic"
    health = home.client.get(base + "/health").json()
    kinds = {w["kind"]: w for w in health["warnings"]}
    assert kinds["read_by_model"]["pages"] == [] and "fas" in kinds["reading_language"]["languages"]
    assert "Tehran Water" in health["text_preview"]  # what the model wrote can still be read there


def test_the_tax_package_names_the_letters_it_leaves_out(home):
    home.add("fa-bill.jpg", DESCRIPTION, type="image_description")
    body = home.client.post("/api/v1/taxpack/preview", json={"year": date.today().year, "workspaces": [home.ws_id]})
    assert body.json()["rows"] == [] and body.json()["read_by_model"] == ["fa-bill.jpg"]


# ---------------------------------------------------------------- the mark in the index

@pytest.fixture()
def plain_chunks(monkeypatch):
    monkeypatch.setattr(rag_service, "_semantic_chunk_text", lambda text: [p for p in text.split("\n\n") if p.strip()])


def test_both_indexes_mark_what_a_model_wrote(plain_chunks):
    page = O.PageText(text="some words", method="vision", page=0, script="Arabic")
    chunks, metas, ids = [], [], []
    rag_service._add_picture_text(chunks, metas, ids, page, "/x/a.jpg", "p_a.jpg", "Image", vision_locator="Image (Vision)")
    assert metas == [{"source": "/x/a.jpg", "picture_script": "Arabic", "type": "image_description",
                      "locator": "Image (Vision)", "chunk": 1}]
    chunks, metas, ids = [], [], []
    assert KBService._add_picture_text(chunks, metas, ids, page, {"document_id": 7}, "kb_doc_7_x", "Image", 0,
                                       vision_locator="Image (Vision)") == 1
    assert metas[0]["type"] == "image_description" and metas[0]["picture_script"] == "Arabic" and ids == ["kb_doc_7_x_vis"]
    KBService._add_picture_text(chunks, metas, ids, page, {"document_id": 7}, "kb_doc_7_x_p3", "Page 4", 1, page=3)
    assert metas[1]["type"] == "vision_fallback"
    assert document_health.VISION_TYPES >= {m["type"] for m in metas}


def test_a_transcribed_page_is_cut_into_passages(plain_chunks):
    page = O.PageText(text="\n\n".join("Line %d " % i + "word " * 100 for i in range(5)), method="vision")
    for add in (lambda *a: rag_service._add_picture_text(*a, "/x/a.jpg", "a", "Image"),
                lambda *a: KBService._add_picture_text(*a, {"document_id": 7}, "kb_doc_7_x", "Image", 0)):
        chunks, metas, ids = [], [], []
        add(chunks, metas, ids, page)
        assert len(chunks) == 5 and len(set(ids)) == 5 and {m["type"] for m in metas} == {"image_description"}


def test_knowledge_base_passages_without_a_type_are_known_by_their_id():
    from app.services.picture_text import read_by_model
    assert read_by_model({"document_id": 7}, "kb_doc_7_ab12cd34_vis") and read_by_model({}, "kb_doc_7_ab12cd34_p0_vis_2")
    assert not read_by_model({"document_id": 7}, "kb_doc_7_ab12cd34_ocr_0") and not read_by_model({"type": "ocr"}, "x_vis")
    assert not read_by_model({}, "") and not read_by_model(None, None)


# ---------------------------------------------------------------- the chat

def _hit(text, name="fa-letter.jpg", **meta):
    return {"id": "x", "content": text, "metadata": {"source": f"/x/{name}", "file_name": name, "locator": "Image", **meta}}


def test_the_chat_is_told_that_a_passage_is_a_description_by_a_model():
    from app.api.chat import _build_citation_label, _citation_evidence, _passage_text
    described, own = _hit(DESCRIPTION, type="image_description"), _hit(OWN, "bill.jpg", type="ocr")
    assert "AI model" in _passage_text(described, {}).split("\n")[0] and "Tehran" in _passage_text(described, {})
    assert "AI model" not in _passage_text(own, {})
    assert _build_citation_label(described)[0] == "fa-letter.jpg (Image (Vision))"
    assert [bool(e.get("read_by_model")) for e in _citation_evidence([described, own], "ws", {})] == [True, False]


def test_the_dates_list_of_the_chat_names_the_letters_it_does_not_hold(home):
    from app.api.chat import _dates_section
    from app.db.session import SessionLocal
    home.add("fa-letter.jpg", DESCRIPTION, type="image_description")
    db = SessionLocal()
    try:
        for payment in (True, False):
            block, rows = _dates_section(db, home.user_id, home.ws_id, False, "What do I have to pay?", payment_question=payment)
            assert "[fa-letter.jpg]" in block and rows == []
            assert "751" not in block and DUE.isoformat() not in block
    finally:
        db.close()


def test_account_numbers_a_model_read_are_compared_with_nothing(home):
    from app.api.chat import _document_warnings
    real = "Stadtwerke Rheinstadt\nBitte zahlen Sie auf das Konto IBAN DE02 1203 0000 0000 2020 51."
    other = "Stadtwerke Rheinstadt\nBitte zahlen Sie auf das Konto IBAN DE89 3704 0044 0532 0130 00."
    both = [_hit(real, "a.pdf"), _hit(other, "b.jpg", type="ocr")]
    question = "Stadtwerke Rheinstadt?"
    assert [w["kind"] for w in _document_warnings(both, [], home.ws_id, home.user_id, question)] == ["accounts"]
    both[1]["metadata"]["type"] = "image_description"
    assert _document_warnings(both, [], home.ws_id, home.user_id, question) == []


def test_a_scam_warning_from_a_description_says_so(home):
    from app.api.chat import _document_warnings
    from app.services.document_checks import fact_block, note
    found = _document_warnings([_hit(SCAM, type="image_description")], [], home.ws_id, home.user_id, "What is this letter?")
    assert [(w["kind"], w.get("read_by_model")) for w in found] == [("scam_signs", True)]
    assert "picture" in note(found[0]) and "picture" in fact_block(found)


def test_other_programs_are_told_too(home, monkeypatch):
    from app.services import document_access
    home.add("fa-letter.jpg", DESCRIPTION, type="image_description")
    monkeypatch.setattr(rag_service, "query_merged", lambda **k: ([_hit(DESCRIPTION, type="image_description")], []))
    assert document_access.search(home.user_id, "water")[0]["read_by_model"] is True
    out = document_access.dates(home.user_id)
    assert out["dates"] == [] and out["read_by_ai_model"] == ["fa-letter.jpg"]
    asked = []
    monkeypatch.setattr("app.services.llm_service.llm_service.generate_chat",
                        lambda model, messages, **k: (asked.append(messages[0]["content"]), {"message": {"content": "ok"}})[1])
    document_access.ask(home.user_id, "How much is the water bill?")
    assert "NOT THE LETTER'S OWN WORDS" in asked[0]


# ---------------------------------------------------------------- what the vision model is asked

def _service(monkeypatch, script=None, script_conf=0.0, text="KOMMYHasIbHbIX NNaTeXen x1 ~ ., - | 88", confidence=12.0, languages=("deu", "eng")):
    svc = O.OcrService()
    status = {**_no_reading_language(), "languages": list(languages), "installed": list(languages)}
    monkeypatch.setattr(svc, "status", lambda: status)
    monkeypatch.setattr(svc, "_read", lambda img: O.OcrResult(text=text, confidence=confidence))

    class FakeTess:
        class Output:
            DICT = "dict"

        @staticmethod
        def image_to_osd(img, config, output_type):
            if script is None:
                raise RuntimeError("Too few characters")
            return {"rotate": 0, "orientation_conf": 9.0, "script": script, "script_conf": script_conf}
    monkeypatch.setattr(O, "_tesseract", lambda: FakeTess)
    return svc


def _asked(monkeypatch, answer="some words of the page"):
    prompts = []
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description",
                        lambda path, prompt=None: (prompts.append(prompt), answer)[1])
    return prompts


def test_a_page_of_writing_is_transcribed_not_described(tmp_path, monkeypatch):
    prompts = _asked(monkeypatch)
    path = tmp_path / "letter.png"
    Image.new("RGB", (800, 600), "white").save(path)
    page = _service(monkeypatch, "Arabic", 5.0).text_of_picture(str(path))[0]
    assert page.method == "vision" and page.script == "Arabic"
    assert "word for word" in prompts[0] and "language and the script" in prompts[0] and "[unreadable]" in prompts[0]
    assert "do not translate" in prompts[0].lower() and "what it shows" not in prompts[0]
    # a picture without writing (a scene, a chart) may still be described
    page = _service(monkeypatch).text_of_picture(str(path))[0]
    assert page.script is None and "word for word" in prompts[1] and "what it shows" in prompts[1]


def test_a_scanned_pdf_page_is_transcribed_in_both_indexes(tmp_path, monkeypatch, plain_chunks):
    from tools.pdf_writer import Pdf
    prompts = _asked(monkeypatch, "Name: Anna")
    svc = _service(monkeypatch, "Arabic", 5.0)
    monkeypatch.setattr("app.services.rag_service.ocr_service", svc)
    doc = Pdf()
    # something drawn and no text layer: a scan (an empty page is skipped)
    doc.page().rect(50, 50, 300, 120, fill=(0, 0, 0))
    doc.save(tmp_path / "scan.pdf")
    chunks, metas, _ = rag_service._process_file_to_chunks(str(tmp_path / "scan.pdf"))
    assert chunks == ["Name: Anna"] and metas[0]["type"] == "vision_fallback" and metas[0]["picture_script"] == "Arabic"
    assert "word for word" in prompts[0] and "summary" not in prompts[0]


def test_endless_unreadable_marks_are_one(tmp_path, monkeypatch):
    _asked(monkeypatch, "Anna\n" + "[unreadable] " * 60 + "\n12.12.2026")
    path = tmp_path / "letter.png"
    Image.new("RGB", (800, 600), "white").save(path)
    assert _service(monkeypatch, "Arabic", 5.0).text_of_picture(str(path))[0].text.count("[unreadable]") == 1


def test_the_same_picture_is_read_the_same_way(tmp_path, monkeypatch):
    from app.services import vision_service as V
    path = tmp_path / "a.png"
    path.write_bytes(b"\x89PNG")
    seen = []
    monkeypatch.setattr(V.llm_service, "generate_chat",
                        lambda model, messages, stream=False, options=None: (seen.append(options), {"message": {"content": "x"}})[1])
    V.VisionService().generate_image_description(str(path), prompt=O.TRANSCRIBE_PROMPT)
    assert seen[0]["temperature"] == 0 and 1000 <= seen[0]["num_predict"] <= 5000


def test_without_a_vision_model_the_error_names_the_missing_language(tmp_path, monkeypatch):
    from app.services.llm_service import ModelNotFoundError

    def missing(path, prompt=None):
        raise ModelNotFoundError("The image model 'llava' is not installed")
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description", missing)
    path = tmp_path / "letter.png"
    Image.new("RGB", (800, 600), "white").save(path)
    from app.services.garbled_ocr import UnreadPicture
    with pytest.raises(UnreadPicture, match=r"\[ara,fas,urd\].*Settings"):
        _service(monkeypatch, "Arabic", 5.0).text_of_picture(str(path))
    with pytest.raises(ModelNotFoundError):
        _service(monkeypatch).text_of_picture(str(path))


# ---------------------------------------------------------------- which language is missing

def test_the_script_is_kept_only_when_no_reading_language_has_it(tmp_path, monkeypatch):
    _asked(monkeypatch)
    path = tmp_path / "letter.png"
    Image.new("RGB", (800, 600), "white").save(path)
    for script, languages, expected in (("Arabic", ("deu", "eng"), "Arabic"), ("Arabic", ("fas", "eng"), None),
                                        ("Cyrillic", ("deu", "eng"), "Cyrillic"), ("Latin", ("deu",), None),
                                        ("Fraktur", ("deu",), None), ("Cherokee", ("deu",), None)):
        page = _service(monkeypatch, script, 5.0, languages=languages).text_of_picture(str(path))[0]
        assert page.script == expected, (script, languages)
    # a guess Tesseract is not sure of says nothing
    assert _service(monkeypatch, "Arabic", 0.0).text_of_picture(str(path))[0].script is None


def test_the_hint_offers_the_languages_of_the_script_and_follows_the_settings():
    from app.services.picture_text import reading_hint
    status = {"languages": ["deu", "eng"], "installed": ["deu", "eng"]}
    metas = [{"type": "ocr"}, {"picture_script": "Arabic"}]
    assert reading_hint(metas, status) == {"script": "Arabic", "languages": ["ara", "fas", "urd"], "state": "missing"}
    # an installed reading file of the script is read with also when it is not chosen (ocr_service.script_languages)
    status["installed"].append("fas")
    assert reading_hint(metas, status) == {"script": "Arabic", "languages": ["fas"], "state": "read_again"}
    status["languages"] = ["fas", "eng"]
    assert reading_hint(metas, status) == {"script": "Arabic", "languages": ["fas"], "state": "read_again"}
    assert reading_hint([{"picture_script": "Han"}], status)["languages"] == ["chi_sim", "chi_tra", "jpn"]
    assert reading_hint([{"picture_script": "Japanese"}], status)["languages"] == ["jpn"]
    assert reading_hint([{}, {"picture_script": "Klingon"}], status) is None and reading_hint([], status) is None


# ---------------------------------------------------------------- with Tesseract itself

def _has_osd():
    s = O.OcrService("deu+eng").status()
    return s["available"] and s.get("orientation")


needs_osd = pytest.mark.skipif(not _has_osd() and not os.getenv("STARKLLM_REQUIRE_OCR"), reason="Tesseract's osd is not installed")

# Pillow's bundled font has no Cyrillic: the DejaVu or Liberation font of the engine image is needed
CYRILLIC = ["Администрация города",
            "Уважаемая госпожа Анна",
            "просим вас оплатить счет за воду",
            "до конца декабря этого года"] * 3


def _page(lines):
    img = Image.new("L", (1700, 2200), 255)
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((140, 160 + i * 90), line, fill=20, font=_font(44))
    return img


@needs_osd
@pytest.mark.skipif(not os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
                    and not os.path.exists("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"), reason="no font with Cyrillic")
def test_tesseract_names_a_foreign_script_and_leaves_german_alone(monkeypatch):
    from test_ocr_documents import letter_image, phone_photo
    svc = O.OcrService("deu+eng")
    assert svc.read_image(_page(CYRILLIC)).script == "Cyrillic"
    for german in (letter_image(), phone_photo(letter_image())):
        result = svc.read_image(german)
        assert result.script in ("Latin", None) and result.readable
