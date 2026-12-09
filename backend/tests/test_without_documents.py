""""Do not use documents" in a question: nothing is searched, no source is shown (services/without_documents.py)."""
import json
import urllib.parse
import uuid

import pytest

from app.services.without_documents import asked_without_documents

YES = [
    "Do not use documents. Write a long story about a ship.",
    "Tell me about the sea, but don't use my documents.",
    "Explain inflation without using any documents",
    "Please don’t use the files for this answer: what is a heat pump?",
    "Answer without looking at my letters. What is a notice period?",
    "Verwende keine Dokumente. Erzähle eine Geschichte.",
    "Bitte verwenden Sie dafür keine Unterlagen: Was ist eine Kündigungsfrist?",
    "Was ist Inflation? Benutzen Sie meine Dokumente nicht.",
    "Erklären Sie das, ohne meine Dokumente zu verwenden.",
    "Antworten Sie bitte ohne Dokumente: Was ist ein Bescheid?",
    "N'utilisez pas les documents. Qu'est-ce que l'inflation ?",
    "Répondez sans utiliser mes documents.",
    "No use los documentos. ¿Qué es la inflación?",
    "Responda sin usar mis documentos, por favor.",
    "Non usare i documenti. Che cos'è l'inflazione?",
    "Risponda senza utilizzare i miei documenti.",
    "Belgeleri kullanma. Enflasyon nedir?",
    "Lütfen belgelerimi kullanmadan yanıtlayın: enflasyon nedir?",
    "\u0627\u0632 \u0627\u0633\u0646\u0627\u062f \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u0646\u06a9\u0646. \u062a\u0648\u0631\u0645 \u0686\u06cc\u0633\u062a\u061f",
    "\u0628\u062f\u0648\u0646 \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u0627\u0632 \u0627\u0633\u0646\u0627\u062f \u0645\u0646 \u067e\u0627\u0633\u062e \u0628\u062f\u0647: \u062a\u0648\u0631\u0645 \u0686\u06cc\u0633\u062a\u061f",
    "\u0627\u0632 \u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc \u0645\u0646 \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u0646\u06a9\u0646\u06cc\u062f. \u06cc\u06a9 \u062f\u0627\u0633\u062a\u0627\u0646 \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f.",
    "\u0644\u0627 \u062a\u0633\u062a\u062e\u062f\u0645 \u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a. \u0645\u0627 \u0647\u0648 \u0627\u0644\u062a\u0636\u062e\u0645\u061f",
    "\u0623\u062c\u0628 \u062f\u0648\u0646 \u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u064a.",
    "不要使用文档。什么是通货膨胀？",
    "请勿参考我的文件，写一个故事。",
    "文書を使わずに答えてください。インフレとは何ですか。",
    "ドキュメントは使用しないで、物語を書いてください。",
]
NO = [
    "What does the contract say about the notice period?",
    "Which letters came without documents?",
    "Do not use the documents from 2024, only the new ones: what do I owe?",
    "Do not use invoice.pdf, what does the other letter ask for?",
    "Why does the letter say that I may not use documents of other people?",
    "How do I use documents in this app?",
    "Welche Unterlagen fehlen noch?",
    "Kam der Brief ohne Unterlagen an?",
    "Verwende keine Dokumente aus 2024: was muss ich zahlen?",
    "Darf ich die Dokumente nicht benutzen?",
    "Quels documents n'ont pas été envoyés ?",
    "¿Qué documentos no están firmados?",
    "Quali documenti non sono firmati?",
    "Hangi belgeler eksik?",
    "\u06a9\u062f\u0627\u0645 \u0627\u0633\u0646\u0627\u062f \u0627\u0645\u0636\u0627 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a\u061f",
    "\u0645\u0627 \u0647\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a \u0627\u0644\u0646\u0627\u0642\u0635\u0629\u061f",
    "哪些文件没有签名？",
    "どの書類が足りませんか。",
    "",
]


@pytest.mark.parametrize("text", YES)
def test_the_user_says_not_to_use_the_documents(text):
    assert asked_without_documents(text)


@pytest.mark.parametrize("text", NO)
def test_a_question_about_documents_stays_one(text):
    assert not asked_without_documents(text)


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"nodoc_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    for i in range(5):
        db.add(models.Document(workspace_id=ws.id, filename=f"letter-{i}.pdf", filepath=f"/x/letter-{i}.pdf", file_type="pdf", status="indexed"))
    db.commit()
    ws_id = ws.id
    db.close()
    seen = {"searched": 0, "prompt": ""}

    def query_merged(*a, **k):
        seen["searched"] += 1
        return ([{"content": f"The sailor keeps watch on the harbour, letter {i}, storm captain island treasure.",
                  "metadata": {"source": f"/x/letter-{i}.pdf", "filename": f"letter-{i}.pdf", "chunk": 0}, "rerank_score": 5.0, "similarity": 0.9,
                  "score": 0.9, "distance": 0.1} for i in range(5)], [])

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen["prompt"] = messages[0]["content"]
        text = "The sailor keeps watch on the harbour. The captain sails to the island in a storm and finds a treasure.\n"
        return iter([text]) if stream else {"message": {"content": text}}
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", query_merged)
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, **extra):
        r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": message, "stream": True, **extra})
        assert r.status_code == 200, r.text
        chat = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=headers).json()
        return r, chat["messages"][-1]["sources"]
    return ask, seen


def test_no_search_no_passage_no_source(env):
    ask, seen = env
    r, saved = ask("Do not use documents. Write a long story about a captain and an island.")
    assert seen["searched"] == 0
    assert "letter 0" not in seen["prompt"]
    assert urllib.parse.unquote(r.headers["X-WS-Sources"]) == "" and r.headers["X-Sources-Mode"] == "none"
    assert not saved.get("ws") and not saved.get("kb") and not saved.get("evidence")
    assert not (saved.get("searched") or {}).get("ws")
    assert json.loads(urllib.parse.unquote(r.headers["X-Doc-Warnings"])) == []


def test_the_same_question_without_the_instruction_is_searched(env):
    ask, seen = env
    ask("Write about the captain and the island in my documents.")
    assert seen["searched"] == 1


def test_the_next_question_uses_the_documents_again(env):
    ask, seen = env
    r, _ = ask("Do not use documents. Write a story about a captain.")
    ask("What do my documents say about the captain?", chat_id=int(r.headers["X-Chat-ID"]))
    assert seen["searched"] == 1
