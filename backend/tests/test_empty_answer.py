"""A model that ends without a word after its tools ran (services/empty_answer.py): asked once more for the answer only, no tool
runs twice, and the user reads what was done."""
import json
import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import empty_answer, ollama_first_token  # noqa: E402
from app.services import llm_service as L  # noqa: E402

CALL = '```tool_call\n{"name": "%s", "arguments": {"text": "Elternabend am Donnerstag"}}\n```'
TOOLS = [{"name": "ext__notes__write_file", "description": "Write a file", "tier": "write", "server": "notes",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}}]


def lines(*texts, thinking="", done="stop"):
    out = [{"message": {"thinking": thinking}}] if thinking else []
    out += [{"message": {"content": t}} for t in texts]
    return [json.dumps(x).encode() for x in out + [{"done": True, "done_reason": done, "message": {"content": ""}, "eval_count": 5, "eval_duration": 10**9}]]


class Response:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_lines(self, *a, **k):
        return iter(self.body)

    def close(self):
        pass


@pytest.fixture
def env(monkeypatch):
    """The whole chat with a stand-in for Ollama's HTTP: a chat whose last message is a tool call that ran."""
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    name = f"empty_{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Notes", user_id=user.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    asked, replies = [], []

    def first_line(url, payload, on_status=None):
        asked.append(payload)
        rows = iter(replies.pop(0))
        return Response([]), rows, next(rows)
    monkeypatch.setattr(ollama_first_token, "first_line", first_line)
    client = TestClient(app)
    head = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, stream=True, chat_id=None, language="de", tools=TOOLS):
        return client.post("/api/v1/chat/", headers=head, json={"workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": stream,
                                                                "model": "m", "language": language, "extra_tools": tools})

    def after_tool(question="Schreib den Elternabend in meine Notizen.", result="saved", tool="ext__notes__write_file"):
        replies.append(lines(CALL % tool))
        chat_id = int(ask(question).headers["X-Chat-ID"])
        del asked[:]
        return chat_id, f"Ergebnis des Werkzeugs {tool}:\n\n{result}"

    def saved(chat_id):
        with SessionLocal() as db:
            return [m.content for m in db.query(models.Message).filter(models.Message.chat_id == chat_id, models.Message.role == "assistant").order_by(models.Message.id)]
    return ask, after_tool, asked, replies, saved


def text_of(r, stream):
    assert r.status_code == 200, r.text
    return r.text if stream else r.json()["response"]


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("thinking", ["", "The file is written."])
def test_the_second_request_is_for_the_answer_only(env, stream, thinking):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool()
    replies += [lines(thinking=thinking), lines("Der Elternabend ", "steht in Ihren Notizen.")]
    assert text_of(ask(result, stream, chat_id), stream).startswith("Der Elternabend steht in Ihren Notizen.")
    first, second = ["\n".join(m["content"] for m in p["messages"]) for p in asked]
    assert "ext__notes__write_file" in first and TOOLS[0]["description"] in first
    assert TOOLS[0]["description"] not in second and empty_answer.NUDGE in second and "saved" in second


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("again", [[], [CALL % "ext__notes__write_file"], ['```tool_call\n{"name": "ext__notes__write_file", "argu'],
                                   ['{"name": "ext__notes__write_file", "arguments": {"text": "x"}}'], [CALL % "search_local_kb"]])
def test_no_tool_is_called_a_second_time_and_the_steps_are_named(env, stream, again):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool()
    replies += [lines(), lines(*again)]
    said = text_of(ask(result, stream, chat_id), stream)
    assert len(asked) == 2 and "tool_call" not in said and "arguments" not in said
    assert "Das Modell hat keine Antwort geschrieben." in said and "`notes: write_file`: ausgef\u00fchrt" in said
    assert saved(chat_id)[-1].strip() == said.strip(), "what was done stays in the chat"


def test_the_answer_around_a_second_call_is_kept(env):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool()
    replies += [lines(), lines("Der Elternabend steht in Ihren Notizen.\n\n", CALL % "ext__notes__write_file")]
    assert ask(result, True, chat_id).text.strip() == "Der Elternabend steht in Ihren Notizen."


TWO = "L\u00f6sche die Zeile mit der Milch und \u00e4ndere die Uhrzeit in der Datei termine.txt."


