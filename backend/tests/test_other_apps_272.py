"""Other programs (Settings > Other apps) on a PC with two accounts, 2.7.2.

- a key of account B reads, lists, deletes and switches nothing of account A
- the model "starkllm-rag" of /v1 gets the same rules as the MCP tool ask_documents: passages as data, the rule for
  untrusted text and the warnings of StarkLLM's checks (before, a letter with the signs of a scam came without a warning)
- what fails is not told to the other program with the text of the error (it can name folders of this PC)"""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import auth, openai_compat, system
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import connections_service, document_access, untrusted

client = TestClient(app)
INSIDE = r"C:\Users\Anna\AppData\StarkLLM\data\chroma\index.bin"


def _account():
    db = SessionLocal()
    try:
        u = models.User(username=f"oa_{uuid.uuid4().hex[:8]}", hashed_password="x")
        db.add(u)
        db.commit()
        ws = models.Workspace(name="W", user_id=u.id)
        db.add(ws)
        db.commit()
        db.refresh(u)
        return {"id": u.id, "ws": ws.id, "h": {"Authorization": f"Bearer {auth.session_token(u)}"}}
    finally:
        db.close()


@pytest.fixture
def two(tmp_path, monkeypatch):
    monkeypatch.setattr(connections_service, "CONFIG_PATH", str(tmp_path / "connections.json"))
    a, b = _account(), _account()
    from app.api import connections
    for module in (system, connections):
        monkeypatch.setattr(module, "is_admin", lambda user, _db: user.id == a["id"], raising=False)
    assert client.put("/api/v1/connections", json={"enabled": True}, headers=a["h"]).status_code == 200
    a["key"] = client.post("/api/v1/connections/keys", json={"name": "of A"}, headers=a["h"]).json()
    b["key"] = client.post("/api/v1/connections/keys", json={"name": "of B"}, headers=b["h"]).json()
    return a, b


def _bearer(account):
    return {"Authorization": f"Bearer {account['key']['key']}"}


def _rpc(account, name, args):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}},
                       headers=_bearer(account))


def _chat(account, text="When is the rent due?", stream=False):
    return client.post("/v1/chat/completions", headers=_bearer(account),
                       json={"model": "starkllm-rag", "stream": stream, "messages": [{"role": "user", "content": text}]})


def _documents(monkeypatch, a, b):
    """Each account has one letter; the search gives a caller only its own."""
    def search(user_id, query, limit=6, status=None):
        owner = "A" if user_id == a["id"] else "B" if user_id == b["id"] else "?"
        text = f"The rent of {owner} is due on the 3rd."
        return [{"file": f"letter-of-{owner}.pdf", "where": "page 1", "workspace": "W", "text": text, "_raw": {"content": text, "metadata": {}}}]
    monkeypatch.setattr(document_access, "search", search)
    prompts = []

    def chat(*args, **kw):
        prompts.append("\n".join(m["content"] for m in (kw.get("messages") or args[1])))
        return iter(["ok"]) if kw.get("stream") else {"message": {"content": "ok"}}
    monkeypatch.setattr(openai_compat.llm_service, "generate_chat", chat)
    return prompts


def test_a_key_of_the_second_account_reads_only_its_own_documents(two, monkeypatch):
    a, b = two
    prompts = _documents(monkeypatch, a, b)
    assert _chat(b).status_code == 200
    assert "letter-of-B.pdf" in prompts[-1] and "letter-of-A" not in prompts[-1] and "rent of A" not in prompts[-1]
    answer = _rpc(b, "ask_documents", {"question": "rent?"}).json()["result"]["content"][0]["text"]
    assert "letter-of-B.pdf" in answer and "letter-of-A" not in answer and "letter-of-A" not in prompts[-1]
    found = _rpc(b, "search_documents", {"query": "rent"}).json()["result"]["content"][0]["text"]
    assert "letter-of-B.pdf" in found and "letter-of-A" not in found
    assert _chat(a).status_code == 200 and "letter-of-A.pdf" in prompts[-1] and "letter-of-B" not in prompts[-1]


