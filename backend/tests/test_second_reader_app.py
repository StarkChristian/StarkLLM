"""The second reader in the app: what it found is shown as "please check", nothing is replaced, no reminder, calendar entry or
payment comes from it before the user confirmed it; the worker stays behind the chat, on this PC, within its time."""
import json
import threading
import time
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import second_reader, second_reader_store as store, second_reader_worker as worker, summaries
from app.services.facts_service import document_facts
from test_document_inbox import _drop, _user

client = TestClient(app)
API = "/api/v1"
DAY = lambda n: date.today() + timedelta(days=n)
EN = lambda n: f"{DAY(n).day} {DAY(n):%B} {DAY(n).year}"

# the rules find the deadline in 20 days and the total; they do not find the instalment or the job number
BILL = f"""Hartnell Furniture Ltd

Date: {EN(-5)}
Invoice number: 77-12345
Job 44-KM-9

Total due £483.88
Please pay by {EN(20)}.
Instalment 1  {EN(30)}  £241.94

Yours sincerely
Hartnell Furniture Ltd
"""
BOTH = {"sender": "Hartnell Furniture Ltd", "letter_date": EN(-5), "amount_due": "£483.88", "deadlines": [EN(20), EN(30)], "references": ["44-KM-9"]}
OTHER = {**BOTH, "amount_due": "£241.94", "deadlines": [EN(30)]}


@pytest.fixture(autouse=True)
def quiet(monkeypatch, tmp_path):
    monkeypatch.setenv("STARKLLM_SECOND_READER", "off")       # no thread: the tests take the steps themselves
    monkeypatch.setenv("STARKLLM_SUMMARY_PACE", "full")
    monkeypatch.setenv("STARKLLM_SECOND_READER_FILE", str(tmp_path / "second_reader.json"))
    monkeypatch.setattr(summaries, "_last_chat", 0.0)
    worker._asked.clear()
    worker._interrupted.clear()
    worker._last_older = 0.0
    worker._stop.clear()
    with SessionLocal() as db:
        db.query(models.SecondReading).delete()
        db.query(models.SecondReadingDecision).delete()
        db.commit()
    yield
    worker._asked.clear()


@pytest.fixture
def letter(tmp_path):
    made = []

    def make(*texts):
        ids, headers, doc_ids = _user(tmp_path, [(f"l{i}.pdf", t) for i, t in enumerate(texts)])
        made.append(ids)
        return headers, doc_ids
    yield make
    for ids in made:
        _drop(ids)


def put(doc_id, text, answer, model="qwen3:8b@abc", status="ok"):
    pages = {1: text}
    result = second_reader.read_letter(pages, document_facts(pages, "l.pdf", date.today().isoformat()),
                                       lambda *a: json.dumps(answer))
    assert result["status"] == status, result
    with SessionLocal() as db:
        store.save(db, "ws", doc_id, model, pages, result)


def inbox_doc(headers, doc_id):
    docs = client.get(f"{API}/dashboard/inbox", headers=headers).json()["documents"]
    return next(d for d in docs if d["id"] == doc_id and d["scope"] == "ws")


def deadlines(headers):
    return client.get(f"{API}/dashboard/deadlines", headers=headers).json()["deadlines"]


def decide(headers, doc_id, field, key, correct):
    return client.post(f"{API}/second-reader/decision", headers=headers,
                       json={"scope": "ws", "document_id": doc_id, "field": field, "key": key, "correct": correct})


def without_second(doc):
    return {k: v for k, v in doc["facts"].items() if k != "second"}


