"""#569: a tool call's arguments are checked against the tool's input schema before anything runs.

- arguments that do not match: no approval card, nothing runs; the model is told in one short note what is wrong and
  may call once more (the tools stay offered)
- a second call with wrong arguments is not shown and not run: the model answers without tools
- the same for the tools of the user's MCP servers and n8n (as the desktop app sends their schemas)
- the MCP endpoint checks again right before it runs a built-in tool (the user may have edited the arguments)
The desktop side (MCP servers, n8n, the web task) is in desktop/test/tool-args.test.js."""
import uuid

import pytest

from app.services import refused_calls, tool_args
from app.services.mcp_service import TOOL_SCHEMAS

Q = "What does my report say about the rent?"
Q_N8N = "Make an n8n workflow that sends me the weather each morning."


def _call(name, args):
    import json
    return "```tool_call\n" + json.dumps({"name": name, "arguments": args}) + "\n```"


BAD_SEARCH = _call("search_local_kb", {"n_results": "five"})
GOOD_SEARCH = _call("search_local_kb", {"query": "rent", "n_results": 5})
N8N_CREATE = {"name": "ext__n8n__create_workflow", "description": "Create a workflow.",
              "parameters": {"type": "object", "properties": {"code": {"type": "string"}, "name": {"type": "string"}},
                             "required": ["code"]}}
N8N_UPDATE = {"name": "ext__n8n__update_workflow", "description": "Change a workflow.",
              "parameters": {"type": "object", "properties": {
                  "workflowId": {"type": "string"},
                  "operations": {"type": "array", "minItems": 1, "items": {
                      "type": "object", "properties": {"type": {"type": "string", "enum": ["renameNode", "addNode"]}},
                      "required": ["type"]}}},
                  "required": ["workflowId", "operations"]}}


# ---- the check

def test_the_built_in_tools():
    assert tool_args.problem_note({"name": "search_local_kb", "arguments": {"query": "rent"}}, TOOL_SCHEMAS) is None
    # an optional argument given as null is as if not given; 5.0 is a whole number
    assert tool_args.problem_note({"name": "search_local_kb", "arguments": {"query": "x", "folder_ids": None,
                                                                            "n_results": 5.0}}, TOOL_SCHEMAS) is None
    note = tool_args.problem_note({"name": "search_local_kb", "arguments": {"n_results": "five"}}, TOOL_SCHEMAS)
    assert note.startswith("The app did not run the tool search_local_kb: ")
    assert 'argument "query" is missing' in note and 'argument "n_results" must be an integer' in note
    assert "Call the tool once more" in note
    note = tool_args.problem_note({"name": "search_local_kb", "arguments": {"query": "x", "folder_ids": [1, "a"]}},
                                  TOOL_SCHEMAS)
    assert 'argument "folder_ids[1]" must be an integer' in note
    assert tool_args.problem_note({"name": "list_workspace_files", "arguments": {"workspace_id": True}},
                                  TOOL_SCHEMAS) == ("The app did not run the tool list_workspace_files: argument "
                                                    "\"workspace_id\" must be an integer. Call the tool once more with "
                                                    "arguments that match its parameters, or answer without the tool.")


def test_tools_of_mcp_servers_and_n8n():
    tools = [N8N_CREATE, N8N_UPDATE]
    ok = {"workflowId": "wf1", "operations": [{"type": "renameNode", "oldName": "A"}]}
    assert tool_args.problem_note({"name": "ext__n8n__update_workflow", "arguments": ok}, tools) is None
    note = tool_args.problem_note({"name": "ext__n8n__update_workflow",
                                   "arguments": {"workflowId": 7, "operations": [{"type": "paint"}]}}, tools)
    assert 'argument "workflowId" must be a string' in note
    assert 'argument "operations[0].type" must be one of: renameNode, addNode' in note
    assert 'needs at least 1' in tool_args.problem_note(
        {"name": "ext__n8n__update_workflow", "arguments": {"workflowId": "w", "operations": []}}, tools)
    # a tool that is not offered, no call, or no schema: other rules see to it
    assert tool_args.problem_note({"name": "ext__other__x", "arguments": {}}, tools) is None
    assert tool_args.problem_note(None, tools) is None
    assert tool_args.problem_note({"name": "free", "arguments": {"a": 1}}, [{"name": "free"}]) is None


def test_forms_the_check_knows_and_what_it_accepts():
    schema = {"type": "object", "additionalProperties": False, "properties": {
        "size": {"anyOf": [{"type": "integer"}, {"type": "string", "maxLength": 3}]},
        "mode": {"const": "fast"}, "path": {"$ref": "#/defs/path"}, "n": {"type": ["integer", "null"], "minimum": 1}}}
    assert tool_args.problems({"size": "big", "mode": "fast", "path": 5, "n": 2}, schema) == []
    found = tool_args.problems({"size": "large", "mode": "slow", "n": 0, "x": 1}, schema)
    assert found == ['argument "size" matches none of the allowed forms', "argument \"mode\" must be 'fast'",
                     'argument "n" must be at least 1', 'argument "x" is not a parameter of this tool']
    many = tool_args.note("t", ["a", "b", "c", "d", "e"])
    assert "a; b; c; and 2 more." in many and len(many) <= 600


