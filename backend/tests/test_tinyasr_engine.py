"""TinyASR in dictation (2.11): the wrapper over a fake library, the speech packs (pinned, checked, removed), which
engine writes a recording, and the noise fallback (services/tinyasr.py, speech_packs.py, speech_engine.py). No library,
no pack and no network are needed: CI has none of them."""
import gzip
import hashlib
import json
import os
import re

import numpy as np
import pytest

from app.core import netguard
from app.services import dictation, speech_engine, speech_models, speech_packs, tinyasr

RATE = 16000


class FakeLib:
    """The library's C functions, in Python. `said`: what a file pass writes; `heard`: what tinylid answers."""

    def __init__(self, said="Hallo Welt", heard=("de", 0.95)):
        self.said, self.heard = said, heard
        self.loaded, self.freed, self.pushed, self.threads = [], [], 0, None

    def tinyasr_version(self):
        return tinyasr.API_VERSION

    def tinyasr_load_file(self, model, vad, err, n):
        self.loaded.append(os.path.basename(model.decode()))
        return len(self.loaded)

    def tinyasr_set_threads(self, handle, n):
        self.threads = n

    def tinyasr_free(self, handle):
        self.freed.append(handle)

    def tinyasr_file_new(self, handle, language, beam, err, n):
        self.language, self.parts = language.decode(), [json.dumps([{"text": " " + self.said}]).encode()]
        return 7

    def tinyasr_file_push(self, f, ptr, n):
        self.pushed += n

    def tinyasr_file_finish(self, f):
        pass

    def tinyasr_file_next(self, f):
        return self.parts.pop(0) if self.parts else None

    def tinyasr_file_free(self, f):
        pass

    def tinylid_load(self, blob, n):
        return 3

    def tinylid_set_vad(self, lid, vad, n):
        return 0

    def tinylid_set_threads(self, lid, n):
        pass

    def tinylid_detect(self, lid, ptr, n, candidates, out, size, p):
        self.candidates = candidates.decode().split(",")
        if not self.heard:
            return 0
        out.value = self.heard[0].encode()
        p._obj.value = self.heard[1]
        return 1