@pytest.mark.parametrize("stream", [True, False])
def test_one_of_two_changes_done_is_not_said_to_be_both(env, stream):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool(TWO)
    replies += [lines(), lines("Ich habe beide \u00c4nderungen vorgenommen: Die Zeile wurde gel\u00f6scht und die Uhrzeit wurde ge\u00e4ndert.")]
    said = text_of(ask(result, stream, chat_id), stream)
    second = "\n".join(m["content"] for m in asked[1]["messages"])
    assert "If part of what the user asked for has not been done, say so plainly" in second
    assert said.startswith("Ich habe beide") and said.count("Diese Schritte wurden gestartet:") == 1 and "1. `notes: write_file`: ausgef\u00fchrt" in said
    assert "2. `" not in said and saved(chat_id)[-1].strip() == said.strip()


@pytest.mark.parametrize("stream", [True, False])
def test_a_false_both_done_after_a_failed_change_still_gets_the_note(env, stream):
    from app.services import change_claims
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool(TWO, result="Error: the tool reported an error. disk full")
    replies += [lines(), lines("Ich habe beide \u00c4nderungen vorgenommen: Die Zeile wurde gel\u00f6scht und die Uhrzeit wurde ge\u00e4ndert.")]
    said = text_of(ask(result, stream, chat_id), stream)
    assert change_claims.note("de").strip() in said and "Diese Schritte" not in said


def test_a_normal_answer_after_a_change_gets_no_steps(env):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool(TWO)
    replies += [lines("Die Zeile wurde gel\u00f6scht.")]
    assert ask(result, True, chat_id).text.strip() == "Die Zeile wurde gel\u00f6scht."


@pytest.mark.parametrize("stream", [True, False])
def test_the_limit_reached_without_a_word_is_called_thinking(env, stream):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool(result="Error: the tool reported an error. disk full")
    replies += [lines(done="length"), lines(done="length")]
    said = text_of(ask(result, stream, chat_id), stream)
    assert "Platz zum Nachdenken verbraucht" in said and "`notes: write_file`: hat nicht funktioniert" in said
    assert asked[1]["think"] is False


@pytest.mark.parametrize("stream", [True, False])
def test_without_a_tool_the_reason_is_said_in_the_language_of_the_user(env, stream):
    ask, after_tool, asked, replies, saved = env
    replies += [lines(done="length"), lines(done="length")]
    r = ask("Was ist die Hauptstadt von Australien?", stream)
    said = r.text if stream else r.json()["detail"]
    assert r.status_code == (200 if stream else 502) and said.strip() == empty_answer.note("de", thought=True)
    assert "Error" not in said and len(asked) == 2


def test_an_answer_after_a_tool_is_not_touched(env):
    ask, after_tool, asked, replies, saved = env
    chat_id, result = after_tool()
    second = CALL % "ext__notes__write_file"
    replies += [lines("Noch eine Datei. ", second)]
    assert "tool_call" in ask(result, True, chat_id).text and len(asked) == 1


def test_an_online_model_is_asked_once_more_too(monkeypatch):
    service, asked = L.llm_service, []

    def stream(base, key, model, messages, options=None):
        asked.append(messages)
        if len(asked) == 1:
            raise L.empty_answer_error(model, False)
        yield "Fertig."
    monkeypatch.setattr(service, "_stream_openai_compatible", stream)
    once = empty_answer.Once(lambda: [{"role": "user", "content": "x"}])
    got = service.generate_chat("m", [{"role": "user", "content": "with tools"}], stream=True, provider="openai", base_url="http://127.0.0.1:1234/v1", once=once)
    assert "".join(empty_answer.only_text(got, once, "m")) == "Fertig." and asked[1][-1]["content"] == empty_answer.NUDGE
    with pytest.raises(L.LLMBackendError):
        del asked[:]
        list(service.generate_chat("m", [], stream=True, provider="openai", base_url="http://127.0.0.1:1234/v1"))


def test_the_note_in_every_app_language():
    from app.services.chat_pipeline.answer_text import APP_LANGUAGES
    assert set(empty_answer.TEXTS) == set(APP_LANGUAGES)
    notes = [empty_answer.note(c, [("a", 3), ("b", 4), ("c", 5)], thought) for c in APP_LANGUAGES for thought in (False, True)]
    assert len(set(notes)) == 2 * len(APP_LANGUAGES) and all(len(t) == 8 and all(t) for t in empty_answer.TEXTS.values())
    assert empty_answer.note("pt") != empty_answer.note("en")
    assert empty_answer.note("ru") != empty_answer.note("en") and "Модель" in empty_answer.note("ru")
    assert empty_answer.note("hi") != empty_answer.note("en") and "मॉडल ने कोई जवाब नहीं लिखा" in empty_answer.note("hi")
    assert empty_answer.note("id") != empty_answer.note("en") and "Model tidak menulis jawaban." in empty_answer.note("id-ID")
    assert empty_answer.note("ko") == empty_answer.note("en")
