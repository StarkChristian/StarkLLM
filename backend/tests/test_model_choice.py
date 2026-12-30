"""A chosen chat model that is not installed: the best installed one answers, and the user is told."""
import json
import uuid
from pathlib import Path

import pytest

from app.services import model_choice, replaced_notice

GIB = 1024 ** 3
CASES = json.loads((Path(__file__).parent / "model_choice_cases.json").read_text(encoding="utf-8"))["cases"]


def tags(models):
    """The models of a case as Ollama's /api/tags lists them."""
    return [{"name": m["name"], "size": int(m["size"] * GIB), "capabilities": m["capabilities"],
             "details": {"family": m["family"], "parameter_size": m["parameterSize"]}} for m in models]


def pc(ram, vram=0, kind="discrete"):
    return {"ram_total": int(ram * GIB),
            "gpus": [{"kind": kind, "vram_total": int(vram * GIB)}] if vram else []}


LLAMA = {"name": "llama3.1:latest", "size": 4.6, "family": "llama", "parameterSize": "8.0B", "capabilities": []}
QWEN35 = {"name": "qwen3.5:9b", "size": 6.1, "family": "qwen35", "parameterSize": "9.7B", "capabilities": []}
DOLPHIN = {"name": "dolphin3:8b", "size": 4.6, "family": "llama", "parameterSize": "8.0B", "capabilities": []}
INSTALLED = tags([DOLPHIN, LLAMA, QWEN35])


@pytest.mark.parametrize("case", CASES, ids=[c["case"] for c in CASES])
def test_the_best_installed_model(case):
    assert model_choice.best_chat_model(tags(case["installed"]), pc(case["ram"], case["vram"])) == case["engine"]
    assert model_choice.best_chat_model(tags(case["installed"])[::-1], pc(case["ram"], case["vram"])) == case["engine"]


def test_a_chosen_model_that_is_installed_is_never_replaced():
    hw = pc(32)
    for name in ("dolphin3:8b", "llama3.1", "llama3.1:latest", "Dolphin3:8B"):
        assert model_choice.for_request(name, INSTALLED, hw) == name
    # on purpose: a cloud model, an image model, a model too large for the PC
    for name, size in (("gpt-oss:120b-cloud", 0), ("llava:latest", 4), ("llama3.3:70b", 40)):
        assert model_choice.for_request(name, INSTALLED + [{"name": name, "size": size * GIB}], hw) == name


def test_a_missing_model_is_replaced_by_the_best_one():
    assert model_choice.for_request("qwen2.5:7b", INSTALLED, pc(32)) == "qwen3.5:9b"
    assert model_choice.for_request("qwen3.5:27b", INSTALLED, pc(32)) == "qwen3.5:9b"      # another size is another model
    assert model_choice.for_request("qwen2.5:7b", [], pc(32)) == "qwen2.5:7b"              # Ollama not reached: unknown
    assert model_choice.for_request("qwen2.5:7b", tags([{**LLAMA, "name": "nomic-embed-text:latest"}]), pc(32)) == "qwen2.5:7b"


def test_a_list_without_details_and_unknown_memory():
    assert model_choice.best_chat_model([{"name": "dolphin3:8b"}, {"name": "llama3.1:latest", "details": None}, {}, None], {}) == "llama3.1:latest"
    assert model_choice.best_chat_model(None, None) is None


def test_the_memory_of_a_mac_and_of_integrated_graphics():
    assert model_choice._memory(pc(16, 12, kind="unified")) == (16 * GIB, 12 * GIB)
    assert model_choice._memory(pc(24, 9, kind="integrated")) == (24 * GIB, 9 * GIB)
    assert model_choice._memory(pc(24)) == (24 * GIB, 0)


