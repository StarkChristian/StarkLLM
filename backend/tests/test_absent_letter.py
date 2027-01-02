"""A question about an amount of one letter the user does not have here (services/absent_letter.py, api/chat.py).

2.10 on the Mac and the iPhone: "Which amount is due on the invoice TEST-4711?" in a workspace with no documents got an
invented amount eight times out of eight, with no notice. Now it is answered by rule, in the question's language and
without the model; so is a question whose reference no document of a full workspace holds. Arabic script in escapes
(docs/RULES.md, R2).
"""
import uuid

import pytest

from app.services import absent_letter
from app.services.absent_letter import asks_about_one_letter

FA_AMOUNT = "\u0645\u0628\u0644\u063a \u0641\u0627\u06a9\u062a\u0648\u0631 TEST-4711 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"

# (language of the answer, question): a detail of one letter the question points at
YES = [
    ("en", "Which amount is due on the invoice TEST-4711?"),
    ("en", "How much do I have to pay for my invoice?"),
    ("en", "When is my electricity bill due?"),
    ("de", "Welcher Betrag ist auf der Rechnung TEST-4711 f\u00e4llig?"),
    ("de", "Wie viel muss ich f\u00fcr meine Rechnung bezahlen?"),
    ("de", "Bis wann muss ich die Mahnung Nr. 88123 zahlen?"),
    ("de", "Wie viel muss ich f\u00fcr meine Stromrechnung bezahlen und bis wann?"),
    ("fa", FA_AMOUNT),
    ("fa", "\u0645\u0628\u0644\u063a \u0641\u0627\u06a9\u062a\u0648\u0631\u0645 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"),  # "my invoice"
    ("fa", "\u0633\u0631\u0631\u0633\u06cc\u062f \u0642\u0628\u0636 \u0628\u0631\u0642 \u0645\u0646 \u06a9\u06cc \u0627\u0633\u062a\u061f"),  # "my electricity bill"
    ("fa", "\u0645\u0628\u0644\u063a \u0641\u0627\u0643\u062a\u0648\u0631 TEST-4711 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"),  # Arabic kaf
    # the other languages of the app
    ("fr", "Quel montant dois-je payer pour la facture TEST-4711 ?"),
    ("es", "\u00bfCu\u00e1nto tengo que pagar por mi factura de la luz?"),
    ("it", "Quando scade la mia bolletta del gas?"),
    ("pt", "Qual \u00e9 o valor da fatura TEST-4711?"),
    ("ru", "\u0421\u043a\u043e\u043b\u044c\u043a\u043e \u043d\u0443\u0436\u043d\u043e \u0437\u0430\u043f\u043b\u0430\u0442\u0438\u0442\u044c \u043f\u043e \u0441\u0447\u0451\u0442\u0443 TEST-4711?"),
    ("hi", "\u092e\u0947\u0930\u0947 \u092c\u093f\u091c\u0932\u0940 \u0915\u0947 \u092c\u093f\u0932 \u0915\u0940 \u0930\u093e\u0936\u093f \u0915\u093f\u0924\u0928\u0940 \u0939\u0948?"),
    ("id", "Berapa jumlah tagihan listrik saya?"),
    ("tr", "Faturam\u0131n son \u00f6deme tarihi ne zaman?"),
    ("zh", "\u6211\u7684\u7535\u8d39\u8d26\u5355\u4ec0\u4e48\u65f6\u5019\u5230\u671f\uff1f"),
    ("ja", "\u8acb\u6c42\u66f8 TEST-4711 \u306e\u91d1\u984d\u306f\u3044\u304f\u3089\u3067\u3059\u304b\uff1f"),
    ("ar", "\u0643\u0645 \u0645\u0628\u0644\u063a \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 TEST-4711\u061f"),
    ("ar", "\u0645\u062a\u0649 \u064a\u062c\u0628 \u062f\u0641\u0639 \u0641\u0627\u062a\u0648\u0631\u062a\u064a\u061f"),  # "my invoice"
]

