"""2.8.0 rc1 Windows test (dolphin3, an empty workspace, Connected): R3, a Persian number question got a
fetch_cited_chunk call for "number.txt" (no such file) and, after Cancel, no answer at all; R2, the next question of the
same chat came back word for word and only the "could not write a proper answer" note was shown.

- no document tools in a workspace without documents
- a call for a file that is not there is refused by the app (no approval card) and the model answers
- after Cancel the model is asked again, without tools, and answers
- a tool call without a result does not stay dangling in the history
- when nothing of the answer is left, the model is asked once more without tools before the note is shown

Persian texts are written as escapes (scripts/check-languages.py)."""
import json
import uuid

import pytest

from app.services import refused_calls

# "What exactly is the number 751,000? Write only the numeric value in Latin digits, with no unit."
Q_NUMBER = ("عدد ۷۵۱٬۰۰۰ دقیقاً "
            "چند است؟")
# "This is a simple language question and needs no tool or document. Write 751,000 in Persian words."
Q_WORDS = ("این یک پرسش زبانی ساده "
           "است و نیازی به هیچ ابزار "
           "یا سندی ندارد.")
# "seven hundred fifty-one thousand"
WORDS = "هفتصد و پنجاه و یک هزار"
NO_ANSWER_FA = "این بار نتوانستم"

