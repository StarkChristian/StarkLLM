"""The line under an answer that was not written on this PC ("Answered by ... (cloud)"): also for a cloud model of
this PC's Ollama (llm_service.answer_host), with the computer Ollama names, in the chat and for a question about a
picture. Nothing is claimed for a model of this PC, for a computer at home, or when Ollama does not say."""
import json
import uuid

import pytest

from app.core import netguard
from app.services import llm_service as L
from chat_code import patch_chat

REAL_HOST_OF = L.host_of   # conftest puts a name-only stand-in in its place for every test
LIST = [
    {"name": "qwen3:4b"},
    {"name": "glm-5:cloud", "remote_host": "https://ollama.com:443", "remote_model": "glm-5"},
    {"name": "copy:latest", "remote_host": "https://ollama.com:443", "remote_model": "gpt-oss:120b"},
    {"name": "far:latest", "remote_host": "https://models.example.org", "remote_model": "x"},
    {"name": "big:latest", "remote_host": "http://192.168.0.20:11434", "remote_model": "qwen3:32b"},
]


class Tags:
    status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return {"models": LIST}


@pytest.fixture
def ollama(monkeypatch):
    """This PC's Ollama as /api/tags says it; Ollama is really asked where a model runs."""
    monkeypatch.setattr(L, "host_of", REAL_HOST_OF)
    monkeypatch.setattr(L, "_local_seen", {})
    monkeypatch.setattr(netguard, "_models", {"at": 0.0, "base": "", "hosts": {}})
    monkeypatch.setattr(netguard, "get", lambda url, **kw: Tags())
    monkeypatch.setattr(netguard, "post", lambda *a, **k: pytest.fail("nothing is sent"))
    monkeypatch.setattr(netguard, "is_offline", lambda: False)


@pytest.mark.parametrize("provider, base_url, model, host", [
    ("ollama", None, "qwen3:4b", None),
    ("ollama", None, "glm-5:cloud", "ollama.com"),
    ("ollama", None, "copy", "ollama.com"),                       # a cloud model under another name (ollama cp)
    ("ollama", None, "far:latest", "models.example.org"),         # the computer Ollama names, not a guess
    ("ollama", None, "big:latest", None),                         # another computer at home is not the cloud
    ("ollama", None, "", None),
    ("ollama", None, None, None),
    ("ollama", "http://192.168.0.47:11434/api", "qwen3:4b", None),   # an Ollama at home
    ("openai_compatible", "https://api.deepseek.com/v1", "deepseek-chat", "api.deepseek.com"),   # as before
    ("openai_compatible", "http://localhost:1234/v1", "glm-5:cloud", None),   # LM Studio on this PC, whatever the name
])
def test_who_writes_the_answer(ollama, provider, base_url, model, host):
    assert L.answer_host(provider, base_url, model) == host


def test_nothing_is_claimed_while_the_model_is_not_used_or_ollama_does_not_say(ollama, monkeypatch):
    monkeypatch.setattr(netguard, "is_offline", lambda: True)     # fully offline: a cloud model is refused, not used
    assert L.answer_host("ollama", None, "glm-5:cloud") is None
    monkeypatch.setattr(netguard, "is_offline", lambda: False)
    netguard.set_phone_request(True)                              # so is a question from the phone
    try:
        assert L.answer_host("ollama", None, "glm-5:cloud") is None
    finally:
        netguard.set_phone_request(False)
    assert L.answer_host("ollama", None, "glm-5:cloud") == "ollama.com"

    def silent(model):
        raise netguard.ModelHostUnknown("Ollama did not say")
    monkeypatch.setattr(L, "host_of", silent)
    assert L.answer_host("ollama", None, "copy") is None


