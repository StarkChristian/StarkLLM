"""The scenario run asks as the desktop page does: with the list of the uploads it showed in the chat, empty because
the letters were added in the workspace. Without a list, the uploads of the last minutes count as the letters of the
question (this_document.fresh_documents), and a question's passages depended on how fast the model answered the ones
before it. One question still asks without a list, as the phone apps do, so that path stays measured."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scenarios.questions import QUESTIONS  # noqa: E402
from scenarios.run import chat_body  # noqa: E402


def test_every_question_but_the_phone_one_sends_the_desktop_pages_empty_list():
    phone = [q["id"] for q in QUESTIONS if q.get("phone")]
    assert phone == ["tax-amount"]
    for q in QUESTIONS:
        body = chat_body(q, 7, "m")
        assert body["workspace_id"] == 7 and body["message"] == q["q"] and body["model"] == "m"
        if q.get("phone"):
            assert "fresh_document_ids" not in body
        else:
            assert body["fresh_document_ids"] == []


def test_a_follow_up_is_asked_in_the_chat_of_the_question_before():
    follow = next(q for q in QUESTIONS if q.get("after"))
    assert chat_body(follow, 7, None, 42)["chat_id"] == 42
    assert "chat_id" not in chat_body(follow, 7)
    assert "model" not in chat_body(follow, 7)
