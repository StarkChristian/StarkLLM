"""The voices of the setup are not in git (2.11): every build fetches them from one pinned place and checks them by
SHA-256 (backend/tools/setup_voices.py), and the packages hold the same files as before. No network here."""
import hashlib
import importlib.util
from pathlib import Path

import pytest

from app.services import voice_packages as P
from app.services import voice_service as V

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent


def _setup_voices():
    spec = importlib.util.spec_from_file_location("setup_voices", BACKEND / "tools" / "setup_voices.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_build_fetches_the_same_files_as_the_voice_packages_name():
    S = _setup_voices()
    assert S.REPO == P.PIPER and S.REVISION == P.BUILT_IN_REVISION and len(S.REVISION) == 40
    assert S.PLACE.startswith("https://huggingface.co/") and "{revision}" in S.PLACE
    for language in ("en", "de"):
        package = P.PACKAGES[language]
        model = next(f for f in package["files"] if f["name"].endswith(".onnx"))
        assert S.VOICES[model["name"]] == (model["path"], model["size"], model["sha256"])
        assert package["revision"] == S.REVISION
    assert {name[:-len(".onnx")] for name in S.VOICES} == set(V.VOICE_MODELS)


def test_a_missing_voice_is_fetched_and_a_wrong_one_stops_the_build(tmp_path, monkeypatch):
    S = _setup_voices()
    blobs = {name: name.encode() * 3 for name in S.VOICES}
    monkeypatch.setattr(S, "VOICES", {name: (path, len(blobs[name]), hashlib.sha256(blobs[name]).hexdigest())
                                      for name, (path, _, _) in S.VOICES.items()})
    asked = []

    def fetch(url, dest):
        asked.append(url)
        Path(dest).write_bytes(blobs[Path(dest).name[:-len(".part")]])
    assert len(S.fill(str(tmp_path), fetch)) == 2
    assert all(u.startswith(f"https://huggingface.co/{S.REPO}/resolve/{S.REVISION}/") for u in asked) and len(asked) == 2
    asked.clear()
    S.fill(str(tmp_path), fetch)
    assert asked == [], "files that are here and match are only checked"
    (tmp_path / "en_US-mike-medium.onnx").write_bytes(b"something else")
    with pytest.raises(SystemExit):
        S.fill(str(tmp_path), fetch)
    (tmp_path / "en_US-mike-medium.onnx").unlink()

    def wrong(url, dest):
        Path(dest).write_bytes(b"not the voice")
    with pytest.raises(SystemExit):
        S.fill(str(tmp_path), wrong)
    assert not (tmp_path / "en_US-mike-medium.onnx").exists() and not list(tmp_path.glob("*.part"))


def test_every_build_and_every_test_run_from_the_checkout_gets_the_voices():
    if not (ROOT / ".github").is_dir():
        pytest.skip("only in the repository")
    text = lambda name: (ROOT / name).read_text(encoding="utf-8")
    assert "tools/setup_voices.py" in text("backend/Dockerfile")
    assert "setup_voices" in text("packaging/bundled_voices.py")
    for build in (".github/workflows/native-engine-package.yml", "packaging/macos/build-engine.sh"):
        assert "packaging/bundled_voices.py" in text(build), build
    assert "/app/app/en_US-mike-medium.onnx" in text(".github/workflows/backend-tests.yml")
    for name in V.VOICE_MODELS:
        assert f"backend/app/{name}.onnx" in text(".gitignore") and f"app/{name}.onnx" in text("backend/.dockerignore")
