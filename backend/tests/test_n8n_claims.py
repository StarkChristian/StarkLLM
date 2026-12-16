"""An answer that says a workflow was created in n8n with no n8n tool behind it (services/n8n_claims.py; Topol,
16 Dec 2026, qwen3:14b in German): the next turn tells the model that nothing was created. The page shows a note under
the answer (frontend/src/utils/n8nClaim.js). Persian and Arabic texts are written as escapes (scripts/check-languages.py)."""
from pathlib import Path

from app.services import n8n_claims

N8N = [{"name": "ext__n8n__create_workflow_simple"}, {"name": "ext__n8n__list_workflows"}]
CALL = '```tool_call\n{"name": "ext__n8n__create_workflow_simple", "arguments": {"template": "manual_set"}}\n```'
VERIFIED = "Result of the tool create_workflow_simple:\n\nCreated and read back from n8n: workflow \"News\" (id wf1), 4 nodes, switched off."
FAILED = "Result of the tool create_workflow_simple:\n\nNOT CREATED: step 2: url is missing\nverified: false."
# "The workflow was built successfully." / "The workflow was not built."
FA_MADE = "\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0628\u0627 \u0645\u0648\u0641\u0642\u06cc\u062a \u0633\u0627\u062e\u062a\u0647 \u0634\u062f."
FA_NOT = "\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0633\u0627\u062e\u062a\u0647 \u0646\u0634\u062f."
# "The workflow was created successfully." / "The workflow was not created."
AR_MADE = "\u062a\u0645 \u0625\u0646\u0634\u0627\u0621 \u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644 \u0628\u0646\u062c\u0627\u062d."
AR_NOT = "\u0644\u0645 \u064a\u062a\u0645 \u0625\u0646\u0634\u0627\u0621 \u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644."


def test_claims_in_the_languages_and_not_plans_questions_or_denials():
    for text in ["Der Workflow wurde erfolgreich erstellt. Soll ich ihn aktivieren?", "工作流已成功创建。", FA_MADE, AR_MADE,
                 "The workflow has been created.", "Le workflow a été créé.", "Il workflow è stato creato.",
                 "İş akışı başarıyla oluşturuldu.", "ワークフローを作成しました。", "El flujo de trabajo fue creado."]:
        assert n8n_claims.claims_workflow_change(text), text
    for text in ["Soll ich den Workflow erstellen?", "Der Workflow wurde nicht erstellt.", "No workflow was created.", FA_NOT, AR_NOT,
                 "工作流未创建。", "I will create the workflow at 8:00.", "Your letter was created in 2019.", CALL,
                 "Here is the updated plan for the workflow."]:
        assert not n8n_claims.claims_workflow_change(text), text


def test_the_topol_case_gets_the_note_a_verified_create_does_not():
    plan = [("user", "Jeden Tag um 8 Uhr die Nachrichten."), ("assistant", "Plan: Zeitplan, RSS, Mail. Soll ich?"),
            ("user", "Ja."), ("assistant", "Der Workflow wurde erfolgreich erstellt. Soll ich ihn aktivieren?")]
    assert n8n_claims.correction(plan, N8N) == n8n_claims.NOTE
    assert n8n_claims.correction(plan, [{"name": "ext__files__read"}]) is None, "only with the n8n tools"
    made = plan[:3] + [("assistant", CALL), ("user", VERIFIED), ("assistant", "Der Workflow wurde erstellt.")]
    assert n8n_claims.correction(made, N8N) is None
    failed = plan[:3] + [("assistant", CALL), ("user", FAILED), ("assistant", "Der Workflow wurde erstellt.")]
    assert n8n_claims.correction(failed, N8N) == n8n_claims.NOTE
    zh = [("user", "创建"), ("assistant", "工作流已成功创建。")]
    assert n8n_claims.correction(zh, N8N) == n8n_claims.NOTE
    fa = [("user", "x"), ("assistant", CALL), ("user", VERIFIED), ("assistant", FA_MADE), ("user", "y"), ("assistant", FA_MADE)]
    assert n8n_claims.correction(fa, N8N) is None, "a verified create of the turn before backs it"
    assert "nothing was created or changed" in n8n_claims.NOTE


def test_the_chat_adds_the_note_after_the_history():
    src = (Path(__file__).resolve().parents[1] / "app" / "api" / "chat.py").read_text(encoding="utf-8")
    assert "n8n_claims.system_notes(history, _texts, ct.req.extra_tools)" in src
    assert src.index("n8n_claims.system_notes(") > src.index("_texts := refused_calls.history_content(history)")


def test_system_notes_never_fail_the_answer():
    class M:
        def __init__(self, role):
            self.role = role
    hist = [M("user"), M("assistant")]
    assert n8n_claims.system_notes(hist, ["x", "Der Workflow wurde erstellt."], N8N) == [{"role": "system", "content": n8n_claims.NOTE}]
    assert n8n_claims.system_notes(hist, ["x", "Hallo."], N8N) == []
    assert n8n_claims.system_notes(hist, ["x", "Der Workflow wurde erstellt."], None) == []
    assert n8n_claims.system_notes(None, None, N8N) == []
