"""Harness idea A (23 Dec 2026): the dates, codes, reference numbers and amounts of a document answer, checked against
the text the model read (services/answer_values.py); and idea N: switches that turn single harness stages off for an
eval (services/harness_switches.py).

Wrong values as small models write them: a reference code with one wrong figure, a customer number copied wrong, a date
that is in no letter and not counted from one, an amount without a currency read wrong. Negative controls (no note):
every value of the letter in another way of writing it (14.03.2027 / 14 March 2027, 1.234,56 / 1,234.56, Persian and
Arabic figures, a Solar Hijri date), a deadline counted from the letter, a yearly sum of a monthly amount, the question's
own values, IBANs and amounts with a currency (payment_check's, so no value gets two notes). Everything is invented."""
import re
from datetime import date
from pathlib import Path

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.services import answer_values as av
from app.services import date_check, harness_switches, payment_check, replaced_notice
from tests.test_payment_check import LETTER as PAY_LETTER, chat_env  # noqa: F401  (the fixture: a letter, a fake model)

LETTER = ("Stadtwerke Musterstadt GmbH\nAktenzeichen: ZK-4117\nKundennummer 4711003\nRechnung vom 12.11.2026\n"
          "Bitte überweisen Sie 1.234,56 EUR bis zum 15.12.2026. Abschlag 84,20 monatlich.\n"
          "IBAN: DE89 3704 0044 0532 0130 00\nTelefon 030 1234567\n")
TODAY = date(2026, 12, 23)


@pytest.fixture(autouse=True)
def _answer_values_on(monkeypatch):
    # off by default until measured; these tests check the stage itself, so it is on here
    monkeypatch.setenv("STARKLLM_ANSWER_VALUES", "on")


def found(answer, read=LETTER):
    return av.findings(answer, read, TODAY)


# ---- values that are not in the letter ------------------------------------------------------------------------------

@pytest.mark.parametrize("answer,wrong,right", [
    ("Das Aktenzeichen ist ZK-4118.", "ZK-4118", "ZK-4117"),                       # one figure copied wrong
    ("Your customer number is 4711093.", "4711093", "4711003"),
    ("\u0634\u0645\u0627\u0631\u0647 \u067e\u0631\u0648\u0646\u062f\u0647 ZK-4118 \u0627\u0633\u062a.", "ZK-4118", "ZK-4117"),
    ("\u0634\u0645\u0627\u0631\u0647 \u0645\u0634\u062a\u0631\u06cc \u06f4\u06f7\u06f1\u06f1\u06f0\u06f9\u06f3",
     "\u06f4\u06f7\u06f1\u06f1\u06f0\u06f9\u06f3", "4711003"),                       # Persian figures
    ("Dosya numarası AB-9921.", "AB-9921", ""),                                     # made up: nothing alike
    ("Zahlen Sie bis zum 15.08.2029.", "15.08.2029", ""),                           # no date of the letter, not counted
    ("Le montant est de 1.243,56.", "1.243,56", ""),                                # an amount without currency, read wrong
])
def test_a_value_that_is_not_in_the_letter(answer, wrong, right):
    assert found(answer) == [av.Finding(wrong, right)]


# ---- the same values written otherwise, and values worked out: no note ----------------------------------------------

@pytest.mark.parametrize("answer", [
    "Das Aktenzeichen ist ZK-4117, Kundennummer 4711003.",
    "Az. ZK 4117, zahlbar bis 15. Dezember 2026.",
    "Pay by 15 December. The letter is dated 12 Nov 2026.",
    "The amount is 1,234.56; the monthly payment 84.20.",
    "Der Abschlag beträgt 84,20 im Monat, also 1.010,40 im Jahr.",                 # 12 x 84,20
    "Frist: 26.11.2026 (14 Tage nach dem Brief).",                                  # counted from the letter
    "Bis Ende Dezember, also 31.12.2026.",
    "Heute ist der 23.12.2026.",
    "Rufen Sie 030 1234567 an.",
    "\u0645\u0628\u0644\u063a \u06f1\u066c\u06f2\u06f3\u06f4\u066b\u06f5\u06f6 \u06cc\u0648\u0631\u0648 \u062a\u0627 \u06f1\u06f5.\u06f1\u06f2.\u06f2\u06f0\u06f2\u06f6\u060c \u067e\u0631\u0648\u0646\u062f\u0647 ZK-4117",
    "\u0627\u0644\u0645\u0628\u0644\u063a \u0661\u066c\u0662\u0663\u0664\u066b\u0665\u0666 \u064a\u0648\u0631\u0648\u060c \u0627\u0644\u0645\u0644\u0641 ZK-4117",
    "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u06f2\u06f4 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0627\u0633\u062a.",  # 15.12.2026, Solar Hijri
    "支付截止日期为2026年12月15日，编号ZK-4117。",
    "お支払いは2026年12月15日までです。",
    "Ödeme tarihi 15.12.2026, tutar 1.234,56 EUR, dosya ZK-4117.",
    "Write a 300-word reply; pages 2-3.",
    "IBAN DE89 3704 0044 0532 0130 06, 1.243,56 EUR.",                             # payment_check's, not this note's
    "No figures at all.",
])
def test_no_note_for_the_letters_own_values(answer):
    assert found(answer) == [], answer