# ---------------------------------------------------------------------------------------- shown, never counted
def test_a_new_value_is_to_be_checked_and_counts_for_nothing(letter):
    headers, (doc_id,) = letter(BILL)
    before = inbox_doc(headers, doc_id)
    assert "second" not in before["facts"] and [d["date"] for d in deadlines(headers)] == [DAY(20).isoformat()], "the rules find more now"
    put(doc_id, BILL, BOTH)
    doc = inbox_doc(headers, doc_id)
    items = {(i["field"], i["key"]): i for i in doc["facts"]["second"]["items"]}
    assert set(items) == {("deadlines", DAY(30).isoformat()), ("references", "44KM9")}
    day = items["deadlines", DAY(30).isoformat()]
    assert day["status"] == "new" and day["page"] == 1 and "Instalment 1" in day["text"]
    assert without_second(doc) == without_second(before), "the rules' facts changed"
    assert doc["next"]["value"] == DAY(20).isoformat()
    assert [d["date"] for d in deadlines(headers)] == [DAY(20).isoformat()]
    home = client.get(f"{API}/dashboard/home", headers=headers).json()
    assert [d["date"] for d in home["dates"]] == [DAY(20).isoformat()]
    for path in ("deadlines.ics", "dates.ics"):
        assert DAY(30).strftime("%Y%m%d") not in client.get(f"{API}/dashboard/{path}", headers=headers).text
    key = f"ws:{doc_id}:{DAY(30).isoformat()}:deadline"
    client.put(f"{API}/dashboard/deadlines/reminders", headers=headers, json={"key": key, "days_before": [3]})
    assert not any(d["reminders"] for d in deadlines(headers))


def test_a_confirmed_deadline_is_one_and_a_rejected_value_goes(letter):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, BOTH)
    assert decide(headers, doc_id, "deadlines", DAY(30).isoformat(), True).status_code == 200
    assert decide(headers, doc_id, "references", "44KM9", False).status_code == 200
    doc = inbox_doc(headers, doc_id)
    assert "second" not in doc["facts"]
    assert not [r for r in doc["facts"]["references"] if r["value"] == "44-KM-9"]
    got = {d["date"]: d for d in deadlines(headers)}
    assert set(got) == {DAY(20).isoformat(), DAY(30).isoformat()} and got[DAY(30).isoformat()]["confirmed"]
    r = client.put(f"{API}/dashboard/deadlines/reminders", headers=headers, json={"key": got[DAY(30).isoformat()]["key"], "days_before": [3]})
    assert r.status_code == 200 and {d["date"]: d["reminders"] for d in deadlines(headers)}[DAY(30).isoformat()] == [3]
    home = client.get(f"{API}/dashboard/home", headers=headers).json()
    assert DAY(30).isoformat() in [d["date"] for d in home["dates"]]
    assert DAY(30).strftime("%Y%m%d") in client.get(f"{API}/dashboard/deadlines.ics", headers=headers).text
    # taken back: a question again
    decide(headers, doc_id, "deadlines", DAY(30).isoformat(), None)
    assert [d["date"] for d in deadlines(headers)] == [DAY(20).isoformat()]
    assert inbox_doc(headers, doc_id)["facts"]["second"]["items"]


def test_disagreement_keeps_the_rules_value_and_marks_both(letter):
    headers, (doc_id,) = letter(BILL)
    before = inbox_doc(headers, doc_id)["facts"]
    put(doc_id, BILL, OTHER)
    facts = inbox_doc(headers, doc_id)["facts"]
    items = {i["field"]: i for i in facts["second"]["items"] if i["status"] == "conflict"}
    assert set(items) == {"amount_due", "deadlines"}
    assert items["amount_due"]["rule"][0]["value"] == before["amounts"][0]["value"]
    total = [a for a in facts["amounts"] if a.get("total")]
    assert total[0]["value"] == "483.88 GBP" and total[0]["check"], "the rules' sum was replaced or not marked"
    assert [a["value"] for a in facts["amounts"]] == [a["value"] for a in before["amounts"]]
    due = deadlines(headers)
    assert [(d["date"], d["check"]) for d in due] == [(DAY(20).isoformat(), True)], "the rules' deadline must stay, marked"
    home = client.get(f"{API}/dashboard/home", headers=headers).json()["dates"]
    assert [(d["date"], d.get("check")) for d in home] == [(DAY(20).isoformat(), True)]


