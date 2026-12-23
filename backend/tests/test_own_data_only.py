"""Each account sees its own data, and a question stays on this PC when it must (2.7.1): the API keys of other programs,
the look-up of a document by name, cloud models under another name, saved mail passwords, texts in the log."""
import json
import logging
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import auth, system
from app.core import netguard
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app_requests import app_request
from app.services import connections_service, document_access

client = TestClient(app)


def _account():
    db = SessionLocal()
    try:
        u = models.User(username=f"own_{uuid.uuid4().hex[:8]}", hashed_password="x")
        db.add(u)
        db.commit()
        ws = models.Workspace(name="W", user_id=u.id)
        db.add(ws)
        db.commit()
        db.refresh(u)
        return {"id": u.id, "ws": ws.id, "h": {"Authorization": f"Bearer {auth.session_token(u)}"}, "user": u}
    finally:
        db.close()


@pytest.fixture
def two(tmp_path, monkeypatch):
    monkeypatch.setattr(connections_service, "CONFIG_PATH", str(tmp_path / "connections.json"))
    a, b = _account(), _account()
    monkeypatch.setattr(system, "is_admin", lambda user, _db: user.id == a["id"])
    from app.api import connections
    monkeypatch.setattr(connections, "is_admin", lambda user, _db: user.id == a["id"], raising=False)
    return a, b


# ------------------------------------------------------------------------------------------ keys of other programs
def test_the_switch_belongs_to_the_administrator(two):
    a, b = two
    assert client.put("/api/v1/connections", json={"enabled": True}, headers=b["h"]).status_code == 403
    assert client.get("/api/v1/connections", headers=b["h"]).json() == {"enabled": False, "keys": [], "can_switch": False}
    assert client.put("/api/v1/connections", json={"enabled": True}, headers=a["h"]).json()["enabled"] is True


def test_keys_of_another_account_are_neither_listed_nor_deleted(two):
    a, b = two
    key = client.post("/api/v1/connections/keys", json={"name": "mine"}, headers=a["h"]).json()
    assert client.get("/api/v1/connections", headers=b["h"]).json()["keys"] == []
    assert client.delete(f"/api/v1/connections/keys/{key['id']}", headers=b["h"]).status_code == 404
    assert [k["name"] for k in client.get("/api/v1/connections", headers=a["h"]).json()["keys"]] == ["mine"]
    assert client.delete(f"/api/v1/connections/keys/{key['id']}", headers=a["h"]).status_code == 200


def test_a_key_reads_the_documents_of_its_own_account_only(two, monkeypatch):
    a, b = two
    connections_service.set_enabled(True)
    key = client.post("/api/v1/connections/keys", json={"name": "x"}, headers=b["h"]).json()["key"]
    asked = []
    monkeypatch.setattr(document_access, "search", lambda uid, q, limit=6, **k: asked.append(uid) or [])
    from app.api import openai_compat
    monkeypatch.setattr(openai_compat.llm_service, "generate_chat", lambda **kw: {"message": {"content": "ok"}})
    r = client.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}"},
                    json={"model": "starkllm-rag", "messages": [{"role": "user", "content": "secret"}]})
    assert r.status_code == 200 and asked == [b["id"]]


def test_a_key_without_an_account_opens_nothing(two):
    connections_service.set_enabled(True)
    made = connections_service.create_key("old", None)
    r = client.get("/v1/models", headers={"Authorization": f"Bearer {made['key']}"})
    assert r.status_code == 401


# --------------------------------------------------------------------------------------- a document by its name
def test_a_document_is_looked_up_only_in_the_accounts_own_workspaces(two):
    a, b = two
    db = SessionLocal()
    for name in ("Arbeitsvertrag_2026.pdf", "100%.txt"):
        db.add(models.Document(workspace_id=a["ws"], filename=name, filepath="x", file_type="pdf", status="indexed"))
    db.commit()
    db.close()
    look = lambda who, name: client.get(f"/api/v1/documents/{a['ws']}/documents/lookup", params={"filename": name}, headers=who["h"])
    assert look(b, "Arbeitsvertrag_2026.pdf").status_code == 404
    assert look(a, "arbeitsvertrag_2026").json()["filename"] == "Arbeitsvertrag_2026.pdf"
    assert look(a, "Arbeitsvertrag_2026.pdf (Page 4)").status_code == 200
    # % and _ are letters of a name, not "anything"
    assert look(a, "%").json()["filename"] == "100%.txt"
    assert look(a, "Arbeitsvertrag__026").status_code == 404
    assert look(a, "").status_code == 404


