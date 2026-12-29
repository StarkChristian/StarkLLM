"""Action cards against fictional full-length letters (fixtures/action_letters_de.json): each letter brings exactly
its cards and the dates it really states, look-alike letters (invoices, reminders, refusals, adverts) bring none, and
the cards read in German, English and Persian."""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from app.services import action_cards as ac
from app.services.action_cards import matcher

D = date.fromisoformat
TODAY = D("2026-12-15")
CORPUS = json.loads((Path(__file__).parent / "fixtures" / "action_letters_de.json").read_text(encoding="utf-8"))
LETTERS = CORPUS["letters"]
LOOK_ALIKES = CORPUS["look_alikes"]
_ARABIC_SCRIPT = re.compile(r"[\u0600-\u06FF]")


def _facts(day):
    return {"letter": True, "date": {"value": day}, "sender": {"value": "Absender"}, "references": []}


@pytest.mark.parametrize("letter", LETTERS, ids=[x["id"] for x in LETTERS])
def test_letter_brings_exactly_its_cards(letter):
    cards = ac.build(letter["text"], _facts(letter["letter_date"]), "en", TODAY)
    assert [c["id"] for c in cards] == letter["cards"]


@pytest.mark.parametrize("letter", LETTERS, ids=[x["id"] for x in LETTERS])
def test_letter_yields_only_the_dates_it_states(letter):
    found = matcher.inputs(letter["text"], D(letter["letter_date"]))
    for name, want in letter["inputs"].items():
        got = found[name].isoformat() if found[name] else None
        assert got == want, name


@pytest.mark.parametrize("letter", LOOK_ALIKES, ids=[x["id"] for x in LOOK_ALIKES])
def test_look_alike_letter_brings_no_card(letter):
    assert ac.build(letter["text"], _facts("2026-12-01"), "en", TODAY) == []


def test_every_card_of_the_list_is_met_by_a_letter():
    met = {cid for x in LETTERS for cid in x["cards"]}
    assert met == set(ac.catalog.cards()), set(ac.catalog.cards()) - met


@pytest.mark.parametrize("letter", LETTERS, ids=[x["id"] for x in LETTERS])
def test_cards_read_in_german_english_and_persian(letter):
    by_lang = {lang: ac.build(letter["text"], _facts(letter["letter_date"]), lang, TODAY) for lang in ("de", "en", "fa")}
    assert [c["id"] for c in by_lang["de"]] == [c["id"] for c in by_lang["en"]] == [c["id"] for c in by_lang["fa"]]
    for de, en, fa in zip(by_lang["de"], by_lang["en"], by_lang["fa"]):
        assert de["deadline"] == en["deadline"] == fa["deadline"], de["id"]   # the language changes words, not days
        for key in ("title", "do", "why"):
            assert de[key] and en[key] and fa[key], (de["id"], key)
            assert de[key] != en[key], (de["id"], key)
            assert _ARABIC_SCRIPT.search(fa[key]) and not _ARABIC_SCRIPT.search(en[key]), (de["id"], key)
        if de.get("draft"):
            assert de["draft"]["text"] == fa["draft"]["text"]                 # the letter stays German
            assert _ARABIC_SCRIPT.search(fa["draft"]["note"]), de["id"]
