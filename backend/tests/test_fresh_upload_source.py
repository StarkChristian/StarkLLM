"""The answer to a question about the letter just added in the chat names that letter as its source.

Mac hand test, 22 Dec 2026: rechnung.png was added with the "+" of the chat, the question was "Wie viel muss ich
bezahlen?" and the answer "Sie m\u00fcssen 128,40 EUR bezahlen." was right, but no source was shown under it. The question
has no word that names documents, so it counted as "maybe about the documents", where only a file the answer names (or
shares a lot with) is listed; one shared amount was not enough. A question that this_document.py puts on the fresh
upload is a question about that document.
"""
import pytest

from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)
from test_this_document import _add

BILL = "Zahnarztpraxis Dr. Beispiel. Rechnung Nr. 2026-311. Gesamtbetrag: 128,40 EUR. Zahlbar bis 15.01.2027."
LABEL = "rechnung.png (Chunk 1)"


@pytest.fixture
def ask(env, monkeypatch):  # noqa: F811
    client, headers, ws_id, seen, reply, history = env
    from app.services.rag_service import rag_service
    new_id, path = _add(ws_id, "rechnung.png")
    _add(ws_id, "mietvertrag.pdf", minutes_ago=600)
    found = [{"id": "d1_c0", "content": BILL, "score": 0.9,
              "metadata": {"file_name": "rechnung.png", "file_path": path, "source": path, "chunk": 1}}]
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (list(found), []))

    def go(question, answer, stream=False, **extra):
        reply["text"] = answer
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "stream": stream, "model": "m", "language": "de", "message": question, **extra})
        assert r.status_code == 200, r.text
        session = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=headers).json()
        return r, [m for m in session["messages"] if m["role"] == "assistant"][-1]["sources"]
    go.new_id = new_id
    return go


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("question, answer", [
    ("Wie viel muss ich bezahlen?", "Sie m\u00fcssen 128,40 EUR bezahlen."),
    ("How much do I have to pay?", "You have to pay 128,40 EUR."),
    ("Combien dois-je payer ?", "Vous devez payer 128,40 EUR."),
])
def test_a_short_answer_about_the_fresh_upload_shows_it_as_source(ask, question, answer, stream):
    r, sources = ask(question, answer, stream=stream, fresh_document_ids=[ask.new_id])
    assert r.headers["X-Sources-Mode"] == "documents"
    assert sources["ws"] == [LABEL]


def test_an_answer_that_found_nothing_in_the_fresh_upload_shows_no_source(ask):
    _, sources = ask("Wie viel muss ich bezahlen?", "Dazu habe ich in dem Dokument nichts gefunden.",
                     fresh_document_ids=[ask.new_id])
    assert sources["ws"] == []
