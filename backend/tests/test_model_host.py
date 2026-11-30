"""The network log names the server a model is really downloaded from (up to 2.7.0 always registry.ollama.ai)."""
import json

import pytest

from app.services import llm_service as L


@pytest.mark.parametrize("name, host", [
    ("qwen3:8b", "registry.ollama.ai"),
    ("llava", "registry.ollama.ai"),
    ("owner/model:latest", "registry.ollama.ai"),
    ("registry.ollama.ai/library/qwen3:8b", "registry.ollama.ai"),
    ("hf.co/Qwen/Qwen3-8B-GGUF:Q4_K_M", "hf.co"),
    ("HF.co/Qwen/Qwen3-8B-GGUF", "hf.co"),
    ("huggingface.co/Qwen/Qwen3-8B-GGUF", "huggingface.co"),
    ("https://hf.co/Qwen/Qwen3-8B-GGUF", "hf.co"),
    ("example.org:5000/owner/model:tag", "example.org"),
    ("127.0.0.1:5000/owner/model", "127.0.0.1"),
    ("[::1]:5000/owner/model", "::1"),
    ("", "registry.ollama.ai"),
    (None, "registry.ollama.ai"),
])
def test_the_host_of_a_model(name, host):
    assert L.model_host(name) == host


class _Answer:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def iter_lines(self):
        return iter([b'{"status":"success"}'])


def test_the_download_is_recorded_with_its_real_host(monkeypatch):
    seen = []
    monkeypatch.setattr(L.netguard, "post", lambda url, **kw: seen.append((kw["feature"], kw["via"])) or _Answer())
    for name in ("qwen3:8b", "hf.co/Qwen/Qwen3-8B-GGUF:Q4_K_M"):
        assert [json.loads(x) for x in L.llm_service.pull_model_stream(name)] == [{"status": "success"}]
    assert seen == [("model_download", "registry.ollama.ai"), ("model_download", "hf.co")]


@pytest.mark.parametrize("name", ["qwen3:8b", "hf.co/Qwen/Qwen3-8B-GGUF", "127.0.0.1:5000/owner/model", "localhost/owner/model"])
def test_fully_offline_refuses_every_download(name, monkeypatch, tmp_path):
    """A registry on this PC too: Ollama may pass such a request on, and before this change it was refused as well."""
    monkeypatch.setattr(L.netguard, "is_offline", lambda: True)
    monkeypatch.setattr(L.netguard, "record", lambda *a, **k: {"id": ""})
    monkeypatch.setattr(L.netguard.requests, "post", lambda *a, **k: pytest.fail("Ollama was asked"))
    lines = [json.loads(x) for x in L.llm_service.pull_model_stream(name)]
    assert len(lines) == 1 and "offline" in lines[0]["error"].lower()
