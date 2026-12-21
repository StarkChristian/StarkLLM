"""A question about a kitchen, an offer or a letter is not a question about StarkLLM (services/about_question.py).

German 32-turn chat, 20 Dec 2026, two models: turn 27 began with "Ja, StarkLLM ist kostenlos und quelloffen unter der Apache
License 2.0. Der Code liegt auf GitHub." The German "sie" (she, it, they) and "ihr" are also the words for "you", so
"Was kostet sie?" (the kitchen) was read as "What do you cost?". Now a question for the price or the licence counts
only when it names the app or speaks to the assistant (du, Sie with its capital, you, ...); a follow-up only when it is the
whole message. No model, no network."""
import pytest

from app.services import about_question

KITCHEN = [
    "Was kostet sie?", "Wie viel kostet sie mich?", "Ist sie kostenlos?", "Sind sie frei?", "Muss ich für sie zahlen?",
    "Und was kostet sie, und wie lange dauert der Einbau?", "Ist sie wirklich frei, und wann kommt sie?",
    "Ist die Lieferung kostenlos?", "Ist der Code für die Tür frei?", "Welche Lizenz braucht der Elektriker?",
    "Ist der Rabatt frei wählbar?", "Wie viel kostet ihr mich?",
]


@pytest.mark.parametrize("question", KITCHEN)
def test_kitchen_questions_are_no_questions_about_the_app(question):
    assert about_question.find(question, "de") is None


@pytest.mark.parametrize("question", KITCHEN)
def test_not_even_after_a_question_about_the_app(question):
    found = about_question.find_in_chat(question, ["Wer hat dich gemacht?"], "de")
    assert found is None


def test_follow_up_must_be_the_whole_message():
    assert about_question.find("Und kostenlos?", "de", before=True).kinds == ("free",)
    assert about_question.find("Ist das kostenlos?", "de", before=True).kinds == ("free",)
    assert about_question.find("Wie lange dauert der Einbau und was kostet es?", "de", before=True) is None


@pytest.mark.parametrize("code,question", [
    ("de", "Ist StarkLLM kostenlos?"), ("de", "Bist du kostenlos?"), ("de", "Sind Sie kostenlos?"),
    ("de", "Was kostest du?"), ("en", "Are you free?"), ("en", "Is this app free?"), ("fr", "Es-tu gratuit ?"),
    ("es", "¿Eres gratis?"), ("it", "Sei gratuito?"), ("tr", "Ücretsiz misiniz?"), ("zh", "你免费吗?"),
    ("ja", "あなたは無料ですか?"), ("ar", "\u0647\u0644 \u0623\u0646\u062a \u0645\u062c\u0627\u0646\u064a\u061f"),
    ("fa", "\u0622\u06cc\u0627 \u062a\u0648 \u0631\u0627\u06cc\u06af\u0627\u0646 \u0647\u0633\u062a\u06cc\u061f"),
    ("fa", "\u0622\u06cc\u0627 \u0634\u0645\u0627 \u0631\u0627\u06cc\u06af\u0627\u0646 \u0647\u0633\u062a\u06cc\u062f\u061f"),
])
def test_real_questions_about_the_app_are_still_found(code, question):
    found = about_question.find(question, code)
    assert found and "free" in found.kinds


@pytest.mark.parametrize("code,question", [
    ("fa", "\u0622\u06cc\u0627 \u0627\u0648 \u0631\u0627\u06cc\u06af\u0627\u0646 \u0627\u0633\u062a\u061f"),
    ("en", "Is she free?"), ("fr", "Combien coûte-t-elle ?"), ("it", "Quanto costa lei?"), ("es", "¿Cuánto cuesta ella?"),
])
def test_other_languages_stay_none(code, question):
    assert about_question.find(question, code) is None
