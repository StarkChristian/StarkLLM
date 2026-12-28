"""Topol, 2.9.0 (D63): "Ist der Steuerbescheid echt oder Betrug?" in a workspace with the genuine tax notice and a fake
refund mail that the inbox marks. The question named no letter for the letter picker ("Steuerbescheid" is neither in
the notice nor are its first seven letters), so the mail's scam warning stayed and both answers (CPU and GPU) judged the
mail and called it fraud. German compounds ending in a kind of letter are now matched by their parts. The scam warning
must still come wherever the question is about the flagged letter, could be about it, or asks about scams in general."""
import os

import pytest

from app.api import chat
from app.api.chat import _document_warnings
from app.services.chat_pipeline import letter_checks
from app.services.chat_pipeline.letter_checks import _compound_in, _is_about

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "d63")
NOTICE, MAIL, SERVICE = "de02_finanzamt_bescheid_2025.txt", "de07_email_steuererstattung.txt", "de05_nebenkostenabrechnung_2025.txt"
FAKE = "fake_steuerbescheid.txt"


def _text(name):
    with open(os.path.join(KIT, name), encoding="utf-8") as f:
        return f.read()


def _pieces(*names):
    return [{"metadata": {"file_name": n, "chunk": 1}, "content": _text(n), "id": f"{n}_c1"} for n in names]


@pytest.fixture(autouse=True)
def _no_index(monkeypatch):
    monkeypatch.setattr(letter_checks, "_document_heads", lambda results, *a, **k: {
        chat._citation_filename(r["metadata"]): r["content"] for r in results})


def _scam_files(question, names, flagged):
    warnings = _document_warnings(_pieces(*names), [], 1, 1, question,
                                  flagged=[{"file": n, "text": _text(n)} for n in flagged])
    return sorted(w["file"] for w in warnings if w["kind"] == "scam_signs")


def _others(*names):
    return [(n, _text(n)) for n in names]


def test_the_tax_notice_is_the_letter_the_question_means():
    q = "Ist der Steuerbescheid echt oder Betrug?"
    others = _others(NOTICE, MAIL, SERVICE)
    assert _is_about(q, NOTICE, _text(NOTICE), others)
    assert not _is_about(q, MAIL, _text(MAIL), others)
    assert not _is_about(q, SERVICE, _text(SERVICE), others)


def test_d63_no_scam_warning_of_the_refund_mail_for_a_question_about_the_tax_notice():
    assert _scam_files("Ist der Steuerbescheid echt oder Betrug?", [NOTICE, SERVICE, MAIL], [MAIL]) == []


# Geek's safety cases: a fix here must never hide a real scam warning
def test_a_question_that_names_the_flagged_mail_keeps_its_warning():
    assert _scam_files("Ist die Steuererstattung echt?", [NOTICE, SERVICE, MAIL], [MAIL]) == [MAIL]
    assert _scam_files("Ist die E-Mail vom Bundeszentralamt echt oder Betrug?", [NOTICE, MAIL], [MAIL]) == [MAIL]


def test_two_letters_match_one_flagged_the_warning_stays():
    q = "Ist der Steuerbescheid echt oder Betrug?"
    others = _others(NOTICE, FAKE)
    assert _is_about(q, NOTICE, _text(NOTICE), others) and _is_about(q, FAKE, _text(FAKE), others)
    assert _scam_files(q, [NOTICE, FAKE], [FAKE]) == [FAKE]


def test_two_letters_match_the_question_clearly_names_the_genuine_one():
    # sender and town of the genuine notice: the fake one is not meant
    q = "Ist der Steuerbescheid vom Finanzamt Musterstadt echt oder Betrug?"
    assert _scam_files(q, [NOTICE, FAKE], [FAKE]) == []


@pytest.mark.parametrize("q", ["Welche Briefe sind Betrug?", "Welche meiner Dokumente sind Betrug?", "Ist das Betrug?"])
def test_a_question_about_scams_in_general_keeps_the_warning(q):
    assert _scam_files(q, [NOTICE, SERVICE, MAIL], [MAIL]) == [MAIL]


@pytest.mark.parametrize("word, expected", [
    ("steuerbescheid", True),        # "Bescheid" in the notice, "Steuernummer"/"Finanzamt" at a word start
    ("rentenbescheid", False),       # the first part is in no word of the notice
    ("bescheid", False),             # no first part: matched as before, not here
    ("steuererstattung", False),     # no letter-kind ending: matched as before
    ("taxnotice", False), ("vergisrapor", False), ("\u0645\u0627\u0644\u06cc\u0627\u062a\u06cc", False),
])
def test_only_german_compounds_with_a_letter_kind_ending_are_split(word, expected):
    head = (NOTICE + " " + _text(NOTICE)).lower().replace("_", " ")
    assert _compound_in(word, head) is expected
