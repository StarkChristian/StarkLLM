"""Harness idea J (23 Dec 2026): short answer shapes per kind of question, in the language of the answer.

Small models ramble, leave out the amount or bury the deadline. A question about the user's letters of the kinds
deadline, amount, summary, what-to-do or scam check gets a short guide to the points of its answer, with the point
names in the answer language (eleven languages). No letters read, a letter to write, or STARKLLM_ANSWER_TEMPLATES=off:
no guide. Arabic script in escapes.
"""
from types import SimpleNamespace

import pytest

from app.services import answer_templates as at


@pytest.fixture(autouse=True)
def _switched_on(monkeypatch):
    # off by default until measured; these tests check the stage itself, so it is on here
    monkeypatch.setenv("STARKLLM_ANSWER_TEMPLATES", "on")

LANGS = ["en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt"]


@pytest.mark.parametrize("question, kinds", [
    ("What does this letter want from me?", ["what_to_do"]),
    ("Was will die Krankenkasse von mir?", ["what_to_do"]),
    ("\u00bfQu\u00e9 tengo que hacer con esta carta?", ["what_to_do"]),
    ("Que dois-je faire maintenant ?", ["what_to_do"]),
    ("Cosa devo fare con questa lettera?", ["what_to_do"]),
    ("Bu mektup benden ne istiyor?", ["what_to_do"]),
    ("\u8fd9\u5c01\u4fe1\u8981\u6211\u505a\u4ec0\u4e48\uff1f", ["what_to_do"]),
    ("\u3053\u306e\u624b\u7d19\u3067\u4f55\u3092\u3059\u308c\u3070\u3044\u3044\u3067\u3059\u304b\uff1f", ["what_to_do"]),
    ("\u0645\u0627\u0630\u0627 \u064a\u0631\u064a\u062f\u0648\u0646 \u0645\u0646\u064a\u061f", ["what_to_do"]),
    ("\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0627\u0632 \u0645\u0646 \u0686\u0647 \u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u062f\u061f", ["what_to_do"]),
    ("O que devo fazer com esta carta?", ["what_to_do"]),
    ("Bis wann muss ich die Rechnung bezahlen?", ["deadline", "amount"]),
    ("When is the deadline for the objection?", ["deadline"]),
    ("Qual \u00e9 o prazo?", ["deadline"]),
    ("How much is the electricity bill?", ["amount"]),
    ("Is this SMS from the bank a scam?", ["scam"]),
    ("Summarize the letter from the tax office", ["summary"]),
    ("Who is the author of this book?", []),
])
def test_the_kind_of_the_question(question, kinds):
    assert at.kinds(question) == kinds


@pytest.mark.parametrize("code", LANGS)
def test_every_kind_has_its_points_in_eleven_languages(code):
    assert set(at.SHAPES[code]) == set(at.KINDS)
    for kind in at.KINDS:
        assert len(at.SHAPES[code][kind]) == len(at.SHAPES["en"][kind])
        assert all(p.strip() for p in at.SHAPES[code][kind])
    text = at.shape(["deadline", "amount"], code)
    assert text.startswith(at.FRAME) and at.SHAPES[code]["amount"][0] in text and "1) " in text


def test_the_scam_guide_never_lets_the_model_call_a_message_safe():
    assert "Never call the message safe" in at.shape(["scam"], "en")
    assert "Never call the message safe" not in at.shape(["amount"], "en")


def test_an_unknown_language_gets_english_and_no_kind_no_guide():
    assert at.SHAPES["en"]["deadline"][0] in at.shape(["deadline"], "ko")
    assert at.shape([], "en") == ""


def _turn(message, ws="Bill: pay 250.00 EUR by 15 January 2027.", language="en", **kw):
    return SimpleNamespace(**{"req": SimpleNamespace(message=message, language=language), "ws_context": ws,
                              "kb_context": "", "tools_first": False, "_tool_question": None, **kw})


def test_the_chat_gets_the_guide_only_with_letters():
    assert at.for_chat(_turn("How much is the electricity bill?"))[0].startswith(at.FRAME)
    assert at.for_chat(_turn("How much is the electricity bill?", ws="")) == []
    assert at.for_chat(_turn("How much is the electricity bill?", tools_first=True)) == []


def test_a_letter_to_write_gets_no_guide():
    assert at.for_chat(_turn("Write a letter to my landlord about the deadline")) == []


def test_the_guide_is_in_the_language_of_the_question():
    fa = "\u0645\u0628\u0644\u063a \u0642\u0628\u0636 \u0628\u0631\u0642 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"
    out = at.for_chat(_turn(fa, language="en"))
    assert out and at.SHAPES["fa"]["amount"][0] in out[0]


def test_the_switch(monkeypatch):
    monkeypatch.setenv("STARKLLM_ANSWER_TEMPLATES", "off")
    assert at.for_chat(_turn("How much is the electricity bill?")) == []
    monkeypatch.delenv("STARKLLM_ANSWER_TEMPLATES")
    assert not at.enabled() and at.for_chat(_turn("How much is the electricity bill?")) == []  # off until measured


def _fitted_turn(window):
    turn = _turn("How much is the electricity bill?")
    turn.model_name, turn.options = "m", {"num_ctx": window}
    turn.req.provider, turn.req.base_url = "ollama", None
    return turn


def test_the_guide_goes_at_the_end_of_the_last_words_when_it_fits():
    msgs = [{"role": "system", "content": "S"}, {"role": "user", "content": "Q"},
            {"role": "system", "content": "Write your answer in English."}]
    out = at.added(_fitted_turn(32768), msgs)
    assert out[-1]["content"].startswith("Write your answer in English. " + at.FRAME)
    assert out[:-1] == msgs[:-1] and msgs[-1]["content"] == "Write your answer in English."  # a copy, not changed


def test_the_guide_never_takes_the_place_of_a_passage():
    # a prompt that already fills the window: the guide is left out, nothing else changes
    msgs = [{"role": "system", "content": "word " * 9000}, {"role": "user", "content": "Q"},
            {"role": "system", "content": "Write your answer in English."}]
    assert at.added(_fitted_turn(4096), msgs) == msgs
