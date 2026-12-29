"""Portuguese in the engine: the answer's language is told apart from Spanish in both directions, the notices of an
answer exist in every language of the interface, and the web search asks in the region with the most speakers."""
import json
from pathlib import Path

import pytest

from app.services import current_info, language_guard
from app.services.chat_pipeline import answer_text, web_search
from app.services.language_detect import language_of

ROOT = Path(__file__).parents[2]

# short real sentences, the same eight things said in both languages
PORTUGUESE = [
    "O valor da multa é de 60 euros e você tem 15 dias úteis para responder.",
    "Você precisa pagar a fatura até o dia 10 de janeiro. O boleto está em anexo.",
    "Não encontrei essa informação nos seus documentos.",
    "Sim, a carta é do seu banco. Não há nenhum sinal de fraude.",
    "Obrigado pela pergunta. A resposta está na segunda página do contrato.",
    "O prazo termina amanhã.",
    "Tudo bem, vou resumir o documento para você.",
    "A reunião foi marcada para sexta-feira às dez horas.",
]
SPANISH = [
    "El importe de la multa es de 60 euros y usted tiene 15 días hábiles para responder.",
    "Tiene que pagar la factura antes del 10 de enero. El recibo está adjunto.",
    "No encontré esa información en sus documentos.",
    "Sí, la carta es de su banco. No hay ninguna señal de fraude.",
    "Gracias por la pregunta. La respuesta está en la segunda página del contrato.",
    "El plazo termina mañana.",
    "De acuerdo, voy a resumir el documento para usted.",
    "La reunión quedó fijada para el viernes a las diez.",
]
QUESTIONS = [("Qual é o valor da multa nesta carta e até quando tenho de responder?", "Portuguese"),
             ("Quanto devo pagar?", "Portuguese"), ("Resuma este documento", "Portuguese"),
             ("¿Cuál es el importe de la multa en esta carta?", "Spanish"), ("Cuánto tengo que pagar?", "Spanish"),
             ("Resume este documento", "Spanish")]


@pytest.mark.parametrize("text", PORTUGUESE)
def test_a_portuguese_answer_is_portuguese_and_not_spanish(text):
    assert language_of(text) == "Portuguese"
    assert language_guard.other_language(text, "Portuguese") is None
    assert language_guard.right_language(text, "Portuguese")
    assert language_guard.other_language(text, "Spanish", whole=True) == "Portuguese"  # a Spanish question, answered in Portuguese


@pytest.mark.parametrize("text", SPANISH)
def test_a_spanish_answer_is_spanish_and_not_portuguese(text):
    assert language_of(text) == "Spanish"
    assert language_guard.other_language(text, "Spanish") is None
    assert language_guard.right_language(text, "Spanish")
    assert language_guard.other_language(text, "Portuguese", whole=True) == "Spanish"  # a Portuguese question, answered in Spanish


@pytest.mark.parametrize("question, language", QUESTIONS)
def test_short_questions_in_the_two_languages(question, language):
    assert language_of(question) == language
    assert answer_text.notice_language(question, "en") == {"Portuguese": "pt", "Spanish": "es"}[language]


def test_the_guard_checks_portuguese_like_the_other_latin_languages():
    assert "Portuguese" in language_guard.LATIN and "Portuguese" in language_guard.LANGUAGES
    assert language_guard.expected("Portuguese", "Quanto devo pagar?") == "Portuguese"
    english = "The fine is 60 euros and you have to answer within 15 working days of the notice."
    assert language_guard.other_language(english, "Portuguese", whole=True) == "English"


def test_the_notices_of_an_answer_exist_in_every_language_of_the_interface():
    """The chip under an answer ("Documents: file · Part 1", "Photo, read from the image") is written in the language the
    engine names. A language of the interface the engine does not know got English there (Portuguese build, 20 Dec 2026)."""
    interface = {p.stem for p in (ROOT / "frontend" / "src" / "i18n").glob("*.json")} | {"en"}
    assert set(answer_text.APP_LANGUAGES) == interface
    assert set(current_info.APP_LANGUAGES) == interface
    for code in sorted(interface - {"en"}):
        texts = json.loads((ROOT / "frontend" / "src" / "i18n" / f"{code}.json").read_text(encoding="utf-8"))
        for key in ("Documents", "Knowledge base", "Part {part}", "Page {page}", "Photo", "read from the image",
                    "described by the image model", "Summary of the whole document"):
            assert texts.get(key), (code, key)
        assert answer_text.notice_language("", code) == code  # no question language: the interface's, never English


def test_a_portuguese_question_searches_in_brazil_first():
    assert web_search.search_regions("Portuguese") == ["br-pt", web_search.WORLDWIDE]
    assert web_search.region_for("duckduckgo", "br-pt") == "br-pt"
    assert web_search.search_regions("Spanish") == ["es-es", web_search.WORLDWIDE]
