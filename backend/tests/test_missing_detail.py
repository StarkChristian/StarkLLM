"""A question for a rate, a duration or the amount of interest gets the note to take it from a document or say that the
letter does not give it (missing_detail)."""
import pytest

from app.services import missing_detail
from test_leading_scam_and_self_talk_281 import BILL, BILL_TEXT, _passage, chat_env  # noqa: F401

ASKS = ["How much interest will they charge me if I pay a month late?", "What is the interest rate?",
        "How long until I get the certificate?", "Wie hoch sind die Säumniszuschläge?", "Wie lange dauert die Bearbeitung?", "¿De cuánto sería la sanción?",
        "Quel est le taux d'intérêt ?", "¿Cuánto tardarán en entregarme el certificado?", "¿Qué recargo tengo?",
        "Quanto tempo ci vuole?", "Gecikme zammı ne kadar?", "Bu ihbarnamede ne kadar ceza isteniyor?",
        "\u0686\u0642\u062f\u0631 \u0637\u0648\u0644 \u0645\u06cc\u200c\u06a9\u0634\u062f\u061f",
        "\u0643\u0645 \u0645\u0646 \u0627\u0644\u0648\u0642\u062a \u0633\u064a\u0633\u062a\u063a\u0631\u0642\u061f",
        "\u5229\u7387\u662f\u591a\u5c11\uff1f", "\u3069\u306e\u304f\u3089\u3044\u304b\u304b\u308a\u307e\u3059\u304b\uff1f"]
OTHERS = ["When is the membership fee due?", "Bis wann muss ich die Unterlagen einreichen?", "Who is my landlord?",
          "¿Dónde es la cita?", "Wie viel muss ich zahlen?",
          "How many days have I got left from today to pay the bill?", "Wie viele Tage habe ich ab heute noch Zeit?",
          "Wie hoch ist meine monatliche Rate?", "¿Cuántos puntos me quitan con esta multa?", "Ceza neden kesilmiş?", ""]


def test_a_question_for_a_rate_a_duration_or_interest_asks_a_detail():
    assert [m for m in ASKS if not missing_detail.asks_detail(m)] == []


def test_a_question_for_a_date_a_person_or_the_amount_due_does_not():
    assert [m for m in OTHERS if missing_detail.asks_detail(m)] == []


def test_the_note_asks_for_the_document_or_the_plain_answer_that_the_letter_does_not_give_it():
    note = missing_detail.NOTE
    assert "only if a document states it" in note and "does not give it" in note and "general knowledge" in note


@pytest.mark.parametrize("stream", [False, True])
def test_through_the_chat_only_such_a_question_gets_the_note(chat_env, stream):
    state, prompts, store, ask = chat_env
    store({BILL: BILL_TEXT})
    state["found"] = [_passage(BILL, BILL_TEXT)]
    ask("How much interest will The Workhub charge me if I pay a month late?", stream=stream)
    assert "A DETAIL THE LETTER MAY NOT GIVE" in prompts[-1][0]["content"]
    ask("When is the membership fee due?", stream=stream)
    assert "A DETAIL THE LETTER MAY NOT GIVE" not in prompts[-1][0]["content"]
