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


# real n8n, 16 Dec 2026: a list_workflows answer (status, "zuletzt geaendert", timestamps) was flagged as a claim
LIST_DE = ("Hier sind Ihre n8n-Workflows:\nStarkLLM 1: deadlines of the next 30 days to .ics (ID: 1-deadlines-ics) - Deaktiviert, "
           "zuletzt geaendert: 2026-12-08T20:44:26.383Z\nStarkLLM 2: ... - Deaktiviert, zuletzt geaendert: ...\nStarkLLM 3: ... - "
           "Deaktiviert, zuletzt geaendert: ...\nAlle Workflows sind derzeit deaktiviert. Wenn Sie weitere Informationen zu einem "
           "Workflow benoetigen, koennen Sie ihn mit der ID anfragen.")
LISTS = [
    LIST_DE,
    LIST_DE.replace("geaendert", "geändert").replace("Deaktiviert", "Aktiviert"),
    "Der Workflow \"News\" ist aktiviert, erstellt am 01.12.2026, zuletzt aktualisiert: 2026-12-08.",
    "Here are your n8n workflows:\nStarkLLM 1: deadlines to .ics (ID: 1-deadlines-ics) - Inactive, last modified: "
    "2026-12-08T20:44:26.383Z\nStarkLLM 2: news mail - Active, created: 2026-12-01, last updated 2026-12-08\nStarkLLM 3: backup - "
    "activated, updated on 2026-12-07\nAll workflows are currently deactivated.",
    # fa: "Your n8n workflows: ... - inactive, last change: ... status: active. All workflows are inactive now."
    "\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631\u0647\u0627\u06cc n8n \u0634\u0645\u0627:\nStarkLLM 1 (ID: 1-deadlines-ics) - "
    "\u063a\u06cc\u0631\u0641\u0639\u0627\u0644\u060c \u0622\u062e\u0631\u06cc\u0646 \u062a\u063a\u06cc\u06cc\u0631: 2026-12-08T20:44:26.383Z\n"
    "StarkLLM 2 - \u0648\u0636\u0639\u06cc\u062a: \u0641\u0639\u0627\u0644\n\u0647\u0645\u0647 \u06af\u0631\u062f\u0634 \u06a9\u0627\u0631\u0647\u0627 "
    "\u0627\u06a9\u0646\u0648\u0646 \u063a\u06cc\u0631\u0641\u0639\u0627\u0644 \u0647\u0633\u062a\u0646\u062f.",
    "以下是您的 n8n 工作流：\nStarkLLM 1：截止日期导出到 .ics（ID：1-deadlines-ics）- 已停用，最后修改：2026-12-08T20:44:26.383Z\n"
    "StarkLLM 2：新闻邮件 - 已激活，已启用，创建于 2026-12-01\n所有工作流目前均已停用。",
]


def test_a_listing_of_workflows_is_no_claim():
    for text in LISTS:
        assert not n8n_claims.claims_workflow_change(text), text
    listed = [("user", "Zeig meine Workflows"), ("assistant", '```tool_call\n{"name": "ext__n8n__list_workflows", "arguments": {}}\n```'),
              ("user", "Result of the tool list_workflows:\n\n3 workflows"), ("assistant", LIST_DE)]
    assert n8n_claims.correction(listed, N8N) is None
    for text in ["Workflow created successfully.", "Ich habe den Workflow \"News\" in n8n erstellt.", "Der Workflow ist jetzt aktiviert.",
                 "Der Workflow wurde geaendert.", "我已激活工作流。", "We activated the workflow for you."]:
        assert n8n_claims.claims_workflow_change(text), text


