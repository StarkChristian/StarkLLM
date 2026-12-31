"""Harness idea D (23 Dec 2026): one targeted second try when a check after the answer finds a concrete mistake.

Before, an amount no letter holds ("290.00 EUR" for a bill of 250.00 EUR) only got the note "could not be read
reliably" under the answer. Now the model is asked once more with the mistake named and the letter's amount beside it;
the second answer is taken only when it has fewer mistakes. Streamed, the first answer is already on the screen: the
second one follows under "Corrected answer". STARKLLM_ANSWER_REPAIR=off keeps the old way. Everything is invented; no
network and no real model.
"""
import time
import uuid
from datetime import date

import pytest

from app.services import answer_repair as ar
from chat_code import patch_chat


@pytest.fixture(autouse=True)
def _switched_on(monkeypatch):
    # off by default until measured; these tests check the stage itself, so it is on here
    monkeypatch.setenv("STARKLLM_ANSWER_REPAIR", "on")


BILL = "Brightwave Energy, invoice 2026-114. Please pay 250.00 EUR by 15 January 2027. Basic fee 12.50 EUR."
WRONG = "You must pay 290.00 EUR to Brightwave Energy by 15 January 2027 [bill.pdf]."
RIGHT = "You must pay 250.00 EUR to Brightwave Energy by 15 January 2027 [bill.pdf]."
TODAY = date(2026, 12, 23)


# ------------------------------------------------------------------------------------------------ findings

def test_a_wrong_amount_is_named_with_the_letters_amount():
    found = ar.findings(WRONG, question="How much?", read=BILL, pay_read=BILL, today=TODAY)
    assert len(found) == 1
    assert "You wrote 290.00 EUR" in found[0] and "250.00 EUR" in found[0]


def test_the_right_answer_has_no_findings():
    assert ar.findings(RIGHT, question="How much?", read=BILL, pay_read=BILL, today=TODAY) == []


def test_amounts_are_compared_only_for_answers_about_documents():
    assert ar.findings(WRONG, question="How much?", read=BILL, pay_read=None, today=TODAY) == []


def test_a_weekday_and_a_day_that_does_not_exist_are_named():
    found = ar.findings("The meeting is on Friday, 24 December 2026, the next on 31 June 2027.", today=TODAY)
    assert any("24 December 2026 is a Thursday" in f for f in found)
    assert any("31 June 2027 does not exist" in f and "30 days" in f for f in found)


def test_a_wrong_account_number_is_named_without_repeating_it():
    letter = BILL + " IBAN DE89 3704 0044 0532 0130 00"
    found = ar.findings("Pay 250.00 EUR to DE89 3704 0044 0532 0130 01.", pay_read=letter, read=letter, today=TODAY)
    assert any("account number (IBAN)" in f for f in found)


def test_findings_never_raise():
    assert ar.findings("", today=TODAY) == [] and ar.findings(None) == []


# ------------------------------------------------------------------------------------------------ parts

def test_the_second_try_names_the_mistake_as_the_users_last_words():
    msgs = ar.ask_messages([{"role": "system", "content": "S"}, {"role": "user", "content": "Q"}], WRONG, ["- X"])
    assert msgs[-2] == {"role": "assistant", "content": WRONG}
    assert msgs[-1]["role"] == "user" and "- X" in msgs[-1]["content"] and "whole answer again" in msgs[-1]["content"]


def test_only_a_real_repair_is_taken():
    assert ar.better(WRONG, RIGHT, ["a"], [])
    assert not ar.better(WRONG, RIGHT, ["a"], ["a"])          # not fewer mistakes
    assert not ar.better(WRONG, "Sorry.", ["a"], [])          # a scrap is no answer
    assert not ar.better(WRONG, "", ["a"], [])


def test_the_second_try_is_bounded_in_time():
    def slow():
        yield "a"
        time.sleep(0.05)
        yield "b"
    assert ar.collect(iter(["a", "b"]), time.monotonic() + 5) == "ab"
    assert ar.collect(slow(), time.monotonic() + 0.01) is None
    assert ar.collect(iter(["a"]), time.monotonic() + 5, lambda: True) is None  # stopped by the user


