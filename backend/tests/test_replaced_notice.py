"""A letter that a later one replaced is left out as a whole, and when the question names it the chat itself says so in
front of the answer, with what it asked for. The model never reads or states the old amount of that letter."""
import json
import uuid

import pytest

from app.services import replaced_notice as rn
from app.services.rag_service import rag_service

HEAD = "Praxis für Zahnheilkunde\nDr. Henrike Wollgast\nLindenallee 31, 49999 Birkenfelde\n"
OLD = [HEAD + "Anschrift der Abrechnungsstelle: Postfach 2210.",
       "Rechnungsdatum: 12.10.2026\nRechnungsnummer: ZW-2026-0614\nGesamtbetrag 238,70 Euro. Bitte zahlen Sie 238,70 Euro bis zum 10.12.2026.",
       "Bankverbindung: Ärztebank Seestadt. Kontoinhaber ist die Praxis."]
NEW = [HEAD + "Rechnungsdatum: 26.10.2026\nRechnungsnummer: ZW-2026-0659\n"
       "Unsere Rechnung über 238,70 Euro wird storniert. Diese Rechnungskorrektur ersetzt die Rechnung ZW-2026-0614 vom 12.10.2026. Der richtige Betrag ist 196,30 Euro."]
NO_FACTS = [HEAD + "Rechnungsdatum: 02.10.2026\nRechnungsnummer: ZW-2026-0599\nPosten A 10,00 Euro\nPosten B 20,00 Euro"]
NEW_2 = [HEAD + "Rechnungsdatum: 20.10.2026\nRechnungsnummer: ZW-2026-0640\n"
         "Diese Rechnung ersetzt die Rechnung ZW-2026-0599 vom 02.10.2026. Zu zahlen sind 25,00 Euro."]
STATEMENT = [HEAD + "Datum: 20.10.2026\nOffene Posten", "Rechnung ZW-2026-0614 238,70 Euro\nRechnung ZW-2026-0588 41,00 Euro"]
FILES = {"06-zahnarzt.pdf": OLD, "07-storno.pdf": NEW, "04-alt.pdf": NO_FACTS, "05-neu.pdf": NEW_2}


# ---- the text ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("code", sorted(rn.TEXTS))
def test_ten_languages(code):
    assert len(rn.TEXTS) == 14 and rn.TEXTS["id"][0] == "{file} telah digantikan oleh [{by}]." and rn.TEXTS["hi"][0].startswith("{file} की जगह अब [{by}]")
    full = rn.line("06-zahnarzt.pdf", "07-storno.pdf", "\n".join(OLD), code)
    short = rn.line("04-alt.pdf", "05-neu.pdf", "\n".join(NO_FACTS), code)
    assert "06-zahnarzt.pdf" in full and "[" in full and "07-storno.pdf" in full and "238,70 EUR" in full and "2026" in full
    assert "{" not in full + short and "04-alt.pdf" in short and "05-neu.pdf" in short and "Euro" not in short
    for text in (full, short, full + "\n\n" + short):  # an earlier answer is read again without the notice
        assert rn.strip(text + "\n\nDie Antwort.") == "Die Antwort."
    assert rn.strip("") == ""


def test_the_notice_in_english_and_german():
    assert rn.notice([("06-zahnarzt.pdf", "07-storno.pdf", "\n".join(OLD))], "en") == (
        "06-zahnarzt.pdf was replaced by [07-storno.pdf]. It asked for 238,70 EUR by 10 December 2026; that is no longer due.\n\n")
    assert rn.notice([("06-zahnarzt.pdf", "07-storno.pdf", "\n".join(OLD))], "de-AT").startswith(
        "06-zahnarzt.pdf wurde durch [07-storno.pdf] ersetzt. Verlangt wurden darin 238,70 EUR bis zum 10.12.2026;")
    assert rn.notice([("a.pdf", "b.pdf", "")], "xx") == "a.pdf was replaced by [b.pdf].\n\n"
    assert rn.notice([], "en") == ""


def test_facts_only_when_there_is_exactly_one():
    assert rn.facts("\n".join(OLD)) == ("238,70 EUR", "2026-12-10")
    assert rn.facts("\n".join(NO_FACTS)) is None
    assert rn.facts("Bitte zahlen Sie 10,00 Euro bis zum 10.12.2026. Bitte zahlen Sie 20,00 Euro bis zum 10.01.2027.") is None


