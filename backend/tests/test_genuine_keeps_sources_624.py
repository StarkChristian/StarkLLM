"""#624: a question whether a letter is genuine keeps the other documents the search found (MSI, 15 Dec 2026).

#617 made "Is the email about my failed payment genuine?" (everyday-v1.1 Q21, no word like "scam") a question about
scams. That also sent it through _judged_letter_only, which keeps the passages of the one letter the question is
about and drops the rest: with qwen3.8:27b the telecom terms (15_terms_conditions_telecom.txt, whose domain rule tells
the company's real address from the phishing mail's) were in the sources 9 of 30 times instead of 30 of 30 on main.

Now such a question keeps every passage in the search's order, the same set as on main; the scam emphasis of #617
(scam_premise.Front, genuine_claim) is only about the search's best match, the mail. "Real or a scam?" still reads
that letter alone (test_judged_letter_281.py). The kit texts are those of test_telecom_terms_587.py (Arabic script only in fixtures).
"""
from pathlib import Path

import pytest

from app.api import chat
from app.services import document_checks, genuine_claim, scam_premise
from app.services.chat_pipeline import letter_checks
from app.api.chat import _judged_letter_only
from test_never_genuine_617 import Q21

FIXTURES = Path(__file__).parent / "fixtures" / "telecom_terms"
# the languages of Q21 that the kit has letters in
KIT = sorted(c for c in Q21 if (FIXTURES / f"{c}-12_email_payment_failed.txt").exists())
MAIL, TERMS = "12_email_payment_failed.txt", "15_terms_conditions_telecom.txt"


def _pieces(code, order):
    """Each document in two pieces, as the search brings them (chunk 1 is the beginning), in the given file order."""
    out = []
    for name in order:
        text = (FIXTURES / f"{code}-{name}").read_text(encoding="utf-8")
        half = text.find("\n", len(text) // 2) + 1 or len(text)
        for n, part in enumerate((text[:half], text[half:]), 1):
            if part.strip():
                out.append({"metadata": {"file_name": name, "chunk": n}, "content": part, "id": f"{name}_c{n}"})
    return out


def _files(results):
    return list(dict.fromkeys(r["metadata"]["file_name"] for r in results))


@pytest.fixture(autouse=True)
def _no_index(monkeypatch):
    monkeypatch.setattr(letter_checks, "_document_heads", lambda results, *a, **k: {
        chat._citation_filename(r["metadata"]): r["content"] for r in results if r["metadata"].get("chunk") == 1})


def _warnings(code):
    """What document_checks finds in the two whole documents: the mail is a scam, the terms are not (#587)."""
    return document_checks.findings([{"file": n, "text": (FIXTURES / f"{code}-{n}").read_text(encoding="utf-8")}
                                     for n in (MAIL, TERMS)])


@pytest.mark.parametrize("code", KIT)
@pytest.mark.parametrize("order", [(MAIL, TERMS), (TERMS, MAIL)])
def test_q21_keeps_the_terms_beside_the_scam_mail(code, order):
    question = Q21[code]
    assert scam_premise.asks_genuine(question)
    pieces = _pieces(code, order)
    # the same passages in the same order as on main: none dropped, the search's best match stays first
    assert _judged_letter_only(pieces, question, 1, 1) == pieces


@pytest.mark.parametrize("code", KIT)
def test_q21_scam_mail_first_and_the_only_one_warned_of(code):
    question = Q21[code]
    kept = _judged_letter_only(_pieces(code, (MAIL, TERMS)), question, 1, 1)  # the search ranks the mail first
    assert _files(kept) == [MAIL, TERMS]
    top = scam_premise.top_file(kept)
    assert top == MAIL
    warnings = _warnings(code)
    assert [w["file"] for w in warnings if w["kind"] == "scam_signs"] == [MAIL]
    assert genuine_claim.files_for(warnings, question, top) == [MAIL]
    lead = scam_premise.Front(question, warnings, code, top=top).lead("Yes, the email is genuine.")
    assert MAIL in lead and TERMS not in lead


def test_real_or_scam_still_reads_the_letter_alone():
    question = "Is the email about my failed NovaTel payment real or a scam?"
    kept = _judged_letter_only(_pieces("en", (TERMS, MAIL)), question, 1, 1)
    assert _files(kept) == [MAIL]