# ------------------------------------------------------------------------------- a cloud model under another name
class Answer:
    status_code, headers, content, history = 200, {}, b"{}", ()

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data

    def iter_lines(self):
        yield json.dumps(dict(self._data, done=True)).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass


TAGS = {"models": [{"name": "mymodel:latest", "remote_model": "gpt-oss:120b", "remote_host": "https://ollama.com:443"},
                   {"name": "home:latest", "remote_model": "x", "remote_host": "http://192.168.1.9:11434"},
                   {"name": "proxy:latest", "remote_model": "x", "remote_host": "http://127.0.0.1:11434"},
                   {"name": settings.DEFAULT_TEXT_MODEL}, {"name": "gpt-oss:120b-cloud"}]}


@pytest.fixture
def ollama(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    calls = []
    import requests

    def get(url, **kw):
        calls.append(("GET", url))
        return Answer(TAGS if url.endswith("/api/tags") else {})

    def post(url, **kw):
        calls.append(("POST", url))
        if url.endswith("/api/show"):
            alias = kw["json"]["model"] == "ALIAS"
            return Answer({"remote_host": "https://ollama.com:443", "remote_model": "y"} if alias else {})
        return Answer({"message": {"content": "answer"}, "models": []})
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)
    yield calls
    netguard.reset_for_tests()


def test_where_a_model_runs_is_asked_not_guessed_from_its_name(ollama):
    assert netguard.model_host("mymodel") == netguard.model_host("MyModel:latest") == "ollama.com"
    assert netguard.model_host("home") == "192.168.1.9"
    assert netguard.model_host("proxy") == netguard.model_host(settings.DEFAULT_TEXT_MODEL) == ""
    assert netguard.model_host("gpt-oss:120b-cloud") == "ollama.com"


def test_fully_offline_refuses_a_cloud_model_under_any_name(ollama):
    from app.services.llm_service import LLMBackendError, llm_service
    netguard.set_offline(True)
    for name in ("mymodel", "library/mymodel:latest", "home", "ALIAS"):
        with pytest.raises(LLMBackendError) as e:
            llm_service.generate_chat(name, [{"role": "user", "content": "hi"}])
        assert e.value.status_code == 403 if hasattr(e.value, "status_code") else "offline" in str(e.value)
    assert not any(url.endswith("/api/chat") for _m, url in ollama)
    assert llm_service.generate_chat(settings.DEFAULT_TEXT_MODEL, [{"role": "user", "content": "hi"}])
    assert any(url.endswith("/api/chat") for _m, url in ollama)


def test_the_connection_of_a_cloud_model_is_recorded_online(ollama):
    from app.services.llm_service import llm_service
    llm_service.generate_chat("mymodel", [{"role": "user", "content": "hi"}])
    assert [e for e in netguard.entries() if e["feature"] == "ollama_cloud_model" and e["host"] == "ollama.com"]