def test_no_reminder_and_no_calendar_entry_from_a_disagreement(letter):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, OTHER)
    key = deadlines(headers)[0]["key"]
    r = client.put(f"{API}/dashboard/deadlines/reminders", headers=headers, json={"key": key, "days_before": [3]})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "please_check"
    assert client.get(f"{API}/dashboard/deadlines.ics", headers=headers, params={"key": key}).status_code == 409
    stamp = DAY(20).strftime("%Y%m%d")
    for path in ("deadlines.ics", "dates.ics"):
        assert stamp not in client.get(f"{API}/dashboard/{path}", headers=headers).text, path
    # the user looked: the second reader's day is wrong, the rules' day counts again
    decide(headers, doc_id, "deadlines", DAY(30).isoformat(), False)
    assert not deadlines(headers)[0]["check"]
    assert client.put(f"{API}/dashboard/deadlines/reminders", headers=headers, json={"key": key, "days_before": [3]}).status_code == 200
    assert stamp in client.get(f"{API}/dashboard/deadlines.ics", headers=headers).text
    # a reminder set before can always be taken away, also while the readers disagree
    decide(headers, doc_id, "deadlines", DAY(30).isoformat(), None)
    assert client.put(f"{API}/dashboard/deadlines/reminders", headers=headers, json={"key": key, "days_before": []}).status_code == 200


def test_a_confirmed_sum_sender_and_date_count(letter):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, OTHER)
    key = next(i["key"] for i in inbox_doc(headers, doc_id)["facts"]["second"]["items"] if i["field"] == "amount_due")
    decide(headers, doc_id, "amount_due", key, True)
    amounts = inbox_doc(headers, doc_id)["facts"]["amounts"]
    assert [a["value"] for a in amounts if a.get("total")] == ["241.94 GBP"] and amounts[0]["confirmed"]
    assert "483.88 GBP" in [a["value"] for a in amounts], "the rules' sum is still listed"


def test_the_chat_is_told_to_have_it_checked(letter):
    from app.api.chat import _dates_block
    from app.api.dashboard import document_dates
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, OTHER)
    with SessionLocal() as db:
        owner = db.query(models.Workspace.user_id).join(models.Document, models.Document.workspace_id == models.Workspace.id).filter(models.Document.id == doc_id).scalar()
        today, _, dates = document_dates(db, owner)
    assert "TO BE CHECKED" in _dates_block(today, dates)
    from app.services.payments_overview import overview_block
    rows = [{"filename": "l.pdf", "scam": False, "dates": dates}]
    assert "TO_BE_CHECKED" in overview_block(today, rows, "en")


def test_a_warned_or_replaced_letter_shows_nothing_of_it(letter):
    headers, (doc_id,) = letter(BILL)
    pages = {1: BILL}
    facts = document_facts(pages, "l.pdf", date.today().isoformat())
    reading = {"fields": second_reader.read_letter(pages, facts, lambda *a: json.dumps(BOTH))["fields"], "decisions": {}}
    assert "second" in store.apply(facts, pages, reading)
    assert store.apply({**facts, "warnings": ["scam_signs"]}, pages, reading).get("second") is None
    assert store.apply({**facts, "letter": False}, pages, reading).get("second") is None


def test_the_lists_compare_a_letter_once(letter, monkeypatch):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, BOTH)
    calls, real = [], second_reader.compare
    monkeypatch.setattr(second_reader, "compare", lambda *a: calls.append(1) or real(*a))
    store._COMPARED.clear()
    for _ in range(3):
        assert len(inbox_doc(headers, doc_id)["facts"]["second"]["items"]) == 2
        client.get(f"{API}/dashboard/home", headers=headers)
    assert len(calls) == 1
    put(doc_id, BILL, {**BOTH, "references": []})
    assert len(inbox_doc(headers, doc_id)["facts"]["second"]["items"]) == 1, "an old comparison was shown"


def test_a_broken_stored_reading_never_stops_the_lists(letter):
    headers, (doc_id,) = letter(BILL)
    with SessionLocal() as db:
        db.add(models.SecondReading(scope="ws", document_id=doc_id, model="m@1", version=second_reader.VERSION, status="ok", seconds=1.0, result="{broken"))
        db.add(models.SecondReading(scope="ws", document_id=doc_id, model="m@2", version=second_reader.VERSION, status="ok", seconds=1.0,
                                    result=json.dumps({"text": store.fingerprint({1: BILL}), "fields": {"sender": {"nonsense": 1}, "deadlines": [5]}})))
        db.commit()
    assert inbox_doc(headers, doc_id)["facts"]["sender"]["value"] == "Hartnell Furniture Ltd"
    assert len(deadlines(headers)) == 1


