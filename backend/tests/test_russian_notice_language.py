"""Russian is one of the app's languages: the notices of a Russian answer (the source chip, the photo note, the
corrections) are Russian, as the Portuguese ones became Portuguese (test_portuguese_notice_language.py)."""
from app.services import answer_persona, current_info, image_notice
from app.services.chat_pipeline.answer_text import APP_LANGUAGES, notice_language
from app.services.language_wish import asked_languages


def test_russian_is_an_app_language():
    assert "ru" in APP_LANGUAGES and APP_LANGUAGES.index("ru") == APP_LANGUAGES.index("pt") + 1
    assert set(current_info.APP_LANGUAGES) == set(APP_LANGUAGES)


def test_notices_of_a_russian_question_are_russian():
    assert notice_language("Какие сроки указаны в этом письме и сколько мне нужно заплатить?", "en") == "ru"
    assert notice_language("IBAN?", "ru-RU") == "ru"  # the interface language when the question says nothing
    assert notice_language("ok", "en", wished="Russian") == "ru"


def test_every_app_language_has_its_own_image_notice():
    assert image_notice.text("ru", "a.png") != image_notice.text("en", "a.png")


def test_a_russian_answer_is_polite_like_the_app():
    from app.services.image_question import polite_rule
    assert '"вы"' in polite_rule("Russian")


def test_a_language_wish_in_russian():
    assert asked_languages("Напиши ответ на английском.") == ["English"]
    assert asked_languages("Переведите это на немецкий язык.") == ["German"]
    assert asked_languages("Ответь по-русски, пожалуйста") == ["Russian"]
    assert asked_languages("Объясните на простом русском") == ["Russian"]
    assert asked_languages("Напишите по-французски и по-английски") == ["French", "English"]
    # no wish: an answer to a German letter, a question about letters, money to a German account
    assert asked_languages("Ответь на немецкий запрос") == []
    assert asked_languages("Какие письма на немецком?") == []
    assert asked_languages("Переведи деньги на немецкий счет") == []
    # Russian named in the other languages
    assert asked_languages("Write it in Russian") == asked_languages("Responda em russo") == ["Russian"]


def test_a_standing_wish_and_a_name_in_russian():
    assert answer_persona.standing_language("Всегда отвечай на русском") == "ru"
    assert answer_persona.standing_language("Отныне пишите мне по-немецки") == "de"
    assert answer_persona.standing_language("Always answer in Russian") == "ru"
    assert answer_persona.standing_language("Напиши арендодателю письмо на немецком, всегда вежливо") is None
    assert answer_persona.asked_call_me("Называйте меня Анна") == "Анна"
    assert answer_persona.asked_call_me("Зови меня просто Иван Петрович.") == "Иван Петрович"
    assert answer_persona.asked_call_me("Позвони мне завтра") is None


def test_the_current_info_notice_of_a_russian_question():
    for question in ("Какие сегодня новости?", "Какая завтра погода в Москве?", "Какой курс доллара?",
                     "Кто выиграл матч вчера?"):
        assert current_info.detect(question) == "ru", question
    for question in ("Какой счет мне нужно оплатить до пятницы?", "Что написано в письме из банка?"):
        assert current_info.detect(question) is None, question
    assert current_info.TEXTS["ru"]["offline"].format(level=current_info.LEVEL_NAMES["ru"][0]).count("«Офлайн»") == 1
