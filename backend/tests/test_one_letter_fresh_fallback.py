"""A client that sends no list of the uploads it showed (the phone apps) gets, in a chat without an answer, the user's
documents of the last minutes as "the letter just added" (this_document.fresh_documents). With several such documents
and a question about another subject, that held the answer to the new letters: the scenario run (A/A of 30 Dec 2026)
asked "Wie lange ist meine Kündigungsfrist für die Wohnung?" within ten minutes of adding twenty letters, the lease was
left out, and the answer gave the notice period of the job offer, one of the newest letters (services/one_letter.py)."""
import uuid
from datetime import datetime, timedelta

import pytest

from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)

LETTERS = {
    # the lease: added long ago; its beginning does not hold the words of the question
    "Mietvertrag_Rheinstrasse_14.pdf": "Mietvertrag über die Räume Rheinstraße 14 in Rheinstadt, 2. Obergeschoss links.\n"
                                       "§ 9 Kündigung: Die Kündigungsfrist für die Wohnung beträgt drei Monate.",
    # the newest letters
    "Offer_Letter_Bright_Harbor.pdf": "Arbeitsvertrag Bright Harbor: Kündigungsfrist 28 Tage in der Probezeit.",
    "Scan_Bank_Entgelte.pdf": "Ihre Bank ändert die Kontoführungsentgelte ab dem 1. Februar 2027.",
    "Steuerbescheid_2025.pdf": "Bescheid für 2025 über Einkommensteuer: Nachzahlung 4.122,00 EUR.",
}
MARK = {"Mietvertrag_Rheinstrasse_14.pdf": "drei Monate", "Offer_Letter_Bright_Harbor.pdf": "28 Tage",
        "Scan_Bank_Entgelte.pdf": "Kontoführungsentgelte", "Steuerbescheid_2025.pdf": "4.122,00"}
NEW = ("Offer_Letter_Bright_Harbor.pdf", "Scan_Bank_Entgelte.pdf", "Steuerbescheid_2025.pdf")
QUESTION = "Wie lange ist meine Kündigungsfrist für die Wohnung?"


def _add(ws_id, name, minutes_ago):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        user_id = db.query(models.Workspace.user_id).filter(models.Workspace.id == ws_id).scalar()
        d = models.Document(workspace_id=ws_id, filename=name, filepath=f"/d/{uuid.uuid4().hex[:8]}_{name}",
                            file_type="pdf", status=models.DocStatus.INDEXED, added_by=user_id,
                            created_at=datetime.utcnow() - timedelta(minutes=minutes_ago))
        db.add(d)
        db.commit()
        return d.id, d.filepath
    finally:
        db.close()


def _chat(env, monkeypatch, new):  # noqa: F811
    client, headers, ws_id, seen, reply, history = env
    from app.api import chat as chat_module
    from app.services import retrieval_plan
    docs = {n: _add(ws_id, n, 1 if n in new else 600) for n in LETTERS}
    pieces = [{"id": f"{n}_c1", "content": text, "metadata": {"file_name": n, "chunk": 1, "source": docs[n][1]}}
              for n, text in LETTERS.items()]
    # a small workspace goes to the model whole: the search gives every letter
    monkeypatch.setattr(retrieval_plan, "retrieve", lambda rag, **k: ([dict(p) for p in pieces], []))
    # the beginning of each letter: its first line
    monkeypatch.setattr(chat_module, "_document_heads", lambda results, *a, **k: {
        r["metadata"]["file_name"]: r["content"].split("\n")[0] for r in results})
    body = {"workspace_id": ws_id, "stream": False, "model": "m", "language": "de"}

    def ask(message, **extra):
        r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": message, **extra})
        assert r.status_code == 200, r.text
        prompt = [m for m in seen if m and "CORE IDENTITY" in (m[0].get("content") or "")][-1]
        text = "\n".join(m.get("content") or "" for m in prompt)
        return {n for n in LETTERS if MARK[n] in text}
    return ask, {n: i for n, (i, _) in docs.items()}


def test_several_new_letters_and_a_question_about_another_subject_keep_every_letter(env, monkeypatch):  # noqa: F811
    ask, _ = _chat(env, monkeypatch, NEW)
    assert "Mietvertrag_Rheinstrasse_14.pdf" in ask(QUESTION)


def test_the_page_that_names_no_upload_keeps_every_letter_too(env, monkeypatch):  # noqa: F811
    ask, _ = _chat(env, monkeypatch, NEW)
    assert ask(QUESTION, fresh_document_ids=[]) == set(LETTERS)


# one photo from the phone, then "what is this?" (Persian escaped, scripts/check-languages.py)
WHAT_IS_THIS = ["Was ist das?", "\u0627\u06cc\u0646 \u0686\u06cc\u0633\u062a\u061f", "Bu nedir?", "What is this?",
                "Bis wann muss ich das bezahlen?"]


@pytest.mark.parametrize("question", WHAT_IS_THIS)
def test_one_new_letter_is_still_the_letter_of_a_question_without_an_object(env, monkeypatch, question):  # noqa: F811
    ask, _ = _chat(env, monkeypatch, ("Steuerbescheid_2025.pdf",))
    assert ask(question) == {"Steuerbescheid_2025.pdf"}


def test_several_new_letters_and_a_question_about_this_letter_stay_with_the_new_letters(env, monkeypatch):  # noqa: F811
    ask, _ = _chat(env, monkeypatch, NEW)
    assert ask("Was will dieser Brief von mir?") == set(NEW)
