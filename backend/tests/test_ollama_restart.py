"""Ollama stopped while the app is open (test laptop A5, 20 Dec 2026): started once, the answer asked once more, else a
note in the language of the app (services/ollama_restart.py). Nothing is started here: start and launch are stand-ins."""
import pytest

from app.services import ollama_restart as orr
from app.services.llm_service import LLMBackendError

LANGS = ["en", "de", "es", "fr", "it", "pt", "ru", "hi", "id", "tr", "zh", "ja", "ar", "fa"]


def down():
    return LLMBackendError("Could not reach Ollama. Make sure Ollama is installed and running on this computer, then try again.",
                           "unreachable", 502)


@pytest.fixture(autouse=True)
def local(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.delenv("STARKLLM_OLLAMA_START", raising=False)
    monkeypatch.setattr(orr, "DOCKER_MARK", "/no/such/docker/mark")
    monkeypatch.setattr(orr, "_last_start", 0.0)


@pytest.mark.parametrize("lang", LANGS)
def test_the_note_is_in_the_language_of_the_app(lang):
    text = orr.note(down(), lang, "ollama", None)
    assert "Ollama" in text and "StarkLLM" in text and "Error generating response" not in text
    if lang != "en":
        assert text != orr.NOTES["en"]
    assert orr.note(down(), lang.upper() + "-XX", None, None) == text


def test_the_note_is_only_for_the_local_ollama():
    assert orr.note(down(), "de", "openai", None) is None
    assert orr.note(down(), "de", "ollama", "http://192.168.0.5:11434") is None
    assert orr.note(LLMBackendError("busy", "timeout", 504), "de", "ollama", None) is None
    assert orr.note(down(), "xx", "ollama", None) == orr.NOTES["en"]


def _stream(fails):
    calls = []

    def make():
        calls.append(1)
        if len(calls) <= fails:
            raise down()
        yield "Hallo"
        yield " Welt"
    return make, calls


def test_one_start_and_one_more_try_when_ollama_was_gone():
    make, calls = _stream(1)
    starts, waits = [], []
    out = list(orr.once(make, "ollama", None, waits.append, start=lambda: starts.append(1) or True))
    assert "".join(out) == "Hallo Welt" and len(calls) == 2 and len(starts) == 1
    assert waits == [orr.STATUS_STARTING]


def test_never_a_loop_a_second_failure_goes_to_the_user():
    make, calls = _stream(5)
    starts = []
    with pytest.raises(LLMBackendError):
        list(orr.once(make, "ollama", None, start=lambda: starts.append(1) or True))
    assert len(calls) == 2 and len(starts) == 1


def test_a_failed_start_asks_no_more():
    make, calls = _stream(5)
    with pytest.raises(LLMBackendError):
        list(orr.once(make, "ollama", None, start=lambda: False))
    assert len(calls) == 1


def test_no_start_after_part_of_the_answer_or_for_other_errors():
    def half():
        yield "Hallo"
        raise down()
    starts = []
    with pytest.raises(LLMBackendError):
        list(orr.once(half, "ollama", None, start=lambda: starts.append(1) or True))

    def busy():
        raise LLMBackendError("slow", "timeout", 504)
        yield ""
    with pytest.raises(LLMBackendError):
        list(orr.once(busy, "ollama", None, start=lambda: starts.append(1) or True))
    assert starts == []


@pytest.mark.parametrize("provider, base_url, env, address", [
    ("openai", None, "", "http://127.0.0.1:11434"),               # a cloud model
    ("ollama", "http://192.168.0.5:11434", "", "http://127.0.0.1:11434"),  # a server of the user's own
    ("ollama", None, "off", "http://127.0.0.1:11434"),            # Ollama management switched off
    ("ollama", None, "", "http://host.docker.internal:11434"),    # the engine in Docker: Ollama is not ours to start
])
def test_no_start_when_starkllm_does_not_run_this_ollama(monkeypatch, provider, base_url, env, address):
    from app.core.config import settings
    monkeypatch.setattr(settings, "OLLAMA_BASE_URL", address)
    if env:
        monkeypatch.setenv("STARKLLM_OLLAMA_START", env)
    make, calls = _stream(1)
    starts = []
    with pytest.raises(LLMBackendError):
        list(orr.once(make, provider, base_url, start=lambda: starts.append(1) or True))
    assert starts == [] and len(calls) == 1


def test_try_start_starts_once_and_never_a_second_ollama(monkeypatch):
    clock = [100.0]
    up = [False]
    launched = []

    def launch(cmd, offline):
        launched.append((cmd, offline))
        up[0] = True
        return True

    def sleep(s):
        clock[0] += s
    kw = dict(is_up=lambda: up[0], launch=launch, find=lambda offline: ["C:/Ollama/ollama app.exe"], sleep=sleep,
              now=lambda: clock[0], wait=10)
    monkeypatch.setattr("app.core.netguard.is_offline", lambda: True)
    assert orr.try_start(**kw) and len(launched) == 1 and launched[0][1] is True   # fully offline: OLLAMA_NO_CLOUD
    assert orr.try_start(**kw) and len(launched) == 1                               # it answers: not started again
    up[0] = False
    clock[0] += 5
    assert not orr.try_start(**kw) and len(launched) == 1                           # a start just now: not again
    clock[0] += orr.COOLDOWN_SECONDS
    up[0] = False
    assert orr.try_start(**{**kw, "launch": lambda c, o: launched.append(c) or False}) is False and len(launched) == 2


def test_try_start_gives_up_after_the_wait(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("app.core.netguard.is_offline", lambda: False)
    ok = orr.try_start(is_up=lambda: False, launch=lambda c, o: True, find=lambda offline: ["ollama", "serve"],
                       sleep=lambda s: clock.__setitem__(0, clock[0] + s), now=lambda: clock[0] + 1, wait=3)
    assert ok is False


def test_the_start_command_is_the_one_of_the_desktop_start():
    win = orr.command("win32", {"LOCALAPPDATA": "C:/Users/u/AppData/Local"}, exists=lambda p: True)
    assert win == [orr.os.path.join("C:/Users/u/AppData/Local", "Programs", "Ollama", "ollama app.exe")]
    assert orr.command("win32", {"LOCALAPPDATA": "C:/x"}, exists=lambda p: False) is None
    mac = orr.command("darwin", {"PATH": ""}, exists=lambda p: p.startswith("/Applications/Ollama.app"), offline=True)
    assert mac == ["/usr/bin/open", "-g", "-j", "--env", "OLLAMA_NO_CLOUD=1", "/Applications/Ollama.app"]
    cli = orr.command("darwin", {"PATH": "/opt/homebrew/bin"}, exists=lambda p: p == "/opt/homebrew/bin/ollama")
    assert cli == ["/opt/homebrew/bin/ollama", "serve"]
    assert orr.command("linux", {}, exists=lambda p: True) is None


def test_the_chat_asks_through_the_restart_and_shows_the_note():
    import inspect
    from app.api import chat
    source = inspect.getsource(chat)
    assert "ollama_restart.once(lambda: llm_service.generate_chat(" in source
    assert "ollama_restart.note(e, req.language, req.provider, req.base_url)" in source