def test_the_question_and_the_facts_of_the_program_count_as_read():
    read = LETTER + "\nUser: Is my file number ZK-5550 right?\nDATE FACTS (worked out by StarkLLM): - 12.11.2026 + 3 months = 12.05.2027\n"
    assert found("Your file number ZK-5550 is not in the letter; the deadline is 12.05.2027.", read) == []
    # a sum of the program (amount facts) that stands in no letter
    assert found("Zusammen 3.333,33.", LETTER + "\nAMOUNT FACTS: total 3.333,33\n") == []


def test_no_text_read_no_check():
    assert av.check("ZK-4118", None, "de", TODAY) == ""
    assert av.check("ZK-4118", "   ", "de", TODAY) == ""
    assert av.findings("ZK-4118", "", TODAY) == []


def test_no_amounts_read_nothing_to_compare_an_amount_with():
    assert found("Der Betrag ist 1.243,56.", "Aktenzeichen ZK-4117") == []
    # but a reference number is still checked
    assert found("Kundennummer 4711093.", "Kundennummer 4711003") == [av.Finding("4711093", "4711003")]


def test_the_check_never_raises(monkeypatch):
    monkeypatch.setattr(av.cv, "values", lambda text: 1 / 0)
    assert av.findings("ZK-4118", LETTER, TODAY) == []
    assert av.check("ZK-4118", LETTER, "en", TODAY) == ""


# ---- the note -------------------------------------------------------------------------------------------------------

def test_the_note_in_the_eleven_languages_and_taken_out_of_earlier_answers():
    assert set(av.TEXTS) == {"en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt"}
    for code in av.TEXTS:
        note = av.check("ZK-4118, 15.08.2029", LETTER, code, TODAY)
        assert note.startswith("\n\n**") and "ZK-4117" in note and "ZK-4118" in note and "15.08.2029" in note, code
        assert av.strip("Antwort." + note) == "Antwort.", code
        assert replaced_notice.strip("Antwort." + note) == "Antwort.", code
    assert av.check("ZK-4118", LETTER, "de", TODAY) == ("\n\n**Mit dem Brief vergleichen:** Im Dokument steht ZK-4117, nicht "
                                                       "ZK-4118. Vergleichen Sie es mit dem Brief, bevor Sie sich darauf verlassen.")
    assert av.check("15.08.2029", LETTER, "en", TODAY) == ("\n\n**Check against the letter:** Not found like this in the "
                                                          "documents: 15.08.2029. Compare it with the letter before you rely on it.")
    assert av.check("ZK-4117", LETTER, "xx", TODAY) == ""
    assert "\u2068ZK-4117\u2069" in av.check("ZK-4118", LETTER, "fa", TODAY)          # isolated in right-to-left text


def test_the_text_of_the_notes_has_no_raw_arabic_script_in_code():
    source = Path(av.__file__).read_text(encoding="utf-8")
    assert not re.search("[\u0600-\u06ff]", source)


def test_a_date_put_right_by_date_check_gets_no_second_note():
    corrected = "\n\n**Correction:** the deadline is Thursday, 24 December 2026."
    assert av._date_corrected(corrected, "The deadline is 28.12.2026.")
    assert not av._date_corrected("", "The deadline is 28.12.2026.")


def test_payment_check_asks_other_amounts():
    # the amounts without a currency are asked through payment_check's rules
    assert payment_check._unexplained("", PAY_LETTER, asked=[(123456, True)]) == []
    assert payment_check._unexplained("", PAY_LETTER, asked=[(124356, True)]) == [(124356, True)]
    assert payment_check._unexplained("Pay 1.234,56 EUR", PAY_LETTER) == []


# ---- through the chat -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("stream", [False, True])
def test_a_wrong_invoice_number_through_the_chat_gets_the_note(chat_env, stream):  # noqa: F811
    state, prompts, ask = chat_env
    state["reply"] = "Die Rechnungsnummer ist FF2026000000981, zahlbar bis 15.12.2026."
    shown, chat_id = ask("Welche Rechnungsnummer hat die Rechnung?", stream=stream)
    assert shown.startswith(state["reply"])
    assert shown.endswith(av.line("de", [av.Finding("FF2026000000981", "FF2026000000931")])), shown
    # the next question: the model reads the earlier answer without the note
    state["reply"] = "Der Betrag ist 1.234,56 EUR."
    shown, _ = ask("Und wie viel?", chat_id=chat_id, stream=stream)
    assert shown.strip() == state["reply"]
    earlier = [m["content"] for m in prompts[-1] if m["role"] == "assistant"]
    assert earlier and not any("Mit dem Brief vergleichen" in c for c in earlier)


