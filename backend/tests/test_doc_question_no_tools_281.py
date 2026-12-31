"""2.8.1-beta.3 (Topol, qwen3:14b, Arabic interface, everyday kit v1.1, Q17), with n8n connected as a connection:

"If I cancel the internet and mobile contract today, what is the earliest date it can end?" was answered with
```tool_call {"name": "ext__n8n__list_workflows", "arguments": {"query": "internet mobile contract"}}```, the app ran
the n8n read tool by itself and the answer said "no contracts in n8n" instead of reading the contract in the workspace.

- The tools of n8n are offered for a question answered from the documents only when it is about automations,
  workflows or n8n (services/tool_scope.py); the tools of every other connection stay offered.
- A tool call block (the prompt's form) of a tool that is not offered in the turn is never shown or saved: the app asks
  the model again without tools (refused_calls.without_unoffered).
Arabic and Persian script in escapes (scripts/check-languages.py).
"""
import uuid

import pytest

from app.services import refused_calls, tool_scope
from chat_code import patch_chat

N8N_LIST = {"name": "ext__n8n__list_workflows",
            "description": "Lists the workflows of n8n with their id, name and whether they are on. (tool of \"n8n\")",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "number"}}}}
N8N_ACTIVATE = {"name": "ext__n8n__activate_workflow", "description": "Switches a workflow on. (tool of \"n8n\")",
                "parameters": {"type": "object", "properties": {"workflowId": {"type": "string"}},
                               "required": ["workflowId"]}}
LIST_DIR = {"name": "ext__c1ab2cd__list_directory",
            "description": "Get a detailed listing of all files and directories in a specified path.",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}
N8N_SEARCH_NODES = {"name": "ext__n8n__search_nodes", "description": "Searches the nodes n8n offers for a workflow.",
                    "parameters": {"type": "object", "properties": {"queries": {"type": "array"},
                                                                   "usage": {"type": "string"}}}}
TOOLS = (N8N_LIST, N8N_ACTIVATE, N8N_SEARCH_NODES, LIST_DIR)

# Q17 of the Arabic kit, word for word (results.jsonl of everyday-v11-topol-ar)
Q17_AR = ("\u0625\u0630\u0627 \u0623\u0644\u063a\u064a\u062a \u0639\u0642\u062f \u0627\u0644\u0625\u0646\u062a\u0631\u0646\u062a "
          "\u0648\u0627\u0644\u0645\u062d\u0645\u0648\u0644 \u0627\u0644\u064a\u0648\u0645\u060c \u0641\u0645\u0627 \u0623\u0642\u0631\u0628 "
          "\u062a\u0627\u0631\u064a\u062e \u064a\u0645\u0643\u0646 \u0623\u0646 \u064a\u0646\u062a\u0647\u064a \u0641\u064a\u0647\u061f")
# clause 3.2 and 3.3 of the contract the answer had to read (15_terms_conditions_telecom.txt, chunk 2)
CONTRACT_AR = ("3.2 \u064a\u0645\u0643\u0646\u0643 \u0625\u0646\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u0627\u0639\u062a\u0628\u0627\u0631\u0627\u064b "
               "\u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645 \u0627\u0644\u062f\u0646\u064a\u0627 "
               "\u0628\u0634\u0631\u0637 \u0625\u062e\u0637\u0627\u0631\u0646\u0627 \u0642\u0628\u0644\u0647\u0627 \u0628\u062b\u0644\u0627\u062b\u064a\u0646 "
               "\u064a\u0648\u0645\u0627\u064b \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644. 3.3 \u0625\u0630\u0627 \u0644\u0645 \u062a\u0642\u0645 "
               "\u0628\u0625\u0646\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f\u060c \u064a\u062a\u062c\u062f\u062f \u062a\u0644\u0642\u0627\u0626\u064a\u0627\u064b. "
               "Mindestlaufzeit / minimum term: 24 months from 2025-07-31.")
N8N_CALL = ('```tool_call\n{"name": "ext__n8n__list_workflows", "arguments": {"query": "internet mobile contract"}}'
            '\n```')