def test_the_notice_in_ten_languages_is_taken_out_again():
    assert sorted(model_choice.TEXTS) == sorted(["en", "de", "fr", "es", "it", "pt", "ru", "uk", "hi", "id", "tr", "ar", "fa", "zh", "ja"])
    assert model_choice.notice("a:1b", "b:2b", "pt").startswith("O modelo de IA a:1b não está instalado")
    assert model_choice.notice("a:1b", "b:2b", "ru").startswith("Модель ИИ a:1b не установлена")
    assert model_choice.notice("a:1b", "b:2b", "hi").startswith("AI मॉडल a:1b इंस्टॉल नहीं है")
    assert model_choice.notice("a:1b", "b:2b", "id-ID").startswith("Model AI a:1b tidak terinstal. Jawaban ini ditulis oleh b:2b")
    for code in model_choice.TEXTS:
        note = model_choice.notice("qwen2.5:7b", "hf.co/Org/My-Model.v1:Q4_K_M", code)
        assert "qwen2.5:7b" in note and "hf.co/Org/My-Model.v1:Q4_K_M" in note
        assert replaced_notice.strip(note + "Rome.") == "Rome."
        old = replaced_notice.notice([("a.pdf", "b.pdf", "")], code)
        assert replaced_notice.strip(note + old + "Rome.") == "Rome."
    assert model_choice.notice("a", "b", "xx") == model_choice.notice("a", "b", "en")
    assert replaced_notice.strip("The AI model is good.") == "The AI model is good."


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import model_fit
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"mc_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12), default_model="gone:7b")
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Models", user_id=user.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: pc(32))
    monkeypatch.setattr(chat_module.llm_service, "get_detailed_models", lambda: [dict(m) for m in INSTALLED])
    seen = []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen.append({"model": model_name, "messages": messages})
        return iter(["Rome", "."]) if stream else {"message": {"content": "Rome."}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(**kw):
        body = {"workspace_id": ws_id, "message": "What is the capital of Italy?", "stream": False, "language": "en", **kw}
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        return int(r.headers["X-Chat-ID"]), (r.text if body["stream"] else r.json().get("response") or json.dumps(r.json()))
    return client, headers, ask, seen


NOTE = "The AI model gone:7b is not installed. This answer is by qwen3.5:9b, the best installed model for this computer."


def test_a_question_from_the_phone_with_a_missing_account_model_is_answered_by_the_best_one_and_says_so(env):
    client, headers, ask, seen = env
    chat_id, answer = ask()
    assert seen[-1]["model"] == "qwen3.5:9b"
    assert NOTE in answer and "Rome." in answer
    _, again = ask(chat_id=chat_id)                   # once in a chat
    assert seen[-1]["model"] == "qwen3.5:9b" and NOTE not in again
    assert not any("gone:7b" in str(m["content"]) for m in seen[-1]["messages"])
    # nothing is saved: the choice counts again as soon as the model is installed
    assert client.get("/api/v1/auth/me", headers=headers).json()["default_model"] == "gone:7b"


def test_the_streamed_answer_begins_with_the_notice_in_the_language_of_the_question(env):
    # 2.8: a notice inside an answer follows the language of the question when it is one of the app's languages
    # (chat.notice_language), else the language of the app
    _, _, ask, seen = env
    _, answer = ask(stream=True, model="also-gone:1b", language="de-DE", message="Was ist die Hauptstadt von Italien?")
    assert seen[-1]["model"] == "qwen3.5:9b"
    assert answer == model_choice.notice("also-gone:1b", "qwen3.5:9b", "de") + "Rome."
    _, answer = ask(stream=True, model="also-gone:1b", language="de-DE")  # an English question in the German app
    assert answer == model_choice.notice("also-gone:1b", "qwen3.5:9b", "en") + "Rome."


def test_an_installed_choice_and_an_online_provider_are_left_alone(env):
    _, _, ask, seen = env
    _, answer = ask(model="dolphin3:8b")
    assert seen[-1]["model"] == "dolphin3:8b" and "not installed" not in answer
    ask(model="deepseek-chat", provider="openai_compatible", base_url="http://127.0.0.1:9/v1", api_key="x")
    assert seen[-1]["model"] == "deepseek-chat"
    chat_id, _ = ask(model="dolphin3:8b")
    ask(model="gone:7b", chat_id=chat_id, compare=True)     # the second model is picked from the installed ones
    assert seen[-1]["model"] == "gone:7b"


def test_the_list_of_the_web_ui_names_the_best_one(env):
    client, headers, _, _ = env
    body = client.get("/api/v1/chat/models/detailed", headers=headers).json()
    assert body["best_chat"] == "qwen3.5:9b" and len(body["models"]) == 3
