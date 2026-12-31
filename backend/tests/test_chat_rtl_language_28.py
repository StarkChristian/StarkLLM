"""2.8, owner on Topol (final 2.8.0, Arabic interface, model dolphin3), workspace with one letter, the fake notice
07-….pdf. Question A in Persian with the image 01-….png (image button), then "Is this letter a scam? What is
suspicious?" in Persian without a file:

* the notices of the answer were in Arabic, the interface language, around a Persian answer: they now follow the
  language of the question (notice_language), kept with the answer (sources "language", X-Answer-Language);
* "No passage in your documents answers this well": the image of question A went to a vision model once and is never
  among the documents. The notice now says that the image of the question before was not read (services/image_notice);
* the red box named 07-….pdf, the letter the inbox marks, although the answer used no document and the question did not
  name it: an answer without a document only warns about documents the question names;
* the answer ended with question A and its file name: "<A>\\n\\n🖼 01-….png" stood in the prompt as it was. The model
  now reads that the question was about an image it cannot see.

No network and no real model."""
import json
import pathlib
import urllib.parse
import uuid

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.api import chat as chat_module
from app.services import image_notice
from chat_code import patch_chat

FIX = pathlib.Path(__file__).parent / "fixtures"
FAKE = FIX / "scenario_kit_261" / "en" / "09-tax-recovery-final-notice.txt"
IMAGE = "01-towzi-barq-nemuneh-ghabz-barq.png"
FA_A = "\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a \u0627\u06cc\u0646 \u0642\u0628\u0636 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"
FA_SCAM = ("\u0622\u06cc\u0627 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a\u061f "
           "\u0686\u0647 \u0686\u06cc\u0632\u06cc \u0645\u0634\u06a9\u0648\u06a9 \u0627\u0633\u062a\u061f")
AR_SCAM = "\u0647\u0644 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u062d\u062a\u064a\u0627\u0644\u061f \u0645\u0627 \u0627\u0644\u0630\u064a \u064a\u0628\u062f\u0648 \u0645\u0634\u0628\u0648\u0647\u0627\u064b\u061f"


# ---- the language of the notices --------------------------------------------------------------------------------------

@pytest.mark.parametrize("message, ui, expected", [
    (FA_SCAM, "ar", "fa"),            # Persian question, Arabic interface
    (AR_SCAM, "fa", "ar"),            # Arabic question, Persian interface
    ("Ist dieser Brief echt?", "fa", "de"),
    ("Είναι απάτη αυτό;", "ar", "ar"),  # Greek: not an app language
    ("OK?", "de", "de"),              # unclear: the interface language
    ("OK?", "xx", "en"),
])
def test_the_notices_follow_the_question_when_it_is_an_app_language(message, ui, expected):
    assert chat_module.notice_language(message, ui) == expected


def test_a_language_the_user_asks_for_wins():
    assert chat_module.notice_language(FA_SCAM, "ar", wished="German") == "de"


def test_the_image_note_exists_in_the_ten_languages_with_the_name_isolated():
    assert set(image_notice.TEXTS) == set(chat_module.APP_LANGUAGES)
    for code in chat_module.APP_LANGUAGES:
        note = image_notice.text(code, IMAGE)
        assert f"⁨{IMAGE}⁩" in note and "{name}" not in note
    assert "\u062a\u0635\u0648\u06cc\u0631" in image_notice.text("fa", IMAGE)    # Persian "image"
    assert "\u0627\u0644\u0635\u0648\u0631\u0629" in image_notice.text("ar", IMAGE)  # Arabic "the image"
    assert image_notice.text("hi", IMAGE).startswith("आपके पिछले सवाल की इमेज") and f"⁨{IMAGE}⁩" in image_notice.text("hi", IMAGE)
    assert image_notice.text("ko", IMAGE).startswith("The image")


def test_an_image_question_is_read_again_as_a_question_about_an_image_the_model_cannot_see():
    stored = f"{FA_A}\n\n\U0001F5BC {IMAGE}"
    assert chat_module.image_of_question(stored) == IMAGE
    text = chat_module.history_text(stored)
    assert "\U0001F5BC" not in text and text.startswith(FA_A) and "You cannot see that image" in text
    assert chat_module.history_text("Plain question?") == "Plain question?"
    assert chat_module.image_of_question("Plain question?") is None


def test_an_answer_without_a_document_only_warns_about_documents_the_question_names():
    warnings = [{"kind": "ai_instructions", "file": "07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf"},
                {"kind": "scam_signs", "file": "07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf", "signs": ["urgency"]},
                {"kind": "accounts", "sender": "X", "accounts": [{"iban": "DE00", "files": ["a.pdf", "b.pdf"]}]}]
    assert chat_module._named_warnings(warnings, FA_SCAM) == []
    named = chat_module._named_warnings(warnings, "Is 07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf a scam?")
    assert [w["kind"] for w in named] == ["ai_instructions", "scam_signs"]


