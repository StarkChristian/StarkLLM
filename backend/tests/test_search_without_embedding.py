"""The question cannot be embedded (Ollama busy, not there, an error): the search by words still answers, and the answer
never claims that the documents do not contain it. Uses a real HTTP server that does not answer in time."""
import http.server
import logging
import threading
import time
import uuid

import pytest

from app.services import llm_service as ls
from app.services import rag_service as rs
from app.services.rag_service import rag_service

LETTER = "Stadtwerke Birkenfelde. Nachzahlung 187,42 Euro bis zum 27.11.2026."


@pytest.fixture
def ollama(monkeypatch):
    """an Ollama that hangs, or answers with status 500; counts the requests"""
    state = {"mode": "hang", "calls": 0}
    release = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            state["calls"] += 1
            if state["mode"] == "hang":
                release.wait(5)
                return
            self.send_response(500)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(ls.llm_service, "base_url", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(rs, "QUERY_EMBED_TIMEOUT", (1, 0.5))
    yield state
    release.set()
    server.shutdown()
    server.server_close()


@pytest.fixture
def workspace():
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 7
    cols = [rag_service.get_or_create_collection(ws_id, user_id), rag_service.get_or_create_kb_collection(user_id)]
    cols[0].add(ids=["a_p0_c0", "b_p0_c0"], documents=[LETTER, "Die Bücherhalle bittet um Rückgabe."],
                metadatas=[{"source": "/data/a.pdf", "file_name": "a.pdf"}, {"source": "/data/b.pdf", "file_name": "b.pdf"}],
                embeddings=[[1.0, 0.0], [0.0, 1.0]])
    cols[1].add(ids=["k"], documents=["Stadtwerke im Wissen"], metadatas=[{"source": "/kb/k.pdf"}], embeddings=[[1.0, 0.0]])
    yield ws_id, user_id
    for c in cols:
        rag_service.chroma_client.delete_collection(c.name)


@pytest.mark.parametrize("mode", ["hang", "error"])
@pytest.mark.parametrize("hybrid", [True, False])
def test_the_words_still_find_the_letter(ollama, workspace, caplog, mode, hybrid):
    ollama["mode"] = mode
    ws_id, user_id = workspace
    status = {}
    with caplog.at_level(logging.WARNING):
        ws, kb = rag_service.query_merged(ws_id, user_id, "Wie hoch ist die Nachzahlung der Stadtwerke?", use_kb=True,
                                          use_hybrid_search=hybrid, use_query_rewriting=False, translate_model="", status=status)
    assert [r["metadata"]["file_name"] for r in ws][:1] == ["a.pdf"] and [r["id"] for r in kb] == ["k"]
    assert status.get("embedding_failed") and not status.get("search_failed")
    assert "could not be embedded" in caplog.text
    assert ollama["calls"] == 1  # the second collection does not wait for Ollama again


def test_an_ollama_that_is_not_there(monkeypatch, workspace):
    monkeypatch.setattr(ls.llm_service, "base_url", "http://127.0.0.1:9")
    ws_id, user_id = workspace
    start = time.time()
    ws, _ = rag_service.query_merged(ws_id, user_id, "Nachzahlung Stadtwerke", use_kb=False, use_query_rewriting=False,
                                     translate_model="")
    assert ws and ws[0]["metadata"]["file_name"] == "a.pdf" and time.time() - start < 15


def test_a_working_search_reports_nothing(monkeypatch, workspace):
    monkeypatch.setattr(ls.llm_service, "generate_embeddings", lambda *a, **k: [1.0, 0.0])
    ws_id, user_id = workspace
    status = {}
    ws, _ = rag_service.query_merged(ws_id, user_id, "Nachzahlung", use_kb=False, use_query_rewriting=False,
                                     translate_model="", status=status)
    assert ws and status == {}


@pytest.mark.parametrize("fails", [True, False])
def test_the_prompt_says_that_the_search_was_limited(monkeypatch, fails):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    name = f"busy_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="t", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.add(models.Document(workspace_id=ws_id, filename="a.pdf", filepath="/data/a.pdf", file_type="pdf",
                           status=models.DocStatus.INDEXED))
    db.commit()
    db.close()
    prompts = []

    def query_merged(*a, status=None, **k):
        if fails:
            status["embedding_failed"] = True
        return [], []
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", query_merged)
    monkeypatch.setattr(chat_module.llm_service, "generate_chat",
                        lambda m, messages, *a, **k: prompts.append(messages) or {"message": {"content": "ok"}})
    r = TestClient(app).post("/api/v1/chat/", headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"},
                             json={"workspace_id": ws_id, "message": "What is in the file about the electricity?",
                                   "stream": False, "model": "m", "language": "en"})
    assert r.status_code == 200, r.text
    assert ("search in the documents did not work fully" in prompts[-1][-1]["content"]) is fails


def test_a_named_file_still_comes_first(monkeypatch, workspace):
    monkeypatch.setattr(ls.llm_service, "base_url", "http://127.0.0.1:9")
    ws_id, user_id = workspace
    monkeypatch.setattr(rag_service, "ranker", None)
    ws, _ = rag_service.query_merged(ws_id, user_id, "Nachzahlung Stadtwerke in b-Brief?", use_kb=False, translate_model="",
                                     use_query_rewriting=False, named_sources=["/data/b.pdf"])
    assert ws[0]["metadata"]["file_name"] == "b.pdf"
