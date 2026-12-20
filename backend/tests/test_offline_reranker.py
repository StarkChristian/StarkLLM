"""The small search model comes with the engine (Docker image, packages); the engine itself never loads it from the network."""
import asyncio
import contextlib
import logging
import os
import pathlib
import subprocess
import sys
import threading

import pytest

from app.core import chroma_store
from app.services import small_reranker
from app.services.rag_service import RAGService

REPO = pathlib.Path(__file__).resolve().parents[2]
MODEL = small_reranker.MODEL


@pytest.fixture
def no_model(tmp_path, monkeypatch):
    """In a folder of its own. The search index is named relative to the working folder, and some seconds after a test has
    deleted a collection it is opened anew: here that would be another, empty index, for the tests after this one too."""
    monkeypatch.delenv("STARKLLM_RERANKER_DIR", raising=False)
    with chroma_store._release_lock, contextlib.chdir(tmp_path):
        yield tmp_path


def test_the_search_index_is_not_opened_anew_in_the_folder_of_a_test(no_model):
    free = []
    t = threading.Thread(target=lambda: free.append(chroma_store._release_lock.acquire(blocking=False)))
    t.start()
    t.join()
    assert free == [False]


def test_the_shipped_model_is_used_before_the_one_in_the_data_folder(no_model, monkeypatch):
    assert small_reranker.model_folder() is None
    (no_model / "data" / "models" / MODEL).mkdir(parents=True)
    assert small_reranker.model_folder() == "./data/models"
    monkeypatch.setenv("STARKLLM_RERANKER_DIR", str(no_model / "shipped"))    # folder named, model not there
    assert small_reranker.model_folder() == "./data/models"
    (no_model / "shipped" / MODEL).mkdir(parents=True)
    assert small_reranker.model_folder() == str(no_model / "shipped")


def test_without_the_model_one_line_in_the_log_and_search_keeps_its_order(no_model, caplog):
    with caplog.at_level(logging.INFO):
        ranker = small_reranker.load()
    assert ranker is None and len(caplog.records) == 1 and "without re-ranking" in caplog.text
    assert not os.listdir(no_model), "nothing is made"
    svc = RAGService.__new__(RAGService)
    svc.ranker = None
    found = [{"content": str(i), "metadata": {}} for i in range(5)]
    assert svc._rerank_or_truncate(found, "invoice", 3) == found[:3]


@pytest.mark.parametrize("ranker", [None, object()])
def test_system_status_says_whether_it_is_there(ranker, monkeypatch):
    from app.api import dashboard
    from app.services.rag_service import rag_service

    def no_ollama(*a, **k):
        raise dashboard.requests.exceptions.ConnectionError()
    monkeypatch.setattr(rag_service, "ranker", ranker)
    monkeypatch.setattr(dashboard.netguard, "get", no_ollama)
    assert asyncio.run(dashboard.get_system_status(current_user=None))["small_search_model"] is (ranker is not None)


def test_a_folder_that_goes_away_is_not_loaded_again(no_model, monkeypatch):
    """Between the look and flashrank's own look."""
    asked = []
    monkeypatch.setattr("requests.get", lambda *a, **k: asked.append(a))
    monkeypatch.setattr(small_reranker, "model_folder", lambda: str(no_model))
    assert small_reranker.load() is None and not asked


LOADED = """
import os, socket, sys
names = []
def getaddrinfo(host, *a, **k):
    names.append(str(host))
    raise OSError("no network in this test")
real = socket.socket.connect
def connect(self, address):
    if isinstance(address, tuple) and not str(address[0]).startswith("127.") and address[0] != "::1":
        names.append(str(address[0]))
        raise OSError("no network in this test")
    return real(self, address)
socket.getaddrinfo, socket.socket.connect = getaddrinfo, connect
sys.path.insert(0, sys.argv[1])
import app.main
print("NAMES", names, flush=True)
os._exit(0)
"""


def test_loading_the_engine_looks_for_no_host(no_model):
    """Everything app.main imports runs before the network layer is switched on (netguard.install)."""
    (no_model / "data").mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("SQLITE_URL", "KB_DATA_DIR", "STARKLLM_RERANKER_DIR")}
    r = subprocess.run([sys.executable, "-c", LOADED, str(REPO / "backend")], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180, env={**env, "SECRET_KEY": "t" * 64, "PYTHONUTF8": "1"})
    assert "NAMES []" in r.stdout, r.stdout[-500:] + r.stderr[-2000:]


def test_the_image_and_the_packages_are_not_built_without_the_model():
    docker = (REPO / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "STARKLLM_RERANKER_DIR=/opt/starkllm-models" in docker and f"test -d /opt/starkllm-models/{MODEL}" in docker
    windows, mac = REPO / ".github" / "workflows" / "native-engine-package.yml", REPO / "packaging" / "macos" / "build-engine.sh"
    if windows.exists():                                      # the image holds only the backend
        assert f"if (-not (Test-Path \"$env:PKG\\models\\{MODEL}\")) {{ throw" in windows.read_text(encoding="utf-8")
        assert f'[ -d "$PKG/models/{MODEL}" ] || {{ echo' in mac.read_text(encoding="utf-8")