def test_keys_and_the_switch_of_the_first_account_are_out_of_reach(two):
    a, b = two
    seen = client.get("/api/v1/connections", headers=b["h"]).json()
    assert [k["name"] for k in seen["keys"]] == ["of B"] and seen["can_switch"] is False
    assert a["key"]["prefix"] not in str(seen) and a["key"]["id"] not in str(seen)
    assert client.delete(f"/api/v1/connections/keys/{a['key']['id']}", headers=b["h"]).status_code == 404
    assert client.get("/v1/models", headers=_bearer(a)).status_code == 200   # A's key still works
    assert client.put("/api/v1/connections", json={"enabled": False}, headers=b["h"]).status_code == 403
    assert client.get("/v1/models", headers=_bearer(a)).status_code == 200
    # and the other way round: the administrator's list has only the administrator's keys
    assert [k["name"] for k in client.get("/api/v1/connections", headers=a["h"]).json()["keys"]] == ["of A"]
    assert client.delete(f"/api/v1/connections/keys/{b['key']['id']}", headers=a["h"]).status_code == 404


def test_the_rag_model_gets_the_rules_and_the_warnings_of_the_mcp_tool(two, monkeypatch):
    a, b = two
    prompts = _documents(monkeypatch, a, b)
    from app.services.chat_pipeline import letter_checks
    asked = []

    def warnings(raw, kb, workspace_id, user_id, question=""):
        asked.append(user_id)
        return [{"kind": "ai_instructions", "file": "letter-of-B.pdf"}]
    monkeypatch.setattr(letter_checks, "_document_warnings", warnings)
    r = _chat(b)
    assert r.status_code == 200 and asked == [b["id"]]
    prompt = prompts[-1]
    assert untrusted.UNTRUSTED_RULE in prompt and "<<<BEGIN_DOCUMENT_DATA>>>" in prompt
    assert "WARNING (StarkLLM's checks)" in prompt and "addressed to AI assistants" in prompt
    assert "Never guess" in prompt and "_raw" not in prompt
    said = r.json()["choices"][0]["message"]["content"]
    assert said.startswith("WARNING: letter-of-B.pdf contains text addressed to AI assistants") and said.endswith("ok")
    # the same as the MCP tool says
    tool = _rpc(b, "ask_documents", {"question": "rent?"}).json()["result"]["content"][0]["text"]
    assert tool.split("\n\n")[0] == said.split("\n\n")[0]
    # and as a stream: the warning comes first
    stream = _chat(b, stream=True).text
    assert stream.index("WARNING: letter-of-B.pdf") < stream.index('"content": "ok"') and "[DONE]" in stream


def test_without_a_warning_the_answer_is_only_the_answer(two, monkeypatch):
    a, b = two
    _documents(monkeypatch, a, b)
    assert _chat(b).json()["choices"][0]["message"]["content"] == "ok"


def test_an_error_does_not_tell_the_other_program_its_text(two, monkeypatch, caplog):
    a, b = two
    _documents(monkeypatch, a, b)

    def broken(*args, **kw):
        raise RuntimeError(f"could not open {INSIDE}")
    monkeypatch.setattr(openai_compat.llm_service, "generate_chat", broken)
    r = _chat(b)
    assert r.status_code == 500 and "Anna" not in r.text and "chroma" not in r.text and "could not open" not in r.text
    assert r.json()["detail"] == openai_compat.FAILED
    s = _chat(b, stream=True)
    assert "Anna" not in s.text and "could not open" not in s.text and openai_compat.FAILED in s.text and "[DONE]" in s.text
    plain = client.post("/v1/chat/completions", headers=_bearer(b), json={"model": "starkllm-default", "messages": [{"role": "user", "content": "hi"}]})
    assert plain.status_code == 500 and "Anna" not in plain.text
    # the search itself fails: no answer "from the documents" without them, and no reason
    monkeypatch.setattr(document_access, "search", broken)
    r = _chat(b)
    assert r.status_code == 500 and "Anna" not in r.text and r.json()["detail"] == openai_compat.FAILED
    for name, args in (("search_documents", {"query": "x"}), ("ask_documents", {"question": "x"})):
        out = _rpc(b, name, args).json()["result"]
        assert out["isError"] is True and "Anna" not in str(out) and "could not open" not in str(out) and name in str(out)
    monkeypatch.setattr(document_access, "documents", broken)
    assert "Anna" not in _rpc(b, "list_documents", {}).text
    # a tool name of the caller's own is not written back either
    odd = _rpc(b, "<script>" + INSIDE, {}).json()["result"]
    assert odd["isError"] is True
    # the reason is in StarkLLM's own log
    assert "could not open" in caplog.text