# ---- through the chat -------------------------------------------------------------------------------------------------

@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"rtl28_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="rtl-test", user_id=u.id)
        db.add(ws)
        db.commit()
        user_id, ws_id = u.id, ws.id
        # the one letter of the workspace, read and indexed
        db.add(models.Document(workspace_id=ws_id, filename="07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf",
                               filepath="/uploads/07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf", file_type="pdf",
                               status=models.DocStatus.INDEXED))
        db.commit()
        chat = models.Chat(workspace_id=ws_id, user_id=user_id, title="rtl")
        db.add(chat)
        db.commit()
        chat_id = chat.id
        # question A with its image (as the image route keeps it), and the answer of the vision model
        db.add(models.Message(chat_id=chat_id, role="user", content=f"{FA_A}\n\n\U0001F5BC {IMAGE}"))
        db.commit()
        db.add(models.Message(chat_id=chat_id, role="assistant", content="*[Generation stopped]*", status="stopped"))
        db.commit()
    finally:
        db.close()
    prompts = []
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    patch_chat(monkeypatch, "_with_neighbours", lambda results, *a, **k: results)
    patch_chat(monkeypatch, "_mark_replaced", lambda results, *a, **k: results)
    # the search brings the one letter, far below the threshold: no passage answers the scam question
    weak = {"id": "07", "content": FAKE.read_text(encoding="utf-8"), "_vector_sim": 0.05,
            "metadata": {"source": "/uploads/07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf",
                         "file_name": "07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf"}}
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([dict(weak)], []))
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None, raising=False)
    # the one letter of the workspace, which the inbox marks as a scam
    patch_chat(monkeypatch, "_flagged_letters", lambda *a, **k: [
        {"file": "07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf", "text": FAKE.read_text(encoding="utf-8")}])

    def model(model_name, messages, *a, stream=False, **k):
        prompts.append(messages)
        text = "\u0627\u06cc\u0646 \u062a\u0635\u0648\u06cc\u0631 \u0631\u0627 \u0646\u0645\u06cc\u200c\u0628\u06cc\u0646\u0645."
        return iter([text]) if stream else {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    yield client, headers, ws_id, chat_id, prompts
    try:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")
    except Exception:
        pass


@pytest.mark.parametrize("stream", [False, True])
def test_topol_scam_question_after_an_image_question(env, stream):
    client, headers, ws_id, chat_id, prompts = env
    r = client.post("/api/v1/chat/", headers=headers, json={
        "workspace_id": ws_id, "chat_id": chat_id, "message": FA_SCAM, "stream": stream, "model": "m",
        "language": "ar", "temperature": 0, "today": "2026-12-07"})
    assert r.status_code == 200, r.text
    # the notices in Persian, the language of the question, not Arabic (the interface)
    assert r.headers["X-Answer-Language"] == "fa"
    assert "X-Answer-Language" in r.headers["Access-Control-Expose-Headers"]
    warnings = json.loads(urllib.parse.unquote(r.headers["X-Doc-Warnings"]))
    # no warning about the letter the question did not name and the answer did not use
    assert not any("07-" in (w.get("file") or "") for w in warnings), warnings
    # the notice says that the image of question A was not read, in Persian
    no_source = [w for w in warnings if w.get("kind") == "no_good_source"]
    assert len(no_source) == 1, warnings
    assert no_source[0].get("image") == IMAGE, no_source
    assert no_source[0]["note"] == image_notice.text("fa", IMAGE)
    shown = r.text if stream else r.json()["response"]
    assert FA_A not in shown and IMAGE not in shown
    # the model reads question A as a question about an image it cannot see, and is told so
    prompt = prompts[-1]
    users = [m["content"] for m in prompt if m["role"] == "user"]
    assert users[0].startswith(FA_A) and "\U0001F5BC" not in users[0] and "You cannot see that image" in users[0]
    assert "IMAGE NOT AVAILABLE" in prompt[0]["content"] and IMAGE in prompt[0]["content"]
    # the language is kept with the saved answer: the notices stay Persian when the interface language changes
    saved = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()["messages"][-1]
    assert saved["role"] == "assistant" and saved["sources"]["language"] == "fa"


def test_a_question_that_names_the_marked_letter_keeps_its_warning(env):
    client, headers, ws_id, chat_id, prompts = env
    r = client.post("/api/v1/chat/", headers=headers, json={
        "workspace_id": ws_id, "chat_id": chat_id, "stream": False, "model": "m", "language": "ar",
        "message": "Is the letter 07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf a scam? What is suspicious about it?", "temperature": 0, "today": "2026-12-07"})
    assert r.status_code == 200, r.text
    assert r.headers["X-Answer-Language"] == "en"
    warnings = json.loads(urllib.parse.unquote(r.headers["X-Doc-Warnings"]))
    assert any(w.get("kind") == "scam_signs" and w.get("file", "").startswith("07-") for w in warnings), warnings
