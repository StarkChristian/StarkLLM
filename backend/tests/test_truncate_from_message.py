"""Regenerate and "Save & Submit" delete the question by its id (S02, S03): the page shows lines the chat does not have."""
import pytest

from test_answer_own_question import engine, env, pairs, whole  # noqa: F401  (the stand-in for Ollama)


def _ids(env, chat):
    return [m["id"] for m in env.messages(chat)]


def test_stop_then_regenerate_has_one_question_and_a_clean_answer(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 3)
    env.post("/stop", {"request_id": "a"})
    env.fake.pace["Q-first"] = 0
    d = env.post("/truncate", {"chat_id": chat, "from_message_id": int(r.headers["X-Question-ID"]), "keep_count": 1}).json()
    assert d["deleted"] == 2 and _ids(env, chat) == []
    live = env.ask("Tell me about Q-first.", chat).text
    msgs = env.messages(chat)
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["content"].strip() == live.strip() == whole("Q-first")
    asked = [m for m in env.fake.prompts["Q-first"] if m["role"] != "system"]
    assert len(asked) == 1                              # nothing of the stopped answer is in the prompt


def test_regenerate_while_the_answer_is_still_written(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 3)
    env.post("/truncate", {"chat_id": chat, "from_message_id": int(r.headers["X-Question-ID"])})
    env.fake.pace["Q-first"] = 0
    live = env.ask("Tell me about Q-first.", chat).text
    r.close()
    msgs = env.until(chat, lambda m: len(m) == 2)
    assert len(msgs) == 2 and msgs[1]["content"].strip() == live.strip() == whole("Q-first")


def test_an_edited_question_replaces_the_old_one_and_what_follows(env):
    for n in ("Q-one", "Q-nile", "Q-three"):
        env.fake.lines[n] = 2
    chat = env.new_chat()
    for n in ("Q-one", "Q-nile", "Q-three"):
        env.ask(f"Tell me about {n}.", chat).text
    msgs = env.until(chat, lambda m: len(m) == 6)
    env.post("/truncate", {"chat_id": chat, "from_message_id": msgs[2]["id"], "keep_count": 3})
    env.fake.lines["Q-everest"] = 2
    env.ask("Tell me about Q-everest.", chat).text
    assert pairs(env.messages(chat)) == [("Q-one", {"Q-one"}), ("Q-everest", {"Q-everest"})]
    assert "Q-nile" not in str(env.fake.prompts["Q-everest"][1:])


def test_the_count_still_works_and_one_of_both_is_needed(env):
    env.fake.lines["Q-one"] = 2
    chat = env.new_chat()
    env.ask("Tell me about Q-one.", chat).text
    env.until(chat, lambda m: len(m) == 2)
    assert env.post("/truncate", {"chat_id": chat}).status_code == 422
    assert env.post("/truncate", {"chat_id": chat, "from_message_id": 10 ** 9}).json()["deleted"] == 0
    assert env.post("/truncate", {"chat_id": chat, "keep_count": 1}).json()["deleted"] == 1
    assert [m["role"] for m in env.messages(chat)] == ["user"]


@pytest.mark.parametrize("body", [{"from_message_id": 1}, {"keep_count": 0}])
def test_another_account_cannot(env, body):
    from test_answer_own_question import _account
    other, _ = _account()
    chat = env.new_chat()
    assert env.post("/truncate", {"chat_id": chat, **body}, other).status_code == 404