CALL_MISSING = '```tool_call\n{"name": "fetch_cited_chunk", "arguments": {"filename": "number.txt", "locator": "Page 1"}}\n```'
CALL_REAL = '```tool_call\n{"name": "fetch_cited_chunk", "arguments": {"filename": "report.pdf", "locator": "Page 1"}}\n```'
CANCELLED = ("Result of the tool fetch_cited_chunk:\n\n```json\n"
             + json.dumps({"status": "cancelled_by_user", "note": "The user cancelled this tool call. The tool did not run."},
                          indent=2) + "\n```")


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
    from app.services.mcp_service import mcp_service
    name = f"tce_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        empty = models.Workspace(name="sep-test", user_id=u.id)
        full = models.Workspace(name="with a file", user_id=u.id)
        db.add_all([empty, full])
        db.commit()
        db.add(models.Document(workspace_id=full.id, filename="report.pdf", filepath=str(tmp_path / "report.pdf"),
                               file_type="pdf", status="failed"))
        db.commit()
        ids = {"empty": empty.id, "full": full.id}
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(mcp_service, "get_config", lambda: mcp_service._get_default_config())
    seen = []
    replies = ["OK."]

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen.append(messages)
        text = replies.pop(0) if len(replies) > 1 else replies[0]
        if stream:
            return iter([text[i:i + 3] for i in range(0, len(text), 3)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(ws, message, stream=False, chat_id=None):
        body = {"workspace_id": ids[ws], "message": message, "stream": stream, "model": "m", "language": "fa"}
        if chat_id:
            body["chat_id"] = chat_id
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        return (r.text if stream else r.json()["response"]).strip(), int(r.headers["X-Chat-ID"])

    def history(chat_id):
        msgs = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
        msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
        return [(m["role"], m["content"]) for m in msgs]
    return ask, seen, replies, history


def _tools_offered(prompt):
    return "LOCAL TOOLS" in prompt[0]["content"]


# ---- no document tools without documents

def test_no_document_tools_in_an_empty_workspace(env):
    ask, seen, replies, history = env
    ask("empty", Q_NUMBER)
    system = seen[-1][0]["content"]
    assert "fetch_cited_chunk" not in system and "search_local_kb" not in system and "list_workspace_files" not in system
    assert not _tools_offered(seen[-1])
    # with a file in the workspace they are offered as before
    ask("full", Q_NUMBER)
    assert "fetch_cited_chunk" in seen[-1][0]["content"] and _tools_offered(seen[-1])


def test_without_document_tools_keeps_the_other_tools():
    tools = [{"name": "fetch_cited_chunk"}, {"name": "search_local_kb"}, {"name": "list_workspace_files"},
             {"name": "ext__files__list_directory"}]
    assert [t["name"] for t in refused_calls.without_document_tools(tools, False)] == ["ext__files__list_directory"]
    assert refused_calls.without_document_tools(tools, True) == tools


# ---- a call for a file that is not there

@pytest.mark.parametrize("stream", [False, True])
def test_a_call_for_a_missing_file_is_refused_and_the_model_answers(env, stream):
    ask, seen, replies, history = env
    replies[:] = [CALL_MISSING, "751000"]
    shown, chat_id = ask("full", Q_NUMBER, stream=stream)
    assert shown == "751000"
    assert "tool_call" not in shown
    assert len(seen) == 2
    again = seen[-1]
    assert again[-2] == {"role": "assistant", "content": CALL_MISSING}
    assert again[-1]["role"] == "system" and "number.txt" in again[-1]["content"]
    assert "Do not call any tool" in again[-1]["content"]
    assert not _tools_offered(again)
    saved = history(chat_id)[-1]
    assert saved[0] == "assistant" and "751000" in saved[1] and "tool_call" not in saved[1]


@pytest.mark.parametrize("stream", [False, True])
def test_a_call_for_a_real_file_still_goes_to_the_approval_card(env, stream):
    ask, seen, replies, history = env
    replies[:] = [CALL_REAL]
    shown, chat_id = ask("full", Q_NUMBER, stream=stream)
    assert "```tool_call" in shown and "report.pdf" in shown
    assert len(seen) == 1


def test_unknown_file_matches_like_the_tool():
    call = refused_calls.parse_call(CALL_MISSING)
    assert refused_calls.unknown_file(call, ["report.pdf"]) == "number.txt"
    assert refused_calls.unknown_file(call, ["Number.TXT"]) is None
    assert refused_calls.unknown_file(refused_calls.parse_call(CALL_REAL), ["report.pdf"]) is None
    assert refused_calls.unknown_file({"name": "search_local_kb", "arguments": {"query": "x"}}, []) is None


def test_leading_call_holds_only_a_tool_call():
    hold = refused_calls.LeadingCall()
    out = "".join(hold.feed(CALL_MISSING[i:i + 4]) for i in range(0, len(CALL_MISSING), 4))
    assert out == "" and hold.finish() == CALL_MISSING and hold.held == CALL_MISSING
    hold = refused_calls.LeadingCall()
    text = "```python\nprint(1)\n```"
    out = "".join(hold.feed(text[i:i + 2]) for i in range(0, len(text), 2)) + hold.finish()
    assert out == text and hold.held == ""


# ---- the answer after Cancel

@pytest.mark.parametrize("stream", [False, True])
def test_after_cancel_the_model_answers_without_tools(env, stream):
    ask, seen, replies, history = env
    replies[:] = [CALL_REAL, "751000"]
    shown, chat_id = ask("full", Q_NUMBER)
    assert "```tool_call" in shown
    assert refused_calls.is_cancelled_result(CANCELLED)
    shown, _ = ask("full", CANCELLED, stream=stream, chat_id=chat_id)
    assert shown == "751000"
    prompt = seen[-1]
    assert "TOOL CANCELLED" in prompt[0]["content"] and "did NOT run" in prompt[0]["content"]
    assert Q_NUMBER in prompt[0]["content"]   # the question it answers
    assert not _tools_offered(prompt)
    assert history(chat_id)[-1] == ("assistant", "751000")


# ---- the history after Cancel

def test_history_after_cancel_is_well_formed(env):
    ask, seen, replies, history = env
    replies[:] = [CALL_REAL, "751000", WORDS]
    shown, chat_id = ask("full", Q_NUMBER)
    ask("full", CANCELLED, chat_id=chat_id)
    ask("full", Q_WORDS, chat_id=chat_id)
    # the chat prompt (the fifth message also starts a memory suggestion, which asks the model too)
    prompt = next(p for p in reversed(seen) if p[0]["role"] == "system" and "LOCAL TOOLS" in p[0]["content"])
    turns = [(m["role"], m["content"]) for m in prompt[1:] if m["role"] != "system"]
    roles = [r for r, _ in turns]
    assert roles == ["user", "assistant", "user", "assistant", "user"]
    # the tool call is followed by its (cancelled) result: no dangling call
    assert "```tool_call" in turns[1][1] and "cancelled_by_user" in turns[2][1]


def test_a_tool_call_without_a_result_is_not_left_dangling(env):
    """an older chat: Cancel sent nothing, the next question came right after the tool call"""
    ask, seen, replies, history = env
    replies[:] = [CALL_REAL, WORDS]
    shown, chat_id = ask("full", Q_NUMBER)
    shown, _ = ask("full", Q_WORDS, chat_id=chat_id)
    assert shown == WORDS
    turns = [(m["role"], m["content"]) for m in seen[-1][1:] if m["role"] != "system"]
    assert [r for r, _ in turns] == ["user", "assistant", "user"]
    assert "tool_call" not in turns[1][1] and "was not run" in turns[1][1]


def test_history_content_keeps_answered_calls():
    rows = [("user", "q"), ("assistant", CALL_REAL), ("user", CANCELLED), ("assistant", "a"),
            ("user", "q2"), ("assistant", CALL_REAL), ("user", "q3")]
    out = refused_calls.history_content(rows)
    assert out[1] == CALL_REAL and out[2] == CANCELLED
    assert "was not run" in out[5] and "fetch_cited_chunk" in out[5]
    # the newest message being the call itself (no next message yet) is left as it is
    assert refused_calls.history_content([("user", "q"), ("assistant", CALL_REAL)])[1] == CALL_REAL


# ---- the retry when nothing of the answer is left

@pytest.mark.parametrize("stream", [False, True])
def test_no_answer_left_is_asked_once_more_without_tools(env, stream):
    ask, seen, replies, history = env
    replies[:] = ["", WORDS]
    shown, chat_id = ask("full", Q_WORDS, stream=stream)
    assert shown == WORDS and NO_ANSWER_FA not in shown
    assert len(seen) == 2
    assert _tools_offered(seen[0]) and not _tools_offered(seen[1])
    assert seen[1][-1] == {"role": "system", "content": refused_calls.ECHO_NUDGE}
    assert history(chat_id)[-1] == ("assistant", WORDS)


@pytest.mark.parametrize("stream", [False, True])
def test_the_note_comes_only_after_the_retry_failed_too(env, stream):
    ask, seen, replies, history = env
    replies[:] = [""]
    shown, _ = ask("empty", Q_WORDS, stream=stream)
    assert len(seen) == 2
    assert shown.startswith(NO_ANSWER_FA) and shown.count(NO_ANSWER_FA) == 1
