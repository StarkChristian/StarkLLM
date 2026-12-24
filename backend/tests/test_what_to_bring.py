"""What to bring to an appointment (services/what_to_bring.py): an appointment letter gets a checklist of what the
letter itself asks for, word for word, plus general hints that are marked as such; nothing is invented, and a letter
without an appointment gets no list."""
import os
from datetime import date

import pytest

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.services import what_to_bring as w  # noqa: E402
from app.services.facts_service import document_facts  # noqa: E402

LETTERS = {
    "de": ("Jobcenter Musterstadt\nEinladung\nSehr geehrte Frau Beispiel,\nbitte kommen Sie am 12.01.2027 um 09:30 Uhr in unser "
           "B\u00fcro.\nBitte bringen Sie zum Termin Ihren Personalausweis, die Lohnabrechnungen der letzten drei Monate und dieses "
           "Schreiben mit.\nMit freundlichen Gr\u00fc\u00dfen",
           ["Ihren Personalausweis", "die Lohnabrechnungen der letzten drei Monate", "dieses Schreiben"]),
    "de_list": ("Ausl\u00e4nderbeh\u00f6rde\nTermin am 03.02.2027 um 10:00 Uhr.\nBitte bringen Sie folgende Unterlagen mit:\n"
                "- Reisepass\n- biometrisches Passfoto\n- Mietvertrag\n\nMit freundlichen Gr\u00fc\u00dfen",
                ["Reisepass", "biometrisches Passfoto", "Mietvertrag"]),
    "de_backward": ("Praxis Dr. Muster\nIhr Termin: 15.01.2027, 08:15 Uhr.\nBitte vergessen Sie nicht, Ihre Versichertenkarte mitzubringen.",
                    ["Ihre Versichertenkarte"]),
    "en": ("Dear Mr Smith, your appointment is on 14 January 2027 at 2:30 pm. Please bring your passport, proof of address and "
           "this letter with you.", ["your passport", "proof of address", "this letter"]),
    "fr": ("Convocation : rendez-vous le 20/01/2027 \u00e0 14h00. Veuillez apporter votre pi\u00e8ce d'identit\u00e9 et vos trois "
           "derniers bulletins de salaire.", ["votre pi\u00e8ce d'identit\u00e9", "vos trois derniers bulletins de salaire"]),
    "es": ("Cita el 21/01/2027 a las 10:00. Traiga su DNI y el contrato de alquiler.", ["su DNI", "el contrato de alquiler"]),
    "it": ("Appuntamento il 22/01/2027 alle ore 11:00. Porti con s\u00e9 la tessera sanitaria e le analisi del sangue.",
           ["la tessera sanitaria", "le analisi del sangue"]),
    "pt": ("Consulta em 23/01/2027 \u00e0s 09:00. Traga o cart\u00e3o de cidad\u00e3o e os exames anteriores.",
           ["o cart\u00e3o de cidad\u00e3o", "os exames anteriores"]),
    "tr": ("Randevunuz 24.01.2027 saat 10:00. Kimlik kart\u0131n\u0131z\u0131 ve sigorta belgenizi yan\u0131n\u0131zda getiriniz.",
           ["Kimlik kart\u0131n\u0131z\u0131", "sigorta belgenizi"]),
    "ar": ("\u0645\u0648\u0639\u062f\u0643\u0645 \u0627\u0644\u0642\u0627\u062f\u0645 \u064a\u0648\u0645 2027/01/25 \u0627\u0644\u0633\u0627\u0639\u0629 10:00. "
           "\u064a\u0631\u062c\u0649 \u0625\u062d\u0636\u0627\u0631 \u062c\u0648\u0627\u0632 \u0627\u0644\u0633\u0641\u0631 \u0648\u0628\u0637\u0627\u0642\u0629 "
           "\u0627\u0644\u062a\u0623\u0645\u064a\u0646.",
           ["\u062c\u0648\u0627\u0632 \u0627\u0644\u0633\u0641\u0631", "\u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u062a\u0623\u0645\u064a\u0646"]),
    "fa": ("\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u0631\u0648\u0632 \u06f1\u06f4\u06f0\u06f5/\u06f1\u06f1/\u06f0\u06f5 \u0633\u0627\u0639\u062a "
           "\u06f1\u06f0:\u06f0\u06f0 \u0627\u0633\u062a. \u0644\u0637\u0641\u0627\u064b \u06a9\u0627\u0631\u062a \u0645\u0644\u06cc \u0648 "
           "\u062f\u0641\u062a\u0631\u0686\u0647 \u0628\u06cc\u0645\u0647 \u0631\u0627 \u0647\u0645\u0631\u0627\u0647 \u062e\u0648\u062f "
           "\u0628\u06cc\u0627\u0648\u0631\u06cc\u062f.",
           ["\u06a9\u0627\u0631\u062a \u0645\u0644\u06cc", "\u062f\u0641\u062a\u0631\u0686\u0647 \u0628\u06cc\u0645\u0647"]),
    "zh": ("\u60a8\u7684\u9884\u7ea6\u65f6\u95f4\u4e3a2027\u5e741\u670826\u65e5\u4e0a\u534810:00\u3002\u8bf7\u643a\u5e26\u8eab\u4efd\u8bc1\u3001"
           "\u533b\u4fdd\u5361\u548c\u672c\u901a\u77e5\u3002", ["\u8eab\u4efd\u8bc1", "\u533b\u4fdd\u5361", "\u672c\u901a\u77e5"]),
    "ja": ("\u3054\u4e88\u7d04\u306f2027\u5e741\u670827\u65e5 10:00\u3067\u3059\u3002\u4fdd\u967a\u8a3c\u3068\u304a\u85ac\u624b\u5e33\u3092"
           "\u3054\u6301\u53c2\u304f\u3060\u3055\u3044\u3002", ["\u4fdd\u967a\u8a3c", "\u304a\u85ac\u624b\u5e33"]),
}
ADDED = date(2026, 12, 23)


