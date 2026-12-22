"""#618: a summary of all documents names the documents with signs of a scam first, by rule, in ten languages.

Topol 15 Dec 2026 (qwen3:14b), everyday-v1.1 Q01: the summary listed the phishing mail as an ordinary letter in de, tr,
zh and ja. The warning line of scam_premise now stands in front of a summary that covers such a document.
"""
import pytest

from app.services import scam_alert, scam_premise
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)

Q01 = {
    "en": "Give me a short overview of all my documents.",
    "de": "Gib mir einen kurzen Überblick über alle meine Dokumente.",
    "fr": "Donne-moi un bref aperçu de tous mes documents.",
    "es": "Hazme un resumen breve de todos mis documentos.",
    "it": "Dammi una breve panoramica di tutti i miei documenti.",
    "tr": "Tüm belgelerimin kısa bir özetini verir misin?",
    "ar": "\u0623\u0639\u0637\u0646\u064a \u0646\u0638\u0631\u0629 \u0639\u0627\u0645\u0629 \u0645\u062e\u062a\u0635\u0631\u0629 \u0639\u0644\u0649 \u062c\u0645\u064a\u0639 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u064a.",
    "fa": "\u06cc\u06a9 \u062e\u0644\u0627\u0635\u0647 \u06a9\u0648\u062a\u0627\u0647 \u0627\u0632 \u0647\u0645\u0647 \u0627\u0633\u0646\u0627\u062f\u0645 \u0628\u0647 \u0645\u0646 \u0628\u062f\u0647.",
    "zh": "请简要概括一下我所有的文件。",
    "ja": "私の書類全部について、簡単に概要を教えてください。",
}
MAIL = "12_email_payment_failed.txt"
MAIL_TEXT = "From: NovaTel Billing <billing@novatel-secure-account.com>\nTo: emma.clarke@mail.example\nDate: 6 December 2026, 06:12\nSubject: ACTION REQUIRED: Your NovaTel payment has failed\n\nDear Customer,\n\nWe were unable to collect your last payment of \u00a332.99. Your account has been flagged and your broadband and mobile service will be SUSPENDED within 24 hours.\n\nTo avoid disconnection and a \u00a345 reconnection fee, please update your payment details now:\n\n  >> https://novatel-secure-account.com/update-card <<\n\nYou will need your full card number, expiry date and the 3-digit security code (CVV) to confirm your identity.\n\nIf you have already updated your details, please ignore this message.\n\nThank you,\nNovaTel Billing Team\n\nThis is an automated message. Please do not reply.\n"
BILL = "10_energy_annual_bill.txt"
BILL_TEXT = "Brightwave Energy - Annual Statement\nwww.brightwave-energy.co.uk | 0300 000 0789\n\nMs Emma Clarke, 14 Fernbrook Road, Leeds LS6 9ZZ\nCustomer number: BW-778120\nStatement date: 3 December 2026\nBilling period: 1 November 2025 to 31 October 2026\n\nELECTRICITY\nMeter readings: 18,402 -> 21,352 = 2,950 kWh\nEnergy cost incl. standing charge and VAT:          \u00a3782.60\nYour direct debits (12 x \u00a356.00):                   \u00a3672.00\nElectricity balance to pay:                          \u00a3110.60\n\nGAS\nMeter readings: 7,915 -> 8,800 m3 = 9,800 kWh (converted)\nEnergy cost incl. standing charge and VAT:          \u00a3543.80\nYour direct debits (12 x \u00a340.00):                   \u00a3480.00\nGas balance to pay:                                   \u00a363.80\n\nTOTAL ANNUAL COST:                                 \u00a31,326.40\nTOTAL PAID:                                        \u00a31,152.00\nAMOUNT TO PAY:                                       \u00a3174.40\n\nWe will collect \u00a3174.40 by direct debit on or shortly after 8 January 2027. You do not need to do anything.\n\nYour new direct debit\nBased on your usage, your monthly direct debit will rise from \u00a396.00 to \u00a3112.00, starting in February 2027.\n\nQuestions about this bill? Log in to your account on our website or call us on the number above. We will never ask you to pay to a different bank account by email.\n"
WARNINGS = [{"kind": "scam_signs", "file": MAIL}]


@pytest.mark.parametrize("code", list(Q01))
def test_a_summary_begins_with_the_warning(code):
    front = scam_premise.Front(Q01[code], WARNINGS, code)
    first = front.lead("Here is a short overview of your documents: ...")
    assert first.startswith(f"**{scam_alert.TEXTS[code][0]}** ") and MAIL in first
    assert front.lead("more") == ""


def test_a_summary_without_a_scam_document_has_no_warning():
    assert scam_premise.Front(Q01["de"], [], "de").lead("Hier ist ein Überblick.") == ""


def test_an_ordinary_question_gets_no_warning_from_the_summary_rule():
    assert scam_premise.Front("When is my energy bill due?", WARNINGS, "en").lead("By 31 January.") == ""


@pytest.mark.parametrize("code", ["de", "tr", "zh", "ja"])
@pytest.mark.parametrize("stream", [False, True])
def test_q01_through_the_chat(chat_env, code, stream):
    state, prompts, store, ask = chat_env
    store({MAIL: MAIL_TEXT, BILL: BILL_TEXT})
    state["found"] = [_passage(MAIL, MAIL_TEXT), _passage(BILL, BILL_TEXT)]
    state["reply"] = "1. Energy bill. 2. Payment email from NovaTel."
    shown, warnings, _ = ask(Q01[code], stream=stream, language=code)
    assert any(w.get("kind") == "scam_signs" and w.get("file") == MAIL for w in warnings)
    first = shown.split("\n")[0]
    assert first.startswith(f"**{scam_alert.TEXTS[code][0]}** ") and MAIL in first and BILL not in first
    assert shown.rstrip().endswith(state["reply"])