def test_the_switch(monkeypatch):
    monkeypatch.delenv("STARKLLM_ANSWER_REPAIR", raising=False)
    assert not ar.enabled()  # off until measured
    monkeypatch.setenv("STARKLLM_ANSWER_REPAIR", "on")
    assert ar.enabled()
    monkeypatch.setenv("STARKLLM_ANSWER_REPAIR", "off")
    assert not ar.enabled()


@pytest.mark.parametrize("code", ["en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt"])
def test_the_head_of_the_corrected_answer_in_eleven_languages(code):
    assert ar.HEADER[code].strip()


# ------------------------------------------------------------------------------------------------ the chat

@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"rep_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Bills", user_id=u.id)
        db.add(ws)
        db.commit()
        db.add(models.Document(workspace_id=ws.id, filename="bill.pdf", filepath=str(tmp_path / "bill.pdf"),
                               file_type="pdf", status=models.DocStatus.INDEXED))
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    patch_chat(monkeypatch, "_with_neighbours", lambda results, *a, **k: results)
    patch_chat(monkeypatch, "_mark_replaced", lambda results, *a, **k: results)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (
        [{"id": "c0", "content": BILL, "metadata": {"source": "bill.pdf", "page": 0}, "score": 1.0}], []))
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None, raising=False)
    calls = []

    def model(model_name, messages, *a, stream=False, **k):
        calls.append(messages)
        last = messages[-1].get("content") or ""
        text = RIGHT if "The app checked your answer" in last else WRONG
        if stream:
            return iter([text[i:i + 7] for i in range(0, len(text), 7)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, stream=False):
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "message": message, "stream": stream, "model": "m", "language": "en"})
        assert r.status_code == 200, r.text
        return r.text if stream else r.json()["response"]
    return ask, calls


def _repair_asks(calls):
    return [m for m in calls if "The app checked your answer" in (m[-1].get("content") or "")]


def test_whole_answer_is_repaired(env):
    ask, calls = env
    answer = ask("How much do I have to pay for the Brightwave bill?")
    assert "250.00 EUR" in answer and "290.00" not in answer
    asks = _repair_asks(calls)
    assert len(asks) == 1  # once, never more
    assert "You wrote 290.00 EUR" in asks[0][-1]["content"] and "250.00 EUR" in asks[0][-1]["content"]


def test_streamed_answer_gets_the_corrected_answer_after_it(env):
    ask, calls = env
    answer = ask("How much do I have to pay for the Brightwave bill?", stream=True)
    head = answer.index("**Corrected answer:**")
    assert "290.00 EUR" in answer[:head] and "250.00 EUR" in answer[head:]
    assert len(_repair_asks(calls)) == 1


@pytest.mark.parametrize("stream", [False, True])
def test_switched_off_the_old_note_stays(env, monkeypatch, stream):
    monkeypatch.setenv("STARKLLM_ANSWER_REPAIR", "off")
    ask, calls = env
    answer = ask("How much do I have to pay for the Brightwave bill?", stream=stream)
    assert "290.00 EUR" in answer and "Corrected answer" not in answer
    assert "(290.00 EUR)" in answer  # the note after the answer names the amount, as before (#588)
    assert _repair_asks(calls) == []


@pytest.mark.parametrize("switch, shown", [("on", True), ("off", False)])
def test_the_amount_question_gets_its_answer_shape(env, monkeypatch, switch, shown):
    # idea J (services/answer_templates.py) in the same chat: the last words before the answer hold the guide
    monkeypatch.setenv("STARKLLM_ANSWER_TEMPLATES", switch)
    ask, calls = env
    ask("How much do I have to pay for the Brightwave bill?")
    last = calls[0][-1]["content"]
    assert ("ANSWER SHAPE" in last and "Amount (as written in the letter, with currency)" in last) == shown
    assert "ANSWER SHAPE" not in calls[0][-2]["content"]  # not in the question: it stands once
