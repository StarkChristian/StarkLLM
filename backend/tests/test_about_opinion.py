"""Owner, 28 Dec 2026 (Mac, qwen2.5:1.5b, web search on): "YOUR OPINION ABOUT STARKLLM" was no question about the app
(about_question.py knew no kind for it). So the web search ran for it and hit a human check, and the model answered
"As an AI language model, I do not hold personal opinions", with nothing about StarkLLM. Such a question is now the kind
"opinion": it gets the ready, factual text of about_data (what the app does, that the model can be wrong, what to try),
no web search and no search of the documents. Persian and Arabic are written with escapes (scripts/check-languages.py).
"""
import re

import pytest

from app.services import about_facts, about_question
from test_current_info_28 import env  # noqa: F401  (the whole way of the chat, with web search and a fake model)

FA_OPINION = "\u0646\u0638\u0631\u062a \u062f\u0631\u0628\u0627\u0631\u0647 StarkLLM \u0686\u06cc\u0647\u061f"  # "What's your opinion about StarkLLM?"
FA_GOOD = "\u0627\u0633\u062a\u0627\u0631\u06a9 \u0627\u0644 \u0627\u0644 \u0627\u0645 \u062e\u0648\u0628\u0647\u061f"  # "Is StarkLLM good?", name in Persian letters
AR_OPINION = "\u0645\u0627 \u0631\u0623\u064a\u0643 \u0641\u064a StarkLLM\u061f"  # "What do you think of StarkLLM?"

OPINION = [
    ("en", "YOUR OPINION ABOUT STARKLLM"),
    ("en", "What do you think of StarkLLM?"),
    ("en", "Is StarkLLM any good?"),
    ("en", "How good is this app?"),
    ("en", "Should I use StarkLLM?"),
    ("de", "Was h\u00e4ltst du von StarkLLM?"),
    ("de", "Wie ist Ihre Meinung \u00fcber StarkLLM?"),
    ("de", "Ist StarkLLM gut?"),
    ("de", "Lohnt sich StarkLLM?"),
    ("fa", FA_OPINION),
    ("fa", FA_GOOD),
    ("ar", AR_OPINION),
    ("es", "\u00bfQu\u00e9 opinas de StarkLLM?"),
    ("fr", "Que penses-tu de StarkLLM ?"),
    ("it", "Cosa pensi di StarkLLM?"),
    ("pt", "O que voc\u00ea acha do StarkLLM?"),
    ("ru", "\u0427\u0442\u043e \u0442\u044b \u0434\u0443\u043c\u0430\u0435\u0448\u044c \u043e StarkLLM?"),
    ("tr", "StarkLLM hakk\u0131nda ne d\u00fc\u015f\u00fcn\u00fcyorsun?"),
    ("hi", "StarkLLM \u0915\u0947 \u092c\u093e\u0930\u0947 \u092e\u0947\u0902 \u0906\u092a\u0915\u0940 \u0915\u094d\u092f\u093e \u0930\u093e\u092f \u0939\u0948?"),
    ("id", "Apa pendapat kamu tentang StarkLLM?"),
    ("zh", "\u4f60\u89c9\u5f97StarkLLM\u600e\u4e48\u6837\uff1f"),
    ("ja", "StarkLLM\u306b\u3064\u3044\u3066\u3069\u3046\u601d\u3044\u307e\u3059\u304b\uff1f"),
]

# an opinion on something of the user is no question about the app
NOT_ABOUT_APP = [
    "What do you think of this letter?",
    "Your opinion about the contract?",
    "Is the offer good?",
    "Should I pay this bill?",
    "Was h\u00e4ltst du von dem Angebot?",
    "Ist der Vertrag gut?",
    "\u0646\u0638\u0631\u062a \u062f\u0631\u0628\u0627\u0631\u0647 \u0627\u06cc\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0686\u06cc\u0647\u061f",  # "... about this contract?"
    "\u0645\u0627 \u0631\u0623\u064a\u0643 \u0641\u064a \u0647\u0630\u0627 \u0627\u0644\u0639\u0642\u062f\u061f",  # "... of this contract?"
    "\u4f60\u89c9\u5f97\u8fd9\u5c01\u4fe1\u600e\u4e48\u6837\uff1f",  # "What do you think of this letter?"
]


@pytest.mark.parametrize("code,question", OPINION)
def test_an_opinion_about_the_app_is_a_question_about_the_app(code, question):
    found = about_question.find(question)
    assert found and found.kinds == ("opinion",) and found.code == code and found.pure
    assert about_question.only_about_app(question)  # no search of the documents, no web search


@pytest.mark.parametrize("question", NOT_ABOUT_APP)
def test_an_opinion_about_a_document_is_not(question):
    assert about_question.find(question) is None


@pytest.mark.parametrize("code", sorted(about_facts.DATA))
def test_the_ready_text_is_short_factual_and_ends_with_what_to_try(code):
    text = about_facts.ready("opinion", code, about_facts.model_info("qwen2.5:1.5b"))
    assert text == about_facts.text("opinion", code) and about_facts.APP in text
    parts = [p for p in re.split("(?<=[.!?\u061f\u0964])\\s+|(?<=[\u3002])", text) if p.strip()]
    assert 3 <= len(parts) <= 4, parts
    english = about_facts.text("opinion", "en").lower()
    assert "add a letter and ask me about it" in english
    for claim in ("safe", "secure", "compliant", "best", "private"):
        assert claim not in english


@pytest.mark.parametrize("answer", [
    "As an AI language model, I do not hold personal opinions or beliefs.",
    "StarkLLM is the safest and best assistant there is, fully compliant.",
])
def test_the_model_s_own_opinion_is_replaced_by_the_ready_text(answer):
    turn = about_question.turn("Your opinion about StarkLLM?", about_facts.model_info("qwen2.5:1.5b"))
    assert turn.check(answer) == about_facts.text("opinion", "en")


def test_a_second_question_in_the_message_is_still_answered_by_the_model():
    turn = about_question.turn("What do you think of StarkLLM? And when is my rent due?", about_facts.model_info("gemma3:4b"))
    assert turn is None or not turn.found.pure


@pytest.mark.parametrize("language,question", [("en", "YOUR OPINION ABOUT STARKLLM"), ("de", "Was h\u00e4ltst du von StarkLLM?"),
                                               ("fa", FA_OPINION)])
def test_the_chat_answers_from_the_facts_without_a_web_search(env, language, question):  # noqa: F811
    ask, seen, _ = env
    r, saved = ask(question, use_web_search=True, language=language)
    assert seen["searched"] == [] and seen["net"] == []  # no search service is asked, nothing leaves the PC
    assert "ABOUT THIS APP" in seen["prompt"]
    assert r.text.strip() == about_facts.text("opinion", language) == saved["content"].strip()
