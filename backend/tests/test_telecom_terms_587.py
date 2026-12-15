"""#587: the general terms of a telecom company are no scam (MSI, 2.8.1 everyday-v1.1: ar Q17, tr Q17, ar Q01).

The terms carry weak signs any long contract has: "keep your passwords and PINs secret" (counted as a demand of
secrecy), "we process your notice within 24 hours" (time pressure), "we may verify your identity". In Turkish the three
weak signs reached the threshold. In Arabic the Persian rule word for "inheritance" was found inside the Arabic word
for "natural disasters" (a prize or inheritance with a fee: a strong sign).

Now the reader's own passwords and PINs are no secrecy demand, and the Persian word only counts as a word of its own.
The scams of the same kit (the phishing mail) are still found, and the scam bank is unchanged
(scripts/measure-scam-bank.py: the same numbers before and after).
"""
import json
from pathlib import Path

import pytest

from app.services import document_checks as dc

FIXTURES = Path(__file__).parent / "fixtures" / "telecom_terms"
# the Arabic and Persian sentences (docs/RULES.md, R2: Arabic script only in fixtures)
SENTENCES = json.loads((FIXTURES / "sentences.json").read_text(encoding="utf-8"))
LANGUAGES = ("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it")


def _text(code, name):
    return (FIXTURES / f"{code}-{name}").read_text(encoding="utf-8")


def _scams(file, text):
    return [f for f in dc.findings([{"file": file, "text": text}]) if f["kind"] == "scam_signs"]


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_telecom_terms_are_no_scam(code):
    terms = "15_terms_conditions_telecom.txt"
    assert _scams(terms, _text(code, terms)) == []
    assert "secrecy" not in {s["sign"] for s in dc.scam_signs(_text(code, terms))}


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_phishing_mail_of_the_same_kit_is_still_a_scam(code):
    mail = "12_email_payment_failed.txt"
    found = _scams(mail, _text(code, mail))
    assert found and "secret_request" in found[0]["signs"]


@pytest.mark.parametrize("sentence", [
    "You are responsible for keeping your passwords and PINs secret.",
    "Sie sind verpflichtet, Ihre Passwörter, Ihre PIN und Ihre PUK geheim zu halten.",
    "Usted es responsable de mantener en secreto sus contraseñas y códigos PIN.",
    "Şifrelerinizi ve PIN kodlarınızı gizli tutmaktan siz sorumlusunuz.",
    *SENTENCES["own_secrets"].values(),
    "请对您的密码保密。",
])
def test_keeping_ones_own_passwords_secret_is_no_secrecy_demand(sentence):
    assert not dc._secrecy_asked(sentence)


@pytest.mark.parametrize("sentence", [
    "Keep this matter strictly confidential and do not tell your bank. Pay 900 EUR today.",
    "Behandeln Sie diese Angelegenheit vertraulich und sprechen Sie mit niemandem darüber.",
    "Bu konuyu gizli tutun ve kimseye söylemeyin.",
    *SENTENCES["secret_matter"].values(),
    "此事请严格保密，不要告诉任何人。",
])
def test_a_demand_to_keep_the_matter_secret_still_counts(sentence):
    assert dc._secrecy_asked(sentence)


def test_the_persian_word_for_inheritance_is_not_found_inside_the_arabic_word_for_disasters():
    disasters, inheritance = SENTENCES["disasters_ar"], SENTENCES["inheritance_fa"]
    assert not dc.ADVANCE_FEE.search(disasters)
    assert dc.ADVANCE_FEE.search(inheritance)
