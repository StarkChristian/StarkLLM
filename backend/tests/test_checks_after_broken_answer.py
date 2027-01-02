"""A streamed answer whose model stream breaks off still gets the notes after the answer (answer_repair.after_break)."""
import requests

import app.api.chat as chat_module
from app.db import models
from app.db.session import SessionLocal
from app.services import answer_repair, llm_service
from test_leading_scam_and_self_talk_281 import BILL, BILL_TEXT, FAKE, FAKE_TEXT, _passage, chat_env  # noqa: F401

LIST = f"You have {BILL}, a payment reminder, and {FAKE}, a reminder from Lumenwerk."


def _breaking(prompts, text):
    """A model whose stream breaks off after text (the connection to Ollama aborted), as llm_service raises it."""
    def model(model_name, messages, *a, stream=False, **k):
        prompts.append(messages)

        def pieces():
            for i in range(0, len(text), 9):
                yield text[i:i + 9]
            e = requests.exceptions.ChunkedEncodingError("Connection broken: ConnectionAbortedError(10053)")
            raise llm_service._transport_error(model_name, e, 300) or e
        return pieces() if stream else {"message": {"content": text}}
    return model


def _stored(chat_id):
    db = SessionLocal()
    try:
        m = (db.query(models.Message).filter(models.Message.chat_id == chat_id, models.Message.role == "assistant")
             .order_by(models.Message.id.desc()).first())
        return m.content if m else ""
    finally:
        db.close()


def _ask(chat_env, monkeypatch, text):
    state, prompts, store, ask = chat_env
    store({FAKE: FAKE_TEXT, BILL: BILL_TEXT})
    state["found"] = [_passage(FAKE, FAKE_TEXT, 0.7), _passage(BILL, BILL_TEXT, 0.5)]
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", _breaking(prompts, text))
    shown, _, chat_id = ask("Which documents do I have? Answer in one sentence.", stream=True)
    return shown, _stored(chat_id)


def test_a_partial_answer_that_uses_the_scam_letter_keeps_the_line_after_it(chat_env, monkeypatch):
    shown, stored = _ask(chat_env, monkeypatch, LIST)
    assert stored.startswith(LIST)
    assert f"[{FAKE}]" in stored[len(LIST):] and "signs of a scam" in stored[len(LIST):]
    assert "signs of a scam" in shown and shown.index("signs of a scam") < shown.index("Error generating response")


def test_a_stream_that_breaks_before_any_text_gets_no_note(chat_env, monkeypatch):
    shown, stored = _ask(chat_env, monkeypatch, "")
    assert "signs of a scam" not in shown and stored == ""


def test_a_failing_note_never_costs_what_was_shown():
    class Ct:
        def _after_notes(self, said):
            raise ValueError("broken check")
    assert answer_repair.after_break(Ct(), "You have two documents.") == ""
    assert answer_repair.after_break(Ct(), "  ") == ""
