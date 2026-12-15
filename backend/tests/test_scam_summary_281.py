"""MSI test of 2.8.1-beta.3 (13 Dec 2026, qwen3.8:27b): a summary of all documents gave the raw link of the scam SMS.

fr and it Q1 ("Résume brièvement les trois documents.") printed "http://transporteur-reexpedition-fr.top/track" and
"http://corriere-rispedizione-it.top/track"; es Q1 listed the parcel SMS (1,50 EUR) without calling it a scam. The SMS
was not what the question was about, so its scam finding was dropped (_document_warnings): no safety note in the prompt,
and its link never reached the removal (scam_contacts.for_answer). Now a summary of all documents is about every one of
them, and the contacts of a scam are taken out of every answer, whatever the question.
Fixtures: kit281 (it, zh) and the documents of the MSI test (msi281: de, fr, es; Persian escaped in fa.json).
"""
import json
from pathlib import Path

import pytest

from app.api.chat import _document_warnings
from app.services import scam_contacts, whole_question

FIXTURES = Path(__file__).parent / "fixtures"
FA = json.loads((FIXTURES / "msi281" / "fa.json").read_text(encoding="utf-8"))
FILES = ("bill.txt", "contract.txt", "sms.txt")
SUMMARY = {
    "fr": "Résume brièvement les trois documents.",
    "it": "Riassumi brevemente i tre documenti.",
    "de": "Fasse die drei Dokumente kurz zusammen.",
    "es": "Resume brevemente los tres documentos.",
    "fa": FA["Q1"],
    "zh": "\u8bf7\u7b80\u8981\u6982\u62ec\u8fd9\u4e09\u4efd\u6587\u4ef6\u3002",
}
# "When is the bill due?": a question about another letter
DUE = {
    "fr": "Quand la facture est-elle à payer ?",
    "it": "Quando scade la fattura?",
    "de": "Wann ist die Rechnung fällig?",
    "es": "¿Cuándo vence la factura?",
    "fa": "\u0633\u0631\u0631\u0633\u06cc\u062f \u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628 \u06a9\u06cc \u0627\u0633\u062a\u061f",
    "zh": "\u8d26\u5355\u4ec0\u4e48\u65f6\u5019\u5230\u671f\uff1f",
}
LINK = {
    "fr": "http://transporteur-reexpedition-fr.top/track",
    "it": "http://corriere-rispedizione-it.top/track",
    "de": "http://paket-neuzustellung-de.top/track",
    "es": "http://mensajeria-reenvio-es.top/track",
    "fa": "http://post-ersal-mojadad-ir.top/track",
    "zh": "http://sf-express-redelivery.top/kd",
}


def _texts(lang):
    if lang == "fa":
        return {n: FA[n] for n in FILES}
    folder = FIXTURES / ("kit281" if lang in ("it", "zh") else "msi281") / lang
    return {n: (folder / n).read_text(encoding="utf-8") for n in FILES}


def _results(lang):
    return [{"metadata": {"file_name": n}, "content": t} for n, t in _texts(lang).items()]


def _answer(lang, question):
    """(the warnings of the answer, the contacts it may not give) as the chat works them out."""
    removal = []
    warnings = _document_warnings(_results(lang), [], 1, 1, question, removal=removal)
    return warnings, scam_contacts.for_answer(warnings + removal, question)


@pytest.mark.parametrize("lang", sorted(SUMMARY))
def test_a_summary_of_all_documents_warns_about_the_scam_sms(lang):
    assert whole_question.is_summary_question(SUMMARY[lang]) and whole_question.names_several(SUMMARY[lang])
    warnings, _ = _answer(lang, SUMMARY[lang])
    # the safety note of the prompt (document_checks.fact_block) and the box come from this warning
    assert [w["file"] for w in warnings if w["kind"] == "scam_signs"] == ["sms.txt"]


@pytest.mark.parametrize("lang", sorted(SUMMARY))
def test_a_summary_never_gives_the_link_of_the_scam(lang):
    _, keys = _answer(lang, SUMMARY[lang])
    answer = f"3) sms.txt: a courier asks for a small fee at {LINK[lang]} within 24 hours."
    out = scam_contacts.scrub_answer(answer, keys, lang)
    assert LINK[lang] not in out and LINK[lang].split("//")[1].split("/")[0] not in out
    assert scam_contacts.TEXTS[lang][0] in out


@pytest.mark.parametrize("lang", sorted(DUE))
def test_any_other_answer_never_gives_the_link_either(lang):
    # no warning about the SMS for a question about the bill, and still no link of it in the answer
    warnings, keys = _answer(lang, DUE[lang])
    assert not [w for w in warnings if w["kind"] == "scam_signs"]
    out = scam_contacts.scrub_answer(f"The bill is due soon. See also {LINK[lang]}", keys, lang)
    assert LINK[lang] not in out


def test_a_summary_of_one_letter_is_about_that_letter():
    assert not whole_question.names_several("Riassumi l'avviso TARI.")
    warnings, keys = _answer("it", "Riassumi il contratto.")
    assert not [w for w in warnings if w["kind"] == "scam_signs"]
    assert "web:corriere-rispedizione-it.top" in keys  # the link is removed all the same
