"""The test-only prompt variant (services/prompt_variant.py): off by default, applied only from the environment."""
import json

from app.services import prompt_variant

PROMPT = "You are StarkLLM.\n- You are knowledgeable, precise, and articulate.\nLANGUAGE: German.\n"


def _reset(monkeypatch):
    monkeypatch.setattr(prompt_variant, "_cache", {"path": None, "variant": None})


def test_without_the_variable_the_prompt_stays_the_same(monkeypatch):
    _reset(monkeypatch)
    monkeypatch.delenv(prompt_variant.ENV, raising=False)
    assert prompt_variant.apply(PROMPT) == PROMPT
    assert prompt_variant.name() is None


def test_replace_and_append_from_the_file(monkeypatch, tmp_path):
    _reset(monkeypatch)
    f = tmp_path / "v.json"
    f.write_text(json.dumps({"name": "facts-first",
                             "replace": [["- You are knowledgeable, precise, and articulate.", "- Be exact."],
                                         ["not in the prompt", "never used"]],
                             "append": "Give the figure first."}), encoding="utf-8")
    monkeypatch.setenv(prompt_variant.ENV, str(f))
    out = prompt_variant.apply(PROMPT)
    assert "- Be exact." in out and "articulate" not in out
    assert "never used" not in out
    assert out.rstrip().endswith("Give the figure first.")
    assert out.startswith("You are StarkLLM.") and "LANGUAGE: German." in out
    assert prompt_variant.name() == "facts-first"


def test_a_broken_or_missing_file_changes_nothing(monkeypatch, tmp_path):
    _reset(monkeypatch)
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv(prompt_variant.ENV, str(bad))
    assert prompt_variant.apply(PROMPT) == PROMPT
    _reset(monkeypatch)
    monkeypatch.setenv(prompt_variant.ENV, str(tmp_path / "missing.json"))
    assert prompt_variant.apply(PROMPT) == PROMPT


def test_a_file_that_is_too_large_is_not_used(monkeypatch, tmp_path):
    _reset(monkeypatch)
    big = tmp_path / "big.json"
    big.write_text(json.dumps({"append": "x" * (prompt_variant.MAX_FILE + 10)}), encoding="utf-8")
    monkeypatch.setenv(prompt_variant.ENV, str(big))
    assert prompt_variant.apply(PROMPT) == PROMPT


def test_the_chat_applies_the_variant_after_building_the_prompt():
    """api/chat.py passes the finished system prompt through apply(), once, right after building it."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "app" / "api" / "chat.py").read_text(encoding="utf-8")
    assert src.count("prompt_variant.apply(ct.system_prompt)") == 1