@pytest.mark.parametrize("stream", [False, True])
def test_off_by_default_no_note(chat_env, monkeypatch, stream):  # noqa: F811
    state, prompts, ask = chat_env
    monkeypatch.delenv("STARKLLM_ANSWER_VALUES")
    assert not av.enabled()
    state["reply"] = "Die Rechnungsnummer ist FF2026000000981."
    shown, _ = ask("Welche Rechnungsnummer hat die Rechnung?", stream=stream)
    assert shown.strip() == state["reply"]


# ---- idea N: the switches -------------------------------------------------------------------------------------------

def test_every_stage_is_on_unless_switched_off(monkeypatch):
    monkeypatch.delenv(harness_switches.ENV, raising=False)
    assert all(harness_switches.on(name) for name in harness_switches.STAGES)
    monkeypatch.setenv(harness_switches.ENV, "sum_facts, date_check;nonsense")
    assert harness_switches.off() == {"sum_facts", "date_check"}
    assert not harness_switches.on("sum_facts") and harness_switches.on("payment_check")
    monkeypatch.setenv(harness_switches.ENV, "ALL")
    assert harness_switches.off() == set(harness_switches.STAGES)
    assert harness_switches.describe() == {"harness_off": sorted(harness_switches.STAGES)}


def test_the_switch_works_only_in_an_eval_build(monkeypatch):
    # owner, 23 Dec 2026: no switch in a package for users; one variable for both lists (services/guard_registry.py)
    assert harness_switches.ENV == "STARKLLM_GUARDS_OFF"
    monkeypatch.setenv(harness_switches.ENV, "all")
    monkeypatch.setenv(harness_switches.EVAL_ENV, "0")
    assert harness_switches.off() == frozenset() and harness_switches.on("payment_check")
    with harness_switches.switched_off("payment_check"):
        assert harness_switches.on("payment_check")
    monkeypatch.setenv(harness_switches.EVAL_ENV, "1")
    monkeypatch.setattr(harness_switches, "SOURCE_MARK", Path("/no/such/conftest.py"))
    assert harness_switches.off() == frozenset()


def test_switched_off_in_a_block(monkeypatch):
    monkeypatch.delenv(harness_switches.ENV, raising=False)
    with harness_switches.switched_off("payment_check"):
        assert not harness_switches.on("payment_check")
        with harness_switches.switched_off("payment_check", "sum_facts"):
            assert not harness_switches.on("sum_facts")
        assert not harness_switches.on("payment_check") and harness_switches.on("sum_facts")
    assert harness_switches.on("payment_check")
    with pytest.raises(ValueError):
        with harness_switches.switched_off("no_such_stage"):
            pass


def test_every_listed_stage_is_asked_in_its_module():
    services = Path(av.__file__).parent
    code = "\n".join(p.read_text(encoding="utf-8") for p in services.glob("*.py") if p.name != "harness_switches.py")
    for name in harness_switches.STAGES:
        assert f'harness_switches.on("{name}")' in code, name


def test_the_switches_turn_the_stages_off(monkeypatch):
    monkeypatch.delenv(harness_switches.ENV, raising=False)
    notes = date_check.notes_after([], PAY_LETTER, "de", False, "", "", "", TODAY)
    wrong = "Bitte überweisen Sie 1.234,56 EUR an DE89 3704 0044 0532 0130 06. Das ist am Montag, 15.12.2026."
    assert payment_check.line("de", ["iban_invalid"]) in notes(wrong)
    assert date_check.weekday_line(wrong, TODAY, "de")
    with harness_switches.switched_off("payment_check"):
        assert payment_check.line("de", ["iban_invalid"]) not in notes(wrong) and notes(wrong)
    with harness_switches.switched_off("payment_check", "date_check"):
        assert notes(wrong) == ""
    assert av.check("ZK-4118", LETTER, "de", TODAY)
    monkeypatch.setenv("STARKLLM_ANSWER_VALUES", "off")   # its own on-switch, not the off-list
    assert av.check("ZK-4118", LETTER, "de", TODAY) == ""
    from app.services import quote_check, weekday_fix
    with harness_switches.switched_off("quote_check"):
        assert quote_check.unverified('He wrote "nothing like this at all here".', ["Another text entirely."]) == []
    with harness_switches.switched_off("weekday_fix"):
        assert weekday_fix.fix(wrong, TODAY, "de") == wrong
        inner = object()
        assert weekday_fix.wrap(inner, TODAY, "de") is inner


def test_the_eval_docs_name_every_stage():
    readme = (Path(__file__).resolve().parents[2] / "eval" / "README.md").read_text(encoding="utf-8")
    assert harness_switches.ENV in readme
    for name in harness_switches.STAGES:
        assert f"`{name}`" in readme, name
