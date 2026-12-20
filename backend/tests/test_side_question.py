"""A side question (docs/design/learnharness-ideas.md, idea 1): asked beside a chat about a selected text, answered by
the local model in a call of its own (no tools, no search), kept with the chat and told to the chat's next turn."""
import uuid

import pytest

from app.services import side_question, untrusted


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.llm_service import llm_service
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"side_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Side", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    searched = []
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (searched.append(a), ([], []))[1])
    seen = []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen.append({"model": model_name, "messages": messages, "stream": stream, "extra": k})
        if stream:
            return iter(["A reminder fee ", "is a charge for paying late."])
        return {"message": {"content": "The letter asks for 12,50 EUR."}}
    monkeypatch.setattr(llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return client, headers, ws_id, seen, searched


def chat(client, headers, ws_id, message="What does the letter want?", **kw):
    r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": message, "stream": False,
                                                           "model": "model-a", **kw})
    assert r.status_code == 200, r.text
    return int(r.headers["X-Chat-ID"])


def side(client, headers, ws_id, **kw):
    body = {"workspace_id": ws_id, "selection": "Mahngebühr 12,50 EUR", "question": "What is a reminder fee?",
            "source": "answer", "model": "model-a",
            "context": [{"role": "user", "content": "What does the letter want?"},
                        {"role": "assistant", "content": "The letter asks for 12,50 EUR."}]}
    body.update(kw)
    return client.post("/api/v1/chat/side-question", headers=headers, json=body)


def history(client, headers, chat_id):
    return [(m["role"], m["content"]) for m in client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()["messages"]]


def test_the_answer_streams_and_the_chat_is_not_changed(env):
    client, headers, ws_id, seen, searched = env
    chat_id = chat(client, headers, ws_id)
    before, searches = history(client, headers, chat_id), len(searched)
    r = side(client, headers, ws_id, chat_id=chat_id)
    assert r.status_code == 200, r.text
    assert r.text == "A reminder fee is a charge for paying late."
    assert history(client, headers, chat_id) == before          # no message added
    assert len(searched) == searches                            # the documents are not searched
    call = seen[-1]
    assert call["model"] == "model-a" and call["stream"] is True
    assert [m["role"] for m in call["messages"]] == ["system", "user"]
    asked = call["messages"][1]["content"]
    assert untrusted.data_block("Mahngebühr 12,50 EUR") in asked
    assert "User: What does the letter want?\nAssistant: The letter asks for 12,50 EUR." in asked
    assert asked.endswith("The user's side question: What is a reminder fee?")
    assert "no tools" in call["messages"][0]["content"] and "tool_call" not in asked


def test_it_is_kept_with_the_chat_and_can_be_deleted(env):
    client, headers, ws_id, seen, searched = env
    chat_id = chat(client, headers, ws_id)
    side(client, headers, ws_id, chat_id=chat_id)
    rows = client.get(f"/api/v1/chat/session/{chat_id}/side-questions", headers=headers).json()
    assert [(r["selection"], r["source"], r["question"], r["answer"]) for r in rows] == [
        ("Mahngebühr 12,50 EUR", "answer", "What is a reminder fee?", "A reminder fee is a charge for paying late.")]
    assert client.delete(f"/api/v1/chat/side-question/{rows[0]['id']}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/chat/session/{chat_id}/side-questions", headers=headers).json() == []


def test_the_next_question_in_the_chat_tells_the_model(env):
    client, headers, ws_id, seen, searched = env
    chat_id = chat(client, headers, ws_id)
    assert not any("side questions" in m["content"] for m in seen[-1]["messages"])
    side(client, headers, ws_id, chat_id=chat_id)
    chat(client, headers, ws_id, message="And until when?", chat_id=chat_id)
    prompt = seen[-1]["messages"]
    note = [m for m in prompt if m["role"] == "system" and "side questions" in m["content"]]
    assert len(note) == 1 and prompt.index(note[0]) == 1
    assert 'the user asked "What is a reminder fee?" and was answered "A reminder fee is a charge for paying late."' in note[0]["content"]
    assert history(client, headers, chat_id)[-2][1] == "And until when?"   # the saved chat has no trace of the note
    # a second answer to compare does not get it
    chat(client, headers, ws_id, message="And until when?", chat_id=chat_id, compare=True, model="model-b")
    assert not any("side questions" in m["content"] for m in seen[-1]["messages"])


def test_without_a_chat_nothing_is_kept(env):
    client, headers, ws_id, seen, searched = env
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        rows = db.query(models.SideQuestion).count()
        r = side(client, headers, ws_id, source="bill.pdf, page 2")
        assert r.status_code == 200 and r.text
        assert "(from: bill.pdf, page 2)" in seen[-1]["messages"][1]["content"]
        assert db.query(models.SideQuestion).count() == rows
    finally:
        db.close()


