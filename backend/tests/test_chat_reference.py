"""A question that the chat itself answers gets no "not in your documents" notice (services/chat_reference.py).

German 32-turn chat, 20 Dec 2026: 8 of 32 answers began with "In Ihren Dokumenten keine Informationen ...", then added
up earlier turns. No model, no network."""
from types import SimpleNamespace

import pytest

from app.services import chat_reference, source_quality

EARLIER = [("assistant", "Gut."), ("user", "Die Arbeitsplatte kostet 1200 Euro, der Rabatt ist 10 Prozent.")]


def ct(message, earlier=EARLIER, monkeypatch=None):
    return SimpleNamespace(req=SimpleNamespace(message=message), chat_obj=object(), question_id=1, db=None, _rows=earlier)


@pytest.fixture(autouse=True)
def rows(monkeypatch):
    monkeypatch.setattr(chat_reference, "_earlier", lambda c: list(c._rows))


@pytest.mark.parametrize("message", [
    "Was haben wir für Samstag entschieden?", "Wie viel bleibt dann übrig?", "Wie viel ist es insgesamt?",
    "Was hast du vorhin gesagt?", "What did we decide earlier?", "How much is left?", "How much is it in total?",
    "Qu'avons-nous décidé tout à l'heure ?", "Combien il reste ?", "¿Cuánto queda?", "¿Qué decidimos antes?",
    "Quanto resta?", "Cosa abbiamo deciso poco fa?", "Az önce ne karar verdik?", "Toplam ne kadar?", "我们刚才决定了什么？",
    "还剩多少？", "さっき何を決めましたか？", "合計はいくらですか？",
    "\u0645\u0627\u0630\u0627 \u0642\u0631\u0631\u0646\u0627 \u0642\u0628\u0644 \u0642\u0644\u064a\u0644\u061f", "\u0643\u0645 \u064a\u062a\u0628\u0642\u0649\u061f",
    "\u0686\u0642\u062f\u0631 \u0645\u06cc\u200c\u0645\u0627\u0646\u062f\u061f", "\u0686\u0646\u062f \u0644\u062d\u0638\u0647 \u067e\u06cc\u0634 \u0686\u0647 \u062a\u0635\u0645\u06cc\u0645 \u06af\u0631\u0641\u062a\u06cc\u0645\u061f",
])
def test_questions_the_chat_answers(message):
    assert chat_reference.answers(ct(message))


@pytest.mark.parametrize("message", [
    "Was haben wir im Vertrag vereinbart?", "Wie viel bleibt von meiner Rechnung übrig?", "Wann endet mein Mietvertrag?",
    "Wie hoch ist die Miete?", "What does the letter say?", "Wer hat den Brief geschrieben?", "Wie ist das Wetter?",
])
def test_document_questions_stay_document_questions(message):
    assert not chat_reference.answers(ct(message))


def test_a_total_needs_amounts_in_the_chat_and_a_reference_needs_a_chat():
    assert not chat_reference.answers(ct("Wie viel bleibt dann übrig?", [("user", "Wir bauen eine Küche.")]))
    assert not chat_reference.answers(ct("Was haben wir entschieden?", []))
    assert not chat_reference.answers(ct("Wie viel bleibt dann übrig?", [("assistant", "Es sind 300 Euro.")]))


def test_words_the_chat_uses_are_not_missing_from_the_documents():
    terms = ["Arbeitsplatte", "Dunstabzugshaube"]
    assert chat_reference.unseen(ct("Wie breit ist die Arbeitsplatte oder die Dunstabzugshaube?"), terms) == ["Dunstabzugshaube"]
    assert chat_reference.unseen(ct("Was haben wir entschieden zur Dunstabzugshaube?"), terms) == []
    assert chat_reference.unseen(ct("Wie breit ist die Dunstabzugshaube?", []), terms) == terms


def test_never_raises_without_a_chat():
    broken = SimpleNamespace(req=SimpleNamespace(message="Was haben wir entschieden?"), chat_obj=None, question_id=None, db=None)
    chat_reference._earlier = lambda c: (_ for _ in ()).throw(RuntimeError("no database"))
    assert chat_reference.answers(broken) is False
    assert chat_reference.unseen(broken, ["Arbeitsplatte"]) == ["Arbeitsplatte"]


def test_no_notice_for_a_question_the_chat_answers_but_one_for_a_document_question():
    weak = [{"_rerank_score": 0.01, "content": "x"}]
    msg = "Wie viel bleibt von unserem Budget?"
    assert source_quality.no_good_source(weak, msg, strict_document_mode=False)  # without the chat: "unser" asks for the documents
    assert source_quality.no_good_source(weak, msg, strict_document_mode=False, chat_answers=True) is None
    assert source_quality.no_good_source(weak, "Wie hoch ist meine Miete?", strict_document_mode=False, chat_answers=False)
