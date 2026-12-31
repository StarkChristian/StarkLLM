"""Web search with the user's own key (docs/search-key.md). Every key and every answer here is made up; nothing is sent."""
import json
import logging
import os
import sys
import urllib.parse
import uuid
from types import SimpleNamespace

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient

from app.api import chat as chat_module
from app.api import search_key
from app.api.auth import get_password_hash, session_token
from app.core import netguard, transfers
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal, engine
from app.main import app
from app.services import search_keys, search_service
from app_requests import app_request
from chat_code import patch_chat

KEY = "made-up-" + uuid.uuid4().hex
URL = "/api/v1/search-key/"
QUESTION = "What does the Riverside library in Oakham cost?"
BRAVE = {"web": {"results": [
    {"title": "Riverside <strong>library</strong> fees", "url": "https://library.example/fees", "description": "The library in Oakham costs 12 &amp; 20 a year."},
    {"title": "An ad", "url": "/clev?x", "description": "Riverside library"}]}}
MOJEEK = {"response": {"status": "OK", "head": {}, "results": [
    {"url": "https://library.example/fees", "title": "Riverside library fees", "desc": "The library in Oakham costs 12 a year.", "score": 1}]}}


class Answer:
    def __init__(self, body, status=200):
        self.status_code, self.history, self.headers = status, [], {}
        self.content = json.dumps(body).encode() if body is not None else b"<html>"

    def json(self):
        return json.loads(self.content)


@pytest.fixture
def env(monkeypatch, tmp_path):
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(settings, "SECRET_KEY", "a" * 64)
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    netguard.reset_for_tests()
    search_keys.forget()
    seen = SimpleNamespace(asked=[], usual=[], prompts=[], answer=Answer(BRAVE))

    def get(url, **kw):
        if urllib.parse.urlsplit(url).hostname not in ("api.search.brave.com", "api.mojeek.com"):
            raise requests.exceptions.ConnectionError("nothing else here")   # the local Ollama
        seen.asked.append((url, kw))
        if isinstance(seen.answer, Exception):
            raise seen.answer
        return seen.answer
    monkeypatch.setattr(requests, "get", get)

    class Usual:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, **kw):
            seen.usual.append(query)
            return [{"title": "Library news", "href": "https://news.example/library", "body": "The Riverside library in Oakham costs 15."}]

    def model(model_name, messages, stream=False, *a, **k):
        seen.prompts.append(repr(messages))
        return iter(["It costs 12 a year."]) if stream else {"message": {"content": "It costs 12 a year."}}
    patch_chat(monkeypatch, "DDGS", Usual)
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    db = SessionLocal()
    users = []
    for n in ("a", "b"):
        u = models.User(username=f"sk_{n}_{uuid.uuid4().hex[:8]}", hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Search", user_id=u.id)
        db.add(ws)
        db.commit()
        users.append(SimpleNamespace(id=u.id, name=u.username, ws=ws.id, headers={"Authorization": f"Bearer {session_token(u)}"}))
    db.close()
    client = TestClient(app)

    def hand(user=users[0], service="brave", key=KEY):
        return app_request(client, "POST", URL + "internal/set", sealed={"user": user.id, "name": user.name, "address": service, "key": key})

    def ask(user=users[0], stream=True, message=QUESTION, **kw):
        r = client.post("/api/v1/chat/", headers=user.headers, json={"workspace_id": user.ws, "message": message, "stream": stream,
                                                                    "language": "en", "model": "m", "use_web_search": True, **kw})
        assert r.status_code == 200, r.text
        chat = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=user.headers).json()
        return r, chat["messages"][-1]["sources"]
    yield SimpleNamespace(client=client, a=users[0], b=users[1], seen=seen, hand=hand, ask=ask)
    search_keys.forget()
    netguard.reset_for_tests()


def header(r, name):
    return json.loads(urllib.parse.unquote(r.headers[name]))


def everything_stored():
    """The rows as they lie in the database: other tests leave encrypted ones behind, which cannot be opened here."""
    with engine.connect() as c:
        return "".join(repr(c.exec_driver_sql(f'SELECT * FROM "{table.name}"').fetchall()) for table in models.Base.metadata.sorted_tables)


