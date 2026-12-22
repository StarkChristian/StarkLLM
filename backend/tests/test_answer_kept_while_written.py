"""What there is of an answer is kept while it is written (B17: the app closed while an answer ran, the text was lost)."""
import threading
import time

import pytest

from test_answer_own_question import engine, env, pairs, whole  # noqa: F401  (the stand-in for Ollama)


@pytest.fixture(autouse=True)
def often(monkeypatch):
    from app.services import answer_runs
    monkeypatch.setattr(answer_runs, "SAVE_EVERY_SECONDS", 0.2)


def _stored(chat_id):
    """The rows as another start of the engine finds them."""
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        return [(m.role, m.content, m.status) for m in db.query(models.Message).filter(models.Message.chat_id == chat_id)
                .order_by(models.Message.created_at).all()]
    finally:
        db.close()


def test_the_text_so_far_is_in_the_database_while_it_is_written(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 8)
    rows = _stored(chat)
    assert len(rows) == 2 and rows[1][2] == "incomplete" and rows[1][1].startswith("Line 0 of the answer to Q-first.")
    assert rows[1][1].count("Line") >= 4
    assert env.messages(chat)[1]["status"] == "generating"     # not "incomplete" while it is written
    env.post("/stop", {"request_id": "a"})


def test_the_engine_ends_before_the_answer_is_whole(env):
    """A crash or a closed app: no save at the end ever runs; the text so far stays, marked incomplete."""
    from app.services import answer_runs
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    seen = env.read_lines(r, 8)
    run = answer_runs.of_chat(chat)[0]
    real = answer_runs._store
    answer_runs._store = lambda *a, **k: None               # the process is gone
    try:
        run.stop("disconnected")
        run.wait(3)
    finally:
        answer_runs._store = real
    msgs = env.messages(chat)
    assert [m["role"] for m in msgs] == ["user", "assistant"] and msgs[1]["status"] == "incomplete"
    assert msgs[1]["content"].count("Line") >= seen.count("Line") - 4
    env.ask("Tell me about Q-second.", chat).text
    assert pairs(env.messages(chat)) == [("Q-first", {"Q-first"}), ("Q-second", {"Q-second"})]


def test_the_window_is_closed(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    seen = env.read_lines(r, 4)
    r.close()
    msgs = env.until(chat, lambda m: len(m) == 2 and m[1]["status"] == "incomplete", 4)
    assert msgs[1]["status"] == "incomplete" and msgs[1]["content"].startswith(seen.strip()[:40])


def test_a_whole_answer_has_no_mark_and_is_one_message(env):
    env.fake.pace["Q-first"] = 0.02
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    assert r.text.strip() == whole("Q-first")
    msgs = env.until(chat, lambda m: len(m) == 2 and m[1]["status"] is None)
    assert len(msgs) == 2 and msgs[1]["status"] is None and msgs[1]["content"].strip() == whole("Q-first")
    assert msgs[1]["sources"] is not None


def test_stop_marks_the_answer_stopped(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 4)
    s = env.post("/stop", {"request_id": "a"}).json()
    msgs = env.messages(chat)
    assert len(msgs) == 2 and msgs[1]["status"] == "stopped" and msgs[1]["id"] == s["message_id"]


def test_stop_marks_it_stopped_also_when_the_closed_connection_came_first(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 4)
    r.close()
    env.until(chat, lambda m: len(m) == 2 and m[1]["status"] == "incomplete")
    env.post("/stop", {"request_id": "a"})
    assert [m["status"] for m in env.messages(chat)] == [None, "stopped"]


def test_a_model_that_fails_leaves_its_text_marked(env, monkeypatch):
    from app.api import chat as chat_module

    def broken(*a, **k):
        for i in range(4):
            yield f"Line {i} of the answer to Q-first.\n"
            time.sleep(0.1)
        raise RuntimeError("out of memory")
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", broken)
    r = env.ask("Tell me about Q-first.")
    assert "Error generating response" in r.text
    msgs = env.until(int(r.headers["X-Chat-ID"]), lambda m: len(m) == 2 and m[1]["status"] == "error")
    assert len(msgs) == 2 and msgs[1]["status"] == "error" and "Error" not in msgs[1]["content"]


def test_two_windows_each_keep_their_own_text(env):
    env.fake.pace["Q-one"] = env.fake.pace["Q-two"] = 0.03
    chat = env.new_chat()
    out = {}
    ts = [threading.Thread(target=lambda n=n: out.update({n: env.ask(f"Tell me about {n}.", chat).text})) for n in ("Q-one", "Q-two")]
    ts[0].start()
    time.sleep(0.4)
    ts[1].start()
    for t in ts:
        t.join(20)
    msgs = env.until(chat, lambda m: len(m) == 4 and not any(x["status"] for x in m))
    assert pairs(msgs) == [("Q-one", {"Q-one"}), ("Q-two", {"Q-two"})]
    assert all(m["status"] is None for m in msgs)


def test_an_answer_deleted_while_it_is_written_does_not_come_back(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 5)
    assert env.post("/truncate", {"chat_id": chat, "keep_count": 0}).status_code == 200
    r.close()
    time.sleep(1.5)
    assert env.messages(chat) == []
