"""The latency tool for Talk mode's device tests (tools/talk_latency.py): it never downloads, names what is missing, and
talks to Ollama only on this PC. No model, no network."""
import json
import wave

import pytest

from app.services import speech_models, voice_service
from tools import talk_latency as L


def test_a_language_without_a_voice_is_reported_and_nothing_is_fetched(monkeypatch, tmp_path):
    monkeypatch.setattr(voice_service, "voice_for_language", lambda code: None)
    monkeypatch.setattr(speech_models, "get", lambda *a, **k: pytest.fail("no model is loaded"))
    assert L.speak("fa", str(tmp_path), 1) == {"missing": "voice"}


def test_only_the_speech_models_that_are_here_are_measured(monkeypatch, tmp_path):
    wav = tmp_path / "de.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * 1600)
    monkeypatch.setattr(speech_models, "here", lambda name: name == "small")
    monkeypatch.setattr(speech_models, "get", lambda name: f"model {name}")
    from app.services import dictation
    monkeypatch.setattr(dictation, "listen", lambda data, languages, fixed=None, model=None: {"text": f"{fixed} by {model}"})
    found = L.hear("de", str(wav), 2)
    assert found["small"]["text"] == "de by model small" and found["small"]["seconds"] >= 0
    assert found["base"] == {"missing": "model"}


def test_every_question_is_there_for_the_languages_of_the_test(monkeypatch):
    assert {"de", "en", "ar", "fa", "tr", "zh"} <= set(L.QUESTIONS)
    assert all(len(q) > 20 for q in L.QUESTIONS.values())


def test_ollama_must_be_on_this_pc(tmp_path):
    with pytest.raises(SystemExit):
        L.main(["--ollama", "http://example.org:11434", "--chat-model", "x", "--out", str(tmp_path / "r.json")])


def test_the_report_is_written(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "speak", lambda language, folder, repeat: {"missing": "voice"})
    out = tmp_path / "r.json"
    assert L.main(["--languages", "de,xx", "--out", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert list(report["languages"]) == ["de"] and report["pc"]["cores"]