def test_a_held_call_is_dropped_only_when_it_is_refused():
    hold = refused_calls.LeadingCall(["search_local_kb"], refuse=lambda text: "no")
    assert hold.feed(BAD_SEARCH) == ""
    assert hold.finish() == "" and hold.held == BAD_SEARCH
    hold = refused_calls.LeadingCall(["search_local_kb"], refuse=lambda text: None)
    hold.feed(GOOD_SEARCH)
    assert hold.finish() == GOOD_SEARCH
    hold = refused_calls.LeadingCall(["search_local_kb"], refuse=lambda text: "no")
    assert hold.feed("The rent is 900 EUR.") + hold.finish() == "The rent is 900 EUR."


# ---- in the chat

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
    name = f"targs_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="with a file", user_id=u.id)
        db.add(ws)
        db.commit()
        db.add(models.Document(workspace_id=ws.id, filename="report.pdf", filepath=str(tmp_path / "report.pdf"),
                               file_type="pdf", status="failed"))
        db.commit()
        ws_id = ws.id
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

    def ask(message, stream=False, extra_tools=None):
        body = {"workspace_id": ws_id, "message": message, "stream": stream, "model": "m", "language": "en"}
        if extra_tools:
            body["extra_tools"] = extra_tools
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        return (r.text if stream else r.json()["response"]).strip()
    return ask, seen, replies, client, headers


def _tools_offered(prompt):
    return "LOCAL TOOLS" in prompt[0]["content"]


@pytest.mark.parametrize("stream", [False, True])
def test_wrong_arguments_are_not_run_and_the_model_may_call_once_more(env, stream):
    ask, seen, replies, *_ = env
    replies[:] = [BAD_SEARCH, GOOD_SEARCH]
    shown = ask(Q, stream=stream)
    assert len(seen) == 2
    again = seen[-1]
    assert again[-2] == {"role": "assistant", "content": BAD_SEARCH}
    assert again[-1]["role"] == "system"
    assert 'argument "query" is missing' in again[-1]["content"]
    assert _tools_offered(again), "the tools stay offered for the second call"
    # the second call matches: it goes to the approval card as before; the first one is nowhere
    assert '"query": "rent"' in shown and "five" not in shown


@pytest.mark.parametrize("stream", [False, True])
def test_wrong_arguments_twice_never_run_and_the_model_answers_without_tools(env, stream):
    ask, seen, replies, *_ = env
    replies[:] = [BAD_SEARCH, _call("search_local_kb", {"query": ["rent"]}), "The rent is not in the report."]
    shown = ask(Q, stream=stream)
    assert shown == "The rent is not in the report."
    assert "tool_call" not in shown
    assert len(seen) == 3
    assert not _tools_offered(seen[-1]), "asked once more without tools"


@pytest.mark.parametrize("stream", [False, True])
def test_the_tools_of_n8n_are_checked_too(env, stream):
    ask, seen, replies, *_ = env
    good = _call("ext__n8n__create_workflow", {"code": "export default {}", "name": "Weather"})
    replies[:] = [_call("ext__n8n__create_workflow", {"name": "Weather"}), good]
    shown = ask(Q_N8N, stream=stream, extra_tools=[N8N_CREATE])
    assert len(seen) == 2
    assert 'the tool ext__n8n__create_workflow: argument "code" is missing' in seen[-1][-1]["content"]
    assert "export default" in shown


def test_a_call_that_matches_goes_on_with_one_model_call(env):
    ask, seen, replies, *_ = env
    replies[:] = [GOOD_SEARCH]
    shown = ask(Q, stream=True)
    assert len(seen) == 1 and '"query": "rent"' in shown


def test_the_mcp_endpoint_does_not_run_a_built_in_tool_with_wrong_arguments(env, monkeypatch):
    ask, seen, replies, client, headers = env
    from app.services.mcp_service import mcp_service
    ran = []
    monkeypatch.setattr(mcp_service, "execute_search_local_kb", lambda **k: ran.append(k) or {"results": []})
    call_id = client.post("/api/v1/mcp/create-pending", headers=headers,
                          json={"tool_name": "search_local_kb", "arguments": {"query": "rent"}}).json()["call_id"]
    # the user changed the arguments in the card
    r = client.post("/api/v1/mcp/execute", headers=headers,
                    json={"call_id": call_id, "arguments": {"query": "rent", "n_results": "all"}}).json()
    assert r["success"] is False and 'argument "n_results" must be an integer' in r["error"]
    assert ran == []
    call_id = client.post("/api/v1/mcp/create-pending", headers=headers,
                          json={"tool_name": "search_local_kb", "arguments": {"query": "rent"}}).json()["call_id"]
    r = client.post("/api/v1/mcp/execute", headers=headers, json={"call_id": call_id}).json()
    assert r["success"] is True and len(ran) == 1
