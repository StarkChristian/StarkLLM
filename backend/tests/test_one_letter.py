"""Test laptop, 2.8.5: in a workspace with about ten letters in different languages a question about "this letter"
was answered with facts of other letters (a Portuguese answer with the warning of a scam picture, a reminder that
named an Arabic letter). The letter was found, but all the others were sent along. A question about one letter now
gets that letter's passages alone (services/one_letter.py). Arabic is stored escaped (scripts/check-languages.py)."""
import json
import os
import uuid
from datetime import datetime, timedelta

import pytest

from app.services import one_letter
from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "one_letter")
FILES = ("fine-pt.txt", "fine-ar.txt", "zahnarzt-rechnung.txt", "scam-warning.txt")
# one phrase only that letter has
MARK = {"fine-pt.txt": "Rua da Prata", "fine-ar.txt": "DXB-77120", "zahnarzt-rechnung.txt": "Zahnreinigung",
        "scam-warning.txt": "0800 555 0142"}
PT = "O que esta carta quer de mim e at\u00e9 quando tenho de pagar?"


def _text(name):
    if name == "fine-ar.txt":
        with open(os.path.join(KIT, "ar.json"), encoding="utf-8") as f:
            return json.load(f)[name]
    with open(os.path.join(KIT, name), encoding="utf-8") as f:
        return f.read()


def _pieces(paths=None):
    return [{"id": f"{n}_c1", "content": _text(n),
             "metadata": {"file_name": n, "chunk": 1, "source": (paths or {}).get(n, f"/d/{n}")}} for n in FILES]


def _heads():
    return {n: _text(n) for n in FILES}


def _files(results):
    return [r["metadata"]["file_name"] for r in results]


def _name(meta):
    return meta["file_name"]


# ------------------------------------------------------------------------------------------ the choice of passages

def test_the_letter_the_question_points_at_is_read_alone():
    kept = one_letter.only(_pieces(), "What does this letter want from me?", {"fine-pt.txt"}, True, _heads, _name)
    assert _files(kept) == ["fine-pt.txt"]


def test_a_question_in_a_language_without_word_lists_keeps_to_the_letter_just_added():
    kept = one_letter.only(_pieces(), PT, {"fine-pt.txt"}, False, _heads, _name)
    assert _files(kept) == ["fine-pt.txt"]


@pytest.mark.parametrize("question", ["What does the Northfield warning say about the parcel?",
                                      "Und was kostet die Zahnreinigung bei Dr. Brandt?"])
def test_a_subject_only_another_letter_has_keeps_every_letter(question):
    kept = one_letter.only(_pieces(), question, {"fine-pt.txt"}, False, _heads, _name)
    assert _files(kept) == list(FILES)


def test_without_a_chosen_letter_or_without_its_passages_nothing_is_left_out():
    assert _files(one_letter.only(_pieces(), PT, set(), False, _heads, _name)) == list(FILES)
    assert _files(one_letter.only(_pieces(), PT, {"another.pdf"}, True, _heads, _name)) == list(FILES)


def test_heads_that_cannot_be_read_never_block_the_answer():
    def broken():
        raise RuntimeError("index closed")
    assert _files(one_letter.only(_pieces(), PT, {"fine-pt.txt"}, False, broken, _name)) == list(FILES)


# ---------------------------------------------------------------------------------- the chat, with a fake model

def _add(ws_id, name, minutes_ago=0):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        d = models.Document(workspace_id=ws_id, filename=name, filepath=f"/d/{uuid.uuid4().hex[:8]}_{name}",
                            file_type="txt", status=models.DocStatus.INDEXED,
                            created_at=datetime.utcnow() - timedelta(minutes=minutes_ago))
        db.add(d)
        db.commit()
        return d.id, d.filepath
    finally:
        db.close()


@pytest.fixture
def chat(env, monkeypatch):  # noqa: F811
    client, headers, ws_id, seen, reply, history = env
    from app.services import retrieval_plan
    from app.services.chat_pipeline import letter_checks
    docs = {n: _add(ws_id, n, minutes_ago=600) for n in FILES if n != "fine-pt.txt"}
    docs["fine-pt.txt"] = _add(ws_id, "fine-pt.txt")   # the letter just added
    paths = {n: p for n, (_, p) in docs.items()}
    # a small workspace goes to the model whole: the search gives every letter
    monkeypatch.setattr(retrieval_plan, "retrieve", lambda rag, **k: (_pieces(paths), []))
    monkeypatch.setattr(letter_checks, "_document_heads", lambda results, *a, **k: {
        r["metadata"]["file_name"]: r["content"] for r in results})
    body = {"workspace_id": ws_id, "stream": False, "model": "m", "language": "en"}

    def ask(message, **extra):
        r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": message, **extra})
        assert r.status_code == 200, r.text
        prompt = [m for m in seen if m and "CORE IDENTITY" in (m[0].get("content") or "")][-1]
        text = "\n".join(m.get("content") or "" for m in prompt)
        return int(r.headers["X-Chat-ID"]), {n for n in FILES if MARK[n] in text}, text
    return ask, {n: i for n, (i, _) in docs.items()}


@pytest.mark.parametrize("question", [PT, "What does this letter want from me?", "Is this real or a scam?"])
def test_a_question_about_the_letter_just_added_gets_that_letter_alone(chat, question):
    ask, ids = chat
    _, given, _ = ask(question, fresh_document_ids=[ids["fine-pt.txt"]])
    assert given == {"fine-pt.txt"}


def test_the_next_question_about_this_letter_stays_with_the_only_source_of_the_answer_before(chat):
    ask, ids = chat
    chat_id, given, _ = ask(PT, fresh_document_ids=[ids["fine-pt.txt"]])
    assert given == {"fine-pt.txt"}
    _, given, text = ask("Is this letter real?", chat_id=chat_id)
    assert given == {"fine-pt.txt"}
    assert "only its text is given" in text
    _, given, _ = ask("And how much is it?", chat_id=chat_id)
    assert given == {"fine-pt.txt"}


@pytest.mark.parametrize("question", ["Summarize all my letters", "What do my documents say about payments?",
                                      "And what about the Northfield warning?"])
def test_a_broad_question_or_another_subject_gets_every_letter_again(chat, question):
    ask, ids = chat
    chat_id, given, _ = ask(PT, fresh_document_ids=[ids["fine-pt.txt"]])
    assert given == {"fine-pt.txt"}
    _, given, _ = ask(question, chat_id=chat_id)
    assert given == set(FILES)


def test_a_question_with_no_letter_in_front_of_it_searches_every_letter(chat):
    ask, _ = chat
    _, given, _ = ask("When do I have to pay the dentist?")
    assert given == set(FILES)


def test_a_file_named_in_the_question_is_read_alone(chat):
    ask, _ = chat
    _, given, _ = ask("What is zahnarzt-rechnung.txt about?")
    assert given == {"zahnarzt-rechnung.txt"}


def test_the_dates_list_of_the_prompt_holds_the_dates_of_that_letter_alone():
    dates = [{"filename": "fine-pt.txt", "date": "2027-01-15"}, {"filename": "fine-ar.txt", "date": "2026-12-20"}]
    assert one_letter.dates_block(dates, {"fine-pt.txt"}, lambda ds: ",".join(d["date"] for d in ds)) == "2027-01-15"
    assert one_letter.dates_block(dates, {"zahnarzt-rechnung.txt"}, lambda ds: "never") == ""
