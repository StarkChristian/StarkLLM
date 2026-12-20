"""A model that needs a newer Ollama is not downloaded; the answer names both versions."""
import json

import pytest

from app.api import models_router
from app.services import ollama_version


@pytest.mark.parametrize("have, need, old", [
    ("0.17.1", "0.30.9", True), ("0.30.8", "0.30.9", True), ("v0.9.6", "0.30.9", True), ("0.30.9", "0.30.9", False),
    ("0.40.15", "0.30.9", False), ("", "0.30.9", False), ("0.0.0", "0.30.9", False), ("0.17.1", None, False)])
def test_which_version_is_too_old(have, need, old):
    assert ollama_version.older(have, need) is old


def _pull(monkeypatch, have, model):
    asked = []
    monkeypatch.setattr(ollama_version, "installed", lambda: have)
    monkeypatch.setattr(models_router.llm_service, "pull_model_stream", lambda name: asked.append(name) or iter(['{"status":"success"}\n']))
    return list(models_router.model_download(model)), asked


def test_a_model_that_needs_a_newer_ollama_is_not_downloaded(monkeypatch):
    (line,), asked = _pull(monkeypatch, "0.17.1", "gemma4:12b")
    said = json.loads(line)
    assert (said["code"], said["have"], said["need"], asked) == ("ollama_too_old", "0.17.1", "0.30.9", [])


@pytest.mark.parametrize("have, model", [("0.40.15", "gemma4:12b"), ("", "gemma4:12b"), ("0.17.1", "qwen3:8b")])
def test_everything_else_is_downloaded_as_before(monkeypatch, have, model):
    lines, asked = _pull(monkeypatch, have, model)
    assert (lines, asked) == (['{"status":"success"}\n'], [model])
