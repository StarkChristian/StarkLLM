"""Characterization of POST /chat/ (issue #564, roadmap Q3): the main paths of chat() pinned as they are, so that the
split of chat() into pipeline stages (gather, retrieve, fit, call, post-process) changes nothing a client or the model
can see. Each case records, with a fake model:

  - every request the model gets (all messages, the options, the model name, stream or not),
  - the answer as the client gets it (the JSON body, or the streamed text) and the response headers,
  - the answer saved in the chat (its text and sources) and the background tasks started.

and compares them with tests/fixtures/chat_pipeline/<case>.json. Ids, the user's name, the date of today and the
model's speed are replaced by placeholders, everything else must be equal to the character. The clock stands still
on the day of the recording (TODAY), because the prompt holds date facts worked out from today ("today + 3 months").

A change of the prompt or the answer that is meant (#559 stable prefix, #560 token budgets, ...) writes the files anew:

    STARKLLM_UPDATE_GOLDEN=1 python -m pytest tests/test_chat_pipeline_characterization.py

and the diff of the fixtures shows the change for review."""
import json
import os
import re
import sys
import urllib.parse
import uuid
from datetime import date, datetime
from pathlib import Path

import pytest

GOLDEN = Path(__file__).parent / "fixtures" / "chat_pipeline"
TODAY = date(2026, 12, 14)  # the day the fixtures were recorded
UPDATE = os.environ.get("STARKLLM_UPDATE_GOLDEN") == "1"

INVOICE = ("Rechnung Nr. 4711 der Stadtwerke Beispielstadt über 120,00 EUR für Strom im November. "
           "Kundennummer 55-1234. Bitte überweisen Sie den Betrag auf das angegebene Konto.")
CONTRACT = ("Mietvertrag zwischen Anna Muster und der Wohnbau GmbH. Die Kaltmiete beträgt 850 EUR im Monat, "
            "die Nebenkosten 210 EUR. Die Kündigungsfrist beträgt drei Monate.")
LIST_DIR = {"name": "ext__c1ab2cd__list_directory",
            "description": "Get a detailed listing of all files and directories in a specified path. (tool of \"Files (chosen folders)\")",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}
CALL = '```tool_call\n{"name": "ext__c1ab2cd__list_directory", "arguments": {"path": "C:\\\\StarkLLM-test\\\\watch"}}\n```'
WEB = [{"title": "Paris - Wikipedia", "href": "https://en.wikipedia.org/wiki/Paris",
        "body": "Paris is the capital and largest city of France."},
       {"title": "France facts", "href": "https://example.org/france", "body": "The capital of France is Paris."}]

# the names chat() reads from its own module, wherever they live after the split: patched in every module that has them
PIPELINE_MODULES = ("app.api.chat", "app.services.chat_pipeline")


class FrozenDate(date):
    """datetime.date with the clock standing on TODAY"""

    @classmethod
    def today(cls):
        return cls(TODAY.year, TODAY.month, TODAY.day)


def freeze_today(monkeypatch):
    """date.today() is TODAY in every app module that imported date (chat(), the date facts, the dates of letters)."""
    for mod_name, mod in list(sys.modules.items()):
        if mod is None or not (mod_name == "app" or mod_name.startswith("app.")):
            continue
        for attr in ("date", "_date"):
            if getattr(mod, attr, None) is date:
                monkeypatch.setattr(mod, attr, FrozenDate)


def patch_everywhere(monkeypatch, name, value):
    found = False
    for mod_name, mod in list(sys.modules.items()):
        if mod is not None and mod_name.startswith(PIPELINE_MODULES) and hasattr(mod, name):
            monkeypatch.setattr(mod, name, value)
            found = True
    assert found, f"{name} not found in the chat modules"


