"""Questions about the languages of the app and an answer that denies one of them (services/about_languages.py), in the
thirteen languages; the sentences are in fixtures/knows_itself/<code>.json, "languages"."""
import json
import re
from pathlib import Path

import pytest

from app.services import about_facts, about_languages, about_question
from test_about_facts import says  # noqa: F401
from test_external_tools_chat import env  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
BANK = {p.stem: json.loads(p.read_text(encoding="utf-8"))["languages"]
        for p in sorted((Path(__file__).parent / "fixtures" / "knows_itself").glob("*.json"))}
CODES = about_languages.CODES
QWEN = about_facts.model_info("qwen3:8b")


def names(code):
    return {c: n["name"] for c, n in about_facts.DATA[code]["languages"]["names"].items()}


@pytest.mark.skipif(not (ROOT / "frontend").is_dir(), reason="only the backend is here")
def test_the_languages_are_those_of_the_app():
    assert set(CODES) == {"en"} | {p.stem for p in (ROOT / "frontend/src/i18n").glob("*.json")} == set(BANK)
    written = re.search(r"the app speaks thirteen languages: ([^;]+);", (ROOT / "README.md").read_text(encoding="utf-8")).group(1)
    assert re.split(r", | and ", written) == [names("en")[c] for c in CODES]
    assert all(set(names(code)) == set(CODES) for code in CODES)


@pytest.mark.parametrize("code", CODES)
def test_a_question_about_the_languages(code):
    for question in BANK[code]["ask"]:
        found = about_question.find(question, code)
        assert found and found.kinds == ("languages",) and found.code == code, question
        assert about_question.find(question) and about_question.only_about_app(question), question


@pytest.mark.parametrize("code", CODES)
def test_a_follow_up_counts_only_after_such_a_question(code):
    first = BANK[code]["ask"][0]
    for question in BANK[code]["follow"]:
        found = about_question.find_in_chat(question, [first], code)
        assert found and found.kinds == ("languages",) and found.asked, question
        assert about_question.find(question, code) is None, question
        assert about_question.find_in_chat(question, [first, "Is the bill paid?"], code) is None, question


@pytest.mark.parametrize("code", CODES)
def test_a_look_alike_is_none(code):
    for question in BANK[code]["harmless"]:
        assert about_question.find(question, code) is None, question
        assert about_question.find_in_chat(question, [BANK[code]["ask"][0]], code) is None, question


@pytest.mark.parametrize("code", CODES)
def test_the_ready_answers(code):
    every = about_languages.ready(code, QWEN)
    assert all(n in every for n in names(code).values()) and "qwen3:8b" in every
    asked = "ar" if code == "fa" else "fa"
    one = about_languages.ready(code, QWEN, [asked])
    assert one.count(names(code)[asked]) >= 2 and "qwen3:8b" in one
    assert about_facts.text("language_go_on", code, lang=names(code)[asked]) in one
    other = about_languages.ready(code, QWEN, ["other"])
    for text in (every, one, other):
        assert not any(about_languages.denied(s) for s in about_question.SENTENCE.split(text)), text


@pytest.mark.parametrize("code", CODES)
def test_a_denial_is_found_and_nothing_else(code):
    for sentence in BANK[code]["deny"]:
        assert about_languages.denied(sentence) and about_languages.denied(sentence, {"fa"}), sentence
        assert not about_languages.denied(sentence, {"it"}), sentence
    for sentence in BANK[code]["fine"]:
        assert not about_languages.denied(sentence), sentence


def test_wrong_answers_to_questions_about_the_app():
    found = about_question.turn("Do you speak Persian?", QWEN)
    assert found.check("No, I do not speak Persian.").startswith("Yes, you can write to me in Persian")
    both = about_question.turn("Who made you, and which languages do you speak?", QWEN)
    text = both.check("StarkLLM was made by Christian Stark, the model Qwen by Alibaba. I only speak English and German.")
    assert "Christian Stark" in text and "Japanese" in text and "only speak" not in text
    # a task behind the question is done by the model
    assert about_question.turn("Do you speak Persian? Then translate the letter.", QWEN) is None


def test_which_denial_would_be_wrong():
    wanted = about_languages.wanted
    assert wanted("Please write it in Persian", "en", "en") == {"fa"}
    assert wanted("Was steht im Brief?", "de", "de") == set() and wanted("Was steht im Brief?", "de", "en") == {"de"}
    # the user wants such a sentence, or quotes one
    assert not wanted("Write to my neighbour that I speak no Turkish", "en", "en")
    assert not wanted("Translate into German: \"I do not speak Persian\"", "en", "en")


@pytest.mark.parametrize("size", [1, 7, 1000])
def test_the_denial_is_replaced_in_the_stream(size):
    def stream(answer):
        guard = about_languages.Guard(about_languages.Whole(), "en", QWEN, {"fa"})
        return "".join(guard.feed(answer[i:i + size]) for i in range(0, len(answer), size)) + guard.finish()
    ready = about_languages.ready("en", QWEN, ["fa"])
    assert stream("I'm sorry, but I can't write in Persian. I can help in English.") == ready + " I can help in English."
    assert stream("Sure.\n\nI cannot write in Persian") == "Sure.\n\n" + ready
    for fine in ("Sure. Here it is: Salam!\n\nOne. Two. Three. I do not speak Persian.", "", "I do not speak Polish.\n"):
        assert stream(fine) == fine


@pytest.mark.parametrize("stream", [False, True])
def test_the_chat(env, says, stream):  # noqa: F811
    ask, _, searched = env
    model = says("No, I do not speak Persian.")
    text, chat = ask("Which languages do you speak?", stream=stream, tools=())
    assert "Persian" in text and "Turkish" in text and "I do not" not in text and not searched
    assert "thirteen languages" in model.prompts[-1]
    text, _ = ask("Persian too?", chat_id=chat, stream=stream, tools=())
    assert text.startswith("Yes, you can write to me in Persian")
    text, _ = ask("Write me a greeting in Persian", stream=stream, tools=())
    assert text == about_languages.ready("fa", about_facts.model_info("test-model"), ["fa"], yes=True)  # in Persian, as asked
    assert "premium" not in model.prompts[-1].split("TODAY")[0]
