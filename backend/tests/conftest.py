"""Shared by all backend tests.

A key of its own for the tests: with the published example key the engine takes no session that names no password, and
app_auth answers nothing. Tests about that key set it themselves."""
import os
import sys
import threading

import pytest

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)
# the tests run as on a PC with a graphics card, also on a small test machine (services/small_cpu.py)
os.environ.setdefault("STARKLLM_SMALL_CPU", "0")
# Piper spoken by a process per part, as the tests of voice_service expect; tests/test_piper_worker.py turns workers on
os.environ.setdefault("STARKLLM_PIPER_WORKER", "0")
# no test fetches a model from Hugging Face: one that is not on the machine fails at once instead of downloading in a
# background thread that runs on into later tests (and into their network-guard records)
os.environ.setdefault("HF_HUB_OFFLINE", "1")


@pytest.fixture(autouse=True)
def _the_docker_engines_code_runner(monkeypatch):
    """The code runner is the Docker engine's (Linux) and always off on macOS (test_code_runner.py tests that rule with
    the platform set to darwin). Run on a Mac, the tests of the runner itself test it as the Docker engine has it."""
    system = sys.modules.get("app.api.system")
    if sys.platform == "darwin" and system is not None:
        monkeypatch.setattr(system, "RUNNER_PLATFORM", "linux")


@pytest.fixture(autouse=True)
def _no_question_embedding_kept():
    """Every test asks Ollama itself: no embedding of an earlier test is used again (services/question_embed.py)."""
    from app.services import question_embed
    question_embed.clear()
    yield
    question_embed.clear()


@pytest.fixture(autouse=True)
def _no_model_always_thinks(monkeypatch):
    """The tests have no Ollama to ask for a model's template (test_always_thinks.py gives the real ones)."""
    from app.services import always_thinks
    monkeypatch.setattr(always_thinks, "_seen", {})
    monkeypatch.setattr(always_thinks, "template_of", lambda model: "")


@pytest.fixture(autouse=True)
def _where_models_run(monkeypatch):
    """The tests have no Ollama to ask where a model runs (llm_service.host_of): by its name only, as before. The tests
    of that check (test_local_models_only.py) put the real one back."""
    from app.core import netguard
    from app.services import llm_service
    monkeypatch.setattr(llm_service, "_local_seen", {})
    monkeypatch.setattr(llm_service, "host_of", lambda model: "ollama.com" if netguard.is_cloud_model(model) else "")


@pytest.fixture(autouse=True)
def _no_chat_prefix_or_waiting_work_kept(monkeypatch):
    """The summary's shared prefix and the work waiting for a quiet chat belong to one test (F1). The fake models of the
    tests know a summary request by its first message (chat_compaction.MARKER), so the summary keeps its own prompt
    there; test_side_requests_keep_cache.py turns the shared prefix on."""
    from app.services import idle_work, summary_prefix
    monkeypatch.setattr(summary_prefix, "SHARE", False)
    yield
    summary_prefix.forget()
    idle_work.clear()


def wait_for_speech_threads(timeout=30.0):
    """Joins the speech model threads (speech_models.prepare / download) that are still running; returns their names."""
    left = [t for t in threading.enumerate() if t.name.startswith("speech-") and t is not threading.current_thread()]
    for t in left:
        t.join(timeout)
    return [t.name for t in left]


@pytest.fixture(autouse=True)
def _no_speech_thread_left():
    """A test that starts loading a speech model in the background waits for it before the next test begins."""
    yield
    wait_for_speech_threads()
