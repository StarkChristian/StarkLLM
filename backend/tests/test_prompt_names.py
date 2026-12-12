"""The names of the prompt's parts ("Retrieved Workspace Context") never reach the user."""
import os

import pytest

from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer

NAME = "retrieved workspace context"


def streamed(text, language=None, step=7):
    s = AnswerSanitizer("", language)
    return "".join(s.feed(text[i:i + step]) for i in range(0, len(text), step)) + s.finish()


@pytest.mark.parametrize("answer", [
    "According to the Retrieved Workspace Context, the invoice is due on 5 December.",
    'Based on the "Retrieved Workspace Context", you owe 84.20 EUR.',
    "**Retrieved Workspace Context** says that the contract ends in March.",
    "The invoice is not in the 'Retrieved Workspace Context' provided.",
    "I found two letters.\n\n--- Retrieved Workspace Context ---\nThe first one is from the bank.",
    "I looked at the retrieved  workspace context. It names one bill.",
])
def test_an_answer_never_names_it(answer):
    for out in (sanitize_answer(answer), streamed(answer)):
        assert NAME not in " ".join(out.lower().split()) and out.strip(), out
        assert "\"\"" not in out and "''" not in out and "****" not in out


def test_the_sentence_still_reads_well():
    assert sanitize_answer("According to the Retrieved Workspace Context, the invoice is due on 5 December.") \
        == "According to your documents, the invoice is due on 5 December."
    assert sanitize_answer("Retrieved Workspace Context names one bill.") == "Your documents names one bill."
    assert sanitize_answer("--- Retrieved Workspace Context ---\nThe bill is due today.") == "The bill is due today."


@pytest.mark.parametrize("language,meant", [("German", "Ihren Dokumenten"), ("French", "vos documents"), ("Spanish", "sus documentos"),
                                            ("Italian", "i Suoi documenti"), ("Turkish", "belgeleriniz")])
def test_in_the_language_of_the_answer(language, meant):
    out = sanitize_answer("Laut dem Retrieved Workspace Context: 84,20 EUR.", language=language)
    assert meant in out and NAME not in out.lower()


def test_other_text_stays_as_it_is():
    for text in ("The context of the letter is a claim.", "Passages of the book are marked.", "Put the machine into safe MODE.",
                 "In this context, the deadline is 5 December."):
        assert sanitize_answer(text) == text


def test_the_prompt_has_no_name_that_looks_like_a_document():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "app", "api", "chat.py"), encoding="utf-8") as f:
        assert NAME not in f.read().lower()
    # the system prompt is written in services/chat_pipeline/
    folder = os.path.join(here, "app", "services", "chat_pipeline")
    for name in os.listdir(folder):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                assert NAME not in f.read().lower(), name
