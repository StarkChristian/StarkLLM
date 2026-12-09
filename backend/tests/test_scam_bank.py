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


# Sets of 10 + 10 per language, each written by someone who had seen neither the rules nor the other texts.
# holdout, holdout2 and ar_tune (Arabic, UAE style) were measured blind and then used to make the rules more general;
# holdout3 and holdout4_ar (Arabic, UAE style) were never used for tuning, so their numbers are the honest estimate for
# texts the rules have not seen: their blind results are floors that may only go up.
HELD_OUT = ("holdout.json", "holdout2.json", "holdout3.json", "ar_tune.json", "holdout4_ar.json")
BLIND_FLOOR = {"holdout3.json": {"en": 9, "de": 7, "fa": 8, "ar": 6}, "holdout4_ar.json": {"ar": 6}}


def held(name: str) -> dict:
    return json.loads((BANK / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang", LANGUAGES)
def test_held_out_sets(lang):
    for name in HELD_OUT:
        b = held(name).get(lang)
        if not b:
            continue
        found = sum(warns(i["text"]) for i in b["scam"])
        alarms = [i["id"] for i in b["genuine"] if warns(i["text"])]
        floor = BLIND_FLOOR[name][lang] if name in BLIND_FLOOR else 0.7 * len(b["scam"])
        assert found >= floor, (name, found)
        assert alarms == [], (name, alarms)


def test_bank_is_invented():
    """Domains only on .example, no real-looking web addresses."""
    import re
    items = [i for lang in LANGUAGES for i in bank(lang)["scam"] + bank(lang)["genuine"]]
    for name in HELD_OUT:
        items += [i for b in held(name).values() if isinstance(b, dict) for i in b["scam"] + b["genuine"]]
    for item in items:
        for host in re.findall(r"(?:https?://)?([\w.-]+\.[a-z]{2,})(?:/|\b)", item["text"]):
            assert host.endswith(".example"), (item["id"], host)