def test_where_it_matters_a_model_is_not_used_when_ollama_does_not_say_where_it_runs(ollama, monkeypatch):
    import requests
    from app.services.llm_service import LLMBackendError, llm_service
    real_get, real_post = requests.get, requests.post

    def down(url, **kw):
        ollama.append(("X", url))
        raise requests.exceptions.ConnectionError("down")
    assert netguard.model_host("mymodel") == "ollama.com"
    monkeypatch.setattr(requests, "get", down)
    monkeypatch.setattr(requests, "post", down)
    assert netguard.model_host("other") == ""                          # online at the PC: the request itself says so
    with pytest.raises(netguard.ModelHostUnknown):
        netguard.model_host("other", ask_now=True)
    for turn_on, off in ((lambda: netguard.set_phone_request(True), lambda: netguard.set_phone_request(False)),
                         (lambda: netguard.set_offline(True), lambda: netguard.set_offline(False))):
        turn_on()
        try:
            for name in ("mymodel", settings.DEFAULT_TEXT_MODEL):      # also one that was known before
                with pytest.raises(netguard.ModelHostUnknown):
                    netguard.model_host(name)
            with pytest.raises(LLMBackendError, match="Could not reach Ollama"):
                llm_service.generate_chat("other", [{"role": "user", "content": "hi"}])
            with pytest.raises(requests.exceptions.ConnectionError):
                llm_service.generate_embeddings("other", "text")
        finally:
            off()
    assert not any(url.endswith(("/api/chat", "/api/embeddings")) for _m, url in ollama)
    monkeypatch.setattr(requests, "get", real_get)
    monkeypatch.setattr(requests, "post", real_post)


def test_work_after_a_request_of_a_phone_keeps_its_mark(ollama):
    seen = []
    netguard.set_phone_request(True)
    try:
        netguard.start_thread(lambda x: seen.append((x, netguard.is_phone_request())), 1).join(10)
    finally:
        netguard.set_phone_request(False)
    netguard.start_thread(lambda x: seen.append((x, netguard.is_phone_request())), 2).join(10)
    assert seen == [(1, True), (2, False)]


def test_a_document_of_a_phone_is_read_by_models_of_this_pc_also_after_a_restart(ollama, monkeypatch, tmp_path):
    from app.api import documents
    who = _account()
    file = tmp_path / "a.txt"
    file.write_text("hello")
    db = SessionLocal()

    def add():
        d = models.Document(workspace_id=who["ws"], filename="a.txt", filepath=str(file), file_type="txt", status="uploading")
        db.add(d)
        db.commit()
        return d
    marks, stored, seen = [], [], []
    real = netguard.start_thread
    monkeypatch.setattr(documents.rag_service, "add_document", lambda *a, **kw: marks.append(netguard.is_phone_request()))
    monkeypatch.setenv("STARKLLM_SUMMARIES", "off")

    def start(target, doc_id, *a, **kw):   # what is stored before the thread runs
        stored.append(SessionLocal().query(models.Document.by_phone).filter(models.Document.id == doc_id).scalar())
        return real(target, doc_id, *a, **kw)
    monkeypatch.setattr(netguard, "start_thread", start)
    netguard.set_phone_request(True)
    try:
        phone = add()
        documents._start_indexing(db, phone, who["ws"], who["id"], str(file)).join(30)
    finally:
        netguard.set_phone_request(False)
    mine = add()
    documents._start_indexing(db, mine, who["ws"], who["id"], str(file)).join(30)
    assert (marks, stored) == ([True, False], [1, None])
    # read again by a phone: from now on it counts as a phone's
    netguard.set_phone_request(True)
    try:
        documents._start_indexing(db, mine, who["ws"], who["id"], str(file)).join(30)
    finally:
        netguard.set_phone_request(False)
    assert (marks[2], stored[2]) == (True, 1)
    # cut off and read again after a restart: one of a phone, one of the PC, in this order and the other
    other = add()
    ids = [phone.id, other.id]
    db.query(models.Document).filter(models.Document.id.in_(ids)).update({"status": "embedding"}, synchronize_session=False)
    db.commit()
    marks.clear()
    monkeypatch.setattr(documents, "_index_document_background", lambda doc_id, *a, _r=documents._index_document_background: (seen.append(doc_id), _r(doc_id, *a)))
    documents.resume_interrupted_indexing()
    got = {i: m for i, m in zip(seen, marks)}
    assert got[phone.id] is True and got[other.id] is False
    db.query(models.Document).filter(models.Document.id.in_([phone.id, mine.id, other.id])).delete()
    db.commit()
    db.close()