class FakeModel:
    """Records every request; answers by what the last user message is about."""

    def __init__(self):
        self.calls = []
        self.fail = None

    def answer(self, messages):
        last = [m for m in messages if m["role"] == "user"][-1]["content"]
        if "Result of the tool" in last:
            return "The folder holds a.pdf and notes.txt."
        if "folder" in last.lower():
            return CALL
        if "invoice" in last.lower() or "Rechnung" in last:
            return "According to [Rechnung.txt], the invoice 4711 is about 120,00 EUR for electricity."
        if "rent" in last.lower():
            return "According to [Mietvertrag.txt], the rent is 850 EUR a month."
        if "capital" in last.lower():
            return "Paris is the capital of France (Paris - Wikipedia)."
        return "Hello! I am fine, thank you. How can I help you today?"

    def __call__(self, model_name, messages, stream=False, options=None, provider=None, api_key=None, base_url=None,
                 **kwargs):
        self.calls.append({"model": model_name, "stream": stream, "options": dict(options or {}),
                           "provider": provider, "base_url": base_url, "extra": sorted(k for k in kwargs if k != "allow_cloud"),   # test_local_models_only.py
                           "messages": [dict(m) for m in messages]})
        if self.fail:
            raise self.fail
        text = self.answer(messages)
        if stream:
            return iter([text[i:i + 9] for i in range(0, len(text), 9)])
        return {"message": {"role": "assistant", "content": text}}


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module  # noqa: F401 (loads the chat modules before patching them)
    from app.api.auth import create_access_token, get_password_hash
    from app.core import netguard
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import context_budget
    from app.services.llm_service import llm_service
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service

    name = f"charz_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        # workspaces of before "memory off by default", so the recorded answers keep the memory they had
        empty = models.Workspace(name="Empty", user_id=u.id, memory_on_by_default=1)
        letters = models.Workspace(name="Letters", user_id=u.id, memory_on_by_default=1)
        db.add_all([empty, letters])
        db.commit()
        # fixed, distinct upload times: chat() lists the files newest first, and two rows added in one commit get the
        # same time on Windows but times a few microseconds apart on Linux, so their order would depend on the clock
        for fname, path, created in (("Rechnung.txt", "/charz/Rechnung.txt", datetime(2026, 1, 2, 12, 0)),
                                     ("Mietvertrag.txt", "/charz/Mietvertrag.txt", datetime(2026, 1, 1, 12, 0))):
            db.add(models.Document(workspace_id=letters.id, filename=fname, filepath=path, file_type="txt",
                                   status=models.DocStatus.INDEXED, created_at=created))
        db.commit()
        ids = {"empty": empty.id, "letters": letters.id, "user": u.id}
    finally:
        db.close()

    passages = {
        "/charz/Rechnung.txt": {"id": "c0", "content": INVOICE, "score": 0.92,
                                "metadata": {"source": "/charz/Rechnung.txt", "page": 0, "locator": "Page 1"}},
        "/charz/Mietvertrag.txt": {"id": "c1", "content": CONTRACT, "score": 0.88,
                                   "metadata": {"source": "/charz/Mietvertrag.txt", "page": 0, "locator": "Page 1"}},
    }
    searched = []

    def query_merged(*a, **k):
        query = k.get("query_text") or k.get("query") or (a[0] if a else "")
        searched.append(query)
        if k.get("workspace_id", ids["letters"]) != ids["letters"]:
            return [], []
        q = query.lower()
        if "rent" in q or "miete" in q:
            return [dict(passages["/charz/Mietvertrag.txt"])], []
        if "invoice" in q or "rechnung" in q:
            return [dict(passages["/charz/Rechnung.txt"])], []
        return [], []

    memory = {"text": ""}
    suggested = []
    model = FakeModel()
    monkeypatch.setattr(rag_service, "query_merged", query_merged)
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: memory["text"])
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: suggested.append(len(a[0])))
    monkeypatch.setattr(llm_service, "generate_chat", model)
    monkeypatch.setattr(llm_service, "get_detailed_models", lambda: [])
    monkeypatch.setattr(context_budget, "max_context", lambda *a, **k: 8192)
    patch_everywhere(monkeypatch, "_with_neighbours", lambda results, *a, **k: results)
    patch_everywhere(monkeypatch, "_mark_replaced", lambda results, *a, **k: results)

    class FakeDDGS:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, **kw):
            return [dict(r) for r in WEB]

    patch_everywhere(monkeypatch, "DDGS", FakeDDGS)
    patch_everywhere(monkeypatch, "wikipedia_search", lambda *a, **k: [])
    freeze_today(monkeypatch)
    netguard.reset_for_tests()

    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    today = TODAY

    def ask(message, workspace="empty", chat_id=None, stream=False, expect=200, **extra):
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ids[workspace], "chat_id": chat_id, "message": message, "stream": stream,
            "model": "test-model", "today": today.isoformat(), **extra})
        assert r.status_code == expect, r.text
        return r

    def saved(chat_id):
        db = SessionLocal()
        try:
            rows = (db.query(models.Message).filter(models.Message.chat_id == chat_id)
                    .order_by(models.Message.created_at, models.Message.id).all())
            return [{"role": m.role, "content": m.content,
                     "sources": json.loads(m.sources) if m.sources else None} for m in rows]
        finally:
            db.close()

    state = {"ask": ask, "saved": saved, "model": model, "memory": memory, "suggested": suggested,
             "searched": searched, "ids": ids, "name": name, "today": today}
    yield state
    netguard.reset_for_tests()