NO = [
    "What is usually on an invoice?",
    "Write an invoice for TEST-4711 over 250 euros.",
    "How much is a stamp for a letter?",
    "How much does it cost to send my letter to Spain?",
    "What was the average invoice amount in 2026?",
    "What's new in this letter?",
    "Tell me about the history of Rome.",
    "Schreib eine Rechnung Nr. 4711 \u00fcber 200 Euro.",
    "Wie lange muss man eine Rechnung aufbewahren?",
    "Wie viel kostet eine Briefmarke f\u00fcr meinen Brief?",
    "\u0628\u0631\u0646\u0627\u0645\u0647 4711 \u0686\u0642\u062f\u0631 \u0637\u0648\u0644 \u0645\u06cc\u06a9\u0634\u062f\u061f",  # "program", not "letter"
    "\u06cc\u06a9 \u0641\u0627\u06a9\u062a\u0648\u0631 TEST-4711 \u0628\u0646\u0648\u06cc\u0633 \u0628\u0627 \u0645\u0628\u0644\u063a 200",  # "write an invoice"
    "Which amount is due on the invoice TEST-4711? " + "The letter says: " + "x " * 160,  # the letter in the message
    "\u00c9cris une facture TEST-4711 de 200 euros.",
    "\u00bfQu\u00e9 suele poner en una factura?",
    "Quanto costa un francobollo per la mia lettera?",
    "\u041d\u0430\u043f\u0438\u0448\u0438 \u0441\u0447\u0451\u0442 TEST-4711 \u043d\u0430 200 \u0435\u0432\u0440\u043e.",
    "\u53d1\u7968\u4e0a\u901a\u5e38\u5199\u4ec0\u4e48\uff1f",
    "\u8acb\u6c42\u66f8\u306b\u306f\u666e\u901a\u4f55\u304c\u66f8\u3044\u3066\u3042\u308a\u307e\u3059\u304b\uff1f",
    "\u0627\u0643\u062a\u0628 \u0641\u0627\u062a\u0648\u0631\u0629 TEST-4711 \u0628\u0645\u0628\u0644\u063a 200.",
    "Bir faturada genelde ne yazar?",
]


@pytest.mark.parametrize("code,question", YES)
def test_a_detail_of_one_letter_is_found(code, question):
    assert asks_about_one_letter(question)


@pytest.mark.parametrize("question", NO)
def test_other_questions_are_not(question):
    assert not asks_about_one_letter(question)


def test_a_letter_pasted_earlier_in_the_chat_is_answered_from_the_chat():
    assert not asks_about_one_letter("How much is due on invoice TEST-4711?", told="Invoice TEST-4711, total 250 EUR")
    assert not asks_about_one_letter("How much is my invoice?", told="Here is my invoice: 80 EUR until 3 March")


def test_every_language_of_the_app_has_rules_and_both_answers():
    assert set(absent_letter.LANGUAGES) == {"en", "de", "fr", "es", "it", "pt", "ru", "hi", "id", "tr", "zh", "ja", "fa", "ar"}
    for code in absent_letter.LANGUAGES:
        assert absent_letter._RULES[code], code
        assert absent_letter.EMPTY[code].strip() and "{ref}" in absent_letter.NOT_FOUND[code], code
    assert absent_letter.text("xx") == absent_letter.EMPTY["en"]
    assert not any(ch.isdigit() for t in list(absent_letter.EMPTY.values()) + list(absent_letter.NOT_FOUND.values()) for ch in t)


def test_short_with_the_button_to_add_a_letter():
    import json
    import os
    i18n = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "i18n")
    for code in absent_letter.LANGUAGES:
        label = "Add a letter or document"
        if code != "en":
            with open(os.path.join(i18n, f"{code}.json"), encoding="utf-8") as f:
                label = json.load(f)[label]
        assert label in absent_letter.EMPTY[code] and label in absent_letter.NOT_FOUND[code], code
        assert len(absent_letter.EMPTY["en"]) < 200


def test_the_reference_keeps_its_direction():
    assert absent_letter.text("fa", "TEST-4711").count("\u2068TEST-4711\u2069") == 1