# Q20 of the Turkish kit, word for word (results.jsonl of everyday-v11-topol-tr): the same defect with search_nodes
Q20_TR = "Ufuknet'in genel abonelik şartlarının en sonunda ne yazıyor?"
CONTRACT_TR = ("Ufuknet İletişim A.Ş. - Genel Abonelik Şartları. 9.4 Bu şartlar 1 Ağustos 2025 tarihinden itibaren "
               "geçerlidir ve Türkiye Cumhuriyeti hukukuna tabidir.")
N8N_SEARCH_CALL = ('```tool_call\n{"name": "ext__n8n__search_nodes", "arguments": {"queries": '
                   '["Ufuknet genel abonelik şartları"], "usage": "workflow"}}\n```')
DOC_ANSWER_TR = "Son madde 9.4: şartlar Türkiye Cumhuriyeti hukukuna tabidir. [15_terms_conditions_telecom.txt]"
DOC_ANSWER = "\u0623\u0642\u0631\u0628 \u062a\u0627\u0631\u064a\u062e: 2027-07-31 [15_terms_conditions_telecom.txt]"
N8N_ANSWER = "You have one workflow: Monday mail."

# a question answered from the documents, in the ten languages (also "renews automatically": no automation question)
DOCUMENT_QUESTIONS = [
    "When can I end my phone contract at the earliest?",
    "Does the contract renew automatically?",
    "Wann kann ich meinen Handyvertrag frühestens kündigen? Verlängert er sich automatisch?",
    "Quand puis-je résilier mon contrat de téléphone au plus tôt ? Se renouvelle-t-il automatiquement ?",
    "¿Cuándo puedo cancelar mi contrato de teléfono como muy pronto? ¿Se renueva automáticamente?",
    "Quando posso disdire il mio contratto telefonico al più presto? Si rinnova automaticamente?",
    "Telefon sözleşmemi en erken ne zaman feshedebilirim? Otomatik olarak yenilenir mi?",
    Q17_AR,
    "\u0632\u0648\u062f\u062a\u0631\u06cc\u0646 \u0632\u0645\u0627\u0646 \u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f "
    "\u062a\u0644\u0641\u0646 \u0647\u0645\u0631\u0627\u0647 \u0645\u0646 \u06a9\u06cc \u0627\u0633\u062a\u061f",
    "我最早什么时候可以解除手机合同？会自动续约吗？",
    "携帯電話の契約は最短でいつ解約できますか？自動更新されますか？",
]
# a question about automations, workflows or n8n, in the ten languages
AUTOMATION_QUESTIONS = [
    "Which workflows do I have in n8n?",
    "Automate a reminder for my rent.",
    "Welche Automatisierungen laufen gerade?",
    "Crée une automatisation qui m'envoie un e-mail chaque lundi.",
    "¿Qué flujos de trabajo tengo?",
    "Quali automazioni ho?",
    "Hangi iş akışlarım var?",
    "\u0645\u0627 \u0647\u064a \u0645\u0633\u0627\u0631\u0627\u062a \u0627\u0644\u0639\u0645\u0644 \u0639\u0646\u062f\u064a\u061f",
    "\u0623\u0631\u064a\u062f \u0623\u062a\u0645\u062a\u0629 \u062a\u0630\u0643\u064a\u0631 \u0627\u0644\u0625\u064a\u062c\u0627\u0631",
    "\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631\u0647\u0627\u06cc \u0645\u0646 \u0631\u0627 \u0646\u0634\u0627\u0646 \u0628\u062f\u0647",
    "\u0627\u062a\u0648\u0645\u0627\u0633\u06cc\u0648\u0646 \u0627\u062c\u0627\u0631\u0647 \u0631\u0627 \u0628\u0633\u0627\u0632",
    "我有哪些工作流？",
    "ワークフローを一覧にして",
]


# ---- the rule ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("question", DOCUMENT_QUESTIONS)
def test_a_document_question_gets_no_n8n_tools_in_ten_languages(question):
    assert not tool_scope.is_automation_question(question)
    names = [t["name"] for t in tool_scope.for_question(TOOLS, question, documents=True)]
    assert names == ["ext__c1ab2cd__list_directory"]  # the other connection stays