def test_only_the_desktop_app_hands_a_key_over_and_nobody_gets_it_back(env):
    plain = {"user": env.a.id, "name": env.a.name, "address": "brave", "key": KEY}
    assert env.client.post(URL + "internal/set", json=plain, headers=env.a.headers).status_code in (403, 422)
    r = env.hand()
    assert r.json() == {"known": True, "taken": True} and KEY not in r.text
    assert {route.path for route in search_key.router.routes} == {"/internal/set", "/internal/forget", "/internal/accounts", "/test"}
    assert env.hand(service="somebody").json()["taken"] is False
    assert search_keys.of(env.a.id) == ("brave", KEY) and search_keys.of(env.b.id) == ("", "")
    netguard.set_phone_request(True)
    try:
        assert search_keys.of(env.a.id) == ("", "")
    finally:
        netguard.set_phone_request(False)
    body = {"accounts": {str(env.a.id): env.a.name, "99999999": "gone"}}
    assert app_request(env.client, "POST", URL + "internal/accounts", body).json() == {"unknown": [99999999]}
    env.client.post("/api/v1/auth/logout", headers=env.a.headers)
    assert search_keys.of(env.a.id) == ("", "")


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("service,answer", [("brave", BRAVE), ("mojeek", MOJEEK)])
def test_the_service_of_the_key_is_asked_first_and_its_pages_are_not_kept(env, caplog, service, answer, stream):
    caplog.set_level(logging.DEBUG)
    env.hand(service=service)
    env.seen.answer = Answer(answer)
    r, saved = env.ask(stream=stream)
    (url, sent), = env.seen.asked
    assert urllib.parse.urlsplit(url).hostname == {"brave": "api.search.brave.com", "mojeek": "api.mojeek.com"}[service]
    assert url.startswith("https://") and sent["params"]["q"] == QUESTION and sent["allow_redirects"] is False
    assert (sent["headers"].get("X-Subscription-Token") or sent["params"].get("api_key")) == KEY
    assert env.a.name not in repr(sent), "only the question and the key"
    assert env.seen.usual == []
    assert "costs 12" in env.seen.prompts[0] and "&amp;" not in env.seen.prompts[0] and "/clev" not in env.seen.prompts[0]
    assert header(r, "X-Web-Sources-Json") == [{"title": "Riverside library fees", "url": "https://library.example/fees"}]
    assert header(r, "X-Web-Service") == {"service": service, "reason": "", "found": 1}
    assert saved["web"] == [] and saved["web_service"] == {"service": service, "reason": "", "found": 1}
    stored = everything_stored()
    assert QUESTION in stored, "the question itself is kept, so a page kept beside it would be seen here"
    assert "library.example" not in stored and "Riverside library fees" not in stored and KEY not in stored
    assert KEY not in caplog.text and "library.example" not in caplog.text
    log = netguard.entries()
    assert [(e["feature"], e["host"]) for e in log if e["zone"] == "internet"] == [("web_search_key", urllib.parse.urlsplit(url).hostname)]
    assert KEY not in json.dumps(log) and "Oakham" not in json.dumps(log)


def brave_error(code, status):
    return Answer({"type": "ErrorResponse", "error": {"code": code, "detail": "x", "status": status}}, status)


@pytest.mark.parametrize("service,answer,reason", [
    ("brave", brave_error("SUBSCRIPTION_TOKEN_INVALID", 422), "key"), ("brave", brave_error("SUBSCRIPTION_NOT_FOUND", 404), "key"),
    ("brave", brave_error("QUOTA_LIMITED", 429), "quota"), ("brave", brave_error("RATE_LIMITED", 429), "busy"),
    ("brave", brave_error("INTERNAL", 500), "failed"), ("brave", Answer(None, 302), "failed"),
    ("brave", requests.exceptions.ConnectTimeout("no"), "unreachable"),
    ("mojeek", Answer({"response": {"status": "ERROR: Daily Limit Reached"}}), "quota"),
    ("mojeek", Answer({"response": {"status": "ERROR: Invalid API key"}}), "key"), ("mojeek", Answer(None, 403), "key"),
    ("mojeek", Answer(["odd"]), "failed"),
])
def test_an_error_is_named_and_the_usual_search_answers(env, service, answer, reason):
    env.hand(service=service)
    env.seen.answer = answer
    r, saved = env.ask()
    assert len(env.seen.asked) == 1 and env.seen.usual
    assert header(r, "X-Web-Service") == saved["web_service"] == {"service": service, "reason": reason, "found": 0}
    assert [w["url"] for w in saved["web"]] == ["https://news.example/library"], "the usual pages are kept as before"


