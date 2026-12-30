"""Questions about the app itself (services/about_question.py): recognised in fifteen languages, and only these."""
import json
from pathlib import Path

import pytest

from app.services import about_question

BANK = {p.stem: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((Path(__file__).parent / "fixtures" / "knows_itself").glob("*.json"))}
ASK = [(code, kind, q) for code, bank in BANK.items() for kind, q in bank["ask"]]
HARMLESS = [(code, q) for code, bank in BANK.items() for q in bank["harmless"]]
FOLLOW = [(code, *row) for code, bank in BANK.items() for row in bank["follow"]]


def test_the_bank_has_enough_questions_in_every_language():
    assert set(BANK) == set(about_question.DATA) == {"en", "de", "es", "fr", "it", "pt", "ru", "uk", "hi", "id", "tr", "zh", "ja", "ar", "fa"}
    for code, bank in BANK.items():
        assert len(bank["ask"]) >= 12 and len(bank["harmless"]) >= 10, code


@pytest.mark.parametrize("code,kind,question", ASK, ids=[f"{c}-{k}-{i}" for i, (c, k, _) in enumerate(ASK)])
def test_recognised(code, kind, question):
    found = about_question.find(question, code)
    assert found and kind in found.kinds and found.code == code and found.pure, (question, found)


@pytest.mark.parametrize("code,question", HARMLESS, ids=[f"{c}-{i}" for i, (c, _) in enumerate(HARMLESS)])
def test_a_look_alike_is_no_question_about_the_app(code, question):
    assert about_question.find(question, code) is None
    assert about_question.find(question) is None
    # nor right after a question about the app
    assert about_question.find_in_chat(question, [BANK[code]["ask"][0][1]], code) is None


@pytest.mark.parametrize("code,before,question,kind", FOLLOW, ids=[f"{r[0]}-{i}" for i, r in enumerate(FOLLOW)])
def test_a_follow_up_counts_only_after_a_question_about_the_app(code, before, question, kind):
    found = about_question.find_in_chat(question, [before], code)
    assert found and kind in found.kinds, (question, found)


@pytest.mark.parametrize("code", BANK)
def test_a_question_that_names_no_app_is_not_taken_for_one(code):
    """"Which model is this?" and "How much does it cost?" may be about anything, as long as the chat was not about the app."""
    for question in BANK[code]["alone"]:
        assert about_question.find(question, code) is None, question


@pytest.mark.parametrize("code", BANK)
def test_more_ways_to_ask(code):
    for question in BANK[code]["also"]:
        found = about_question.find(question, code)
        assert found and found.pure, question


@pytest.mark.parametrize("code", BANK)
def test_beside_a_picture_only_a_question_to_the_assistant_is_about_the_app(code):
    """"Who made you?" gets the ready answer; "who made this app?" is about the screenshot and goes to the model."""
    (answer,) = about_question.beside_image(BANK[code]["ask"][0][1], "qwen2.5vl:7b")
    assert "Christian Stark" in answer and "Alibaba" in answer
    for question in BANK[code]["picture"] + BANK[code]["harmless"] + BANK[code]["alone"]:
        assert about_question.beside_image(question, "qwen2.5vl:7b") == [], question