@pytest.mark.parametrize("question", AUTOMATION_QUESTIONS)
def test_a_question_about_automations_keeps_the_n8n_tools_in_ten_languages(question):
    assert tool_scope.is_automation_question(question)
    assert tool_scope.for_question(TOOLS, question, documents=True) == list(TOOLS)


def test_without_passages_and_for_a_tool_result_nothing_changes():
    assert tool_scope.for_question(TOOLS, Q17_AR, documents=False) == list(TOOLS)
    assert tool_scope.for_question(TOOLS, "Result of the tool list_workflows: ...", documents=True,
                                   tool_result_turn=True) == list(TOOLS)
    assert tool_scope.for_question([LIST_DIR], Q17_AR, documents=True) == [LIST_DIR]
    assert tool_scope.for_question([], Q17_AR, documents=True) == []


# ---- a call of a tool that is not offered ------------------------------------------------------------------------

def test_a_call_of_a_tool_not_offered_is_left_out():
    assert refused_calls.as_call(N8N_CALL, ["ext__c1ab2cd__list_directory"]) == ""
    assert refused_calls.as_call(N8N_CALL, []) == ""
    assert refused_calls.as_call(N8N_CALL + "\n\nNo contracts in n8n.", []) == "No contracts in n8n."
    assert refused_calls.as_call("<tool_call>" + N8N_CALL[12:-4] + "</tool_call>", []) == ""
    # an offered tool: the call stays as it is (the approval card)
    assert refused_calls.as_call(N8N_CALL, ["ext__n8n__list_workflows"]) is None
    assert refused_calls.as_call("The answer is 5.", []) is None
    # a whole answer
    r = refused_calls.as_response({"message": {"content": "Read it.\n" + N8N_CALL}}, ["ext__c1ab2cd__list_directory"])
    assert r["message"]["content"] == "Read it."


def test_the_streamed_hold_leaves_a_call_of_a_tool_not_offered_out():
    hold = refused_calls.LeadingCall(["ext__c1ab2cd__list_directory"])
    shown = "".join(hold.feed(N8N_CALL[i:i + 5]) for i in range(0, len(N8N_CALL), 5)) + hold.finish()
    assert shown == "" and hold.held == ""
    hold = refused_calls.LeadingCall(["ext__n8n__list_workflows"])
    shown = "".join(hold.feed(N8N_CALL[i:i + 5]) for i in range(0, len(N8N_CALL), 5)) + hold.finish()
    assert shown == N8N_CALL and hold.held == N8N_CALL


# ---- the whole way, with the real chat endpoint --------------------------------------------------------------------

class FakeModel:
    """qwen3:14b of the Topol run: calls n8n whenever its tools are in the prompt (always=True: also when they are not),
    else answers from the contract."""

    def __init__(self):
        self.prompts = []
        self.always = False
        self.call = N8N_CALL
        self.doc_answer = DOC_ANSWER

    def __call__(self, model_name, messages, *a, stream=False, **k):
        self.prompts.append(messages[0]["content"])
        last_user = [m for m in messages if m["role"] == "user"][-1]["content"]
        offered = "`ext__n8n__list_workflows`" in messages[0]["content"]
        if "Result of the tool" in last_user:
            answer = N8N_ANSWER
        elif (offered or self.always) and len(self.prompts) == 1 or (offered and "n8n" in last_user):
            answer = self.call
        else:
            answer = self.doc_answer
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
    name = f"n8nq_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Letters", user_id=u.id)
        db.add(ws)
        db.commit()
        db.add(models.Document(workspace_id=ws.id, filename="15_terms_conditions_telecom.txt",
                               filepath=str(tmp_path / "t.txt"), file_type="txt", status=models.DocStatus.INDEXED))
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    patch_chat(monkeypatch, "_with_neighbours", lambda results, *a, **k: results)
    patch_chat(monkeypatch, "_mark_replaced", lambda results, *a, **k: results)
    passage = {"text": CONTRACT_AR}
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([
        {"id": "c1", "content": passage["text"], "score": 1.0,
         "metadata": {"source": "15_terms_conditions_telecom.txt", "page": 0, "locator": "Chunk 2"}}], []))
    model = FakeModel()
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, chat_id=None, stream=False, language="ar"):
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": stream, "model": "qwen3:14b",
            "language": language, "extra_tools": list(TOOLS)})
        assert r.status_code == 200, r.text
        cid = int(r.headers["X-Chat-ID"]) if r.headers.get("X-Chat-ID") else r.json().get("chat_id")
        return (r.text if stream else r.json()["response"]), cid

    def saved(chat_id):
        s = SessionLocal()
        try:
            return [m.content for m in s.query(models.Message).filter(models.Message.chat_id == chat_id,
                                                                     models.Message.role == "assistant")]
        finally:
            s.close()
    ask.passage = passage
    return ask, model, saved