# ---------------------------------------------------------------------------------------- kept per text and model
def test_a_reading_is_void_for_another_text_version_or_after_reading_in_again(letter, monkeypatch):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL + "Another page.", BOTH)
    assert "second" not in inbox_doc(headers, doc_id)["facts"], "a reading of another text was shown"
    put(doc_id, BILL, BOTH)
    assert "second" in inbox_doc(headers, doc_id)["facts"]
    monkeypatch.setattr(second_reader, "VERSION", 999)
    assert "second" not in inbox_doc(headers, doc_id)["facts"]
    monkeypatch.undo()
    from app.api.documents import _second_reading
    _second_reading(doc_id)
    assert "second" not in inbox_doc(headers, doc_id)["facts"]
    with SessionLocal() as db:
        assert db.query(models.SecondReading).filter_by(document_id=doc_id).count() == 0


def test_one_row_per_model_and_the_newest_is_shown(letter):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, BOTH, "a@1")
    put(doc_id, BILL, {**BOTH, "references": []}, "a@1")
    put(doc_id, BILL, {**BOTH, "deadlines": []}, "b@1")
    with SessionLocal() as db:
        assert db.query(models.SecondReading).filter_by(document_id=doc_id).count() == 2
    assert [i["field"] for i in inbox_doc(headers, doc_id)["facts"]["second"]["items"]] == ["references"]


def test_readings_and_decisions_go_with_their_document(letter):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, BOTH)
    decide(headers, doc_id, "references", "44KM9", True)
    with SessionLocal() as db:
        models.forget_documents(db, "ws", [doc_id])
        db.commit()
        assert not db.query(models.SecondReading).filter_by(document_id=doc_id).count()
        assert not db.query(models.SecondReadingDecision).filter_by(document_id=doc_id).count()


def test_what_is_kept_is_protected_and_holds_no_words_of_the_model(letter):
    from app.core.protection import ProtectedText
    for table, column in ((models.SecondReading, "result"), (models.SecondReadingDecision, "key")):
        assert isinstance(table.__table__.columns[column].type, ProtectedText)


def test_a_decision_needs_the_document_and_a_value_that_was_found(letter):
    headers, (doc_id,) = letter(BILL)
    put(doc_id, BILL, BOTH)
    assert decide(headers, doc_id, "deadlines", "2031-01-01", True).status_code == 404, "a made-up deadline was accepted"
    assert decide(headers, doc_id, "deadlines", "44KM9", True).status_code == 404
    assert decide(headers, doc_id, "kind", "x", True).status_code == 422
    stranger, _ = letter(BILL)
    assert decide(stranger, doc_id, "deadlines", DAY(30).isoformat(), True).status_code == 404
    assert client.post(f"{API}/second-reader/decision", json={}).status_code == 401


# ---------------------------------------------------------------------------------------- which model
GB = 1024 ** 3
PC = {"ram_total": 32 * GB, "gpus": [{"kind": "discrete", "vram_total": 12 * GB}]}
SLOW_PC = {"ram_total": 32 * GB, "gpus": []}


def entry(name, size="8.0B", gb=5, **more):
    return {"name": name, "digest": "0123456789abcdef", "size": int(gb * GB), "details": {"parameter_size": size, "family": "qwen3"}, **more}


@pytest.mark.parametrize("model,why", [
    (entry("qwen3:8b"), None), (entry("qwen2.5:7b", "7.6B"), None), (entry("qwen3:4b", "4.0B", 2.5), "small"), (entry("odd:latest", ""), "small"),
    (entry("gpt-oss:120b-cloud", "120B"), "cloud"), (entry("mine:latest", remote_host="https://ollama.com:443"), "cloud"),
    (entry("mine2:latest", remote_model="x"), "cloud"), (entry("nomic-embed-text:latest", "137M"), "embedding"),
    (entry("bge-m3:latest", "8.0B"), "embedding"), (entry("huge:70b", "70B", 60), "memory"),
])
def test_which_model_is_suitable(model, why):
    assert worker.judge(model, PC, "auto") == why


def test_a_pc_that_would_read_slowly_is_not_used_by_itself():
    assert worker.judge(entry("qwen3:8b"), SLOW_PC, "auto") == "slow"
    assert worker.judge(entry("qwen3:8b"), SLOW_PC, "on") is None
    assert worker.judge(entry("qwen3:4b", "4.0B", 2.5), SLOW_PC, "on") is None
    assert worker.judge(entry("far:cloud"), PC, "on") == "cloud" and worker.judge(entry("huge:70b", "70B", 60), PC, "on") == "memory"


