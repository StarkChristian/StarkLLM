"""2.7.0 rc2 (report section 51, step 3): a "Files (chosen folders)" connection was installed and two read tools were
on, but "Which files are in the folder?" never got a tool call: every question with "file" in it counted as a question
about the documents, and the tools of the user's MCP servers were left out of the prompt for those. A fake model that
answers with a tool call shows the whole way: the tools are in the prompt, the tool call reaches the app unchanged, and
the result the app sends back is answered from the result, not searched in the documents."""
import json
import uuid

import pytest
from chat_code import patch_chat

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
    patch_chat(monkeypatch, "_with_neighbours", lambda results, *a, **k: results)
    patch_chat(monkeypatch, "_mark_replaced", lambda results, *a, **k: results)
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

    def ask(message, chat_id=None, stream=False, tools=(LIST_DIR,), language=None, headers_out=None):
        body = {"workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": stream, "model": "test-model",
                "extra_tools": list(tools)}
        if language:
            body["language"] = language
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        if headers_out is not None:
            headers_out.update(r.headers)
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


# ---------------------------------------------------------------- §52 (2.7.0 rc3)

ROOTED = dict(LIST_DIR, roots=["C:\\StarkLLM-test\\watch"])


@pytest.mark.parametrize("question, language, native", [
    ("Welche Dateien liegen in dem Ordner?", "German", "Antworten Sie auf Deutsch."),
    ("Klasörde hangi dosyalar var?", "Turkish", "Türkçe yanıt verin."),
    ("\u0686\u0647 \u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc\u06cc \u062f\u0631 \u0627\u06cc\u0646 "
     "\u067e\u0648\u0634\u0647 \u0647\u0633\u062a\u061f", "Persian", None),
    ("このフォルダにはどんなファイルがありますか？", "Japanese", "日本語で回答してください。"),
])
def test_the_answer_to_a_tool_result_is_in_the_language_of_the_question(env, question, language, native):
    """§52 step 2: "Welche Dateien liegen in dem Ordner?" got an English answer after the tool ran (2 of 2): the result
    message starts with "Result of the tool ..." in the interface language, and the question had no German word the
    detection knew. The result turn now takes the language of the user's question before it."""
    from app.api.chat import NATIVE_REMINDERS
    ask, model, _ = env
    _, chat_id = ask(question)
    first = len(model.prompts)  # the request of the turn; its English answer is asked for again (language_guard)
    ask("Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt", chat_id=chat_id)
    prompt = model.prompts[first]
    messages = model.messages[first]
    assert "TOOL RESULT" in prompt
    assert f"in the language of that question ({language})" in prompt
    assert f"The user's question was: \"{question}\" ({language})" in prompt
    assert f"The user's message is in {language}" in prompt
    # the last line the model reads, in the question's language
    native = native or NATIVE_REMINDERS[language]
    assert messages[-1]["role"] == "system" and f"Write your answer in {language}." in messages[-1]["content"]
    assert native in messages[-1]["content"]
    assert messages[-2]["role"] == "user" and messages[-2]["content"].startswith("Result of the tool")
    assert native in messages[-2]["content"]


@pytest.mark.parametrize("question, kept", [
    ("Wann muss ich die Rechnung bezahlen?", "Names, amounts, dates and reference numbers"),
    ("\u06a9\u06cc \u0628\u0627\u06cc\u062f \u0642\u0628\u0636 \u0631\u0627 \u0628\u067e\u0631\u062f\u0627\u0632\u0645\u061f", "Names, amounts and reference numbers")])
def test_the_prompt_says_one_thing_about_dates(env, question, kept):
    """Persian: "dates from a document stay exactly as written" stood behind the rule that gives them in the Solar Hijri
    calendar."""
    ask, model, _ = env
    ask(question)
    assert f"{kept} from a document stay exactly as written in it." in model.prompts[0]
    assert ("PERSIAN DATES" in model.prompts[0]) == ("dates and" not in kept)


def test_a_short_message_in_an_english_chat_on_a_german_interface_stays_english(env):
    """Real n8n, 16 Dec 2026: in an English chat on a German interface the model answered a whole turn in German and
    the confirm card was German too. "Switch on TEST-en-3" has no common English word ("en" in the name even counted
    as Dutch), so the answer fell back to the interface language. A message too short to tell now keeps the chat's
    language: in the prompt, in the answer's notices and cards (X-Answer-Language) and after the tool's result."""
    ask, model, _ = env
    _, chat_id = ask("Which files are in the folder?", language="de")
    seen = {}
    ask("Switch on TEST-en-3", chat_id=chat_id, language="de", headers_out=seen)
    assert "The user's message is in English" in model.prompts[-1]
    assert seen.get("x-answer-language") == "en"
    ask("Result of the tool list_directory:\n\n[FILE] a.pdf", chat_id=chat_id, language="de", headers_out=seen)
    prompt = [p for p in model.prompts if "TOOL RESULT" in p][-1]  # not the memory step after it
    assert "in the language of that question (English)" in prompt
    assert "The user's message is in English" in prompt
    assert seen.get("x-answer-language") == "en"


def test_a_short_first_message_still_falls_back_to_the_interface_language(env):
    ask, model, _ = env
    seen = {}
    ask("TEST-en-3?", language="de", headers_out=seen)
    assert "The user's message is in" not in model.prompts[-1]
    assert seen.get("x-answer-language") == "de"


