"""The filters of the v3 mix (mix_v3.py): offline, no datasets needed. Run: python research/own-model/tests/test_mix_v3.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mix_v3  # noqa: E402

NOTHING = {"strings": [], "numbers": []}
GOOD_EN = ("How do I ask my landlord to fix the heater?",
           "Write a short, polite message. Say what is broken, since when, and ask for a date for the repair. "
           "Keep a copy of what you send.")


def test_a_plain_answer_is_kept():
    assert mix_v3.reason("en", *GOOD_EN, NOTHING) == ""


def test_personal_data_is_found():
    assert mix_v3.personal("write to jane.doe@example.org today") == "e-mail"
    assert mix_v3.personal("IBAN DE89 3704 0044 0532 0130 00") == "iban"
    assert mix_v3.personal("call +49 30 1234567 now") == "phone"
    assert mix_v3.personal("card 4111 1111 1111 1111") == "card"
    assert mix_v3.personal("card 4111 1111 1111 1112") == ""  # not a valid card number
    assert mix_v3.personal("I live at Gartenstraße 19") == "street"
    assert mix_v3.personal("The meeting has 25 people and costs 300 euros.") == ""


def test_the_filters_drop_what_they_should():
    q, a = GOOD_EN
    assert mix_v3.reason("en", q, a + "\nSee https://example.org", NOTHING) == "web address"
    assert mix_v3.reason("en", q, a + "\n```\ncode\n```", NOTHING) == "markup or code"
    assert mix_v3.reason("en", q, "Too short.", NOTHING) == "answer length"
    assert mix_v3.reason("de", q, a, NOTHING) == "language of the answer"
    assert mix_v3.reason("en", q, a + " It is 60\u06f0 degrees.", NOTHING) == "digits of two scripts mixed"
    wrapped = "This text was copied\nfrom a book and keeps\nits old line breaks\nin the middle of sentences, which reads badly."
    assert mix_v3.reason("en", q, wrapped, NOTHING) == "hard line breaks inside sentences"
    titles = "Some songs:\n" + "\n".join(f'"Song number {i}" by Band {i}' for i in range(5))
    assert mix_v3.reason("en", q, titles, NOTHING) == "list of titles (often made up)"
    assert mix_v3.reason("en", q, a, {"strings": ["landlord"], "numbers": []}) == "letter task names"
    assert mix_v3.reason("en", "Which drug helps with diabetes?", a, NOTHING) == "health, law or tax"
    assert mix_v3.reason("en", "Do I have to pay taxes on this?", a, NOTHING) == "health, law or tax"
    assert mix_v3.reason("en", "Can my landlord sue me?", a, NOTHING) == "health, law or tax"
    assert mix_v3.reason("en", "How do I bake bread?", a, NOTHING) == ""  # "bread" is no "dose" or "drug"


def test_oasst_flags():
    ok = {"review_result": True, "labels": {"pii": {"value": 0.0}, "quality": {"value": 0.8}}}
    assert mix_v3.oasst_flag(ok) == ""
    assert mix_v3.oasst_flag(dict(ok, labels={"pii": {"value": 0.5}})) == "flag: personal data (pii)"
    assert mix_v3.oasst_flag(dict(ok, labels={"quality": {"value": 0.2}})) == "flag: low quality"
    assert mix_v3.oasst_flag(dict(ok, deleted=True)) == "not reviewed, deleted or synthetic"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
