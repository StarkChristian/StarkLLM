"""Portuguese is one of the app's languages (film test, 21 Dec 2026): a Portuguese question in the Portuguese interface
had its source chip and the photo note in English, because the engine named English as the language of the answer's
notices (APP_LANGUAGES had no "pt")."""
from app.services import current_info, image_notice
from app.services.chat_pipeline.answer_text import APP_LANGUAGES, notice_language


def test_portuguese_is_an_app_language():
    assert "pt" in APP_LANGUAGES
    assert set(current_info.APP_LANGUAGES) == set(APP_LANGUAGES)


def test_notices_of_a_portuguese_question_are_portuguese():
    assert notice_language("Quais são os prazos desta carta e quanto eu preciso pagar?", "en") == "pt"
    assert notice_language("IBAN?", "pt-BR") == "pt"  # the interface language when the question says nothing
    assert notice_language("ok", "en", wished="Portuguese") == "pt"


def test_every_app_language_has_its_own_image_notice():
    assert image_notice.text("pt", "a.png") != image_notice.text("en", "a.png")


def test_a_portuguese_answer_is_polite_like_the_app():
    from app.services.image_question import polite_rule
    assert '"você"' in polite_rule("Portuguese")