# ------------------------------------------------------------------------------------------------ recording

HEADERS = ("x-chat-id", "x-question-id", "x-kb-used", "x-kb-sources", "x-ws-sources", "x-web-sources",
           "x-web-sources-urls", "x-web-sources-json", "x-cloud-provider", "x-chat-renamed", "x-doc-warnings",
           "x-sources-mode", "x-memory-sources", "x-answer-language", "x-answer-kind",
           "access-control-expose-headers", "content-type")


def _placeholders(env):
    """(text, placeholder) pairs, the longest first"""
    t = env["today"]
    pairs = [(f"{t:%A}, {t:%d %B %Y}", "<TODAY-LONG>"), (t.isoformat(), "<TODAY>"), (f"{t:%d.%m.%Y}", "<TODAY-DE>"),
             (env["name"], "<USER>")]
    return pairs


def _clean(value, env, ids):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k == "speed":
                out[k] = "<SPEED>"
            elif k == "chat_id" and isinstance(v, int):
                out[k] = ids.get(v, "<ID>")
            elif k in ("question_id", "document_id", "doc_id", "id") and isinstance(v, int):
                out[k] = "<ID>"
            else:
                out[k] = _clean(v, env, ids)
        return out
    if isinstance(value, list):
        return [_clean(v, env, ids) for v in value]
    if isinstance(value, str):
        for text, ph in _placeholders(env):
            value = value.replace(text, ph)
        # the facts of the app name its version (services/about_facts.py): not a change of the chat
        return re.sub(r"StarkLLM version \d+\.\d+\.\d+", "StarkLLM version <VERSION>", value)
    return value


def record(env, responses, chat_ids=()):
    """The recording of one case: the model's requests, the responses and the saved chat(s)."""
    ids = {}
    for n, cid in enumerate(chat_ids):
        ids[cid] = f"<CHAT-{n}>"
    out = {"model_calls": env["model"].calls, "responses": [], "saved": [], "memory_suggestions": env["suggested"]}
    for r in responses:
        h = {k: r.headers.get(k) for k in HEADERS if r.headers.get(k) is not None}
        if "x-chat-id" in h:
            h["x-chat-id"] = ids.get(int(h["x-chat-id"]), "<X-CHAT-ID>")
        if "x-question-id" in h:
            # the id of a message, never looked up among the chat ids: in a new database message 1 and chat 1 meet
            h["x-question-id"] = "<X-QUESTION-ID>"
        for k in ("x-doc-warnings", "x-web-sources-json", "x-memory-sources"):
            if k in h:
                h[k] = json.loads(urllib.parse.unquote(h[k]))
        body = r.json() if "application/json" in (r.headers.get("content-type") or "") else r.text
        if isinstance(body, dict) and isinstance(body.get("chat_id"), int):
            body = {**body, "chat_id": ids.get(body["chat_id"], "<CHAT>")}
        out["responses"].append({"status": r.status_code, "headers": h, "body": body})
    for cid in chat_ids:
        out["saved"].append(env["saved"](cid))
    return _clean(out, env, ids)


