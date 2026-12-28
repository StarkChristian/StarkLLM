"""The engine's own texts say "Mac" on a Mac (core/this_computer.py) and stay as they are everywhere else."""
import re
from pathlib import Path

import pytest

from app.core import this_computer
from app.services import about_facts, current_info, model_choice, picture_model, world_time

PC = re.compile(r"(?<![A-Za-z])PC(?![A-Za-z])")
LANGUAGES = ("en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja")


def _texts(code):
    yield from (current_info.notice(kind, code, part=part) for kind in ("off", "offline", "empty") for part in (False, True))
    yield model_choice.notice("a:1b", "b:2b", code)
    yield picture_model.notice("a:1b", "b:2b", code)
    model = about_facts.Model("a:1b")
    yield from (about_facts.ready(kind, code, model) for kind in ("who", "what", "model", "person", "contact", "free"))


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setenv("STARKLLM_COMPUTER", "Mac")


@pytest.mark.parametrize("code", LANGUAGES)
def test_mac_changes_the_word_and_nothing_else(code, monkeypatch):
    monkeypatch.delenv("STARKLLM_COMPUTER", raising=False)
    usual = list(_texts(code))
    assert usual[0] == current_info.TEXTS[code]["off"]
    monkeypatch.setenv("STARKLLM_COMPUTER", "Mac")
    on_mac = list(_texts(code))
    assert on_mac == [PC.sub("Mac", t) for t in usual]
    assert not any(PC.search(t) or "Mac'" in t for t in on_mac)


def test_german_sentence(mac):
    assert current_info.notice("off", "de").startswith("Ich arbeite auf diesem Computer und habe")


def test_facts_for_the_model(mac):
    section = about_facts.section(about_facts.Model("a:1b"))
    assert "the user's own Mac" in section and not PC.search(section)
    assert this_computer.named(world_time.HEAD).count("this Mac") == 2


def test_a_model_name_keeps_its_letters(mac):
    assert "PC" in model_choice.notice("PC:1b", "b:2b", "de")


def test_a_notice_is_taken_out_of_an_earlier_answer_with_both_words(monkeypatch):
    for computer in ("Mac", ""):
        monkeypatch.setenv("STARKLLM_COMPUTER", computer)
        for code in LANGUAGES:
            for module in (model_choice, picture_model):
                told = module.notice("a:1b", "b:2b", code)
                with monkeypatch.context() as other:
                    other.setenv("STARKLLM_COMPUTER", "" if computer else "Mac")
                    assert module.strip(told + "Yes.") == "Yes."


def test_what_is_off_on_the_mac_comes_from_the_desktop_app(monkeypatch):
    model = about_facts.Model("a:1b")
    monkeypatch.delenv("STARKLLM_OFF_HERE", raising=False)
    assert "Not in it yet" not in about_facts.section(model)
    assert "for Mac (Apple silicon, macOS 15 or newer)" in about_facts.section(model)
    source = Path(__file__).resolve().parents[2] / "desktop" / "platform-features.js"
    if not source.exists():
        pytest.skip("the desktop app is not part of this copy")
    off = re.findall(r"'(\w+)'", re.search(r"OFF = \{ darwin: \[([^\]]*)\]", source.read_text(encoding="utf-8")).group(1))
    assert set(off) == set(about_facts.OFF_WORDS)
    monkeypatch.setenv("STARKLLM_OFF_HERE", ",".join(off))
    assert all(words in about_facts.section(model) for words in about_facts.OFF_WORDS.values())