def _small_catalog(monkeypatch, tmp_path):
    """Packs of a few bytes, with their real SHA-256, in a folder of this test."""
    def made(name, content):
        blob = gzip.compress(content)
        (tmp_path / "src").mkdir(exist_ok=True)
        (tmp_path / "src" / name).write_bytes(blob)
        return {"name": name, "size": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
    shared = [made("silero_vad.onnx.gz", b"vad"), made("tinylid.bin.gz", b"lid")]
    packs = {"fr-de": {"languages": ("fr", "de"), "file": made("fr-de.tzf.gz", b"german")},
             "en-es-it-pt": {"languages": ("en", "es", "it", "pt"), "file": made("en-es-it-pt.tzf.gz", b"english")},
             "fa": {"languages": ("fa",), "file": made("fa.tzf.gz", b"persian")}}
    monkeypatch.setattr(speech_packs, "SHARED", shared)
    monkeypatch.setattr(speech_packs, "PACKS", packs)
    monkeypatch.setattr(speech_packs, "folder", lambda: str(tmp_path / "packs"))
    fetched = []

    def fetch(url, dest, expected, progress, feature, agent):
        fetched.append((url, feature))
        data = (tmp_path / "src" / os.path.basename(dest)).read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected["sha256"]
        with open(dest, "wb") as f:
            f.write(data)
        progress(len(data))
    return fetched, fetch


@pytest.fixture(autouse=True)
def _no_library():
    tinyasr.use_library(None)
    yield
    tinyasr.use_library(None)


# ------------------------------------------------------------------------------------------------ the packs

def test_the_catalog_is_pinned_and_every_file_has_its_size_and_sha256():
    assert re.fullmatch(r"[0-9a-f]{40}", speech_packs.REVISION)
    for f in speech_packs.SHARED + [p["file"] for p in speech_packs.PACKS.values()]:
        assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"]) and f["size"] > 500_000 and f["name"].endswith(".gz"), f
    assert speech_packs.PLACE.startswith("https://huggingface.co/") and "{revision}" in speech_packs.PLACE
    for code in ("en", "de", "fr", "es", "it", "pt", "ar", "fa", "hi", "id", "ja", "ru", "tr", "zh"):
        assert speech_packs.packs_of(code), code
    assert speech_packs.packs_of("en")[0] == "en-es-it-pt"
    assert all(30_000_000 < speech_packs.PACKS[p]["file"]["size"] < 40_000_000 for p in speech_packs.PACKS)


def test_a_pack_is_fetched_from_huggingface_at_the_pinned_revision_unpacked_and_removed_again(monkeypatch, tmp_path):
    fetched, fetch = _small_catalog(monkeypatch, tmp_path)
    assert not speech_packs.here("fr-de") and speech_packs.pack_for("de") is None
    assert speech_packs.offered_for("de") == "fr-de"
    first = speech_packs.size_of("fr-de")
    speech_packs.download("fr-de", fetch=fetch)
    assert {f for _, f in fetched} == {speech_packs.FEATURE}
    assert all(u.startswith(f"https://huggingface.co/{speech_packs.REPO}/resolve/{speech_packs.REVISION}/models/") for u, _ in fetched)
    assert speech_packs.here("fr-de") and speech_packs.pack_for("de") == "fr-de" and speech_packs.offered_for("de") is None
    assert open(speech_packs.model_path("fr-de"), "rb").read() == b"german"
    assert open(speech_packs.shared_path("tinylid.bin"), "rb").read() == b"lid"
    assert not [n for n in os.listdir(tmp_path / "packs") if n.endswith(".gz")], "the .gz is not kept"
    # the second pack brings only itself
    assert speech_packs.size_of("fa") < first
    fetched.clear()
    speech_packs.download("fa", fetch=fetch)
    assert [os.path.basename(u) for u, _ in fetched] == ["fa.tzf.gz"]
    speech_packs.remove("fr-de")
    assert not speech_packs.here("fr-de") and speech_packs.here("fa"), "the shared files stay for the other pack"
    speech_packs.remove("fa")
    assert os.listdir(tmp_path / "packs") == [], "the last pack takes the shared files with it"


def test_an_unpacked_file_without_its_mark_or_with_another_sha256_is_not_used(monkeypatch, tmp_path):
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    speech_packs.download("fa", fetch=fetch)
    mark = speech_packs.model_path("fa") + ".sha256"
    with open(mark, "w", encoding="ascii") as f:
        f.write("0" * 64)
    assert not speech_packs.here("fa") and speech_packs.pack_for("fa") is None
    os.remove(mark)
    assert not speech_packs.here("fa")


def test_a_failed_download_is_recorded_and_nothing_is_used(monkeypatch, tmp_path):
    _small_catalog(monkeypatch, tmp_path)

    def broken(url, dest, expected, progress, feature, agent):
        raise RuntimeError("SHA-256 does not match")
    with pytest.raises(RuntimeError):
        speech_packs.download("fa", fetch=broken)
    job = next(p for p in speech_packs.overview() if p["pack"] == "fa")["download"]
    assert job["state"] == "failed" and "SHA-256" in job["error"] and not speech_packs.here("fa")
    with pytest.raises(LookupError):
        speech_packs.download("xx")


def test_the_download_goes_through_the_network_guard_with_its_own_purpose_and_is_listed():
    assert speech_packs.FEATURE in netguard.FEATURES
    doc = open(os.path.join(os.path.dirname(__file__), "..", "..", "docs", "privacy-network.md"), encoding="utf-8").read()
    assert f"`{speech_packs.FEATURE}`" in doc


# ------------------------------------------------------------------------------------------------ the wrapper

def test_without_the_library_nothing_changes(monkeypatch):
    monkeypatch.setattr(tinyasr, "library_path", lambda: None)
    assert not tinyasr.available()
    assert speech_engine.pick("auto", ["de"]) == speech_models.pick("auto", ["de"])
    assert speech_engine.offer("de") is None


def test_the_wrapper_writes_a_recording_finds_its_language_and_frees_idle_packs(monkeypatch, tmp_path):
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    speech_packs.download("fr-de", fetch=fetch)
    lib = FakeLib()
    tinyasr.use_library(lib)
    audio = np.zeros(RATE, dtype=np.float32)
    assert tinyasr.write(audio, "de") == "Hallo Welt"
    assert lib.loaded == ["fr-de.tzf"] and lib.language == "de" and lib.pushed == RATE and 1 <= lib.threads <= 4
    assert tinyasr.write(audio, "de") == "Hallo Welt" and lib.loaded == ["fr-de.tzf"], "loaded once"
    assert tinyasr.language_of(audio, ["de", "en"]) == ("de", pytest.approx(0.95)) and lib.candidates == ["de", "en"]
    lib.heard = ("ja", 0.9)
    assert tinyasr.language_of(audio, ["de", "en"]) is None, "only the user's languages count"
    with pytest.raises(tinyasr.TinyAsrError):
        tinyasr.write(audio, "fa")
    assert tinyasr.release_unused(now=10 ** 9) == ["fr-de"] and lib.freed == [1]


# ------------------------------------------------------------------------------------------------ which engine

def test_tinyasr_is_used_while_the_user_has_not_chosen_a_whisper_model_and_a_pack_is_here(monkeypatch, tmp_path):
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    tinyasr.use_library(FakeLib())
    assert speech_engine.pick("auto", ["de"]) != "tinyasr", "no pack yet: whisper as in 2.10"
    assert speech_engine.offer("de") == {"pack": "fr-de", "size": speech_packs.size_of("fr-de")}
    speech_packs.download("fr-de", fetch=fetch)
    assert speech_engine.pick("auto", ["de"]) == "tinyasr"
    assert speech_engine.pick("auto", ["fa", "de"]) == "tinyasr"
    assert speech_engine.pick("auto", ["fa", "de"], fixed="fa") != "tinyasr"
    monkeypatch.setattr(speech_models, "here", lambda name: True)
    assert speech_engine.pick("small", ["de"]) == "small", "a whisper model the user chose is kept"


def _room_then_speech(room=0.5, speech=2.0, db=30.0, seed=1):
    rng = np.random.default_rng(seed)
    voice = (0.2 * np.sin(np.arange(int(speech * RATE)) * 2 * np.pi * 200 / RATE)).astype(np.float32)
    level = np.sqrt(np.mean(voice ** 2)) / 10 ** (db / 20)
    noise = rng.normal(0, level, int((room + speech) * RATE)).astype(np.float32)
    audio = noise.copy()
    audio[int(room * RATE):] += voice
    return audio, [(int(room * RATE), len(audio))]


def test_the_room_is_read_before_the_speech():
    for db in (5, 10, 15, 30):
        audio, parts = _room_then_speech(db=db)
        heard = 10 * np.log10(1 + 10 ** (db / 10))      # the speech is heard with the room in it
        assert speech_engine.room_db(audio, parts) == pytest.approx(heard, abs=1.0), db
    audio, parts = _room_then_speech(room=0.05)
    assert speech_engine.room_db(audio, parts) is None, "too little room before the speech: no reading, no fallback"
    assert speech_engine.room_db(audio, []) is None


def test_noisy_english_goes_to_turbo_or_small_german_only_to_turbo_and_only_when_it_is_here(monkeypatch):
    here = set()
    monkeypatch.setattr(speech_models, "here", lambda name: name in here)
    monkeypatch.setattr(speech_models, "whisper_name", lambda name: {"large": "large-v3-turbo"}.get(name, name))
    assert speech_engine.fallback_model("en", 7.0) is None, "nothing is fetched for it"
    here.add("small")
    assert speech_engine.fallback_model("en", 7.0) == "small"
    assert speech_engine.fallback_model("de", 7.0) is None, "small writes German worse than TinyASR in noise"
    here.add("large")
    assert speech_engine.fallback_model("en", 14.9) == "large" and speech_engine.fallback_model("de", 7.0) == "large"
    assert speech_engine.fallback_model("en", 15.0) is None and speech_engine.fallback_model("en", None) is None
    for code in ("fa", "ar", "fr", "es"):
        assert speech_engine.fallback_model(code, 3.0) is None, code


def _listen(audio, parts, languages, **kw):
    return speech_engine.listen(b"x", languages, decode=lambda data: audio, speech=lambda a: parts, **kw)


def test_a_dictation_with_its_pack_here_is_written_by_tinyasr_and_whisper_base_is_never_loaded(monkeypatch, tmp_path):
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    speech_packs.download("fr-de", fetch=fetch)
    lib = FakeLib(said="Ich komme morgen.")
    tinyasr.use_library(lib)

    def no_whisper(*a, **k):
        raise AssertionError("whisper was asked")
    monkeypatch.setattr(speech_models, "get", no_whisper)
    from app.services import voice_service
    monkeypatch.setattr(voice_service.VoiceService, "model", property(no_whisper), raising=False)
    audio, parts = _room_then_speech(db=30)
    got = _listen(audio, parts, ["de", "en"])
    assert got["text"] == "Ich komme morgen." and got["language"] == "de" and got["engine"] == "tinyasr"
    assert got["noise_db"] == pytest.approx(30, abs=1.5) and not got["uncertain"] and got["alternatives"] == ["en"]
    silent = _listen(audio, [], ["de"])
    assert silent["empty"] and silent["reason"] == "no_speech"


def test_noisy_english_is_written_by_the_whisper_model_that_is_here(monkeypatch, tmp_path):
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    speech_packs.download("en-es-it-pt", fetch=fetch)
    tinyasr.use_library(FakeLib(said="tiny text", heard=("en", 0.9)))
    monkeypatch.setattr(speech_models, "here", lambda name: name == "small")
    monkeypatch.setattr(dictation, "_write", lambda model, audio, language, names="", tell=None: f"{model} {language}")
    audio, parts = _room_then_speech(db=6)
    got = _listen(audio, parts, ["en"], whisper=lambda name: f"whisper-{name}")
    assert got["text"] == "whisper-small en" and got["engine"] == "small"
    quiet, parts = _room_then_speech(db=30)
    assert _listen(quiet, parts, ["en"], whisper=lambda name: 1 / 0)["engine"] == "tinyasr"


def test_a_language_without_its_pack_goes_back_to_whisper(monkeypatch, tmp_path):
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    speech_packs.download("fr-de", fetch=fetch)
    tinyasr.use_library(FakeLib(heard=("fa", 0.9)))
    audio, parts = _room_then_speech()
    with pytest.raises(speech_engine.NoPack):
        _listen(audio, parts, ["de", "fa"])
    with pytest.raises(speech_engine.NoPack):
        _listen(audio, parts, ["de"], fixed="fa")


def test_the_api_falls_back_to_whisper_when_tinyasr_cannot_write_the_recording(monkeypatch):
    from app.api import voice

    def no_pack(*a, **k):
        raise speech_engine.NoPack("no pack for fa")
    seen = {}

    def whisper_listen(data, languages, recent=None, fixed=None, model=None, names="", tell=None):
        seen["model"] = model
        return {"text": "salam", "empty": False, "language": "fa"}
    monkeypatch.setattr(speech_engine, "listen", no_pack)
    monkeypatch.setattr(dictation, "listen", whisper_listen)
    monkeypatch.setattr(speech_models, "pick", lambda choice, languages=(): "base")
    monkeypatch.setattr(speech_engine, "offer", lambda language: {"pack": "fa", "size": 1})
    got = voice._listen(1, b"x", ["fa"], name="tinyasr")
    assert got["model"] == "base" and got["text"] == "salam" and got["pack_offer"] == {"pack": "fa", "size": 1}
    monkeypatch.setattr(speech_engine, "listen", lambda *a, **k: {"text": "hallo", "empty": False, "engine": "tinyasr"})
    assert voice._listen(1, b"x", ["de"], name="tinyasr")["model"] == "tinyasr"


# ------------------------------------------------------------------------------------------------ the credit

YODAS_AUTHORS = ("William Chen", "Shinnosuke Takamichi", "Sayaka Shiota", "Satoru Fukayama", "Samuele Cornell",
                 "Shinji Watanabe")


def _root_text(name):
    return open(os.path.join(os.path.dirname(__file__), "..", "..", name), encoding="utf-8").read()


def test_tinyasr_and_its_training_data_are_credited_wherever_a_pack_is_used(monkeypatch, tmp_path):
    """CC BY 3.0 asks for the authors, the source and the licence: in NOTICE, in THIRD-PARTY.md, with every pack in
    Settings and with every dictation a pack wrote."""
    yodas = next(c for c in speech_packs.CREDITS if c["name"] == "YODAS v3")
    assert yodas["licence"] == "CC BY 3.0" and yodas["licence_link"] == "https://creativecommons.org/licenses/by/3.0/"
    assert yodas["link"] == "https://huggingface.co/datasets/espnet/yodas3"
    assert all(a in yodas["by"] for a in YODAS_AUTHORS)
    tiny = next(c for c in speech_packs.CREDITS if c["name"] == "TinyASR")
    assert tiny["licence"] == "Apache-2.0" and speech_packs.REVISION in tiny["link"]
    notice, listed = " ".join(_root_text("NOTICE").split()), _root_text("THIRD-PARTY.md")
    for text in (notice, listed):
        assert "YODAS v3" in text and "https://huggingface.co/datasets/espnet/yodas3" in text
        assert "https://creativecommons.org/licenses/by/3.0/" in text and speech_packs.REVISION[:7] in text
        assert all(a in text for a in YODAS_AUTHORS)
        assert "github.com/dkaraush/tinyasr" in text
    # a pack in use carries the credit
    _, fetch = _small_catalog(monkeypatch, tmp_path)
    speech_packs.download("fr-de", fetch=fetch)
    assert all(p["credits"] == speech_packs.CREDITS for p in speech_packs.overview())
    tinyasr.use_library(FakeLib(said="Guten Tag."))
    audio, parts = _room_then_speech(db=30)
    got = _listen(audio, parts, ["de"])
    assert got["engine"] == "tinyasr" and got["credits"] == speech_packs.CREDITS


def test_the_engine_packages_build_the_library_at_the_pinned_commit():
    """Windows and macOS packages build TinyASR's library with packaging/build_tinyasr.sh, at the commit the real-library
    check uses and the third-party list names; the engine finds it in backend/native."""
    root = os.path.join(os.path.dirname(__file__), "..", "..")

    def read(*path):
        with open(os.path.join(root, *path), encoding="utf-8") as f:
            return f.read()
    script = read("packaging", "build_tinyasr.sh")
    commit = re.search(r"^COMMIT=([0-9a-f]{40})$", script, re.M).group(1)
    assert f"TINYASR_COMMIT: {commit}" in read(".github", "workflows", "tinyasr.yml")
    assert f"dkaraush/tinyasr/tree/{commit}" in read("THIRD-PARTY.md")
    assert "--features c-api --crate-type cdylib" in script
    assert 'packaging/build_tinyasr.sh "$(cygpath -u "$PKG")/backend/native"' in read(".github", "workflows", "native-engine-package.yml")
    assert '"$REPO/packaging/build_tinyasr.sh" "$PKG/backend/native"' in read("packaging", "macos", "build-engine.sh")
    assert '"..", "..", "native"' in read("backend", "app", "services", "tinyasr.py")