def check(case, recorded):
    path = GOLDEN / f"{case}.json"
    text = json.dumps(recorded, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    if UPDATE or not path.exists():
        if not UPDATE:
            pytest.fail(f"{path.name} is missing: run with STARKLLM_UPDATE_GOLDEN=1 to write it")
        GOLDEN.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return
    expected = json.loads(path.read_text(encoding="utf-8"))
    assert recorded == expected, f"chat() changed for {case} (compare with {path.name})"


def chat_of(r):
    return int(r.headers["X-Chat-ID"]) if r.headers.get("X-Chat-ID") else r.json()["chat_id"]


# ------------------------------------------------------------------------------------------------ the cases

@pytest.mark.parametrize("stream", [False, True], ids=["json", "stream"])
def test_plain_chat(env, stream):
    """A greeting in a workspace without documents: general mode, no sources."""
    r = env["ask"]("Hello, how are you?", stream=stream)
    cid = chat_of(r)
    r2 = env["ask"]("Und was kannst du alles?", chat_id=cid, stream=stream)
    check(f"plain_{'stream' if stream else 'json'}", record(env, [r, r2], [cid]))


@pytest.mark.parametrize("stream", [False, True], ids=["json", "stream"])
def test_with_documents(env, stream):
    """A question about the documents: retrieval, strict document mode, sources and evidence; then a follow-up."""
    r = env["ask"]("What does the invoice say about the amount?", workspace="letters", stream=stream)
    cid = chat_of(r)
    r2 = env["ask"]("And how much is the rent in the contract?", workspace="letters", chat_id=cid, stream=stream)
    check(f"documents_{'stream' if stream else 'json'}", record(env, [r, r2], [cid]))
    assert env["searched"], "the documents were not searched"


def test_documents_available_but_general_question(env):
    """Documents are there, the question names none of them: document-aware mode."""
    r = env["ask"]("Write me a short poem about winter.", workspace="letters")
    check("documents_maybe", record(env, [r], [chat_of(r)]))


def test_without_documents_asked(env):
    """The user asks not to use the documents: nothing is searched."""
    r = env["ask"]("Without using my documents: what is a good name for a cat?", workspace="letters")
    check("without_documents", record(env, [r], [chat_of(r)]))


@pytest.mark.parametrize("stream", [False, True], ids=["json", "stream"])
def test_with_tools(env, stream):
    """The user's tools: the tool call reaches the client whole, the result is answered from the result."""
    r = env["ask"]("Which files are in the folder?", workspace="letters", stream=stream, extra_tools=[LIST_DIR])
    cid = chat_of(r)
    r2 = env["ask"]("Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt", workspace="letters",
                    chat_id=cid, stream=stream, extra_tools=[LIST_DIR])
    check(f"tools_{'stream' if stream else 'json'}", record(env, [r, r2], [cid]))


def test_tool_cancelled(env):
    r = env["ask"]("Which files are in the folder?", workspace="letters", extra_tools=[LIST_DIR])
    cid = chat_of(r)
    r2 = env["ask"]("Result of the tool list_directory:\n\nError: cancelled_by_user", workspace="letters", chat_id=cid, extra_tools=[LIST_DIR])
    check("tool_cancelled", record(env, [r, r2], [cid]))


@pytest.mark.parametrize("stream", [False, True], ids=["json", "stream"])
def test_web_search(env, stream):
    r = env["ask"]("What is the capital of France?", stream=stream, use_web_search=True)
    check(f"web_{'stream' if stream else 'json'}", record(env, [r], [chat_of(r)]))


def test_current_information_without_web_is_answered_by_rule(env):
    r = env["ask"]("What are the most important news in the world today?", stream=True)
    r2 = env["ask"]("What are the most important news in the world today?", stream=False)
    check("current_info_rule", record(env, [r, r2], [chat_of(r), chat_of(r2)]))
    assert env["model"].calls == []


def test_pasted_scam_text(env):
    """A scam text pasted into the question: the warning in front of the answer and in the sources."""
    r = env["ask"]("Is this a scam? \"Your parcel is held at customs. Pay the fee of 1.99 EUR within 24 hours at "
                   "http://parcel-release-fee.example.com or it will be returned.\"", workspace="letters")
    check("pasted_scam", record(env, [r], [chat_of(r)]))


def test_memory_and_settings(env):
    """Saved memory, the user's sampling settings, the interface language and a German question."""
    env["memory"]["text"] = "- The user prefers short answers.\n- The user lives in Berlin."
    r = env["ask"]("Wie geht es dir heute?", language="de", temperature=0.3, top_p=0.8, max_tokens=256)
    check("memory_settings", record(env, [r], [chat_of(r)]))


def test_compare_answers_the_same_question_again(env):
    r = env["ask"]("What does the invoice say about the amount?", workspace="letters")
    cid = chat_of(r)
    r2 = env["ask"]("What does the invoice say about the amount?", workspace="letters", chat_id=cid, compare=True)
    check("compare", record(env, [r, r2], [cid]))


def test_fifth_message_suggests_memories(env):
    r = env["ask"]("Hello, how are you?")
    cid = chat_of(r)
    rs = [r] + [env["ask"](q, chat_id=cid) for q in ("Tell me a joke.", "Hello again, how are you?")]
    check("memory_suggestion", record(env, rs, [cid]))


def test_model_error(env):
    env["model"].fail = RuntimeError("connection refused")
    r = env["ask"]("Hello, how are you?", expect=502)
    r2 = env["ask"]("Hello, how are you?", stream=True)
    check("model_error", record(env, [r, r2], [chat_of(r2)]))


def test_unknown_workspace_and_chat(env):
    r = env["ask"]("Hello", expect=404, workspace="empty", chat_id=987654321)
    assert r.json() == {"detail": "Chat not found"}
    env["ids"]["missing"] = 987654321
    r = env["ask"]("Hello", expect=404, workspace="missing")
    assert r.json() == {"detail": "Workspace not found"}
    r = env["ask"]("Hello", expect=400, compare=True)
    assert r.json() == {"detail": "A comparison needs the chat of the first answer"}
