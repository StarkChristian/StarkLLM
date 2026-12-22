"""The quote check runs only on answers given from documents (services/quote_check.py, chat_pipeline/citations.py).

Topol, 16 Dec 2026 (de/en/fa): in n8n chats with no documents, the note "StarkLLM did not find these quoted words in
the documents" listed the answer's own quotes: workflow names, status lines, file names like titel.csv and bold text.
A real misquote of a document is still listed. Persian is written as escapes (scripts/check-languages.py)."""
import json

from app.api.chat import _sources_used
from app.services import quote_check

TOOL_RESULT = ('Result of the tool create_workflow_simple:\n\nCreated and read back from n8n: workflow "Daily news from '
               'the Tagesschau feed to a file" (id wf1), 4 nodes, switched off.\nSteps in n8n (read back): Every day '
               '[scheduleTrigger]; Read the feed [rssFeedRead]; Write the headlines to titel.csv [readWriteFile].')
N8N_ANSWERS = [
    'The workflow "Daily news from the Tagesschau feed to a file" was created and is switched off.',
    'n8n says: "Created and read back from n8n: workflow Daily news from the Tagesschau feed to a file".',
    'Der Workflow „Tägliche Nachrichten aus dem Feed in eine Datei schreiben“ ist angelegt und **„nicht aktiv, bis Sie ihn einschalten“**.',
    'It writes to `"/home/node/.n8n-files/titel.csv with the headlines of the day"` every morning.',
    '\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 "Daily news from the Tagesschau feed to a file" \u0633\u0627\u062e\u062a\u0647 \u0634\u062f.',
    'Status: **"switched off until you say yes to activate it"** in n8n.',
]
PAGE = ("Entering that gable-ended Spouter-Inn, you found yourself in a wide, low, straggling entry with "
        "old-fashioned wainscots. The Spouter Inn:—Peter Coffin.")
MISQUOTE = ('In Chapter 3: "Peter Coffin himself, a corpulent, genial old man... and his wife, a very fat, very '
            'good-natured woman, named Houck."')


def test_no_documents_no_quote_check():
    for answer in N8N_ANSWERS:
        # a tool-result turn is not searched in the documents: its passages are empty
        assert quote_check.unverified(answer, ["", ""]) == [], answer
        saved = json.loads(_sources_used(json.dumps({"ws": [], "kb": [], "evidence": []}), answer, ["", ""], (), [TOOL_RESULT]))
        assert saved["unverified_quotes"] == [], answer


def test_with_documents_tool_values_code_and_bold_are_not_quotations():
    # the turn's tool result names it: its value, not a document's
    assert quote_check.unverified(N8N_ANSWERS[0], [PAGE], [TOOL_RESULT]) == []
    assert quote_check.unverified(N8N_ANSWERS[1], [PAGE], [TOOL_RESULT]) == []
    # inline code is never a quotation
    assert quote_check.unverified(N8N_ANSWERS[3], [PAGE]) == []
    # bold markers inside a quotation do not hide a real quotation of the page
    real_bold = 'Ishmael says: "you found yourself in a **wide, low, straggling entry** with old-fashioned wainscots."'
    assert quote_check.unverified(real_bold, [PAGE]) == []


def test_a_real_misquote_of_a_document_is_still_listed():
    assert quote_check.unverified(MISQUOTE, [PAGE], [TOOL_RESULT]) != []
    saved = json.loads(_sources_used(json.dumps({"ws": [], "kb": [], "evidence": []}), MISQUOTE, [PAGE, ""]))
    assert saved["unverified_quotes"] and saved["unverified_quotes"][0].startswith("Peter Coffin himself")


def test_the_chat_passes_the_tool_result_as_known():
    from pathlib import Path
    src = Path(__file__).resolve().parents[1].joinpath("app", "api", "chat.py").read_text(encoding="utf-8")
    assert src.count("[req.message] if ct.tool_result_turn else ()") == 2
