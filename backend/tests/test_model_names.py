"""The Model Hub marks exactly the installed models (up to 2.7.0 one installed size marked every size of its family)."""
import pytest

from app.services import llm_service as L


@pytest.mark.parametrize("a, b, same", [
    ("qwen3:4b", "qwen3:4b", True),
    ("qwen3:4b", "qwen3:14b", False),
    ("nomic-embed-text", "nomic-embed-text:latest", True),
    ("qwen3", "qwen3:4b", False),
    ("owner/model", "owner/model:latest", True),
    ("localhost:5000/owner/model", "localhost:5000/owner/model:latest", True),
    ("qwen3:4b", "other/qwen3:4b", False),
    ("", "qwen3:4b", False),
    (None, None, False),
])
def test_same_model(a, b, same):
    assert L.same_model(a, b) is same


def test_only_the_installed_size_is_marked(monkeypatch):
    monkeypatch.setattr(L.llm_service, "get_available_models", lambda: ["qwen3:4b", "nomic-embed-text:latest"])
    installed = {m["name"] for m in L.llm_service.get_recommended_catalog() if m["is_installed"]}
    assert installed == {"qwen3:4b", "nomic-embed-text:latest"}
