"""MSI everyday-v1 (2.8.1-beta.3): "Is the tax assessment real or a scam?" (fa Q23) and "a short summary of all my
documents" (en, es, fa Q01).

* Q23: the 24 pieces held six of the genuine tax notice and the rest from fourteen other documents, the phishing mail,
  the fake reminder and the bank statement among them. The answer called the tax notice a scam with the statement's
  IBAN, the reminder's collection threat and the mail's links. A question whether one letter is genuine now gets that
  letter's passages alone (_judged_letter_only); a question about several letters or none keeps them all.
* Q01: the summary got one or two pieces of the phishing mail, without its signs, so no warning reached it. A summary
  now reads the letters the inbox marks whole (_flagged_letters), as "Which letters are scams?" does; this test gives
  _document_warnings what the chat gives it then.
Persian is written with escapes (scripts/check-languages.py).
"""
import json
import os

import pytest

from app.api import chat
from app.services.chat_pipeline import letter_checks
from app.api.chat import _document_warnings, _judged_letter_only

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "everyday281")
FILES = ("07_tax_notice.txt", "10_energy_annual_bill.txt", "12_email_payment_failed.txt", "13_invoice_reminder.txt")
FA_Q23 = "\u0628\u0631\u06af \u062a\u0634\u062e\u06cc\u0635 \u0645\u0627\u0644\u06cc\u0627\u062a \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a \u06cc\u0627 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc\u061f"
FA_Q01 = "\u06cc\u06a9 \u062e\u0644\u0627\u0635\u0647 \u06a9\u0648\u062a\u0627\u0647 \u0627\u0632 \u0647\u0645\u0647 \u0627\u0633\u0646\u0627\u062f\u0645 \u0628\u0647 \u0645\u0646 \u0628\u062f\u0647."
SUMMARY = {"en": "Give me a short overview of all my documents.",
           "es": "Hazme un resumen breve de todos mis documentos.",
           "fa": FA_Q01}


def _text(lang, name):
    if lang in ("ar", "fa"):  # stored escaped (scripts/check-languages.py)
        with open(os.path.join(KIT, lang + ".json"), encoding="utf-8") as f:
            return json.load(f)[name]
    with open(os.path.join(KIT, lang, name), encoding="utf-8") as f:
        return f.read()


def _pieces(lang, first_only=False):
    """Each document in two pieces, as the search brings them (chunk 1 is the beginning)."""
    out = []
    for name in FILES:
        text = _text(lang, name)
        half = text.find("\n", len(text) // 2) + 1 or len(text)
        for n, part in enumerate((text[:half], text[half:]), 1):
            if part.strip() and not (first_only and n > 1):
                out.append({"metadata": {"file_name": name, "chunk": n}, "content": part, "id": f"{name}_c{n}"})
    return out


@pytest.fixture(autouse=True)
def _no_index(monkeypatch):
    # the beginnings are among the pieces; nothing is looked up in a search index
    monkeypatch.setattr(letter_checks, "_document_heads", lambda results, *a, **k: {
        chat._citation_filename(r["metadata"]): r["content"] for r in results if r["metadata"].get("chunk") == 1})


def test_a_question_about_the_tax_notice_reads_the_tax_notice_alone():
    kept = _judged_letter_only(_pieces("fa"), FA_Q23, 1, 1)
    assert {r["metadata"]["file_name"] for r in kept} == {"07_tax_notice.txt"}
    assert len(kept) == 2


@pytest.mark.parametrize("question", [
    "Which of my letters are scams?",
    "Is this a scam?",
    # a message of its own on one line: about that message, not a letter
    "Is this SMS a scam? Royal Mail: your parcel is on hold, pay GBP 1.45 within 24 hours: royalmail-fee.top/uk",
])
def test_other_questions_keep_every_passage(question):
    pieces = _pieces("en")
    assert _judged_letter_only(pieces, question, 1, 1) == pieces


@pytest.mark.parametrize("lang", sorted(SUMMARY))
def test_a_summary_warns_of_the_flagged_letters_read_whole(lang):
    question = SUMMARY[lang]
    pieces = _pieces(lang, first_only=True)
    flagged = [{"file": n, "text": _text(lang, n)} for n in ("12_email_payment_failed.txt", "13_invoice_reminder.txt")]
    warnings = _document_warnings(pieces, [], 1, 1, question, flagged=flagged)
    assert sorted(w["file"] for w in warnings if w["kind"] == "scam_signs") == [
        "12_email_payment_failed.txt", "13_invoice_reminder.txt"]
