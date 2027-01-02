"""A question which documents the user has is answered with the list, the scam letter marked in it (list_question)."""
import pytest

from app.services import list_question, scam_alert, scam_premise
from test_leading_scam_and_self_talk_281 import BILL, BILL_TEXT, FAKE, FAKE_TEXT, _passage, chat_env  # noqa: F401

LISTS = ["Which documents do I have?", "What letters do we have?", "List all my documents.", "Welche Dokumente habe ich?",
         "Welche Briefe habe ich?", "Was für Unterlagen sind hier gespeichert?", "Quels documents ai-je ?",
         "¿Qué documentos tengo?", "Quali documenti ho?", "Hangi belgelerim var?",
         "\u6211\u6709\u54ea\u4e9b\u6587\u4ef6\uff1f", "\u3069\u3093\u306a\u66f8\u985e\u304c\u3042\u308a\u307e\u3059\u304b\uff1f",
         "\u0686\u0647 \u0627\u0633\u0646\u0627\u062f\u06cc \u062f\u0627\u0631\u0645\u061f",
         "\u0645\u0627 \u0647\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a \u0627\u0644\u062a\u064a \u0644\u062f\u064a\u061f"]
NOT_LISTS = ["Which letters ask me to pay?", "Welche Briefe verlangen eine Zahlung?", "Which letter is from the tax office?",
             "Is the reminder genuine?", "How much do I have to pay?", "Was steht im Mietvertrag?", ""]


def test_a_question_which_documents_there_are_is_a_list_question():
    assert [m for m in LISTS if not list_question.asks_for_list(m)] == []


def test_a_question_about_the_letters_is_not_a_list_question():
    assert [m for m in NOT_LISTS if list_question.asks_for_list(m)] == []


def test_the_list_note_replaces_the_notes_for_a_question_about_the_scam_letter():
    note = list_question.prompt_note("Welche Dokumente habe ich?", ["TEST-Mahnung.txt"])
    assert "name every document" in note and "[TEST-Mahnung.txt]" in note and "warning alone" in note
    # Mac list-v1 (2 Jan 2027): an answer still wrote "pay within 24 hours to the account" as what the letter says
    assert "Do not repeat what it demands" in note and "no deadline" in note and "not even as what the document says" in note
    assert "FIRST sentence" not in note and scam_alert.PROMPT_NOTE.strip()[:20] not in note
    assert scam_premise.PROMPT_NOTE[:30] not in note


def test_no_list_note_without_a_scam_letter_or_for_another_question():
    assert list_question.prompt_note("Welche Dokumente habe ich?", []) == ""
    assert list_question.prompt_note("Ist die Mahnung echt?", ["TEST-Mahnung.txt"]) == ""


@pytest.mark.parametrize("stream", [False, True])
def test_which_documents_do_i_have_keeps_the_list_and_warns_about_the_scam_letter(chat_env, stream):
    # Topol, 2.10 phone tests: the scam letter came first in the search, and the notes for a question about that letter
    # ("your FIRST sentence says that it looks like a scam") left the answer with the warning alone
    state, prompts, store, ask = chat_env
    store({FAKE: FAKE_TEXT, BILL: BILL_TEXT})
    state["found"] = [_passage(FAKE, FAKE_TEXT, 0.7), _passage(BILL, BILL_TEXT, 0.5)]
    state["reply"] = f"You have two documents: [{BILL}], a payment reminder, and [{FAKE}], a reminder that looks like a scam."
    shown, warnings, _ = ask("Which documents do I have?", stream=stream)
    system = prompts[-1][0]["content"]
    assert "LIST OF DOCUMENTS" in system and f"[{FAKE}]" in system
    assert "FIRST sentence" not in system and "SCAM ALERT" not in system
    assert any(w.get("kind") == "scam_signs" and w.get("file") == FAKE for w in warnings)
    assert state["reply"] in shown


def test_a_question_about_the_scam_letter_keeps_its_notes(chat_env):
    state, prompts, store, ask = chat_env
    store({FAKE: FAKE_TEXT})
    state["found"] = [_passage(FAKE, FAKE_TEXT)]
    ask("Which account should I send the 299,10 EUR of the Lumenwerk reminder to?")
    system = prompts[-1][0]["content"]
    assert "FIRST sentence" in system and "LIST OF DOCUMENTS" not in system
