"""Faster first sound (J4): Piper stays running for a voice (services/piper_worker.py, services/speak_worker.py).
The voice is loaded once for many parts; whatever goes wrong, the part is spoken as before by a process of its own."""
import importlib.util
import json
import os
import sys
import time
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import piper_worker as W, speak_worker as S, voice_service as V

# a stand-in for speak_worker.py: counts its starts, answers as the real one does
FAKE = r'''
import json, sys, wave
starts, mode = sys.argv[1], sys.argv[2]
open(starts, "a").write("x")
if mode == "die":
    sys.exit(3)
print(json.dumps({"ready": True, "ms": 5, "mb": 40}), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    if mode == "silent":
        continue
    if mode == "error":
        print(json.dumps({"error": "ValueError"}), flush=True)
        continue
    with wave.open(request["output"], "wb") as f:
        f.setframerate(22050); f.setsampwidth(2); f.setnchannels(1); f.writeframes(b"\0\0" * len(request["text"]))
    print(json.dumps({"ok": True, "ms": 7, "mb": 41}), flush=True)
'''


@pytest.fixture
def fake(tmp_path):
    program = tmp_path / "fake_worker.py"
    program.write_text(FAKE, encoding="utf-8")
    starts = tmp_path / "starts.txt"
    starts.write_text("")

    def command(mode="ok", name="a"):
        return [sys.executable, str(program), str(starts), mode, name]
    command.starts = lambda: len(starts.read_text())
    return command


@pytest.fixture
def pool():
    p = W.Pool()
    yield p
    p.close_all()


def frames(path):
    with wave.open(str(path)) as f:
        return f.getnframes()


def test_the_voice_is_loaded_once_for_many_parts(fake, pool, tmp_path):
    first, second = {}, {}
    assert pool.speak(fake(), "Gern, ich schaue mir den Brief an.", str(tmp_path / "1.wav"), 30, first)
    assert pool.speak(fake(), "Die Frist endet am 31. März.", str(tmp_path / "2.wav"), 30, second)
    assert fake.starts() == 1
    assert frames(tmp_path / "1.wav") == len("Gern, ich schaue mir den Brief an.")
    assert first == {"path": "worker", "loaded": True, "load_ms": 5, "speak_ms": 7, "worker_mb": 41}
    assert second["loaded"] is False and second["load_ms"] == 0


def test_a_worker_that_cannot_start_is_not_tried_again_for_a_while(fake, pool, tmp_path):
    assert not pool.speak(fake("die"), "Hallo", str(tmp_path / "a.wav"), 30)
    assert not pool.speak(fake("die"), "Hallo", str(tmp_path / "a.wav"), 30)
    assert fake.starts() == 1, "the second part goes straight to a process of its own"


def test_an_error_or_no_answer_gives_the_part_back(fake, pool, tmp_path):
    assert not pool.speak(fake("error"), "Hallo", str(tmp_path / "a.wav"), 30)
    started = time.monotonic()
    assert not pool.speak(fake("silent", "b"), "Hallo", str(tmp_path / "b.wav"), 0.5)
    assert time.monotonic() - started < 10
    assert pool._workers == {}, "a worker that failed is closed"


def test_a_busy_worker_is_not_waited_for(fake, pool, tmp_path):
    assert pool.speak(fake(), "Eins", str(tmp_path / "1.wav"), 30)
    worker = pool._workers[tuple(fake())]
    with worker.busy:      # another text is being read with this voice
        assert not pool.speak(fake(), "Zwei", str(tmp_path / "2.wav"), 30)
    assert pool.speak(fake(), "Drei", str(tmp_path / "3.wav"), 30)
    assert fake.starts() == 1


def test_unused_workers_close_and_at_most_two_run(fake, tmp_path):
    now = [0.0]
    pool = W.Pool(clock=lambda: now[0])
    try:
        for name in ("a", "b", "c"):
            assert pool.speak(fake(name=name), "Hallo", str(tmp_path / f"{name}.wav"), 30)
        assert sorted(k[-1] for k in pool._workers) == ["b", "c"], "the voice unused the longest made room"
        old = list(pool._workers.values())
        for worker in old:
            worker.used = -W.IDLE_SECONDS - 1
        now[0] = 1.0
        assert pool.speak(fake(name="d"), "Hallo", str(tmp_path / "d.wav"), 30)
        assert list(pool._workers) == [tuple(fake(name="d"))]
        assert all(not worker.alive() for worker in old)
    finally:
        pool.close_all()