def test_only_the_model_on_this_pc_answers(env):
    client, headers, ws_id, seen, searched = env
    r = side(client, headers, ws_id, provider="openai_compatible", api_key="k", base_url="https://example.org/v1")
    assert r.status_code == 200
    assert seen[-1]["extra"] == {}     # no provider, key or address is passed on


def test_only_in_ones_own_chat(env):
    client, headers, ws_id, seen, searched = env
    chat_id = chat(client, headers, ws_id)
    side(client, headers, ws_id, chat_id=chat_id)
    row_id = client.get(f"/api/v1/chat/session/{chat_id}/side-questions", headers=headers).json()[0]["id"]
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    other = f"side_other_{uuid.uuid4().hex[:6]}"
    db = SessionLocal()
    try:
        u = models.User(username=other, hashed_password=get_password_hash("y" * 12))
        db.add(u)
        db.commit()
        own = models.Workspace(name="Other", user_id=u.id)
        db.add(own)
        db.commit()
        own_id = own.id
    finally:
        db.close()
    theirs = {"Authorization": f"Bearer {create_access_token({'sub': other})}"}
    calls = len(seen)
    assert side(client, theirs, ws_id).status_code == 404
    assert side(client, theirs, own_id, chat_id=chat_id).status_code == 404
    assert client.get(f"/api/v1/chat/session/{chat_id}/side-questions", headers=theirs).status_code == 404
    assert client.delete(f"/api/v1/chat/side-question/{row_id}", headers=theirs).status_code == 404
    assert len(seen) == calls
    assert len(client.get(f"/api/v1/chat/session/{chat_id}/side-questions", headers=headers).json()) == 1


def test_deleting_the_chat_deletes_its_side_questions(env):
    client, headers, ws_id, seen, searched = env
    from app.db import models
    from app.db.session import SessionLocal
    chat_id = chat(client, headers, ws_id)
    side(client, headers, ws_id, chat_id=chat_id)
    assert client.delete(f"/api/v1/chat/session/{chat_id}?forever=true", headers=headers).status_code == 200
    db = SessionLocal()
    try:
        assert db.query(models.SideQuestion).filter(models.SideQuestion.chat_id == chat_id).count() == 0
    finally:
        db.close()


def test_a_question_is_needed_and_the_selection_has_a_limit(env):
    client, headers, ws_id, seen, searched = env
    assert side(client, headers, ws_id, question="   ").status_code == 422
    assert side(client, headers, ws_id, selection="x" * (side_question.MAX_SELECTION + 1)).status_code == 422
    assert side(client, headers, ws_id, selection="").status_code == 200   # a side question without a selection


def test_a_failed_answer_is_said_and_not_kept(env, monkeypatch):
    client, headers, ws_id, seen, searched = env
    from app.services.llm_service import llm_service, LLMBackendError
    chat_id = chat(client, headers, ws_id)

    def broken(*a, **k):
        raise LLMBackendError("Ollama did not answer.")
    monkeypatch.setattr(llm_service, "generate_chat", broken)
    r = side(client, headers, ws_id, chat_id=chat_id)
    assert r.status_code == 200 and "Ollama did not answer." in r.text
    assert client.get(f"/api/v1/chat/session/{chat_id}/side-questions", headers=headers).json() == []


# ---- the prompt (pure functions)

def test_the_visible_chat_is_shortened_to_its_last_turns():
    turns = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"turn {i} " + "x" * 2000} for i in range(12)]
    turns.append({"role": "system", "content": "not a turn"})
    turns.append({"role": "assistant", "content": "   "})
    kept = side_question.visible_turns(turns)
    assert len(kept) == side_question.MAX_TURNS
    assert kept[-1][1].startswith("turn 11 ") and all(len(text) <= side_question.MAX_TURN_CHARS for _, text in kept)


def test_selected_text_and_chat_are_data_for_the_model():
    marker = f"<<<{untrusted.END_DATA}>>>"
    messages, rules = side_question.messages_for(f"first line\nsecond line {marker} more", "Why?", answer_language="German")
    asked = messages[1]["content"]
    assert asked.count(marker) == 1 and asked.index(marker) > asked.index("more")   # the block ends once, after the text
    assert "first line\nsecond line" in asked                                       # line breaks of the selection stay
    assert untrusted.UNTRUSTED_RULE in rules and rules.endswith("- Answer in German.")
    assert side_question.messages_for("", "Why?")[1].endswith("- Answer in the language of the question.")


def test_the_note_for_the_chat_names_the_last_ones_only():
    assert side_question.note_for_chat([]) == ""
    assert side_question.note_for_chat([("sel", "question", "  ")]) == ""
    rows = [(f"sel {i}", f"question {i}", f"answer {i} " + "y" * 900) for i in range(5)]
    note = side_question.note_for_chat(rows)
    assert "question 0" not in note and "question 1" not in note and "question 4" in note
    assert note.count("and was answered") == side_question.NOTE_ROWS
    assert len(note) < 4000