def test_now_claims_count_but_not_negations_questions_or_listings():
    # Topol, real n8n, 16 Dec 2026: "... ist ab sofort aktiv" with no tool call got no note
    for text in ["I'm creating the workflow in n8n now.",
                 "The workflow is now active.",
                 "Der Workflow wird jetzt erstellt.",
                 "Ich baue den Workflow jetzt. Er ist ab sofort aktiv.",
                 "Estoy creando el flujo de trabajo ahora.",
                 "Je suis en train de créer le workflow.",
                 "Sto creando il workflow.",
                 "İş akışını şimdi oluşturuyorum.",
                 "我现在创建工作流。",
                 "正在创建工作流，请稍候。",
                 "ワークフローを作成しています。",
                 "\u0623\u0642\u0648\u0645 \u0627\u0644\u0622\u0646 \u0628\u0625\u0646\u0634\u0627\u0621 \u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644.",
                 "\u062f\u0631 \u062d\u0627\u0644 \u0633\u0627\u062e\u062a\u0646 \u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0647\u0633\u062a\u0645."]:
        assert n8n_claims.claims_workflow_change(text), text
    for text in ["Der Workflow ist jetzt nicht aktiv.",
                 "The workflow is not active now.",
                 "Soll ich den Workflow jetzt erstellen?",
                 "Shall I create the workflow now?",
                 "Alle Workflows sind derzeit deaktiviert.",
                 "\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0627\u06a9\u0646\u0648\u0646 \u0641\u0639\u0627\u0644 \u0646\u06cc\u0633\u062a."] + LISTS:
        assert not n8n_claims.claims_workflow_change(text), text


def test_steps_the_created_workflow_does_not_have_get_a_note():
    """Topol, real n8n, 16 Dec 2026, S07: two nodes built, the answer told of a file appended (same rules as the page)."""
    built = "Every day [scheduleTrigger]; Fetch page [httpRequest]."
    created = f"Result of the tool create_workflow_simple:\n\nCreated and read back from n8n: workflow \"Prices\" (id wf1), 2 nodes, switched off.\nSteps in n8n (read back): {built}"
    s07 = "Der Workflow ist fertig: Er ruft jeden Tag die Seite ab und hängt den Preis an die Datei preise.csv an."
    hist = [("user", "Preis in eine CSV"), ("assistant", CALL), ("user", created), ("assistant", s07)]
    assert n8n_claims.unbuilt_steps(hist) == (["file"], built)
    note = n8n_claims.correction(hist, N8N)
    assert note.startswith("Your previous answer told of steps the workflow you created does not have: writing a file. n8n read back only these steps: Every day [scheduleTrigger]")
    for text, key in [("It mails you the headlines.", "mail"), ("每天早上给你发邮件。", "mail"), ("A filter keeps only new items.", "filter"),
                      ("You get it on Telegram.", "telegram"), ("It only continues when there are more than 5 entries.", "filter"),
                      ("Nur wenn es mehr als 5 Einträge gibt, geht es weiter.", "filter"), ("只有超过 5 条时才继续。", "filter"), ("\u0642\u06cc\u0645\u062a \u062f\u0631 \u0641\u0627\u06cc\u0644 \u0630\u062e\u06cc\u0631\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f.", "file")]:
        assert n8n_claims.steps_not_built(text, built) == [key], text
    for text in ["It fetches the page every day.", "It fetches more than 20 headlines every day.", "If you want, I can add a file step.", "Not built: append to a file. Shall I add it?",
                 "Soll ich noch eine E-Mail hinzufügen?", "Later you can add a Telegram step in n8n."]:
        assert n8n_claims.steps_not_built(text, built) == [], text
    assert n8n_claims.steps_not_built("It writes to prices.csv.", built + " Write [readWriteFile].") == []
    # a create of an earlier turn, or an unverified one, says nothing
    assert n8n_claims.correction(hist[:3] + [("assistant", "ok"), ("user", "Was macht er?"), ("assistant", s07)], N8N) is None
    assert n8n_claims.correction(hist[:2] + [("user", created.replace("Created and read back", "NOT VERIFIED"))] + [("assistant", s07)], N8N) is None
