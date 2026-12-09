"""The scam test bank (fixtures/scam_bank, scripts/measure-scam-bank.py) as a guard: in each language at least 70 % of
the invented scams warn, and none of the genuine look-alikes does (the number on main before the scam kinds of 2.8.1
was 0 false alarms too). All texts are invented."""
import json
from pathlib import Path

import pytest

from app.services.document_checks import SCAM_THRESHOLD, scam_signs

BANK = Path(__file__).parent / "fixtures" / "scam_bank"
LANGUAGES = ("en", "de", "fa", "ar")


def warns(text: str) -> bool:
    return sum(s["weight"] for s in scam_signs(text)) >= SCAM_THRESHOLD


def bank(lang: str) -> dict:
    return json.loads((BANK / f"{lang}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang", LANGUAGES)
def test_bank_has_twenty_and_twenty(lang):
    b = bank(lang)
    assert len(b["scam"]) == 20 and len(b["genuine"]) == 20
    assert len({i["id"] for i in b["scam"] + b["genuine"]}) == 40


@pytest.mark.parametrize("lang", LANGUAGES)
def test_at_least_seventy_percent_of_the_scams_warn(lang):
    missed = [i["id"] for i in bank(lang)["scam"] if not warns(i["text"])]
    assert len(missed) <= 6, missed


@pytest.mark.parametrize("lang", LANGUAGES)
def test_no_genuine_look_alike_warns(lang):
    alarms = [(i["id"], scam_signs(i["text"])) for i in bank(lang)["genuine"] if warns(i["text"])]
    assert alarms == []


# holdout*.json: 10 + 10 per language each, written by someone who had seen neither the rules nor the other texts.
# holdout and holdout2 were measured blind and then used to make the rules more general; holdout3 was never used for
# tuning, so its numbers are the honest estimate of texts the rules have not seen. They may only go up.
HOLDOUT3_FLOOR = {"en": 9, "de": 7, "fa": 8, "ar": 6}


@pytest.mark.parametrize("lang", LANGUAGES)
def test_held_out_sets(lang):
    for name in ("holdout.json", "holdout2.json", "holdout3.json"):
        b = json.loads((BANK / name).read_text(encoding="utf-8"))[lang]
        found = sum(warns(i["text"]) for i in b["scam"])
        alarms = [i["id"] for i in b["genuine"] if warns(i["text"])]
        floor = HOLDOUT3_FLOOR[lang] if name == "holdout3.json" else 0.7 * len(b["scam"])
        assert found >= floor, (name, found)
        assert alarms == [], (name, alarms)


def test_bank_is_invented():
    """Domains only on .example, no real-looking web addresses."""
    import re
    items = [i for lang in LANGUAGES for i in bank(lang)["scam"] + bank(lang)["genuine"]]
    for name in ("holdout.json", "holdout2.json", "holdout3.json"):
        held = json.loads((BANK / name).read_text(encoding="utf-8"))
        items += [i for lang in LANGUAGES for i in held[lang]["scam"] + held[lang]["genuine"]]
    for item in items:
        for host in re.findall(r"(?:https?://)?([\w.-]+\.[a-z]{2,})(?:/|\b)", item["text"]):
            assert host.endswith(".example"), (item["id"], host)
