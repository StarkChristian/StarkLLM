"""Ukrainian is told apart from Russian (and Russian stays Russian), and Ukrainian is one of the app's languages: the
notices of a Ukrainian answer are Ukrainian, wishes and questions are read in Ukrainian."""
import json

import pytest

from app.services import (answer_persona, current_info, empty_answer, endless_answer, engine_error, image_notice,
                          language_guard, left_out_notice, model_choice, model_route, ocr_languages, ollama_restart,
                          picture_model, reading_notice, replaced_notice, source_quality, tool_scope, web_failed_notice,
                          web_off_notice, whole_text)
from app.services.chat_pipeline.answer_text import APP_LANGUAGES, notice_language
from app.services.language_detect import language_of, written_language
from app.services.language_wish import _NAMES, asked_languages

UKRAINIAN = [
    "Що це за лист?", "Яка сума?", "Дякую!", "Напиши це", "Який строк оплати?", "Скільки я маю заплатити?",
    "Допоможіть, будь ласка.", "Шановний клієнте, просимо сплатити заборгованість за електроенергію до 15.01.2027.",
    "Податкова надіслала повідомлення-рішення: штраф 340 грн треба сплатити протягом десяти днів.",
    "Мені прийшов лист від Київстар, що це?", "Що означає «срок оплаты» у цьому листі?",
]
RUSSIAN = [
    "Что это за письмо?", "Какая сумма?", "Когда нужно оплатить счет?", "Напишите это, пожалуйста.",
    "Оплата до конца недели", "Что это за письмо из Києва?", "Когда платить по счету от Київстар?",
    "Что значит слово «дякую»?", "Как переводится «рішення» с украинского?",
    "Уважаемый клиент, просим оплатить задолженность за электроэнергию до 15.01.2027.",
]


@pytest.mark.parametrize("text", UKRAINIAN)
def test_ukrainian_is_ukrainian(text):
    assert language_of(text) == "Ukrainian" and written_language(text) == "Ukrainian"


@pytest.mark.parametrize("text", RUSSIAN)
def test_russian_stays_russian(text):
    assert language_of(text) == "Russian" and written_language(text) == "Russian"


def test_the_answer_is_checked_between_the_two():
    russian = "Этот счет нужно оплатить до 15 января, всю сумму полностью, иначе начислят пени."
    ukrainian = "Цей рахунок треба сплатити до 15 січня, всю суму повністю, інакше нарахують пеню."
    assert language_guard.expected("Ukrainian", "Коли платити?") == "Ukrainian"
    assert language_guard.other_language(russian, "Ukrainian") == "Russian"
    assert language_guard.other_language(ukrainian, "Russian") == "Ukrainian"
    assert language_guard.other_language(ukrainian, "Ukrainian") is None and language_guard.right_language(ukrainian, "Ukrainian")
    # no і, ї, є and nothing only Russian has: not called Russian
    assert language_guard.other_language("Так, тут все добре, нема боргу, плата за газ пройшла", "Ukrainian") is None


def test_ukrainian_is_an_app_language():
    assert "uk" in APP_LANGUAGES and current_info.APP_LANGUAGES == APP_LANGUAGES
    assert answer_persona.LANGUAGES["uk"] == "Ukrainian" and all(len(names) == 15 for names in _NAMES.values())
    assert notice_language("IBAN?", "uk-UA") == "uk" and notice_language("Що це за лист?", "en") == "uk"
    assert ocr_languages.OF_APP["uk"] == "ukr" and "ukr" in ocr_languages.BUNDLED


def test_notices_of_a_ukrainian_answer_are_ukrainian():
    notices = [
        empty_answer.note("uk"), endless_answer.TEXTS["uk"][endless_answer.REPEATS], engine_error.TEXTS["server_error"]["uk"],
        engine_error.TEXTS["out_of_memory"]["uk"], image_notice.TEXTS["uk"], *left_out_notice.TEXTS["uk"],
        *reading_notice.TEXTS["uk"], *replaced_notice.TEXTS["uk"], *web_failed_notice.TEXTS["uk"].values(),
        *web_off_notice.TEXTS["uk"], model_choice.notice("a:1b", "b:1b", "uk"), model_route.notice("a:1b", "b:1b", "uk"),
        model_route.HINTS["uk"], ollama_restart.NOTES["uk"], picture_model.notice("a:1b", "b:1b", "uk-UA"),
        *current_info.TEXTS["uk"].values(), whole_text.NOTE["uk"][0],
    ]
    for text in notices:
        assert language_of(text.replace("{level}", "Офлайн")) == "Ukrainian", text
        assert not set("ыэъё") & set(text), text
    assert "«Конфіденційно»" in current_info.notice("offline", "uk", "confidential")
    line = reading_notice.notice([("лист.pdf", 2, 5)], "uk")
    assert line.startswith("«лист.pdf» ще читається") and reading_notice.strip(line + "Відповідь.") == "Відповідь."


@pytest.mark.parametrize("message, wished", [
    ("Відповідай англійською.", ["English"]), ("Напиши це німецькою мовою", ["German"]),
    ("Переклади на англійську", ["English"]), ("Напиши українською та російською", ["Ukrainian", "Russian"]),
    ("Напиши по-українськи", ["Ukrainian"]), ("Напиши на німецьку фірму", []), ("Які листи написані німецькою?", []),
    ("Antworte auf Ukrainisch", ["Ukrainian"]), ("Напиши по-украински", ["Ukrainian"]),
])
def test_a_language_wish(message, wished):
    assert asked_languages(message) == wished


def test_a_standing_wish_and_a_name():
    assert answer_persona.standing_language("Завжди відповідай мені українською") == "uk"
    assert answer_persona.standing_language("Відтепер пиши англійською мовою") == "en"
    assert answer_persona.standing_language("Відповідай українською") is None  # once, not always
    assert answer_persona.standing_language("Орендодавцю завжди відповідай англійською") is None
    assert answer_persona.asked_call_me("Називай мене Олегом") == "Олегом"
    assert answer_persona.asked_call_me("Звертайся до мене Пане Іваненко, будь ласка") == "Пане Іваненко"
    assert answer_persona.asked_call_me("Клич мене завтра") is None


def test_questions_about_live_information_documents_and_automations():
    for question in ("Яка зараз погода в Києві?", "Які сьогодні новини?", "Який курс долара сьогодні?"):
        assert current_info.detect(question) == "uk", question
    for question in ("Коли треба сплатити рахунок за газ?", "Що сьогодні написано в листі з банку?"):
        assert current_info.detect(question) is None, question
    assert source_quality.about_documents("Коли закінчується мій договір?", False)
    assert source_quality.about_documents("Скільки в мене боргу?", False)
    assert tool_scope.re.search(tool_scope._WORDS["uk"], "налаштуй автоматизацію", tool_scope.re.IGNORECASE)
    assert whole_text.asked("Покажи весь лист, будь ласка") == ("uk", "лист")


def test_the_brave_search_gets_the_language():
    from app.services import search_service
    assert search_service._BRAVE_LANGUAGES["uk"] == "uk"


def test_every_small_computer_names_a_model_for_ukrainian():
    from pathlib import Path
    tiers = json.loads((Path(__file__).parents[1] / "app" / "core" / "model_tiers.json").read_text(encoding="utf-8"))["tiers"]
    assert all(t["text_by_language"].get("uk") == t["text_by_language"]["ru"] for t in tiers if "text_by_language" in t)
