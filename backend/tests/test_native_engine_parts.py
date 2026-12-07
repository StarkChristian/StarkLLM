"""The engine without Docker (serve_native.py, Windows engine package) finds what the Docker image has built in."""
import os
import subprocess
import sys
from pathlib import Path

import serve_native
from app.services import voice_service as V

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_bundled_reranker_model_is_used(tmp_path):
    env = {}
    assert serve_native.use_bundled_models(str(tmp_path), env) is False, "no model folder: nothing set"
    (tmp_path / "models" / "ms-marco-TinyBERT-L-2-v2").mkdir(parents=True)
    assert serve_native.use_bundled_models(str(tmp_path), env) is True
    assert env["STARKLLM_RERANKER_DIR"] == str(tmp_path / "models")
    mine = {"STARKLLM_RERANKER_DIR": "/elsewhere"}
    assert serve_native.use_bundled_models(str(tmp_path), mine) is False and mine["STARKLLM_RERANKER_DIR"] == "/elsewhere"


def test_built_in_voices_do_not_depend_on_the_working_directory(tmp_path):
    # the engine without Docker runs in the user's StarkLLM folder, not in the code folder
    code = "import json; from app.services import voice_service as V; print(json.dumps([v['id'] for v in V.available_voices()]))"
    env = {**os.environ, "PYTHONPATH": str(BACKEND_DIR), "SQLITE_URL": f"sqlite:///{tmp_path / 'db.sqlite'}"}
    r = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    voices = r.stdout.strip().splitlines()[-1]
    assert "en_US-mike-medium" in voices and "de_DE-thorsten-medium" in voices
    assert "en_US-lessac-medium" not in voices
    for path in V.VOICE_MODELS.values():
        assert os.path.isabs(path) and os.path.isfile(path), path


def test_a_request_with_the_old_english_voice_is_spoken_by_the_new_one(monkeypatch, tmp_path, caplog):
    asked = []
    monkeypatch.setattr(V.subprocess, "run", lambda cmd, **kw: asked.append(cmd[cmd.index("--model") + 1]))
    V.VoiceService().synthesize("Hello", str(tmp_path / "a.wav"), voice="en_US-lessac-medium")
    assert asked == [V.VOICE_MODELS["en_US-mike-medium"]] and "unknown voice" not in caplog.text
    # a voice of that name in the user's own folder is still the user's
    for name in ("en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx.json"):
        (tmp_path / name).write_text("x")
    monkeypatch.setattr(V, "VOICES_DIR", str(tmp_path))
    V.VoiceService().synthesize("Hello", str(tmp_path / "a.wav"), voice="en_US-lessac-medium")
    assert asked[1] == str(tmp_path / "en_US-lessac-medium.onnx")


def test_every_built_in_voice_brings_its_model_card():
    for path in V.VOICE_MODELS.values():
        card = Path(path).with_suffix(".MODEL_CARD").read_text(encoding="utf-8")
        assert "License: CC0" in card and "lessac" not in card.lower(), path
    assert (BACKEND_DIR / "app" / "voices-CC0-1.0.txt").read_text(encoding="utf-8").startswith("Creative Commons Legal Code")


def test_piper_runs_through_the_engine_python():
    # no `piper` program on PATH in the Windows package: the module of the same Python is used
    command = V.piper_command()
    assert command[0] == sys.executable and command[-1] == "piper"


def test_python_cache_goes_to_the_users_folder():
    """The installer carries the engine (resources\\engine-native); Python must not write its cache there."""
    import types
    fake = types.SimpleNamespace(pycache_prefix=None)
    assert serve_native.use_pycache_folder({}, fake) is False and fake.pycache_prefix is None
    assert serve_native.use_pycache_folder({"STARKLLM_PYCACHE": r"C:\\Users\\u\\AppData\\Local\\StarkLLM\\engine\\pycache"}, fake) is True
    assert fake.pycache_prefix.endswith("pycache")


class _Limits:
    RLIMIT_NOFILE = 8
    RLIM_INFINITY = 2 ** 63 - 1

    def __init__(self, soft, hard, most):
        self.soft, self.hard, self.most = soft, hard, most

    def getrlimit(self, what):
        return self.soft, self.hard

    def setrlimit(self, what, limits):
        if limits[0] > self.most:
            raise ValueError("current limit exceeds maximum limit")
        self.soft = limits[0]


def test_open_files_limit_is_raised_on_macos_only():
    raised = lambda r, platform="darwin": serve_native.raise_open_files_limit(platform, r)
    finder = _Limits(256, _Limits.RLIM_INFINITY, 10 ** 6)
    assert raised(finder) == 10240 and finder.soft == 10240
    assert raised(_Limits(256, _Limits.RLIM_INFINITY, 9000)) == 8192      # kern.maxfilesperproc refuses 10240
    assert raised(_Limits(256, 4096, 10 ** 6)) == 4096                    # the hard limit
    assert raised(_Limits(256, 1024, 10 ** 6)) == 256                     # nothing fits: as it was
    unlimited = _Limits(_Limits.RLIM_INFINITY, _Limits.RLIM_INFINITY, 10 ** 6)
    assert raised(unlimited) == _Limits.RLIM_INFINITY                     # never lowered
    windows = _Limits(256, _Limits.RLIM_INFINITY, 10 ** 6)
    assert raised(windows, "win32") is None and windows.soft == 256


def test_bundled_tesseract_is_found_on_windows_and_macos(tmp_path):
    for name in ("tesseract.exe", "tesseract"):
        package = tmp_path / name.replace(".", "-")
        (package / "tesseract").mkdir(parents=True)
        (package / "tesseract" / name).write_text("")
        env = {}
        assert serve_native.use_bundled_tesseract(str(package), env) is True
        assert env["STARKLLM_TESSERACT"] == str(package / "tesseract" / name)
        assert env["TESSDATA_PREFIX"] == str(package / "tesseract" / "tessdata")
    assert serve_native.use_bundled_tesseract(str(tmp_path / "none"), {}) is False