def test_every_worker_ends_with_the_engine(fake, pool, tmp_path):
    """Stopping: close_all (run when the engine ends) closes stdin, and each worker ends by itself; nothing stays."""
    for name in ("a", "b"):
        assert pool.speak(fake(name=name), "Hallo", str(tmp_path / f"{name}.wav"), 30)
    workers = list(pool._workers.values())
    assert len(workers) == 2 and all(w.alive() for w in workers)
    pool.close_all()
    assert pool._workers == {} and not any(w.alive() for w in workers)
    assert all(w.process.returncode == 0 for w in workers), "ended by itself on closed stdin, not killed"
    assert "atexit.register(POOL.close_all)" in Path(W.__file__).read_text(encoding="utf-8")


def test_the_worker_says_how_much_memory_it_uses(fake, pool, tmp_path):
    assert S.memory_mb() > 0, "this platform's peak memory is read (Linux, macOS, Windows)"
    timing = {}
    assert pool.speak(fake(), "Hallo", str(tmp_path / "a.wav"), 30, timing)
    assert pool._workers[tuple(fake())].memory_mb == 41 and timing["worker_mb"] == 41


def test_warming_loads_the_voice_before_the_first_part(fake, pool, tmp_path):
    assert pool.warm(fake())
    worker = pool._workers[tuple(fake())]
    for _ in range(100):
        if worker.load_ms is not None:
            break
        time.sleep(0.05)
    assert worker.load_ms == 5
    timing = {}
    assert pool.speak(fake(), "Hallo", str(tmp_path / "a.wav"), 30, timing)
    assert timing["loaded"] is False and fake.starts() == 1


def test_voice_service_uses_the_worker_and_falls_back_to_a_process(fake, monkeypatch, tmp_path):
    pool = W.Pool()
    monkeypatch.setattr(W, "POOL", pool)
    monkeypatch.setenv("STARKLLM_PIPER_WORKER", "1")
    runs = []
    monkeypatch.setattr(V.subprocess, "run", lambda cmd, **kw: runs.append(cmd))
    service = V.VoiceService()
    try:
        monkeypatch.setattr(V, "worker_command", lambda model, voice: fake())
        service.synthesize("Guten Tag.", str(tmp_path / "a.wav"), voice="de_DE-thorsten-medium")
        assert runs == [] and service.last_timing["path"] == "worker" and service.last_timing["voice"] == "de_DE-thorsten-medium"
        monkeypatch.setattr(V, "worker_command", lambda model, voice: fake("die", "z"))
        service.synthesize("Guten Tag.", str(tmp_path / "b.wav"), voice="de_DE-thorsten-medium")
        assert len(runs) == 1 and "--output_file" in runs[0] and service.last_timing["path"] == "process"
        monkeypatch.setenv("STARKLLM_PIPER_WORKER", "0")
        monkeypatch.setattr(V, "worker_command", lambda model, voice: fake())
        service.synthesize("Guten Tag.", str(tmp_path / "c.wav"), voice="de_DE-thorsten-medium")
        assert len(runs) == 2, "turned off: always a process of its own"
        assert "total_ms" in service.last_timing
    finally:
        pool.close_all()


def test_the_worker_command_per_voice():
    command = V.worker_command("/v/de_DE-thorsten-medium.onnx", "de_DE-thorsten-medium")
    assert command[0] == sys.executable and command[2] == V.onnx_quiet.RUN_QUIET
    assert command[3].endswith("speak_worker.py") and os.path.isfile(command[3])
    assert command[4:] == ["--model", "/v/de_DE-thorsten-medium.onnx"]
    assert V.worker_command("/v/tr_TR-antalia-medium.onnx", "tr_TR-antalia-medium")[-4:] == ["--noise-scale", "0.5", "--noise-w-scale", "0.333"]
    assert V.worker_command("/v/zh_CN-huayan-medium.onnx", "zh_CN-huayan-medium")[-1] == "--chinese"
    assert V.worker_command("/v/fa_IR-mana-tinyava.onnx", "fa_IR-mana-tinyava") is None, "its own program, as before"


