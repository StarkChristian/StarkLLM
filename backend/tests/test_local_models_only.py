"""What the user did not give a model for in the same view goes only to a model of this PC (llm_service.generate_chat is
local only unless allow_cloud; local_or_default for the other parts). Ollama is asked where a model runs, so a cloud
model under another name (`ollama cp`) is refused too."""
import io
import uuid

import pytest
import requests

from app.core import netguard
from app.services import llm_service as L

REAL_HOST_OF = L.host_of   # conftest puts a name-only stand-in in its place for every test


class Tags:
    status_code = 200

    def __init__(self, models):
        self._models = models

    def json(self):
        return {"models": self._models}


@pytest.fixture
def ollama(monkeypatch):
    """This PC's Ollama as /api/tags says it: "copy:latest" is a cloud model under a local-looking name."""
    monkeypatch.setattr(L, "host_of", REAL_HOST_OF)
    monkeypatch.setattr(netguard, "_models", {"at": 0.0, "base": "", "hosts": {}})
    asked = []
    models = [{"name": "qwen3:4b"}, {"name": "copy:latest", "remote_host": "https://ollama.com:443", "remote_model": "gpt-oss:120b"}]

    def get(url, **kw):
        asked.append(url)
        return Tags(models)
    monkeypatch.setattr(netguard, "get", get)
    monkeypatch.setattr(netguard, "post", lambda *a, **k: pytest.fail("nothing is sent"))
    return asked


@pytest.fixture
def sent(monkeypatch):
    """What reached the model: the payloads of Ollama and of an OpenAI-compatible service."""
    out = []
    monkeypatch.setattr(L, "request_window", lambda *a, **k: 4096)
    monkeypatch.setattr(netguard, "check_model", lambda model: None)
    monkeypatch.setattr(L.ollama_first_token, "whole", lambda url, payload, once=None: out.append(payload) or {"message": {"content": "ok"}})
    monkeypatch.setattr(L.LLMService, "_generate_openai_compatible",
                        lambda self, base, key, model, messages, options=None: out.append({"model": model, "base": base}) or {"message": {"content": "ok"}})
    return out


def ask(model, **kw):
    return L.LLMService().generate_chat(model, [{"role": "user", "content": "a letter"}], **kw)


def test_a_model_of_this_pc_answers(ollama, sent):
    assert ask("qwen3:4b")["message"]["content"] == "ok"
    assert sent[0]["model"] == "qwen3:4b"


@pytest.mark.parametrize("name", ["gpt-oss:120b-cloud", "qwen3.5:cloud"])
def test_a_cloud_model_is_refused_before_anything_is_sent(ollama, sent, name):
    with pytest.raises(L.CloudModelRefused) as e:
        ask(name)
    assert sent == [] and e.value.kind == "cloud_refused" and e.value.http_status == 403
    assert isinstance(e.value, L.LLMBackendError)   # the callers' own handling of model errors shows it


def test_a_cloud_model_copied_under_another_name_is_refused(ollama, sent):
    with pytest.raises(L.CloudModelRefused):
        ask("copy")
    assert sent == [] and ollama   # Ollama was asked, the name alone says nothing


def test_fully_offline_the_offline_rule_says_why(ollama, sent, monkeypatch):
    monkeypatch.setattr(netguard, "is_offline", lambda: True)
    monkeypatch.setattr(netguard, "check_model", lambda model: (_ for _ in ()).throw(netguard.OfflineBlocked("ollama.com", "x")))
    with pytest.raises(L.LLMBackendError) as e:
        ask("copy")
    assert e.value.kind == "offline" and sent == []


def test_the_chat_may_use_the_cloud_model_the_user_picked(ollama, sent):
    ask("copy", allow_cloud=True)
    ask("gpt-oss:120b-cloud", allow_cloud=True)
    assert [p["model"] for p in sent] == ["copy", "gpt-oss:120b-cloud"]


