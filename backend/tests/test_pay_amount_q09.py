"""MSI context stack (15 Dec 2026), es and fr Q09 "by when do I pay what I owe, and how many days is that?": the date
and the day count were right, the amount owed was left out. The amount to pay of the best-matching letter now stands
with the date in the reminders behind the question, in ten languages; only one clear amount, never from a letter with signs
of a scam, never one the payment check would flag. The tax notices are those of the kit
(tests/fixtures/objection_deadline).
"""
import json
from datetime import date

import pytest

from app.services import answer_facts, pay_amount
from test_objection_deadline_589 import LANGUAGES, _passages
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)

TODAY = date(2026, 12, 15)
Q09 = {
    "en": "By when do I have to pay the tax I owe, and how many days is that from today?",
    "de": "Bis wann muss ich die Steuernachzahlung bezahlen, und wie viele Tage sind das ab heute?",
    "fr": "Jusqu'\u00e0 quand dois-je payer l'imp\u00f4t que je dois encore, et dans combien de jours est-ce \u00e0 partir "
          "d'aujourd'hui ?",
    "es": "\u00bfHasta cu\u00e1ndo tengo que pagar lo que debo a Hacienda y cu\u00e1ntos d\u00edas quedan desde hoy?",
    "it": "Entro quando devo pagare le imposte richieste dall'Agenzia delle Entrate, e quanti giorni mancano da oggi?",
    "tr": "Vergi borcumu en ge\u00e7 ne zamana kadar \u00f6demem gerekiyor ve bug\u00fcnden itibaren ka\u00e7 g\u00fcn var?",
    "ar": "\u0645\u0627 \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0633\u062f\u0627\u062f \u0627\u0644\u0636\u0631\u064a\u0628\u0629 \u0627\u0644\u0645\u0633\u062a\u062d\u0642\u0629 \u0639\u0644\u064a\u060c \u0648\u0643\u0645 \u064a\u0648\u0645\u0627 \u0628\u0642\u064a \u0639\u0644\u0649 \u0630\u0644\u0643 \u0645\u0646 \u0627\u0644\u064a\u0648\u0645\u061f",
    "fa": "\u0645\u0627\u0644\u06cc\u0627\u062a\u06cc \u0631\u0627 \u06a9\u0647 \u0628\u062f\u0647\u06a9\u0627\u0631\u0645 \u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0628\u0627\u06cc\u062f \u0628\u067e\u0631\u062f\u0627\u0632\u0645 \u0648 \u0627\u0632 \u0627\u0645\u0631\u0648\u0632 \u0686\u0646\u062f \u0631\u0648\u0632 \u0645\u0627\u0646\u062f\u0647 \u0627\u0633\u062a\u061f",
    "zh": "\u6211\u6b20\u7684\u7a0e\u8981\u5728\u4ec0\u4e48\u65f6\u5019\u4e4b\u524d\u7f34\u6e05\uff1f\u79bb\u4eca\u5929\u8fd8\u6709\u591a\u5c11\u5929\uff1f",
    "ja": "\u7a0e\u52d9\u7f72\u304b\u3089\u901a\u77e5\u3055\u308c\u305f\u7a0e\u91d1\u306f\u3001\u3044\u3064\u307e\u3067\u306b\u6255\u3048\u3070\u3044\u3044\u3067\u3059\u304b\uff1f\u4eca\u65e5\u304b\u3089\u3042\u3068\u4f55\u65e5\u3042\u308a\u307e\u3059\u304b\uff1f",
}
# the kit's key: the amount owed, as the letter writes it (digits normalised)
AMOUNT = {"en": "286.40", "de": "412,00", "fr": "312", "es": "283,54", "it": "314,73", "tr": "4.258,40",
          "ar": "6,615.00", "fa": "26,360,000", "zh": "1,653.48", "ja": "36,600"}


@pytest.mark.parametrize("code", LANGUAGES)
def test_q09_the_amount_owed_is_said_with_the_date(code):
    from app.services.locale_rules import normalize_digits
    assert pay_amount.asks_when_to_pay(Q09[code])
    line = pay_amount.reminder(Q09[code], _passages(code))
    assert line.startswith("The amount to pay that [07_tax_notice.txt] states: ")
    assert AMOUNT[code] in normalize_digits(line)
    assert line in answer_facts.reminder("", Q09[code], _passages(code), TODAY)
    assert any("days" in x for x in answer_facts.reminder("", Q09[code], _passages(code), TODAY))  # the count too


@pytest.mark.parametrize("code", LANGUAGES)
def test_never_from_a_letter_with_signs_of_a_scam(code):
    assert pay_amount.reminder(Q09[code], _passages(code), skip=["07_tax_notice.txt"]) == ""


def test_two_amounts_due_are_no_clear_amount():
    text = ("[Document: bill.txt (Chunk 1)]\n"
            "Please pay EUR 120.00 by 31 January 2027 and EUR 80.00 by 28 February 2027.\n")
    assert pay_amount.amount_due(text) is None


def test_an_amount_the_payment_check_would_flag_is_not_said(monkeypatch):
    from app.services import payment_check
    monkeypatch.setattr(payment_check, "problems", lambda *a, **k: ["amount_not_found"])
    assert pay_amount.reminder(Q09["en"], _passages("en")) == ""


@pytest.mark.parametrize("question", [
    "When is my blood test?", "How much is the fine?", "Until what date can I object to the tax calculation?",
    "Can I still return the laptop to the shop?", "Wann ist der Elternabend?",
])
def test_other_questions_get_no_amount(question):
    assert pay_amount.reminder(question, _passages("en")) == ""


def test_only_the_best_matching_document():
    other = "[Document: 10_energy_annual_bill.txt (Chunk 1)]\nAMOUNT TO PAY: \u00a3174.40 by 8 January 2027\n"
    assert "\u00a3174.40" in pay_amount.reminder(Q09["en"], other + _passages("en"))
    assert "\u00a3286.40" in pay_amount.reminder(Q09["en"], _passages("en") + "\n" + other)


def test_es_q09_through_the_chat(chat_env):
    from test_objection_deadline_589 import LETTER, _letter
    state, prompts, store, ask = chat_env
    store({LETTER: _letter("es")})
    state["found"] = [_passage(LETTER, _letter("es"))]
    state["reply"] = "Hasta el 5 de enero de 2027."
    ask(Q09["es"], language="es")
    sent = json.dumps(prompts[-1], ensure_ascii=False)
    assert "The amount to pay that [07_tax_notice.txt] states: 283,54 \u20ac." in sent