def test_prepare_voice_starts_nothing_without_a_voice_or_with_workers_off(monkeypatch):
    monkeypatch.setenv("STARKLLM_PIPER_WORKER", "1")
    assert V.VoiceService().prepare_voice(None) is False
    assert V.VoiceService().prepare_voice("xx_XX-nobody-medium") is False
    monkeypatch.setenv("STARKLLM_PIPER_WORKER", "0")
    assert V.VoiceService().prepare_voice("de_DE-thorsten-medium") is False


class FakeVoice:
    config = SimpleNamespace(sample_rate=16000)

    def synthesize(self, line, config):
        if line == "kaputt":
            raise ValueError("broken")
        yield SimpleNamespace(sample_rate=16000, sample_width=2, sample_channels=1, audio_int16_bytes=b"\1\0" * len(line))


def test_the_worker_program_speaks_line_by_line_and_survives_a_bad_request(tmp_path):
    answers = []
    requests = [json.dumps({"text": "Eins\n\nZwei", "output": str(tmp_path / "a.wav")}), "",
                json.dumps({"text": "kaputt", "output": str(tmp_path / "b.wav")}), "not json",
                json.dumps({"text": "   ", "output": str(tmp_path / "c.wav")})]
    S.serve(FakeVoice(), None, requests, answers.append)
    assert [a.get("ok") or a.get("error") for a in answers] == [True, "ValueError", "JSONDecodeError", True]
    assert frames(tmp_path / "a.wav") == len("Eins") + len("Zwei")
    assert frames(tmp_path / "c.wav") == 0, "nothing to say: an empty, valid file"
    assert S.lines(" a \n\n b ") == ["a", "b"]


def test_the_worker_program_keeps_its_answer_line_clean():
    source = Path(S.__file__).read_text(encoding="utf-8")
    assert "sys.stdout = sys.stderr" in source and "import app" not in source and "from app" not in source


@pytest.mark.skipif(importlib.util.find_spec("piper_tts") is None, reason="Piper is installed in the engine image")
def test_the_real_worker_speaks_with_a_built_in_voice(pool, tmp_path):
    model = V.VOICE_MODELS["en_US-mike-medium"]
    command = V.worker_command(model, "en_US-mike-medium")
    first, second = {}, {}
    assert pool.speak(command, "Sure, I will look at the letter.", str(tmp_path / "1.wav"), 120, first)
    assert pool.speak(command, "Shall I draft a short reply?", str(tmp_path / "2.wav"), 120, second)
    assert first["loaded"] and not second["loaded"]
    assert first["worker_mb"] > 0
    assert frames(tmp_path / "1.wav") > 22050 * 0.5 and frames(tmp_path / "2.wav") > 22050 * 0.5


def test_the_timing_tool_compares_the_three_ways_without_the_network(monkeypatch):
    from tools import measure_first_sound as M
    assert M.WAYS == ("process", "worker", "warmed")
    source = Path(M.__file__).read_text(encoding="utf-8")
    assert "urllib" not in source and "requests" not in source and "download" not in source.split('"""')[2]
    made = []
    monkeypatch.setattr(V.subprocess, "run", lambda cmd, **kw: made.append(cmd) or open(cmd[cmd.index("--output_file") + 1], "wb").close())
    run = M.measure("de_DE-thorsten-medium", M.PARTS["de"], "process")
    assert run["paths"] == ["process"] * 3 and len(run["next_ms"]) == 2 and len(made) == 3
    assert run["worker_mb"] == 0, "nothing stays running with a process per part"


def test_the_worker_loads_piper_under_the_name_the_engine_starts_it_with_and_the_older_one():
    """piper-tts 1.9 renamed its module from piper to piper_tts; voice_service.piper_command starts the new name (and
    test_native_engine_parts runs it from the package). An engine with the older name still gets the worker."""
    assert S.MODULES[0] == V.piper_command()[-1] == "piper_tts" and S.MODULES[1:] == ("piper",)
    assert S.piper_module(("no_such_piper_module", "wave")).__name__ == "wave", "the next name when the first is missing"
    with pytest.raises(ImportError):
        S.piper_module(("no_such_piper_module",))
    source = Path(S.__file__).read_text(encoding="utf-8")
    assert "from piper_tts import PiperVoice" not in source, "the module comes from piper_module()"