def test_the_users_model_first_then_the_largest_suitable():
    installed = [entry("gpt-oss:20b-cloud", "20B"), entry("nomic-embed-text:latest", "137M"), entry("llama3.1:8b"), entry("qwen3:14b", "14.0B", 9), entry("mini:3b", "3.0B", 2)]
    assert worker.choose_model("llama3.1:8b", installed, PC, "auto")[0]["name"] == "llama3.1:8b"
    assert worker.choose_model("gpt-oss:20b-cloud", installed, PC, "auto")[0]["name"] == "qwen3:14b", "a cloud model was chosen"
    assert worker.choose_model(None, installed, PC, "auto")[0]["name"] == "qwen3:14b"
    assert worker.choose_model(None, [entry("mini:3b", "3.0B", 2)], PC, "auto") == (None, "small")
    assert worker.choose_model(None, installed[:2], PC, "auto") == (None, "none")
    assert worker.choose_model(None, [], PC, "auto") == (None, "none")


# ---------------------------------------------------------------------------------------- the worker
class Model:
    """A fake Ollama behind llm_service.generate_json."""

    def __init__(self, monkeypatch, installed=None, answer=BOTH):
        from app.services.llm_service import llm_service
        self.calls, self.answer, self.before = [], answer, None
        monkeypatch.setattr(llm_service, "get_detailed_models", lambda: [entry("qwen3:8b")] if installed is None else installed)
        monkeypatch.setattr(llm_service, "generate_json", self.generate)
        monkeypatch.setattr(worker, "_hardware", lambda: PC)

    def generate(self, model, messages, schema, timeout=90, cancelled=None):
        self.calls.append((model, messages, timeout))
        if self.before:
            self.before()
        if cancelled():
            raise second_reader.Cancelled()
        if isinstance(self.answer, Exception):
            raise self.answer
        return json.dumps(self.answer)


def older(doc_id, days=60):
    with SessionLocal() as db:
        db.query(models.Document).filter_by(id=doc_id).update({"created_at": datetime.utcnow() - timedelta(days=days)})
        db.commit()


def only(monkeypatch, *doc_ids):
    """The other tests' documents in this database are none of the worker's business here."""
    real = worker.candidates
    monkeypatch.setattr(worker, "candidates", lambda db, model, old: [c for c in real(db, model, old) if c[0] == "ws" and c[1] in doc_ids])


@pytest.fixture
def since(monkeypatch):
    worker.save_settings(since=(datetime.utcnow() - timedelta(days=1)).isoformat())