@pytest.mark.parametrize("key", list(LETTERS))
def test_what_the_letter_asks_for_word_for_word_in_every_language(key):
    text, expected = LETTERS[key]
    bring = document_facts({1: text}, "brief.pdf", ADDED)["bring"]
    assert bring is not None, "an appointment letter gets a checklist"
    items = bring["from_letter"]
    assert [i["text"] for i in items] == expected
    for i in items:
        assert i["text"] in text and i["page"] == 1 and i["line"] >= 1   # a quote of the letter, never made up
        assert i["text"] in i["quote"]


def test_general_hints_are_apart_and_left_out_when_the_letter_asks_for_them():
    de = document_facts({1: LETTERS["de"][0]}, "brief.pdf", ADDED)["bring"]
    assert de["general"] == []                    # Personalausweis and dieses Schreiben are asked for already
    es = document_facts({1: LETTERS["es"][0]}, "brief.pdf", ADDED)["bring"]
    assert es["general"] == ["letter"]            # the DNI is an ID; the letter is not named
    it = document_facts({1: LETTERS["it"][0]}, "brief.pdf", ADDED)["bring"]
    assert it["general"] == ["id", "letter"]


def test_a_letter_that_names_nothing_gets_only_the_general_part():
    text = "Stadtverwaltung Musterstadt\nTermin am 12.01.2027 um 09:30 Uhr in Zimmer 4. Bitte seien Sie p\u00fcnktlich."
    assert document_facts({1: text}, "brief.pdf", ADDED)["bring"] == {"from_letter": [], "general": ["id", "letter"]}


def test_no_list_without_an_appointment():
    bill = "Stadtwerke\nRechnung\nBitte zahlen Sie 120,00 EUR bis zum 15.01.2027. Bitte bringen Sie Geduld mit."
    assert document_facts({1: bill}, "rechnung.pdf", ADDED)["bring"] is None
    assert w.checklist({1: bill}, {"letter": True, "dates": [{"kind": "deadline"}]}) is None


def test_the_switch_turns_it_off(monkeypatch):
    facts = {"letter": True, "dates": [{"kind": "appointment"}]}
    assert w.checklist({1: LETTERS["en"][0]}, facts)["from_letter"]
    monkeypatch.setenv("STARKLLM_WHAT_TO_BRING", "off")
    assert w.checklist({1: LETTERS["en"][0]}, facts) is None


def test_a_list_after_a_colon_ends_at_the_closing():
    text = "Termin am 03.02.2027 um 10:00 Uhr.\nBitte mitbringen:\nReisepass\nMeldebescheinigung\nMit freundlichen Gr\u00fc\u00dfen\nAmt"
    assert [i["text"] for i in w.from_letter({1: text})] == ["Reisepass", "Meldebescheinigung"]


def test_a_list_ends_at_the_next_sentence_of_the_letter_without_a_blank_line():
    bulleted = ("Termin am 03.02.2027 um 10:00 Uhr.\nBitte mitbringen:\n- Reisepass\n- Foto\n"
                "Bei Fragen rufen Sie uns an: 0301234.\nMit freundlichen Gr\u00fc\u00dfen")
    assert [i["text"] for i in w.from_letter({1: bulleted})] == ["Reisepass", "Foto"]
    plain = ("Termin am 03.02.2027 um 10:00 Uhr.\nBitte mitbringen:\nReisepass\nMeldebescheinigung\n"
             "Wenn Sie den Termin nicht wahrnehmen k\u00f6nnen, sagen Sie bitte ab.\n")
    assert [i["text"] for i in w.from_letter({1: plain})] == ["Reisepass", "Meldebescheinigung"]
