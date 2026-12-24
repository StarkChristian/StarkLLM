"""2.9.0-beta.2 test: a letter already in the workspace could not be attached to a question (uploading it again is
refused as a duplicate), so "this letter" could not be held to it. "+" > "From my documents" sends its id as
attached_document_ids, and it counts like an upload of this chat, whenever it was added (services/picked_documents.py)."""
import pytest

from app.services import picked_documents
from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)
from test_this_document import NOTE, _add, _ws, chat  # noqa: F401


def test_only_whole_positive_numbers_count_each_once_and_at_most_five():
    assert picked_documents.clean_ids([3, 3, True, "4", 0, -2, 5.0, 7]) == [3, 7]
    assert picked_documents.clean_ids(list(range(1, 20))) == [1, 2, 3, 4, 5]
    assert picked_documents.clean_ids(None) == []


def test_the_switch_turns_it_off(monkeypatch):
    monkeypatch.setenv("STARKLLM_ATTACH_FROM_DOCS", "0")
    assert not picked_documents.enabled()
    assert picked_documents.rows(None, 1, [1]) == []   # not even the database is asked
    monkeypatch.delenv("STARKLLM_ATTACH_FROM_DOCS")
    assert picked_documents.enabled()


def test_an_old_letter_picked_from_the_documents_is_this_letter(chat):
    ask, old = chat
    chat_id, _, _ = ask("Was steht in der Versicherung?")   # an answer first: the old letters were added long before it
    strom_id, strom_path = old[2]
    _, prompt, searched = ask("Wie viel muss ich zahlen und bis wann?", chat_id=chat_id, attached_document_ids=[strom_id])
    assert searched["named_sources"] == [strom_path]
    assert "[stromrechnung-2026.pdf] to this chat" in prompt[-1]["content"]


def test_the_same_old_letter_as_an_upload_id_is_not_fresh_so_the_pick_is_what_makes_it_count(chat):
    ask, old = chat
    chat_id, _, _ = ask("Was steht in der Versicherung?")
    strom_id, _ = old[2]
    _, prompt, _ = ask("Wie viel muss ich zahlen und bis wann?", chat_id=chat_id, fresh_document_ids=[strom_id])
    assert all(NOTE not in (m.get("content") or "") for m in prompt)


def test_a_picked_letter_in_a_new_chat_and_two_picked_letters(chat):
    ask, old = chat
    (a, pa), (b, pb) = old[0], old[2]
    _, prompt, searched = ask("Ist das echt oder Betrug?", attached_document_ids=[a])
    assert searched["named_sources"] == [pa] and NOTE in prompt[-1]["content"]
    _, prompt, searched = ask("Was will dieser Brief von mir?", attached_document_ids=[a, b])
    assert sorted(searched["named_sources"]) == sorted([pa, pb])
    assert "Do not pick one silently" in prompt[-1]["content"]


def test_a_picked_upload_and_a_fresh_upload_count_together(chat):
    ask, old = chat
    chat_id, _, _ = ask("Hallo")
    new_id, new_path = _add(_ws(chat_id), "06-zahnarzt-rechnung.pdf")
    _, prompt, searched = ask("Was will dieser Brief von mir?", chat_id=chat_id, fresh_document_ids=[new_id],
                              attached_document_ids=[old[0][0]])
    assert sorted(searched["named_sources"]) == sorted([new_path, old[0][1]])


@pytest.mark.parametrize("kind", ["other_workspace", "trash", "unread"])
def test_a_letter_of_another_workspace_in_the_trash_or_not_read_is_ignored(chat, kind):
    from datetime import datetime
    from app.db import models
    from app.db.session import SessionLocal
    ask, _ = chat
    chat_id, _, _ = ask("Hallo")
    ws = _ws(chat_id)
    if kind == "other_workspace":
        doc_id, _ = _add(ws + 100000, "fremd.pdf", minutes_ago=600)
    elif kind == "unread":
        doc_id, _ = _add(ws, "fremd.pdf", minutes_ago=600, status=models.DocStatus.EXTRACTING)
    else:
        doc_id, _ = _add(ws, "fremd.pdf", minutes_ago=600)
        db = SessionLocal()
        try:
            db.query(models.Document).filter(models.Document.id == doc_id).update({"trashed_at": datetime.utcnow()})
            db.commit()
        finally:
            db.close()
    _, prompt, searched = ask("Was will dieser Brief von mir?", chat_id=chat_id, attached_document_ids=[doc_id])
    assert all(NOTE not in (m.get("content") or "") for m in prompt)
    assert "fremd" not in " ".join(searched.get("named_sources") or [])
    if kind != "unread":   # a letter still being read is named by the reading notice (services/reading_notice.py)
        assert all("fremd.pdf" not in (m.get("content") or "") for m in prompt)


def test_with_the_switch_off_a_picked_old_letter_is_not_this_letter(chat, monkeypatch):
    ask, old = chat
    chat_id, _, _ = ask("Was steht in der Versicherung?")
    monkeypatch.setenv("STARKLLM_ATTACH_FROM_DOCS", "0")
    _, prompt, _ = ask("Wie viel muss ich zahlen und bis wann?", chat_id=chat_id, attached_document_ids=[old[2][0]])
    assert all(NOTE not in (m.get("content") or "") for m in prompt)