def test_an_online_service_only_where_the_user_picked_it(ollama, sent):
    with pytest.raises(L.CloudModelRefused):
        ask("gpt-5", provider="openai_compatible", base_url="https://api.openai.com/v1")
    assert sent == []
    ask("gpt-5", provider="openai_compatible", base_url="https://api.openai.com/v1", allow_cloud=True)
    ask("local", provider="openai_compatible", base_url="http://127.0.0.1:1234/v1")   # LM Studio on this PC
    assert [p["model"] for p in sent] == ["gpt-5", "local"]


def test_when_ollama_does_not_say_nothing_is_sent(monkeypatch, sent):
    monkeypatch.setattr(L, "host_of", REAL_HOST_OF)

    def unknown(name, ask_now=False):
        raise netguard.ModelHostUnknown("no answer")
    monkeypatch.setattr(netguard, "model_host", unknown)
    with pytest.raises(L.LLMBackendError) as e:
        ask("qwen3:4b")
    assert e.value.kind == "unreachable" and sent == []


def test_a_local_verdict_is_kept_for_a_few_seconds_a_cloud_one_never(monkeypatch, sent):
    monkeypatch.setattr(L, "host_of", REAL_HOST_OF)
    calls = []

    def host(name, ask_now=False):
        calls.append((name, ask_now))
        return "ollama.com" if name == "copy" else ""
    monkeypatch.setattr(netguard, "model_host", host)
    for _ in range(3):
        ask("qwen3:4b")
    assert calls == [("qwen3:4b", True)]          # one question to Ollama for the many calls of one job
    for _ in range(2):
        with pytest.raises(L.CloudModelRefused):
            ask("copy")
    assert calls.count(("copy", True)) == 2
    monkeypatch.setattr(L.time, "monotonic", lambda: 10 ** 9)   # later: asked again
    ask("qwen3:4b")
    assert calls.count(("qwen3:4b", True)) == 2


def test_local_or_default(ollama, monkeypatch):
    monkeypatch.setattr(L.settings, "DEFAULT_TEXT_MODEL", "qwen3:4b")
    assert L.local_or_default("qwen3:4b") == "qwen3:4b"
    assert L.local_or_default("copy") == "qwen3:4b"
    assert L.local_or_default("gpt-oss:120b-cloud") == "qwen3:4b"
    assert L.local_or_default(None) == L.local_or_default("") == "qwen3:4b"
    monkeypatch.setattr(L.settings, "DEFAULT_TEXT_MODEL", "copy")
    with pytest.raises(L.NoLocalModel) as e:
        L.local_or_default("glm-5:cloud")
    assert e.value.kind == "no_local_model" and isinstance(e.value, L.LLMBackendError)


def test_local_or_default_when_ollama_does_not_answer(monkeypatch):
    monkeypatch.setattr(L, "host_of", REAL_HOST_OF)

    def unknown(name, ask_now=False):
        raise netguard.ModelHostUnknown("no answer")
    monkeypatch.setattr(netguard, "model_host", unknown)
    with pytest.raises(L.LLMBackendError) as e:
        L.local_or_default("qwen3:4b")
    assert e.value.kind == "unreachable"


def test_the_second_reader_refuses_a_copied_cloud_model(ollama):
    service = L.LLMService()
    service.base_url = "http://127.0.0.1:11434"
    with pytest.raises(L.CloudRefused):
        service.generate_json("copy", [], {"type": "object"})


def test_the_other_name_checks_ask_ollama_too(ollama):
    from app.services import query_bridge, reply_letters
    assert query_bridge.local_model("qwen3:4b") and not query_bridge.local_model("copy")
    assert reply_letters.local_model("qwen3:4b") == "qwen3:4b" and reply_letters.local_model("copy") is None