# the chat: answered by rule without the model in an empty workspace, and in a full one whose documents do not hold the
# reference; otherwise the model answers as before

@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"absent_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    seen = {"model": 0, "chunks": []}

    class Collection:  # the pieces of the workspace's documents, for the lookup of a reference
        def get(self, where_document=None, limit=10, include=None, **k):
            form = (where_document or {}).get("$contains", "")
            docs = [c for c in seen["chunks"] if form in c][:limit]
            return {"ids": [str(i) for i in range(len(docs))], "documents": docs}

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen["model"] += 1
        text = "The amount due is 250 EUR."
        return iter([text]) if stream else {"message": {"content": text}}

    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda *a, **k: Collection())
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, stream=True, **extra):
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "message": message, "stream": stream, **extra})
        assert r.status_code == 200, r.text
        return r

    def add_document(text="Invoice RE-2026-118: 84,20 EUR due on 15 March.", filename="other.pdf"):
        seen["chunks"].append(text)
        db = SessionLocal()
        db.add(models.Document(workspace_id=ws_id, filename=filename, filepath=f"/tmp/{name}-{filename}",
                               status=models.DocStatus.INDEXED))
        db.commit()
        db.close()
    yield ask, seen, add_document


@pytest.mark.parametrize("code,question", [YES[0], YES[3], ("fa", FA_AMOUNT)])
def test_an_empty_workspace_gets_the_answer_by_rule(env, code, question):
    ask, seen, _ = env
    r = ask(question, language="en")
    assert r.text == absent_letter.EMPTY[code]
    assert seen["model"] == 0, "no model call: it would guess an amount"
    assert r.headers["X-Answer-Kind"] == "rule" and r.headers["X-Sources-Mode"] == "none"


def test_without_streaming_too(env):
    ask, seen, _ = env
    assert ask(YES[3][1], stream=False).json()["response"] == absent_letter.EMPTY["de"]
    assert seen["model"] == 0


def test_a_general_question_still_goes_to_the_model(env):
    ask, seen, _ = env
    r = ask("What is usually on an invoice?")
    assert seen["model"] == 1 and "X-Answer-Kind" not in r.headers


@pytest.mark.parametrize("code,question", [YES[0], YES[3], ("fa", FA_AMOUNT)])
def test_a_reference_no_document_holds_gets_the_answer_by_rule(env, code, question):
    ask, seen, add_document = env
    add_document()  # another invoice: its amount must not be taken for TEST-4711
    r = ask(question)
    assert r.text == absent_letter.text(code, "TEST-4711")
    assert seen["model"] == 0 and r.headers["X-Answer-Kind"] == "rule"


@pytest.mark.parametrize("text,filename", [
    ("Rechnung TEST-4711 vom 2. Januar: 471,10 EUR", "letter.pdf"),
    ("Rechnung TEST 4711: 471,10 EUR", "letter.pdf"),  # written with a space by the reader of a scan
    ("Invoice: 471,10 EUR", "TEST-4711.pdf"),  # in the file name only
    ("\u0641\u0627\u06a9\u062a\u0648\u0631 TEST-\u06f4\u06f7\u06f1\u06f1", "letter.pdf"),  # Persian digits
])
def test_a_reference_a_document_holds_goes_to_the_model(env, text, filename):
    ask, seen, add_document = env
    add_document(text, filename)
    r = ask(YES[0][1])
    assert seen["model"] == 1 and "X-Answer-Kind" not in r.headers


def test_a_question_without_a_reference_in_a_full_workspace_goes_to_the_model(env):
    ask, seen, add_document = env
    add_document()
    r = ask("How much do I have to pay for my invoice?")
    assert seen["model"] == 1 and "X-Answer-Kind" not in r.headers


def test_web_search_on_is_not_answered_by_rule(env, monkeypatch):
    from app.api import chat as chat_module
    monkeypatch.setattr(chat_module, "_retrieve_web", lambda ct: _nothing())
    ask, seen, _ = env
    ask(YES[0][1], use_web_search=True)
    assert seen["model"] == 1


async def _nothing():
    return [], [], ""
