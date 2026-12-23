"""The date calculator in the chat (services/date_tool.py), with a fake model: a call of it is worked out by the engine
itself, never shown, and its result is in the context the model answers from; a model that writes no call finds the
same sum in the DATE FACTS of its prompt; other questions are not offered the calculator."""
import uuid

import pytest

CALL = ('```tool_call\n{"name": "date_calculator", "arguments": {"operation": "add_days", "date": "2026-12-18", '
        '"days": 10, "working_days": true}}\n```')
QUESTION = "I got the letter on 18 December 2026 and have 10 working days to answer. What is the last day?"
RIGHT = "Friday, 1 January 2027"


class FakeModel:
    """calls: answers with a call of the calculator until a DATE RESULT is in its messages, then quotes it."""

    def __init__(self, calls=True):
        self.calls, self.messages = calls, []

    def __call__(self, model_name, messages, *a, stream=False, **k):
        self.messages.append(messages)
        result = next((m["content"] for m in messages if m["role"] == "system" and "DATE RESULT" in m["content"]), "")
        if result:
            # the words of the DATE FACTS line: a fact the answer may repeat, not a copy of the instructions
            answer = f"The last day is {RIGHT}. Public holidays are not counted." if RIGHT in result else "No date was given."
        else:
            answer = CALL if self.calls else "I do not know."
        if stream:
            return iter([answer[i:i + 7] for i in range(0, len(answer), 7)])
        return {"message": {"content": answer}}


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
    name = f"datet_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Chat", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, model, stream=False):
        monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "message": message, "stream": stream, "model": "test-model"})
        assert r.status_code == 200, r.text
        return r.text if stream else r.json()["response"]
    return ask, client, headers


@pytest.mark.parametrize("stream", [False, True])
def test_a_call_is_worked_out_by_the_engine_and_the_answer_comes_from_its_result(env, stream):
    ask, _, _ = env
    model = FakeModel()
    answer = ask(QUESTION, model, stream=stream)
    assert RIGHT in answer and "tool_call" not in answer and "date_calculator" not in answer
    first, second = model.messages[0], model.messages[1]
    assert "DATE CALCULATOR" in first[0]["content"] and '"date_calculator"' in first[0]["content"]
    # the second time the model reads its own call and the result of the engine, and is offered no tool any more
    assert second[-2] == {"role": "assistant", "content": CALL}
    assert second[-1]["role"] == "system" and "DATE RESULT" in second[-1]["content"]
    assert "Friday, 1 January 2027 (2027-01-01)" in second[-1]["content"]
    assert "public holidays not counted" in second[-1]["content"]
    assert "DATE CALCULATOR" not in second[0]["content"]
    assert len(model.messages) == 2


def test_a_model_that_writes_no_call_has_the_sum_in_its_prompt(env):
    ask, _, _ = env
    model = FakeModel(calls=False)
    ask(QUESTION, model)
    prompt = model.messages[0][0]["content"]
    assert "DATE FACTS" in prompt and "within 10 working days of Friday, 18 December 2026" in prompt
    assert "the last day is Friday, 1 January 2027 (2027-01-01)" in prompt and "public holidays not counted" in prompt


def test_a_persian_question_gets_the_persian_weekend_and_calendar(env):
    ask, _, _ = env
    model = FakeModel(calls=False)
    # "I got the letter on 27 Azar 1405 and have 10 working days."
    ask("\u0646\u0627\u0645\u0647 \u0631\u0627 \u06f2\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u06af\u0631\u0641\u062a\u0645 \u0648 "
        "\u06f1\u06f0 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u0645\u0647\u0644\u062a \u062f\u0627\u0631\u0645. \u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u06a9\u06cc \u0627\u0633\u062a\u061f", model)
    prompt = model.messages[0][0]["content"]
    assert "8 Dey 1405 (Solar Hijri 1405-10-08" in prompt and "Tuesday, 29 December 2026" in prompt
    assert "Friday is off; public holidays not counted" in prompt


def test_a_question_without_dates_is_not_offered_the_calculator(env):
    ask, _, _ = env
    model = FakeModel(calls=False)
    ask("What is the capital of France?", model)
    assert "DATE CALCULATOR" not in model.messages[0][0]["content"]


def test_a_call_that_reaches_the_card_gives_the_same_sum(env):
    _, client, headers = env
    args = {"operation": "add_days", "date": "2026-12-18", "days": 10, "working_days": True}
    r = client.post("/api/v1/mcp/create-pending", headers=headers, json={"tool_name": "date_calculator", "arguments": args})
    assert r.status_code == 200, r.text
    r = client.post("/api/v1/mcp/execute", headers=headers, json={"call_id": r.json()["call_id"]})
    assert r.status_code == 200 and r.json()["success"] and RIGHT in r.json()["result"]["text"]