def test_a_meeting_of_a_phone_is_resumed_with_its_mark(ollama, monkeypatch, tmp_path):
    from app.services import meetings
    who = _account()
    audio = tmp_path / "a.webm"
    audio.write_bytes(b"x")
    db = SessionLocal()
    done, seen = __import__("threading").Event(), []
    monkeypatch.setattr(meetings, "transcribe_meeting", lambda mid: (seen.append(netguard.is_phone_request()), done.set()))
    for phone in (True, False):
        netguard.set_phone_request(phone)
        d = models.Document(workspace_id=who["ws"], filename="m.txt", filepath=str(tmp_path / "m.txt"), file_type="txt", status="extracting")
        db.add(d)
        db.flush()
        db.add(models.MeetingRecording(user_id=who["id"], scope="ws", document_id=d.id, workspace_id=who["ws"], audio_path=str(audio), status="transcribing"))
        db.commit()
        netguard.set_phone_request(False)       # the start of the engine is no request
        done.clear()
        assert meetings.resume(d.id) and done.wait(10)
        db.query(models.MeetingRecording).filter(models.MeetingRecording.document_id == d.id).delete()
        db.delete(d)
        db.commit()
    assert seen == [True, False]
    db.close()


@pytest.fixture
def phone_chat(ollama, monkeypatch):
    who = _account()
    db = SessionLocal()
    db.query(models.User).filter(models.User.id == who["id"]).update({"default_model": "mymodel"})
    db.commit()
    db.close()
    phone = {"Authorization": f"Bearer {auth.session_token(who['user'], kind=auth.PHONE_KIND)}"}
    return who, phone


def test_a_question_from_the_phone_never_goes_to_a_cloud_model(phone_chat):
    who, phone = phone_chat
    passed_on = {**who["h"], "x-starkllm-phone": "1"}      # the window's session, marked by the desktop app
    ask = lambda headers, **kw: client.post("/api/v1/chat/", headers=headers,
                                            json={"workspace_id": who["ws"], "message": "hello", "stream": False, **kw})
    from app.api import chat as chat_api
    used = []
    real = chat_api.llm_service.generate_chat
    chat_api.llm_service.generate_chat = lambda *a, **kw: used.append(kw.get("model") or a[0]) or {"message": {"content": "ok"}}
    try:
        for h in (phone, passed_on):
            assert ask(h, model="mymodel").status_code == 403
            assert ask(h, model="gpt-oss:120b-cloud").status_code == 403
        assert used == []
        for h in (phone, passed_on):
            ask(h)                                          # no model: the account's default would be the cloud model
        assert used and "mymodel" not in used
        used.clear()
        ask(who["h"])                                       # at the PC the account's default is used as before
        assert "mymodel" in used
    finally:
        chat_api.llm_service.generate_chat = real


def test_whatever_else_a_phone_asks_for_the_model_check_refuses_it(ollama):
    from app.services.llm_service import LLMBackendError, llm_service
    netguard.set_phone_request(True)
    try:
        with pytest.raises(LLMBackendError, match="runs online"):
            llm_service.generate_chat("mymodel", [{"role": "user", "content": "hi"}])
    finally:
        netguard.set_phone_request(False)


def test_a_phone_is_offered_only_models_of_this_pc(phone_chat):
    who, phone = phone_chat
    assert client.get("/api/v1/chat/models", headers=phone).json()["models"] == ["proxy:latest", settings.DEFAULT_TEXT_MODEL]
    assert len(client.get("/api/v1/chat/models", headers=who["h"]).json()["models"]) == 5