def test_an_error_result_asks_the_model_to_retry_in_the_language_of_the_question(env):
    """Try 1 of §52: the call had no path and the result was an input error. The model is told to call again with
    corrected arguments, and the answer stays German."""
    ask, model, _ = env
    _, chat_id = ask("Welche Dateien liegen in dem Ordner?")
    ask("Result of the tool list_directory:\n\nInput validation error: path: expected string, received undefined",
        chat_id=chat_id)
    prompt = model.prompts[-1]
    assert "call the tool again with corrected arguments" in prompt
    assert "in the language of that question (German)" in prompt


def test_the_tool_schema_with_required_arguments_and_the_allowed_folder_reach_the_model(env):
    """§52 step 2, try 1: list_directory was called without its path. The model now sees the whole schema with the
    required list, and the folder the connection may read."""
    ask, model, _ = env
    ask("Welche Dateien liegen in dem Ordner?", tools=(ROOTED,))
    prompt = model.prompts[-1]
    assert '"required":["path"]' in prompt   # compact JSON since #562
    assert "Required arguments: path (always give them)" in prompt
    assert "Folders this tool may read: C:\\StarkLLM-test\\watch." in prompt


def test_external_tool_entries_are_checked():
    from app.api.chat import _external_tools
    tools = _external_tools([
        dict(LIST_DIR, roots=["C:\\Docs", "bad`root", "x" * 400, "", 5]),
        {"name": "ext__c1ab2cd__read_file", "description": "Read",
         "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path", "nope", 3]}},
        {"name": "not-a-tool", "parameters": {}},
    ])
    assert [t["name"] for t in tools] == ["ext__c1ab2cd__list_directory", "ext__c1ab2cd__read_file"]
    assert tools[0]["roots"] == ["C:\\Docs", "5"]
    assert tools[0]["parameters"]["required"] == ["path"]
    assert tools[1]["parameters"]["required"] == ["path"] and tools[1]["roots"] == []


@pytest.mark.parametrize("question, language", [
    ("Welche Dateien liegen in dem Ordner?", "German"),
    ("Welche Dateien sind im Ordner?", "German"),
    ("Klasörde hangi dosyalar var?", "Turkish"),
    ("このフォルダにはどんなファイルがありますか？", "Japanese"),
    ("Which files are in the folder?", "English"),
])
def test_the_language_of_short_folder_questions(question, language):
    from app.services.language_detect import language_of
    assert language_of(question) == language


# ---------------------------------------------------------------- 2.8.3: a file in a connected folder, MSI 19 Dec 2026

@pytest.mark.parametrize("question", [
    "Read the file einkauf.txt in my folder and tell me what is in it.",
    "Lies die Datei einkauf.txt und sage mir, was darin steht.",
])
def test_without_passages_the_connected_tools_come_before_the_document_rules(env, monkeypatch, question):
    """On 2.8.2 "file" or ".txt" chose the strict document mode, also with nothing of the documents in the prompt: the
    model said "I can answer only from the passages" and did not call the tool (en 1 of 15 right)."""
    from app.services.rag_service import rag_service
    ask, model, _ = env
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    ask(question)
    prompt = model.prompts[-1]
    assert "CONNECTED TOOLS" in prompt and "`ext__c1ab2cd__list_directory`" in prompt
    assert "STRICT DOCUMENT RAG MODE" not in prompt and "you MUST refuse to answer" not in prompt
    assert "LOCAL TOOLS reaches" in model.messages[-1][-1]["content"]  # the last line the model reads


def test_with_passages_the_refusal_lets_the_tool_come_first(env):
    ask, model, _ = env
    ask("Read the file einkauf.txt in my folder.")
    prompt = model.prompts[-1]
    assert "Rechnung Nr. 4711" in prompt
    assert "you MUST refuse to answer" not in prompt
    assert "write the tool call block" in prompt


def test_without_connected_tools_the_strict_refusal_stays(env):
    ask, model, _ = env
    ask("What does the file say?", tools=())
    assert "you MUST refuse to answer" in model.prompts[-1]
    assert "LOCAL TOOLS reaches" not in model.messages[-1][-1]["content"]


def test_the_chats_language_counts_only_for_a_short_message():
    from app.services.chat_pipeline.answer_text import message_language
    long_one = "Pourquoi les feuilles changent-elles de couleur en automne ? R\u00e9ponds en deux phrases."
    assert message_language(long_one, "Spanish") in (None, "French")
    assert message_language("7:30 please", "English") == "English"
    assert message_language("TEST-en-3", "German") == "German"


# 2.8.3 on a real PC: the model asked "shall I read it?" in words, with passages in the prompt (strict document mode) and
# after the result of a search; both prompts said nothing about it outside of the short reminder.
def test_the_next_tool_is_called_not_asked_for_in_words(env):
    ask, model, _ = env
    _, cid = ask("Which files are in the folder?")
    strict = " ".join(model.prompts[-1].split())
    assert "Rechnung Nr. 4711" in strict and "STRICT DOCUMENT RAG MODE" in strict
    assert "write the tool call block. Do not ask in words whether you may: the app asks the user" in strict
    ask("Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt", chat_id=cid)
    after = " ".join(model.prompts[-1].split())
    assert "write the next tool call block at once. Do not ask in words whether you may" in after
    assert "only after the result of the tool that does it" in after