@pytest.mark.parametrize("stream", [False, True])
def test_topol_ar_q17_reads_the_contract_not_n8n(env, stream):
    ask, model, saved = env
    answer, chat_id = ask(Q17_AR, stream=stream)
    prompt = model.prompts[0]
    assert "\u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645" in prompt  # the contract is in the prompt
    assert "ext__n8n__" not in prompt
    assert "`ext__c1ab2cd__list_directory`" in prompt  # the other connection is still offered
    assert "tool_call" not in answer and "ext__n8n__" not in answer
    assert "2027-07-31" in answer
    assert all("tool_call" not in c and "ext__n8n__" not in c for c in saved(chat_id))


@pytest.mark.parametrize("stream", [False, True])
def test_a_call_of_n8n_written_anyway_is_never_shown_or_saved(env, stream):
    ask, model, saved = env
    model.always = True
    answer, chat_id = ask(Q17_AR, stream=stream)
    assert "ext__n8n__" not in model.prompts[0]
    assert "tool_call" not in answer and "ext__n8n__" not in answer
    assert "2027-07-31" in answer  # asked again without tools
    assert "LOCAL TOOLS (MCP" not in model.prompts[-1]  # the tools section is left out of the second try
    assert all("tool_call" not in c for c in saved(chat_id))


def test_a_question_about_n8n_workflows_still_gets_them(env):
    ask, model, _ = env
    answer, chat_id = ask("Which workflows do I have in n8n?", language="en")
    assert "`ext__n8n__list_workflows`" in model.prompts[-1]
    assert answer.strip() == N8N_CALL  # the approval card (n8n read tools run by themselves)
    answer, _ = ask("Result of the tool ext__n8n__list_workflows:\n\nMonday mail (id 7, off)", chat_id=chat_id,
                    language="en")
    assert answer == N8N_ANSWER
    # a follow-up without the words ("switch it on") in the same chat keeps them
    ask("Switch it on.", chat_id=chat_id, language="en")
    assert not tool_scope.is_automation_question("Switch it on.")
    chat_prompts = [p for p in model.prompts if "LOCAL TOOLS (MCP" in p]  # not the memory model's prompt
    assert "`ext__n8n__activate_workflow`" in chat_prompts[-1]


@pytest.mark.parametrize("always", [False, True])
@pytest.mark.parametrize("stream", [False, True])
def test_topol_tr_q20_reads_the_terms_not_n8n_search_nodes(env, stream, always):
    """Topol tr Q20: "what is written at the very end of Ufuknet's general terms?" got ext__n8n__search_nodes, a 3.3 KB
    result of n8n nodes and "no n8n node found" instead of the last clause of the terms."""
    ask, model, saved = env
    ask.passage["text"] = CONTRACT_TR
    model.call, model.doc_answer, model.always = N8N_SEARCH_CALL, DOC_ANSWER_TR, always
    answer, chat_id = ask(Q20_TR, stream=stream, language="tr")
    assert "9.4 Bu şartlar" in model.prompts[0]
    assert "ext__n8n__" not in model.prompts[0]
    assert "`ext__c1ab2cd__list_directory`" in model.prompts[0]
    assert "tool_call" not in answer and "ext__n8n__" not in answer and "search_nodes" not in answer
    assert "9.4" in answer
    assert all("tool_call" not in c and "ext__n8n__" not in c for c in saved(chat_id))
