"""#576: no published example SECRET_KEY outside development, and the STARKLLM_* settings are documented.

An engine that ran with the example key so far does not stop with the update: it makes a key of its own on the first
start, keeps it in data/engine-secret.key and uses it from then on (core/secret_key.py). The whole start of an engine
with the example key is in test_account_rules.py (test_docker_first_start_with_the_example_key_*)."""
import os
import re
import stat
import subprocess
import sys

import pytest

from app.core import secret_key

EXAMPLE = "starkllm_research_beta_secure_fallback_key_2026_change_in_production"
OLD_EXAMPLE = "dev_secret_key_please_change_in_production"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


@pytest.fixture(autouse=True)
def not_development(monkeypatch):
    monkeypatch.delenv("STARKLLM_ENV", raising=False)


def test_a_key_that_is_set_is_used_as_it_is(tmp_path):
    assert secret_key.settle("a" * 64, str(tmp_path)) == ("a" * 64, "set")
    assert not (tmp_path / secret_key.FILE_NAME).exists()


@pytest.mark.parametrize("example", [EXAMPLE, OLD_EXAMPLE])
def test_an_example_key_is_replaced_by_a_stored_key_of_its_own(tmp_path, example):
    key, source = secret_key.settle(example, str(tmp_path / "data"))
    assert source == "stored" and re.fullmatch(r"[0-9a-f]{64}", key)
    path = tmp_path / "data" / secret_key.FILE_NAME
    assert path.read_text(encoding="utf-8") == key
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    # every later start (and every other process of the engine) uses the same key
    assert secret_key.settle(EXAMPLE, str(tmp_path / "data")) == (key, "stored")


def test_in_development_the_example_key_stays(tmp_path, monkeypatch):
    monkeypatch.setenv("STARKLLM_ENV", "development")
    assert secret_key.settle(EXAMPLE, str(tmp_path)) == (EXAMPLE, "example")
    assert not (tmp_path / secret_key.FILE_NAME).exists()


def test_a_key_another_process_stored_first_is_the_one(tmp_path, monkeypatch):
    (tmp_path / secret_key.FILE_NAME).write_text("b" * 64, encoding="utf-8")
    assert secret_key.settle(EXAMPLE, str(tmp_path)) == ("b" * 64, "stored")
    # the file appears between the look and the write: the other process's key is read, not overwritten
    other = tmp_path / "race"
    other.mkdir()
    real = secret_key._read
    calls = []

    def first_empty(path):
        calls.append(path)
        if len(calls) == 1:
            with open(path, "w", encoding="utf-8") as f:
                f.write("c" * 64)
            return ""
        return real(path)
    monkeypatch.setattr(secret_key, "_read", first_empty)
    assert secret_key.settle(EXAMPLE, str(other)) == ("c" * 64, "stored")


def test_a_damaged_key_file_or_a_folder_that_cannot_be_written_stops_the_start_with_a_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(secret_key.time, "sleep", lambda s: None)
    (tmp_path / secret_key.FILE_NAME).write_text("short", encoding="utf-8")
    with pytest.raises(RuntimeError, match="damaged"):
        secret_key.settle(EXAMPLE, str(tmp_path))
    blocked = tmp_path / "a-file"
    blocked.write_text("x", encoding="utf-8")
    with pytest.raises(RuntimeError, match="could not store a key of its own.*SECRET_KEY in .env"):
        secret_key.settle(EXAMPLE, str(blocked / "data"))


def test_the_engine_never_runs_with_the_example_key_outside_development(tmp_path):
    script = "from app.core import config, app_auth; print(config.SECRET_KEY_SOURCE, app_auth.available(), config.settings.SECRET_KEY.startswith('starkllm_'))"
    env = {**os.environ, "SECRET_KEY": EXAMPLE, "PYTHONPATH": os.path.join(ROOT, "backend")}
    env.pop("STARKLLM_ENV", None)
    (tmp_path / "data").mkdir()
    out = subprocess.run([sys.executable, "-W", "ignore", "-c", script], cwd=tmp_path, env=env, capture_output=True,
                         text=True, timeout=120)
    assert out.stdout.split()[-3:] == ["stored", "True", "False"], out.stderr[-2000:]
    out = subprocess.run([sys.executable, "-W", "ignore", "-c", script], cwd=tmp_path,
                         env={**env, "STARKLLM_ENV": "development"}, capture_output=True, text=True, timeout=120)
    assert out.stdout.split()[-3:] == ["example", "False", "True"], out.stderr[-2000:]


# ---- the settings are documented

NOT_SETTINGS = {"STARKLLM_BUSY", "STARKLLM_ENGINE_MISSING", "STARKLLM_TABS", "STARKLLM_USER"}   # error codes of the desktop app


def test_every_starkllm_setting_is_on_the_settings_page():
    names = set()
    places = [os.path.join(ROOT, "backend", "app"), os.path.join(ROOT, "desktop"), os.path.join(ROOT, "scripts", "install")]
    files = [os.path.join(ROOT, "docker-compose.yml"), os.path.join(ROOT, "backend", "serve_native.py")]
    for place in places:
        for base, dirs, found in os.walk(place):
            dirs[:] = [d for d in dirs if d not in ("node_modules", "test", "testdata", "__pycache__", "dist")]
            files += [os.path.join(base, f) for f in found if f.endswith((".py", ".js", ".ps1", ".sh"))]
    for path in files:
        if os.path.exists(path):
            with open(path, encoding="utf-8", errors="replace") as f:
                names |= set(re.findall(r"STARKLLM_[A-Z0-9_]*[A-Z0-9]", f.read()))
    with open(os.path.join(ROOT, "docs", "settings.md"), encoding="utf-8") as f:
        page = f.read()
    missing = sorted(n for n in names - NOT_SETTINGS if f"`{n}`" not in page)
    assert len(names) > 50
    assert not missing, f"not in docs/settings.md: {missing}"