def test_without_a_key_or_for_another_account_nothing_changes(env):
    env.hand()
    r, saved = env.ask(user=env.b)
    assert env.seen.asked == [] and env.seen.usual
    assert "X-Web-Service" not in r.headers and "web_service" not in saved
    env.ask(use_web_search=False)
    assert env.seen.asked == []


def test_a_service_that_finds_nothing_is_not_followed_by_others(env):
    env.hand()
    env.seen.answer = Answer({"web": {"results": []}})
    r, _ = env.ask()
    assert env.seen.usual == [] and header(r, "X-Web-Service")["found"] == 0


@pytest.mark.parametrize("level", ["offline", "confidential"])
def test_offline_and_confidential_refuse(env, level):
    env.hand()
    netguard.set_level(level)
    env.ask()
    assert env.client.post(URL + "test", headers=env.a.headers).json() == {"ok": False, "reason": "offline"}
    with pytest.raises(netguard.OfflineBlocked):
        search_service.search("brave", KEY, "x")
    assert env.seen.asked == [] and env.seen.usual == []


def test_the_test_button(env):
    press = lambda user=env.a: env.client.post(URL + "test", headers=user.headers).json()
    assert press() == {"ok": False, "reason": "none"}
    env.hand()
    assert press() == {"ok": True, "reason": ""}
    assert env.seen.asked[0][1]["params"]["q"] == "test"
    env.seen.answer = brave_error("SUBSCRIPTION_TOKEN_INVALID", 422)
    assert press() == {"ok": False, "reason": "key"}
    assert press(env.b) == {"ok": False, "reason": "none"}
    assert env.client.post(URL + "test").status_code == 401


def test_the_language_goes_along_only_where_the_service_knows_it(env):
    env.seen.answer = Answer(BRAVE)
    for language, want in (("de", "de"), ("zh", "zh-hans"), ("fa", None), (None, None)):
        search_service.search("brave", KEY, "x " * 100, language)
        sent = env.seen.asked[-1][1]["params"]
        assert sent.get("search_lang") == want and len(sent["q"].split()) == 75
    env.seen.answer = Answer(MOJEEK)
    search_service.search("mojeek", KEY, "x", "fa")
    assert env.seen.asked[-1][1]["params"]["lb"] == "FA"


def test_an_error_text_in_the_list_of_connections_names_no_path_and_no_query(env, caplog):
    caplog.set_level(logging.DEBUG)
    env.seen.answer = requests.exceptions.ConnectionError(
        f"HTTPSConnectionPool(host='api.mojeek.com', port=443): Max retries exceeded with url: /search?q=Oakham&api_key={KEY} (Caused by X)")
    with pytest.raises(search_service.SearchError) as e:
        search_service.search("mojeek", KEY, "Oakham", "en")
    assert e.value.reason == "unreachable" and KEY not in repr(e.value) and e.value.__suppress_context__
    entry, = netguard.entries()
    assert "api.mojeek.com" in entry["error"] and "Caused by" in entry["error"]
    assert KEY not in json.dumps(entry) and "Oakham" not in json.dumps(entry)
    assert transfers.without_addresses("404 for url: https://a.example/b?q=c") == "404 for url: https://a.example/..."
    logging.getLogger("urllib3.connectionpool").debug('%s "GET %s"', "https://api.mojeek.com:443", f"/search?api_key={KEY}")
    assert KEY not in caplog.text