def test_a_picture_model_elsewhere_does_not_read_the_pages(monkeypatch):
    from app.services import picture_model
    monkeypatch.setattr(picture_model.llm_service, "get_detailed_models", lambda: [
        {"name": "vision-copy:latest", "remote_host": "https://ollama.com:443"}, {"name": "qwen2.5vl:7b"}])
    monkeypatch.setattr(picture_model, "hardly_reads", lambda name: False)
    monkeypatch.setattr(picture_model, "best", lambda models, hw, sees, *a, **k: next(
        m["name"] for m in models if not m.get("remote_host")))
    monkeypatch.setattr(picture_model.model_fit, "detect_hardware", lambda: {})
    assert picture_model.for_reading("vision-copy:latest") == ("qwen2.5vl:7b", True)
    assert picture_model.for_reading("qwen2.5vl:7b") == ("qwen2.5vl:7b", True)


# --------------------------------------------------------------------------------------- the parts without a picker
@pytest.fixture
def account(monkeypatch):
    """An account whose model (picked in the chat) is a cloud model copied under a local name; the engine's own model
    runs on this PC."""
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    name = f"loc_{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12), default_model="copy")
        db.add(u)
        db.commit()
        ws = models.Workspace(name="W", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    monkeypatch.setattr(L.settings, "DEFAULT_TEXT_MODEL", "qwen3:4b")
    hosts = {"copy": "ollama.com"}
    monkeypatch.setattr(L, "host_of", lambda model: hosts.get(model, "ollama.com" if netguard.is_cloud_model(model) else ""))
    seen = []

    def model(*a, **k):
        seen.append(k["model"] if "model" in k else a[0])
        stream = k.get("stream", a[2] if len(a) > 2 else False)
        return iter(["The bill is 48,20 EUR."]) if stream else {"message": {"content": "text"}}
    monkeypatch.setattr(L.llm_service, "generate_chat", model)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return TestClient(app), headers, ws_id, seen, hosts


def test_a_file_question_goes_to_the_model_of_this_pc(account):
    client, headers, _, seen, _ = account
    r = client.post("/api/v1/chat/file-question", headers=headers, data={"question": "How much is the bill?"},
                    files={"file": ("bill.txt", io.BytesIO(b"Amount due: 48,20 EUR."))})
    assert r.status_code == 200 and seen == ["qwen3:4b"]
    r = client.post("/api/v1/chat/file-question", headers=headers, data={"question": "How much?", "model": "glm-5:cloud"},
                    files={"file": ("bill.txt", io.BytesIO(b"Amount due: 48,20 EUR."))})
    assert r.status_code == 200 and seen == ["qwen3:4b", "qwen3:4b"]


def test_a_file_question_without_a_model_of_this_pc_is_not_sent(account, monkeypatch):
    client, headers, _, seen, hosts = account
    hosts["qwen3:4b"] = "ollama.com"
    r = client.post("/api/v1/chat/file-question", headers=headers, data={"question": "How much is the bill?"},
                    files={"file": ("bill.txt", io.BytesIO(b"Amount due: 48,20 EUR."))})
    assert r.status_code == 200 and seen == [] and "runs online" in r.text


def test_studio_goes_to_the_model_of_this_pc(account, monkeypatch):
    from app.api import studio
    client, headers, ws_id, seen, hosts = account
    monkeypatch.setattr(studio, "_extract_workspace_context", lambda *a, **k: "=== Document: a.pdf ===\nLetter text.")
    r = client.post(f"/api/v1/studio/{ws_id}/synthesize", headers=headers, json={"type": "briefing"})
    assert r.status_code == 200, r.text
    assert seen == ["qwen3:4b"] and r.json()["model"] == "qwen3:4b"
    hosts["qwen3:4b"] = "ollama.com"
    r = client.post(f"/api/v1/studio/{ws_id}/synthesize", headers=headers, json={"type": "briefing", "model": "copy"})
    assert r.status_code == 409 and seen == ["qwen3:4b"]


def test_a_side_question_goes_to_the_model_of_this_pc(account):
    client, headers, ws_id, seen, _ = account
    r = client.post("/api/v1/chat/side-question", headers=headers,
                    json={"workspace_id": ws_id, "question": "What does it mean?", "selection": "Amount due", "model": "copy"})
    assert r.status_code == 200, r.text
    assert seen == ["qwen3:4b"]


def test_a_side_question_takes_no_cloud_model_and_no_online_service(account, monkeypatch):
    """Whatever the page sends: a cloud model by name, a copy of one, an online provider with its address and key."""
    client, headers, ws_id, seen, _ = account
    calls = []
    plain = L.llm_service.generate_chat
    monkeypatch.setattr(L.llm_service, "generate_chat", lambda *a, **k: calls.append((a, k)) or plain(*a, **k))
    for extra in ({"model": "glm-5:cloud"}, {"model": "copy"}, {},
                  {"model": "gpt-5", "provider": "openai_compatible", "base_url": "https://api.example.com/v1", "api_key": "k"}):
        r = client.post("/api/v1/chat/side-question", headers=headers,
                        json={"workspace_id": ws_id, "question": "What does it mean?", "selection": "Amount due", **extra})
        assert r.status_code == 200, r.text
    assert seen == ["qwen3:4b"] * 3 + ["gpt-5"]      # "gpt-5" is a name of this PC's Ollama here, not a service
    for a, k in calls:   # nothing that lets a model elsewhere through, and no other address than this PC's Ollama
        assert not k.get("allow_cloud") and not k.get("base_url") and not k.get("api_key")
        assert k.get("provider", "ollama") == "ollama" and len(a) == 2


def test_a_side_question_without_a_model_of_this_pc_is_not_sent(account, monkeypatch):
    client, headers, ws_id, seen, _ = account
    monkeypatch.setattr(L.settings, "DEFAULT_TEXT_MODEL", "glm-5:cloud")
    r = client.post("/api/v1/chat/side-question", headers=headers,
                    json={"workspace_id": ws_id, "question": "What does it mean?", "selection": "Amount due"})
    assert r.status_code == 200 and seen == [] and "runs online" in r.text


def test_a_side_question_never_asks_for_a_model_elsewhere():
    """The second lock is generate_chat itself (the next test): it holds as long as the side question does not ask it
    to let a model elsewhere through."""
    from app.api import side_questions
    with open(side_questions.__file__, encoding="utf-8") as f:
        assert "allow_cloud" not in f.read()


def test_generate_chat_refuses_what_a_side_question_would_send(ollama, sent):
    with pytest.raises(L.CloudModelRefused):
        list(L.LLMService().generate_chat("copy", [{"role": "user", "content": "Amount due"}], stream=True, options={"temperature": 0.2}))
    assert sent == []


def test_the_mcp_question_goes_to_the_model_of_this_pc(monkeypatch):
    from app.services import document_access
    monkeypatch.setattr(L.settings, "DEFAULT_TEXT_MODEL", "qwen3:4b")
    monkeypatch.setattr(L, "host_of", lambda model: "ollama.com" if model in ("copy", "glm-5:cloud") else "")
    monkeypatch.setattr(document_access, "prepare", lambda user_id, q: {"passages": [], "warnings": [], "system": "s"})
    seen = []
    monkeypatch.setattr(L.llm_service, "generate_chat", lambda model, messages, *a, **k: seen.append(model) or {"message": {"content": "a"}})
    document_access.ask(1, "q", model="copy")
    document_access.ask(1, "q")
    assert seen == ["qwen3:4b", "qwen3:4b"]


def test_memory_suggestions_use_a_model_of_this_pc(monkeypatch):
    from app.services.memory_service import memory_service
    monkeypatch.setattr(L.settings, "DEFAULT_TEXT_MODEL", "qwen3:4b")
    monkeypatch.setattr(L, "host_of", lambda model: "ollama.com" if model == "copy" else "")
    seen = []
    monkeypatch.setattr(L.llm_service, "generate_chat", lambda model, messages, *a, **k: seen.append(model) or {"message": {"content": "[]"}})
    memory_service._extract_facts("- I live in Berlin", "English", "copy")
    assert seen == ["qwen3:4b"]


def test_requests_error_types_still_hold():
    # callers catch requests' errors and LLMBackendError: the refusals are both
    assert issubclass(L.CloudModelRefused, requests.exceptions.RequestException)
    assert issubclass(L.NoLocalModel, L.LLMBackendError)