# ------------------------------------------------------------------------------------------------ in the chat
@pytest.fixture
def chat(monkeypatch, ollama):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"ans_{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Answers", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")

    class NotThere:   # what the chat asks Ollama about a model besides (its window, its template): not known here
        status_code = 404
        text = ""

        def json(self):
            return {}
    monkeypatch.setattr(netguard, "post", lambda *a, **k: NotThere())
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(chat_module.llm_service, "get_detailed_models", lambda: [dict(m) for m in LIST])
    monkeypatch.setattr(chat_module.llm_service, "generate_chat",
                        lambda model_name, messages, stream=False, options=None, *a, **k: {"message": {"content": "Rome."}})
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(model, **kw):
        r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": "What is the capital of Italy?",
                                                                "stream": False, "model": model, **kw})
        assert r.status_code == 200, r.text
        with SessionLocal() as db:
            saved = (db.query(models.Message).filter(models.Message.chat_id == int(r.headers["X-Chat-ID"]),
                                                     models.Message.role == "assistant").order_by(models.Message.id.desc()).first())
            sources = json.loads(saved.sources) if saved is not None and saved.sources else {}
        return r.headers.get("X-Cloud-Provider"), sources.get("cloud")
    return ask


def test_an_answer_of_a_cloud_model_of_ollama_says_so_now_and_when_the_chat_is_opened_again(chat):
    assert chat("glm-5:cloud") == ("ollama.com", "ollama.com")
    assert chat("copy:latest") == ("ollama.com", "ollama.com")
    assert chat("far:latest") == ("models.example.org", "models.example.org")


def test_an_answer_of_this_pc_or_of_a_computer_at_home_has_no_such_line(chat):
    assert chat("qwen3:4b") == ("", None)
    assert chat("big:latest") == ("", None)


def test_an_online_service_is_named_as_before(chat):
    assert chat("deepseek-chat", provider="openai_compatible", base_url="https://api.deepseek.com/v1", api_key="k") == (
        "api.deepseek.com", "api.deepseek.com")


# ------------------------------------------------------------------------------------- a question about a picture
def _picture_question(monkeypatch, models, model):
    import io
    from fastapi.testclient import TestClient
    from PIL import Image
    from app.api import chat as chat_api
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models as db_models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import image_question as iq
    monkeypatch.setattr(iq.model_fit, "detect_hardware", lambda: {"ram_total": 16 * 1024 ** 3, "gpus": []})
    monkeypatch.setattr(chat_api.llm_service, "get_available_models", lambda: list(models))
    monkeypatch.setattr(chat_api.llm_service, "get_detailed_models", lambda: [{"name": m} for m in models])
    patch_chat(monkeypatch, "_ollama_show", lambda m: {"capabilities": ["vision"]})
    monkeypatch.setattr(chat_api.llm_service, "generate_chat", lambda *a, **k: iter(["A red ", "square."]))
    iq._capabilities.clear()
    name = f"pic_{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        u = db_models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = db_models.Workspace(name="Pic", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 30, 30)).save(buf, format="PNG")
    client = TestClient(app)
    r = client.post("/api/v1/chat/image", headers=headers,
                    data={"workspace_id": str(ws_id), "message": "What is on it?", "model": model, "language": "en"},
                    files={"image": ("red.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200, r.text
    assert r.text.endswith("A red square.")
    msgs = client.get(f"/api/v1/chat/session/{int(r.headers['X-Chat-ID'])}", headers=headers).json()
    return r.headers, msgs["messages"][1]["sources"]


def test_a_picture_read_by_a_cloud_model_of_ollama_says_so(monkeypatch):
    headers, saved = _picture_question(monkeypatch, ["qwen3:4b", "glm-vision:cloud"], "glm-vision:cloud")
    assert headers["X-Image-Model"] == "glm-vision%3Acloud"
    assert headers["X-Cloud-Provider"] == "ollama.com" and saved["cloud"] == "ollama.com"


def test_a_picture_read_on_this_pc_has_no_such_line(monkeypatch):
    headers, saved = _picture_question(monkeypatch, ["qwen2.5vl:7b"], "qwen2.5vl:7b")
    assert headers["X-Cloud-Provider"] == "" and "cloud" not in saved
