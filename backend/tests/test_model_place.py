"""The mark "Cloud" next to a model: where each model of Ollama's list runs (core/model_place.py), told by the same rule
as netguard.model_host. A model the Ollama of the app runs itself is "local", also when that Ollama is in Docker or on
another computer at home; what the list does not say is "unknown", never "local"."""
import asyncio

import pytest

from app.api import dashboard, models_router
from app.core import model_place, netguard
from app.services import llm_service as L

LIST = [
    {"name": "qwen3:4b", "size": 2_500_000_000},
    {"name": "glm-5:cloud", "remote_host": "https://ollama.com:443", "remote_model": "glm-5"},
    # a cloud model under a name that does not say it (ollama cp)
    {"name": "copy:latest", "remote_host": "https://ollama.com:443", "remote_model": "gpt-oss:120b"},
    {"name": "nomic-embed-text:latest", "size": 270_000_000},
]


class Answer:
    status_code = 200

    def __init__(self, body):
        self._body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self._body


@pytest.fixture
def ollama(monkeypatch):
    """The Ollama of the app answers /api/tags with LIST; the test can change the list and the address."""
    state = {"models": [dict(m) for m in LIST], "asked": []}

    def get(url, **kw):
        state["asked"].append(url)
        if url.endswith("/api/version"):
            return Answer({"version": "0.12.6"})
        return Answer({"models": state["models"]})
    monkeypatch.setattr(netguard, "get", get)
    monkeypatch.setattr(netguard, "post", lambda *a, **k: pytest.fail("nothing is sent"))
    monkeypatch.setattr(netguard, "_models", {"at": 0.0, "base": "", "hosts": {}})
    monkeypatch.setattr(models_router.model_fit, "detect_hardware", lambda: {"ram_gb": 16, "gpus": []})
    return state


def at(monkeypatch, url):
    monkeypatch.setattr(L.llm_service, "base_url", url)
    monkeypatch.setattr(L.settings, "OLLAMA_BASE_URL", url)


@pytest.mark.parametrize("entry, place", [
    ({"name": "qwen3:4b"}, "local"),
    ({"model": "qwen3:4b"}, "local"),
    ({"name": "glm-5:cloud"}, "cloud"),                                  # the name says it
    ({"name": "gpt-oss:120b-cloud"}, "cloud"),
    ({"name": "copy:latest", "remote_host": "https://ollama.com:443", "remote_model": "gpt-oss:120b"}, "cloud"),
    ({"name": "copy:latest", "remote_model": "gpt-oss:120b"}, "cloud"),  # no address: Ollama's own servers
    ({"name": "copy:latest", "remote_host": "ollama.com"}, "cloud"),
    ({"name": "mine:latest", "remote_host": "http://127.0.0.1:11434", "remote_model": "qwen3:4b"}, "local"),
    ({"name": "mine:latest", "remote_host": "http://localhost:11434"}, "local"),
    # another computer at home is not the cloud, and it is not this PC either
    ({"name": "big:latest", "remote_host": "http://192.168.0.20:11434", "remote_model": "qwen3:32b"}, "unknown"),
    ({"name": "big:latest", "remote_host": "http://nas.local:11434"}, "unknown"),
    ({"name": ""}, "unknown"),
    ({}, "unknown"),
    ("qwen3:4b", "unknown"),
    (None, "unknown"),
])
def test_where_a_model_of_the_list_runs(entry, place):
    assert model_place.place(entry) == place
    assert place in model_place.PLACES


def test_the_mark_and_the_refusal_follow_one_rule(ollama, monkeypatch):
    """What model_host (the check before a model is used) calls a model elsewhere is never called local here, and the
    other way round."""
    ollama["models"] += [{"name": "big:latest", "remote_host": "http://192.168.0.20:11434"},
                         {"name": "mine:latest", "remote_host": "http://127.0.0.1:11434"}]
    places = model_place.places(ollama["models"])
    assert places == {"qwen3:4b": "local", "glm-5:cloud": "cloud", "copy:latest": "cloud",
                      "nomic-embed-text:latest": "local", "big:latest": "unknown", "mine:latest": "local"}
    for name, place in places.items():
        assert (netguard.model_host(name, ask_now=True) == "") == (place == "local"), name


def test_the_list_of_models_says_where_each_runs(ollama):
    body = models_router.get_models()
    assert body["models"] == [m["name"] for m in LIST]          # as before: the phones and older pages read only this
    assert body["places"] == {"qwen3:4b": "local", "glm-5:cloud": "cloud", "copy:latest": "cloud",
                              "nomic-embed-text:latest": "local"}
    detailed = {m["name"]: m["place"] for m in models_router.get_detailed_models()["models"]}
    assert detailed == body["places"]


@pytest.mark.parametrize("address", ["http://ollama:11434", "http://host.docker.internal:11434",
                                     "http://192.168.0.47:11434", "http://nas.local:11434"])
def test_an_ollama_in_docker_or_at_home_is_not_the_cloud(ollama, monkeypatch, address):
    at(monkeypatch, address)
    body = models_router.get_models()
    assert ollama["asked"] and all(u.startswith(address) for u in ollama["asked"])
    assert body["places"]["qwen3:4b"] == "local" and body["places"]["nomic-embed-text:latest"] == "local"
    assert body["places"]["copy:latest"] == "cloud"             # its cloud models are still marked
    assert "cloud" not in {m["place"] for m in models_router.get_detailed_models()["models"] if not m.get("remote_host")}


def test_what_ollama_does_not_say_is_unknown_not_local(ollama, monkeypatch):
    monkeypatch.setattr(L.llm_service, "get_available_models", lambda: ["qwen3:4b", "other:latest"])
    monkeypatch.setattr(L.llm_service, "get_detailed_models", lambda: [])       # the second question was not answered
    assert models_router.get_models()["places"] == {"qwen3:4b": "unknown", "other:latest": "unknown"}
    monkeypatch.setattr(L.llm_service, "get_detailed_models", lambda: [{"name": "qwen3:4b"}, "not an entry", {"size": 1}])
    assert models_router.get_models()["places"] == {"qwen3:4b": "local", "other:latest": "unknown"}


def test_a_phone_is_offered_no_cloud_model_and_none_is_marked(ollama):
    netguard.set_phone_request(True)
    try:
        body = models_router.get_models()
    finally:
        netguard.set_phone_request(False)
    assert body["models"] == ["qwen3:4b", "nomic-embed-text:latest"]
    assert set(body["places"].values()) == {"local"}


def test_the_status_page_gets_the_places_of_its_list(ollama, monkeypatch):
    monkeypatch.setattr(dashboard.netguard, "get", netguard.get)
    result = asyncio.run(dashboard.get_system_status(current_user=None))
    assert result["available_models"] == [m["name"] for m in LIST]
    assert result["model_places"]["copy:latest"] == "cloud" and result["model_places"]["qwen3:4b"] == "local"
