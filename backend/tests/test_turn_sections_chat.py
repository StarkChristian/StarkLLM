"""Small PC, through the real chat path: what a one-slot prompt cache reads anew per answer in a chat with memory hits
and in one with documents (services/prompt_cache.py, K12). Before, the whole turn part moved next to the question and
was read again every turn: about 900 tokens per turn with memory, 1500 to 2500 with documents."""
import os
import uuid

import pytest

from app.services import context_budget, prompt_units

LONG = [
    "Ich habe einen Brief von meiner Hausverwaltung bekommen. Sie wollen die Miete ab März um 45 Euro erhöhen. Darf das sein?",
    "Wie lange habe ich Zeit, um zu widersprechen, und was muss in dem Schreiben stehen?",
    "Kannst du mir einen kurzen Widerspruch schreiben, höflich und mit dem Datum von heute?",
    "Was passiert, wenn ich die Erhöhung einfach nicht zahle und nichts sage?",
    "Und wenn ich die Erhöhung annehme, ab welchem Monat gilt sie dann genau?",
    "Wie viel zahle ich dann im Jahr mehr, und kann ich das von der Steuer absetzen?",
    "Muss ich den Brief per Einschreiben schicken oder reicht eine E-Mail an die Verwaltung?",
    "Was kostet ein Einschreiben mit Rückschein bei der Post ungefähr?",
    "Fass bitte alles, was wir besprochen haben, in drei kurzen Sätzen zusammen.",
    "Danke dir. Gibt es noch etwas, woran ich denken sollte, bevor ich den Brief abschicke?",
]
ANSWER = ("Eine Mieterhöhung ist nur unter bestimmten Bedingungen erlaubt: Die Vermieterin muss sie schriftlich begründen, "
          "zum Beispiel mit dem Mietspiegel, und die Kappungsgrenze beachten. Sie haben bis zum Ende des zweiten Monats "
          "nach dem Zugang Zeit, um zuzustimmen. Prüfen Sie den Brief genau und fragen Sie bei Unklarheiten nach. ") * 2
PIECES = [f"Mietvertrag Seite {i}: Die Kaltmiete beträgt 850 Euro, die Nebenkosten {100 + i} Euro im Monat. "
          f"Kündigungsfrist drei Monate. Klausel {i}: Schönheitsreparaturen trägt der Mieter. " * 3 for i in range(8)]


@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    name = f"k12_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        plain = models.Workspace(name="Plain", user_id=u.id)
        docs = models.Workspace(name="Docs", user_id=u.id)
        db.add_all([plain, docs])
        db.commit()
        db.add(models.Document(workspace_id=docs.id, filename="vertrag.pdf", filepath=str(tmp_path / "vertrag.pdf"),
                               file_type="pdf", status=models.DocStatus.INDEXED))
        db.commit()
        ids = {"plain": plain.id, "docs": docs.id}
    finally:
        db.close()
    monkeypatch.setattr(chat_module, "_with_neighbours", lambda results, *a, **k: results)
    monkeypatch.setattr(chat_module, "_mark_replaced", lambda results, *a, **k: results)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return client, headers, ids


def _flat(messages):
    return "".join(f"<{m['role']}>{m['content']}" for m in messages)


def _run(env, monkeypatch, kind):
    from app.services.llm_service import llm_service
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    client, headers, ids = env
    monkeypatch.setenv("STARKLLM_SMALL_CPU", "1")
    prompt_units._STATE.clear()
    state = {"i": 0}
    hits = ["- The landlord is Mr Keller.", "- The rent is paid on the 1st.", "- The tax office is in Graz.",
            "- The user has a dog named Bruno."]
    monkeypatch.setattr(memory_service, "retrieve_memory_context",
                        lambda *a, **k: hits[state["i"] % 4] + "\n" + hits[(state["i"] + 1) % 4] if kind == "memory" else "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (
        [{"id": f"c{j}", "content": PIECES[j], "metadata": {"source": "vertrag.pdf", "page": j}, "score": 1.0}
         for j in (state["i"] % 8, (state["i"] + 3) % 8)] if kind == "docs" else [], []))
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None, raising=False)
    prompts = []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        if "You are StarkLLM" in str(messages[0].get("content")):
            prompts.append([dict(m) for m in messages])
        return {"message": {"content": ANSWER}}
    monkeypatch.setattr(llm_service, "generate_chat", model)
    ws = ids["docs" if kind == "docs" else "plain"]
    if kind == "memory":
        assert client.put(f"/api/v1/chat/memory/{ws}/settings", headers=headers, json={"memory": True}).status_code == 200
    chat_id = None
    for i, q in enumerate(LONG):
        state["i"] = i
        body = {"workspace_id": ws, "message": q, "stream": False, "model": "qwen3:4b-instruct"}
        r = client.post("/api/v1/chat/", headers=headers, json=dict(body, **({"chat_id": chat_id} if chat_id else {})))
        assert r.status_code == 200, r.text
        chat_id = int(r.headers["X-Chat-ID"])
    return [context_budget.estimate_tokens(_flat(p)[len(os.path.commonprefix([_flat(a), _flat(p)])):])
            for a, p in zip(prompts, prompts[1:])]


def test_with_memory_hits_only_the_hits_are_read_again(env, monkeypatch):
    anew = _run(env, monkeypatch, "memory")
    assert len(anew) == len(LONG) - 1 and max(anew[2:]) < 600, anew        # before: about 900 from turn 8


def test_with_documents_only_the_passages_are_read_again(env, monkeypatch):
    anew = _run(env, monkeypatch, "docs")
    assert len(anew) == len(LONG) - 1
    # questions 3 to 5 bring no tools: only their passages and a few rule lines go next to the question (measured
    # 973, 506, 675; section by section 1699, 1695, 1864). A question that brings the tools reads them again (about 800
    # tokens), and the turn that leaves the document mode reads the history again once.
    assert max(anew[2:5]) < 1000, anew
    assert sum(anew[1:]) < 13000, anew                                     # section by section: 16598