def test_a_new_letter_is_read_by_itself_once(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    assert worker.step() == "ok" and len(fake.calls) == 2
    assert worker.step() == "idle" and len(fake.calls) == 2, "the same letter was read again"
    assert inbox_doc(headers, doc_id)["facts"]["second"]["items"]
    with SessionLocal() as db:
        row = db.query(models.SecondReading).filter_by(document_id=doc_id).one()
        assert row.model == "qwen3:8b@0123456789ab" and "Instalment 1" in row.result


@pytest.mark.parametrize("config,state", [({"mode": "off"}, "off"), ({}, "no_model")])
def test_off_or_without_a_model_the_rules_are_alone(letter, monkeypatch, since, config, state):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    worker.save_settings(**config)
    fake = Model(monkeypatch, installed=[entry("gpt-oss:120b-cloud", "120B"), entry("nomic-embed-text:latest", "137M")] if state == "no_model" else None)
    assert worker.step() == state and fake.calls == []
    assert "second" not in inbox_doc(headers, doc_id)["facts"] and len(deadlines(headers)) == 1


def test_older_letters_only_on_request_or_slowly(letter, monkeypatch, since):
    headers, (one, two) = letter(BILL, BILL.replace("77-12345", "77-54321"))
    older(one), older(two)
    only(monkeypatch, one, two)
    fake = Model(monkeypatch)
    assert worker.step() == "idle" and fake.calls == []
    worker._asked.append(("ws", one))
    assert worker.step() == "ok" and len(fake.calls) == 2 and not worker._asked
    worker.save_settings(older=True)
    assert worker.step() == "ok" and len(fake.calls) == 4
    with SessionLocal() as db:
        db.query(models.SecondReading).delete()
        db.commit()
    assert worker.step() == "idle" and len(fake.calls) == 4, "two older letters without a pause"
    worker._last_older = time.time() - worker.OLDER_EVERY - 1
    assert worker.step() == "ok"


def test_a_question_of_the_user_comes_first(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    fake.before = lambda: summaries.note_chat()               # the user asks while the model writes
    waits = []
    monkeypatch.setattr(summaries, "_wait_until_quiet", lambda stop=None: waits.append(1))
    assert worker.step() == "cancelled" and len(fake.calls) == 1
    with SessionLocal() as db:
        assert db.query(models.SecondReading).filter_by(document_id=doc_id).count() == 0
    fake.before = None
    assert worker.step() == "ok" and len(waits) >= 3, "nothing waited for a quiet moment"


def test_a_letter_interrupted_again_and_again_is_left(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    fake.before = lambda: summaries.note_chat()
    monkeypatch.setattr(summaries, "_wait_until_quiet", lambda stop=None: None)
    assert [worker.step() for _ in range(worker.MAX_INTERRUPTIONS + 1)] == ["cancelled"] * worker.MAX_INTERRUPTIONS + ["idle"]


def test_one_model_call_at_a_time_with_the_summaries(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    done = []
    with summaries.MODEL_CALL:
        t = threading.Thread(target=lambda: done.append(worker.step()))
        t.start()
        time.sleep(0.5)
        assert fake.calls == []
    t.join(20)
    assert done == ["ok"]


def test_the_summaries_hold_the_same_lock(monkeypatch):
    from app.services.llm_service import llm_service
    held = []

    def generate_chat(**kw):
        held.append(summaries.MODEL_CALL.locked())
        return {"message": {"content": "text"}}
    monkeypatch.setattr(llm_service, "generate_chat", generate_chat)
    assert summaries._ask("x", "y", 10) == "text" and held == [True] and not summaries.MODEL_CALL.locked()


def test_it_rests_like_the_summaries(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    Model(monkeypatch)
    rests = []
    monkeypatch.setattr(summaries, "_rest", lambda worked, stop=None: rests.append(worked))
    assert worker.step() == "ok" and len(rests) == 2


def test_a_model_that_is_gone_is_tried_later_and_nothing_is_kept(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch, answer=ConnectionError("no Ollama"))
    assert worker.step() == "error"
    with SessionLocal() as db:
        assert db.query(models.SecondReading).filter_by(document_id=doc_id).count() == 0
    fake.answer = BOTH
    assert worker.step() == "ok"


@pytest.mark.parametrize("answer,status", [(TimeoutError(), "timeout"), ("no object", "bad_answer")])
def test_a_letter_the_model_cannot_read_is_not_asked_again(letter, monkeypatch, since, answer, status):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch, answer=answer)
    assert worker.step() == status
    n = len(fake.calls)
    assert worker.step() == "idle" and len(fake.calls) == n


def readings(n, seconds, model="qwen3:8b@0123456789ab"):
    with SessionLocal() as db:
        for i in range(n):
            db.add(models.SecondReading(scope="kb", document_id=900_000 + i, model=model, version=second_reader.VERSION, status="ok", seconds=seconds))
        db.commit()


def test_a_slow_pc_stops_by_itself_but_not_for_a_request_or_when_switched_on(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    readings(3, worker.SLOW_S + 30)
    assert worker.step() == "slow" and fake.calls == []
    with SessionLocal() as db:
        assert worker.status(db)["state"] == "slow"
    worker._asked.append(("ws", doc_id))
    assert worker.step() == "ok"
    with SessionLocal() as db:
        db.query(models.SecondReading).filter_by(document_id=doc_id).delete()
        db.commit()
    worker.save_settings(mode="on")
    assert worker.step() == "ok"


def test_two_slow_letters_are_no_proof():
    assert not worker.too_slow([200, 200]) and worker.too_slow([200, 200, 200]) and not worker.too_slow([5, 5, 5, 200, 200])


def test_the_model_time_of_a_day_is_limited(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    readings(60, 25)                                          # 25 minutes, each letter fast enough
    assert worker.step() == "budget" and fake.calls == []
    with SessionLocal() as db:
        db.query(models.SecondReading).update({"created_at": datetime.utcnow() - timedelta(days=2)})
        db.commit()
    assert worker.step() == "ok"


def test_waiting_and_resting_do_not_count_against_a_letter(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    monkeypatch.setattr(summaries, "_rest", lambda worked, stop=None: time.sleep(0.3))
    assert worker.step() == "ok" and fake.calls[1][2] == second_reader.CALL_TIMEOUT
    with SessionLocal() as db:
        assert db.query(models.SecondReading.seconds).filter_by(document_id=doc_id).scalar() < 0.3


def test_a_deleted_document_leaves_nothing(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)

    def delete():
        with SessionLocal() as db:
            db.query(models.Document).filter_by(id=doc_id).delete()
            db.commit()
    fake.before = delete
    assert worker.step() == "gone"
    with SessionLocal() as db:
        assert db.query(models.SecondReading).filter_by(document_id=doc_id).count() == 0


def test_a_document_without_text_is_not_asked_about(letter, monkeypatch, since):
    headers, (doc_id,) = letter("   ")
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    assert worker.step() == "gone" and fake.calls == [] and worker.step() == "idle"


def test_closing_stops_it(letter, monkeypatch, since):
    headers, (doc_id,) = letter(BILL)
    only(monkeypatch, doc_id)
    fake = Model(monkeypatch)
    fake.before = worker.stop
    assert worker.step() == "cancelled" and len(fake.calls) == 1


# ---------------------------------------------------------------------------------------- the setting
def test_the_setting_starts_as_auto_and_a_damaged_file_is_auto(tmp_path, monkeypatch):
    assert worker.load_settings()["mode"] == "auto" and worker.load_settings()["older"] is False
    path = tmp_path / "second_reader.json"
    for text in ("{", "[]", '{"mode": "always", "older": "yes", "since": 5}'):
        path.write_text(text)
        assert worker.load_settings() == {"mode": "auto", "older": False, "since": None}
    assert worker._since() <= datetime.utcnow() and worker.load_settings()["since"]


def test_only_the_owner_changes_the_setting(letter, monkeypatch):
    Model(monkeypatch)
    headers, _ = letter(BILL)                                  # never the first account of this database
    with SessionLocal() as db:
        first = db.query(models.User).order_by(models.User.id).first()
        from app.api.auth import create_access_token
        owner = {"Authorization": f"Bearer {create_access_token({'sub': first.username})}"}
    stranger, _ = letter(BILL)
    assert client.put(f"{API}/second-reader", headers=stranger, json={"mode": "off"}).status_code == 403
    assert client.get(f"{API}/second-reader", headers=stranger).json()["can_manage"] is False
    r = client.put(f"{API}/second-reader", headers=owner, json={"mode": "off"})
    assert r.status_code == 200 and r.json()["state"] == "off" and worker.load_settings()["mode"] == "off"
    assert client.put(f"{API}/second-reader", headers=owner, json={"mode": "maybe"}).status_code == 422
    client.put(f"{API}/second-reader", headers=owner, json={"mode": "auto", "older": True})
    assert worker.load_settings()["older"] is True
    assert client.get(f"{API}/second-reader").status_code == 401


def test_a_request_reads_one_document_and_says_why_not(letter, monkeypatch):
    headers, (doc_id,) = letter(BILL)
    stranger, _ = letter(BILL)
    body = {"scope": "ws", "document_id": doc_id}
    Model(monkeypatch)
    assert client.post(f"{API}/second-reader/read", headers=stranger, json=body).status_code == 404
    assert client.post(f"{API}/second-reader/read", headers=headers, json=body).status_code == 202 and worker._asked == [("ws", doc_id)]
    client.post(f"{API}/second-reader/read", headers=headers, json=body)
    assert worker._asked == [("ws", doc_id)], "asked twice, queued twice"
    Model(monkeypatch, installed=[])
    r = client.post(f"{API}/second-reader/read", headers=headers, json=body)
    assert r.status_code == 409 and r.json()["detail"] == {"code": "no_model", "reason": "none"}
    worker.save_settings(mode="off")
    assert client.post(f"{API}/second-reader/read", headers=headers, json=body).json()["detail"]["code"] == "off"
