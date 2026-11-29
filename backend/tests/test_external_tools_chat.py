"""2.7.0 rc2 (report section 51, step 3): a "Files (chosen folders)" connection was installed and two read tools were
on, but "Which files are in the folder?" never got a tool call: every question with "file" in it counted as a question
about the documents, and the tools of the user's MCP servers were left out of the prompt for those. A fake model that
answers with a tool call shows the whole way: the tools are in the prompt, the tool call reaches the app unchanged, and
the result the app sends back is answered from the result, not searched in the documents."""
import json
import uuid

import pytest

LIST_DIR = {"name": "ext__c1ab2cd__list_directory",
            "description": "Get a detailed listing of all files and directories in a specified path. (tool of \"Files (chosen folders)\")",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}
CALL = '```tool_call\n{"name": "ext__c1ab2cd__list_directory", "arguments": {"path": "C:\\\\StarkLLM-test\\\\watch"}}\n```'


class FakeModel:
    """Answers the first question with a tool call, the tool result with an answer from it."""

    def __init__(self):
        self.prompts = []
        self.messages = []

    def __call__(self, model_name, messages, *a, stream=False, **k):
        self.prompts.append(messages[0]["content"])
        self.messages.append(messages)
        last_user = [m for m in messages if m["role"] == "user"][-1]["content"]
        answer = ("The folder holds a.pdf and notes.txt." if "Result of the tool" in last_user else CALL)
        if stream:
            return iter([answer[i:i + 7] for i in range(0, len(answer), 7)])
        return {"message": {"content": answer}}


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
    name = f"mcpt_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Letters", user_id=u.id)
        db.add(ws)
        db.commit()
        # a workspace with documents, as in the test: the question must still be offered the tools
        db.add(models.Document(workspace_id=ws.id, filename="Rechnung.txt", filepath=str(tmp_path / "r.txt"), file_type="txt",
                               status=models.DocStatus.INDEXED))
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(chat_module, "_with_neighbours", lambda results, *a, **k: results)
    monkeypatch.setattr(chat_module, "_mark_replaced", lambda results, *a, **k: results)
    searched = []

    def query_merged(*a, **k):
        searched.append(k.get("query", a[0] if a else ""))
        return [{"id": "c0", "content": "Rechnung Nr. 4711 über 120,00 EUR, fällig am 15.12.2026.",
                 "metadata": {"source": "Rechnung.txt", "page": 0, "locator": "Page 1"}, "score": 1.0}], []
    monkeypatch.setattr(rag_service, "query_merged", query_merged)
    model = FakeModel()
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, chat_id=None, stream=False, tools=(LIST_DIR,)):
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": stream, "model": "test-model",
            "extra_tools": list(tools)})
        assert r.status_code == 200, r.text
        cid = int(r.headers["X-Chat-ID"]) if r.headers.get("X-Chat-ID") else r.json().get("chat_id")
        return (r.text if stream else r.json()["response"]), cid
    return ask, model, searched


@pytest.mark.parametrize("question", [
    "Which files are in the folder?",
    "Use the Files connection: which files are in the folder C:\\StarkLLM-test\\watch?",
    "Call the list_directory tool for the folder.",
    "Welche Dateien liegen im Ordner?",
])
def test_turned_on_tools_are_offered_also_for_a_question_about_files(env, question):
    ask, model, _ = env
    answer, _ = ask(question)
    prompt = model.prompts[-1]
    assert "Rechnung Nr. 4711" in prompt  # the passages are there too
    assert "`ext__c1ab2cd__list_directory`" in prompt
    assert "LOCAL TOOLS" in prompt
    assert "never\nsay that you cannot run tools" in prompt
    # the document rules let the tool come first for what it reaches
    assert "write the tool call\n  block instead of saying that it is not in the documents" in prompt
    # the tool call reaches the app whole: ChatArea turns it into the approval card
    assert answer.strip() == CALL


def test_the_tool_call_survives_the_streamed_answer(env):
    ask, model, _ = env
    text, _ = ask("Which files are in the folder?", stream=True)
    assert CALL in text
    block = text[text.index("```tool_call") + len("```tool_call"):]
    call = json.loads(block[:block.index("```")])
    assert call == {"name": "ext__c1ab2cd__list_directory", "arguments": {"path": "C:\\StarkLLM-test\\watch"}}


def test_the_tool_result_is_answered_from_the_result_not_from_the_documents(env):
    ask, model, searched = env
    _, chat_id = ask("Which files are in the folder?")
    n = len(searched)
    result = "Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt"
    answer, _ = ask(result, chat_id=chat_id)
    assert answer == "The folder holds a.pdf and notes.txt."
    prompt = model.prompts[-1]
    assert "TOOL RESULT" in prompt
    assert "STRICT DOCUMENT RAG MODE" not in prompt and "DOCUMENT-AWARE MODE" not in prompt
    assert len(searched) == n, "the tool result was searched in the documents"
    # the model sees the question, its tool call and the result
    roles = [(m["role"], m["content"][:20]) for m in model.messages[-1][1:]]
    assert ("assistant", CALL[:20]) in roles
    assert any(r == "user" and c.startswith("Result of the tool") for r, c in roles)


def test_a_result_line_without_a_tool_call_before_it_is_a_normal_message(env):
    ask, model, _ = env
    ask("Result of the tool list_directory: what does the invoice document say?", tools=())
    prompt = model.prompts[-1]
    assert "TOOL RESULT" not in prompt
    assert "STRICT DOCUMENT RAG MODE" in prompt


def test_without_turned_on_tools_the_document_rules_stay_as_they_were(env):
    ask, model, _ = env
    ask("Which files are in the folder?", tools=())
    prompt = model.prompts[-1]
    assert "ext__" not in prompt
    assert "LOCAL TOOLS (see above) are turned on" not in prompt
    assert "STRICT DOCUMENT RAG MODE" in prompt