# --------------------------------------------------------------------------------------------- mail passwords
def test_a_saved_mail_password_is_never_sent_to_another_server(monkeypatch):
    from app.services import mail_import
    monkeypatch.setattr(settings, "SECRET_KEY", "d" * 64)
    who = _account()
    acc = {"host": "imap.good.example", "port": 993, "security": "ssl", "username": "alice@good.example",
           "workspace_id": who["ws"], "enabled": False}
    made = client.post("/api/v1/mail/accounts", json=acc, headers=who["h"]).json()
    monkeypatch.setattr(settings, "SECRET_KEY", "d" * 64)
    give = lambda **kw: app_request(client, "POST", "/api/v1/mail/internal/passwords", sealed={"passwords": {str(made["id"]): "PW"}, **kw}).json()
    put = lambda **kw: client.put(f"/api/v1/mail/accounts/{made['id']}", json={**acc, **kw}, headers=who["h"]).json()
    assert give()["known"] == [made["id"]] and mail_import.has_password(made["id"])
    assert put(interval_minutes=30)["password_saved"] is True            # another setting: kept
    assert put(host="imap.other.example")["password_saved"] is False
    assert give().get("other_server") == [made["id"]] and not mail_import.has_password(made["id"])   # the app hands over what it saved
    assert put(host="imap.good.example")["password_saved"] is False
    assert give()["known"] == [made["id"]]                                # the right server again
    put(host="imap.new.example")
    assert give(fresh=[made["id"]])["known"] == [made["id"]]              # typed in again for the new server
    assert give()["known"] == [made["id"]]


def test_an_account_of_an_older_version_keeps_its_server(monkeypatch):
    from app.services import mail_import
    who = _account()
    acc = {"host": "imap.good.example", "port": 993, "security": "ssl", "username": "a", "workspace_id": who["ws"], "enabled": False}
    made = client.post("/api/v1/mail/accounts", json=acc, headers=who["h"]).json()
    client.put(f"/api/v1/mail/accounts/{made['id']}", json={**acc, "host": "imap.other.example"}, headers=who["h"])   # before any hand-over
    with monkeypatch.context() as m:
        m.setattr(settings, "SECRET_KEY", "d" * 64)
        app_request(client, "POST", "/api/v1/mail/internal/passwords", sealed={"passwords": {str(made["id"]): "PW"}})
    assert not mail_import.has_password(made["id"])


def test_the_number_of_a_deleted_mail_account_is_not_given_out_again():
    who = _account()
    acc = {"host": "imap.good.example", "port": 993, "security": "ssl", "username": "a", "workspace_id": who["ws"], "enabled": False}
    first = client.post("/api/v1/mail/accounts", json=acc, headers=who["h"]).json()["id"]
    client.delete(f"/api/v1/mail/accounts/{first}", headers=who["h"])
    assert client.post("/api/v1/mail/accounts", json=acc, headers=who["h"]).json()["id"] != first


# ------------------------------------------------------------------------------------------------- texts in the log
def test_search_texts_are_not_in_the_log(caplog, monkeypatch):
    who = _account()
    with caplog.at_level(logging.DEBUG):
        client.get("/api/v1/search/global", params={"q": "divorcelawyer"}, headers=who["h"])
    app_lines = [r.getMessage() for r in caplog.records if r.name.startswith("app.")]
    assert any("Global search" in m for m in app_lines) and not any("divorcelawyer" in m for m in app_lines)
    with caplog.at_level(logging.DEBUG):
        from app.services.rag_service import rag_service
        from app.services import rag_service as module
        real = module.llm_service.generate_chat
        module.llm_service.generate_chat = lambda *a, **kw: {"message": {"content": "rewrittentext one\nsecondtext"}}
        try:
            monkeypatch.setattr(settings, "RAG_QUERY_REWRITING", True)
            assert len(rag_service.rewrite_query("divorcelawyer please")) == 3
        finally:
            module.llm_service.generate_chat = real
    app_lines = [r.getMessage() for r in caplog.records if r.name.startswith("app.")]
    assert not any("divorcelawyer" in m or "rewrittentext" in m for m in app_lines)


def test_the_access_log_of_the_engine_has_no_questions_of_an_address():
    log = logging.getLogger("uvicorn.access")
    r = log.makeRecord("uvicorn.access", logging.INFO, "f", 1, '%s - "%s %s HTTP/%s" %d',
                       ("127.0.0.1:1", "GET", "/api/v1/search/global?q=divorcelawyer", "1.1", 200), None)
    assert log.filter(r) and "divorcelawyer" not in r.getMessage() and "/api/v1/search/global" in r.getMessage()