def test_the_old_amount_is_taken_out_of_the_valid_letter_for_the_model():
    old = "\n".join(OLD)
    assert rn.without_old_amount(NEW[0], old, NEW[0]) == NEW[0].replace("238,70 Euro", "…")
    same = "Korrigierte Rechnung. Bitte zahlen Sie 238,70 Euro bis zum 20.12.2026."
    assert rn.without_old_amount(same, old, same) == same  # only the address was wrong: the amount is valid
    assert rn.without_old_amount(NEW[0], "\n".join(NO_FACTS), NEW[0]) == NEW[0]


def test_an_answer_that_only_looks_like_a_notice_stays():
    for text in ("The roof was replaced by Anna. It asked for 5.", "07.pdf says: a.pdf was replaced by [b.pdf]. More."):
        assert rn.strip(text) == text


# ---- the chat ------------------------------------------------------------------------------------------------------
@pytest.fixture
def chat(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import auth, chat as chat_module
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    db = SessionLocal()
    user = models.User(username=f"notice_{uuid.uuid4().hex[:8]}", hashed_password=auth.get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="t", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id, user_id = ws.id, user.id
    col = rag_service.get_or_create_collection(ws_id, user_id)
    for name, pages in FILES.items():
        db.add(models.Document(workspace_id=ws_id, filename=name, filepath=f"/data/{name}", file_type="pdf",
                               status=models.DocStatus.INDEXED))
        col.add(ids=[f"{name}_p0_c{i}" for i in range(len(pages))], documents=pages,
                metadatas=[{"source": f"/data/{name}", "file_name": name, "page": 0, "chunk": i + 1} for i in range(len(pages))],
                embeddings=[[1.0, float(i)] for i in range(len(pages))])
    db.commit()
    tokens = {"window": auth.create_access_token({"sub": user.username}),
              "phone": auth.create_access_token({"sub": user.username, "kind": auth.PHONE_KIND, "pw": auth.password_tag(user)})}
    db.close()
    prompts, reply, broken = [], {"text": "The new bill says 196,30 Euro."}, {"on": False}
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None)
    monkeypatch.setattr("app.core.netguard.model_host", lambda *a, **k: "")   # the model runs on this PC (asked for a phone)
    monkeypatch.setattr("app.services.llm_service.llm_service.generate_embeddings", lambda *a, **k: [1.0, 0.0])

    def model(m, messages, stream=False, *a, **k):
        prompts.append("\n".join(x["content"] for x in messages))
        if broken["on"]:
            def fail():
                raise RuntimeError("no")
                yield ""
            return fail()
        return iter([reply["text"][i:i + 5] for i in range(0, len(reply["text"]), 5)]) if stream else {"message": {"content": reply["text"]}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)

    def ask(message, language="en", stream=False, token="window", chat_id=None):
        r = client.post("/api/v1/chat/", headers={"Authorization": f"Bearer {tokens[token]}"}, json={
            "workspace_id": ws_id, "message": message, "stream": stream, "model": "m", "language": language, "chat_id": chat_id})
        assert r.status_code == 200, r.text
        s = SessionLocal()
        saved = (s.query(models.Message).filter(models.Message.chat_id == int(r.headers["X-Chat-ID"]),
                                                models.Message.role == "assistant").order_by(models.Message.id.desc()).first())
        out = {"shown": r.text if stream else r.json()["response"], "saved": saved.content if saved else None,
               "sources": json.loads(saved.sources) if saved and saved.sources else {}, "prompt": prompts[-1],
               "chat_id": int(r.headers["X-Chat-ID"])}
        s.close()
        return out
    ask.reply, ask.broken = reply, broken
    yield ask
    rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


NOTICE = "06-zahnarzt.pdf was replaced by [07-storno.pdf]. It asked for 238,70 EUR by 10 December 2026; that is no longer due.\n\n"


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("token", ["window", "phone"])
def test_the_notice_stands_in_front_of_the_shown_and_the_saved_answer(chat, stream, token):
    out = chat("Amount and deadline of 06-zahnarzt.pdf?", stream=stream, token=token)
    assert out["shown"] == out["saved"] == NOTICE + chat.reply["text"]  # exported and copied is the saved or shown answer
    # the model reads nothing of the old letter, only that it was replaced; the valid letter is a source
    assert "238,70" not in out["prompt"] and "196,30 Euro" in out["prompt"]
    assert "10.12.2026" not in out["prompt"] and "Postfach 2210" not in out["prompt"] and "Ärztebank" not in out["prompt"]
    assert "06-zahnarzt.pdf was replaced by 07-storno.pdf" in out["prompt"]
    assert any("07-storno.pdf" in label for label in out["sources"]["ws"])


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("code", sorted(rn.TEXTS))
def test_the_notice_is_in_the_interface_language_when_the_question_has_none(chat, code, stream):
    # 2.8 (owner): the answer and its notices follow the language of the question when it is one of the app's
    # languages (chat.notice_language); a question with no words of a language keeps the interface language
    out = chat("06-zahnarzt.pdf?", language=code, stream=stream)
    assert out["saved"].startswith(rn.line("06-zahnarzt.pdf", "07-storno.pdf", "\n".join(OLD), code) + "\n\n")
    assert out["saved"].endswith(chat.reply["text"]) and out["shown"] == out["saved"]


@pytest.mark.parametrize("ui", ["de", "fa"])
def test_the_notice_follows_the_language_of_the_question_not_the_interface(chat, ui):
    out = chat("Amount and deadline of 06-zahnarzt.pdf?", language=ui)
    assert out["saved"].startswith(rn.line("06-zahnarzt.pdf", "07-storno.pdf", "\n".join(OLD), "en") + "\n\n")
    assert out["sources"]["language"] == "en"
    assert chat("Was steht in 06-zahnarzt.pdf und wann ist das fällig?", language="en")["saved"].startswith("06-zahnarzt.pdf wurde")


def test_without_an_interface_language_the_language_of_the_question(chat):
    assert chat("Was steht in 06-zahnarzt.pdf und wann ist das fällig?", language=None)["saved"].startswith("06-zahnarzt.pdf wurde")


def test_several_replaced_letters_and_one_without_facts(chat):
    out = chat("Compare 04-alt.pdf and 06-zahnarzt.pdf")
    assert out["saved"].startswith("04-alt.pdf was replaced by [05-neu.pdf].\n\n" + NOTICE)


def test_a_letter_the_question_does_not_name_gets_no_notice(chat):
    out = chat("What is in the file of the dentist?")
    assert out["saved"] == chat.reply["text"] and "Postfach 2210" not in out["prompt"]
    assert chat("What does 07-storno.pdf say?")["saved"] == chat.reply["text"]


def test_the_next_question_does_not_give_the_notice_to_the_model(chat):
    first = chat("Amount and deadline of 06-zahnarzt.pdf?")
    chat.reply["text"] = "Yes."
    second = chat("Is 07-storno.pdf the right one?", chat_id=first["chat_id"])
    assert "It asked for" not in second["prompt"] and "The new bill says 196,30 Euro." in second["prompt"]


def test_the_valid_letter_is_a_source_also_when_the_model_found_nothing(chat):
    chat.reply["text"] = "I could not find this in the documents."
    out = chat("Amount and deadline of 06-zahnarzt.pdf?")
    assert any("07-storno.pdf" in label for label in out["sources"]["ws"])


def test_a_failed_answer_is_not_saved_as_a_notice_alone(chat):
    chat.broken["on"] = True
    out = chat("Amount and deadline of 06-zahnarzt.pdf?", stream=True)
    assert out["saved"] is None and "Error generating" in out["shown"] and "It asked for" not in out["shown"]


def test_when_nothing_matches_well_the_valid_letter_stays(chat, monkeypatch):
    from app.services import source_quality
    monkeypatch.setattr(source_quality, "no_good_source", lambda *a, **k: {"kind": "no_good_source", "signal": "vector", "score": 0.1})
    out = chat("Amount and deadline of 06-zahnarzt.pdf?")
    assert "NO GOOD SOURCE" not in out["prompt"] and "196,30" in out["prompt"] and out["saved"].startswith(NOTICE)


# ---- which letters ---------------------------------------------------------------------------------------------------
def test_a_list_of_several_bills_is_judged_by_its_passage_only():
    from app.api.chat import _mark_replaced
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 8
    col = rag_service.get_or_create_collection(ws_id, user_id)
    try:
        for name, pages in (("a", STATEMENT), ("b", OLD), ("c", NEW)):
            col.add(ids=[f"{name}{i}" for i in range(len(pages))], documents=pages,
                    metadatas=[{"source": f"/d/{name}", "page": 0, "chunk": i + 1} for i in range(len(pages))],
                    embeddings=[[1.0, float(i)] for i in range(len(pages))])
        res = [{"id": "a0", "content": STATEMENT[0], "metadata": {"source": "/d/a"}},
               {"id": "b0", "content": OLD[0], "metadata": {"source": "/d/b"}}]
        out = {r["id"]: r for r in _mark_replaced(res, ws_id, user_id)}
        assert not out["a0"].get("replaced_by") and out["b0"]["replaced_by"] == "c" and out["b0"]["replaced_text"] == "\n".join(OLD)
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")
