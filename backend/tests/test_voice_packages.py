"""Reading aloud: one voice package per language (services/voice_packages.py), and never a text read by the voice of
another language. No network: the downloads use a fake fetcher."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api import voice as voice_api
from app.api import voice_packages as api
from app.core import netguard, pinned_download
from app.services import speak_chinese, voice_packages as P, voice_service as V


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "packages_dir", lambda: str(tmp_path / "voices"))
    monkeypatch.setattr(V, "VOICES_DIR", "")
    monkeypatch.setattr(P, "_jobs", {})
    content = {}
    packages = {}
    for language, package in P.PACKAGES.items():
        files = []
        for f in package["files"]:
            content[f["name"]] = (f["name"] * 3).encode()
            files.append({**f, "size": len(content[f["name"]]), "sha256": hashlib.sha256(content[f["name"]]).hexdigest()})
        packages[language] = {**package, "files": files}
    monkeypatch.setattr(P, "PACKAGES", packages)
    return SimpleNamespace(path=tmp_path / "voices", content=content)


def fetcher(content, urls=None, broken=None):
    def fetch(url, dest, expected, progress, feature, agent):
        if urls is not None:
            urls.append(url)
        if expected["name"].endswith(broken or "never"):
            raise RuntimeError("the downloaded file is not the expected one (size or checksum)")
        Path(dest).write_bytes(content[expected["name"]])
        progress(expected["size"])
    return fetch


def entry(language):
    return next((p for p in P.overview() if p["language"] == language), None)


def test_every_package_is_pinned_and_has_a_licence_a_free_app_may_use():
    for language, package in P.PACKAGES.items():
        assert package["voice"].startswith(language + "_") and len(package["revision"]) == 40
        assert package["licence"].startswith(("CC0-1.0", "CC BY 4.0")) and package["credit"]
        assert [f["name"].split(".", 1)[1] for f in package["files"]] == [
            "onnx.json", "MODEL_CARD", *(["reader.safetensors", "reader.MODEL_CARD"] if language == "fa" else []), "onnx"]
        assert all(len(f.get("revision", "0" * 40)) == 40 for f in package["files"])
        assert all(len(f["sha256"]) == 64 and f["size"] > 0 for f in package["files"])
    assert "{revision}" in P.PLACES[0] and "ja" not in P.PACKAGES and len(P.PLACES) == 2
    assert all(p["offered"] for p in P.PACKAGES.values()) and P.PACKAGES["fa"]["voice"] == "fa_IR-mana-tinyava"


def test_the_german_and_english_packages_are_the_files_of_the_setup():
    for language in ("en", "de"):
        built_in = Path(V.VOICE_MODELS[P.PACKAGES[language]["voice"]])
        for f in P.PACKAGES[language]["files"]:      # also the small ones: with other line ends they would not be kept
            assert pinned_download.is_here(str(built_in.parent / f["name"]), f), f["name"]


def test_a_package_is_fetched_used_and_removed(folder):
    assert V.voice_for_language("fr") is None and not entry("fr")["installed"]
    urls = []
    P.download("fr", fetch=fetcher(folder.content, urls))
    assert all(P.REVISION in u for u in urls) and len(urls) == 3
    state = entry("fr")
    assert state["installed"] and state["removable"] and state["download"]["done"] == state["size"]
    assert V.voice_for_language("fr-FR") == "fr_FR-siwis-medium"
    assert (folder.path / "fr_FR-siwis-medium.MODEL_CARD").is_file()
    P.remove("fr")
    assert os.listdir(folder.path) == [] and V.voice_for_language("fr") is None


def test_a_package_that_stopped_half_way_is_no_voice_and_goes_on_where_it_stopped(folder):
    with pytest.raises(RuntimeError):
        P.download("es", fetch=fetcher(folder.content, broken=".onnx"))
    state = entry("es")
    assert not state["installed"] and state["download"]["state"] == "failed" and "checksum" in state["download"]["error"]
    urls = []
    P.download("es", fetch=fetcher(folder.content, urls))
    assert len(urls) == 1 and entry("es")["installed"]


def test_two_packages_are_told_apart(folder):
    P._jobs["fr"] = {"state": "downloading", "done": 5, "error": ""}
    assert P.start_download("fr") is False
    P.download("it", fetch=fetcher(folder.content))
    assert entry("fr")["download"]["state"] == "downloading" and entry("it")["installed"]
    with pytest.raises(ValueError):
        P.remove("fr")


def test_the_voices_of_the_setup_are_here_and_cannot_be_removed(folder):
    assert entry("de")["installed"] and not entry("de")["removable"]
    P.remove("de")
    assert entry("de")["installed"]


def test_a_language_without_an_allowed_voice_is_not_offered(folder):
    assert entry("ja") is None and not entry("fa")["installed"]
    with pytest.raises(LookupError):
        P.start_download("ja")


def test_the_download_checks_the_file_and_leaves_nothing_behind(tmp_path, monkeypatch):
    class Answer:
        def raise_for_status(self): pass
        def iter_content(self, _): return iter([b"abc", b"", b"def"])
        def close(self): pass
    asked = {}
    monkeypatch.setattr(netguard, "request", lambda method, url, **kw: asked.update(kw) or Answer())
    dest = str(tmp_path / "x.onnx")
    good = {"size": 6, "sha256": hashlib.sha256(b"abcdef").hexdigest()}
    for wrong in ({**good, "size": 7}, {**good, "size": 4}, {**good, "sha256": "0" * 64}):
        with pytest.raises(RuntimeError):
            pinned_download.fetch("https://x", dest, wrong, lambda n: None, P.FEATURE, "a")
        assert os.listdir(tmp_path) == []
    pinned_download.fetch("https://x", dest, good, lambda n: None, P.FEATURE, "a")
    assert asked["feature"] == "voice_download" and pinned_download.is_here(dest, good)
    assert P.FEATURE in netguard.FEATURES if hasattr(netguard, "FEATURES") else True


def test_the_api_says_why_it_does_not_fetch(folder, monkeypatch):
    monkeypatch.setattr(netguard, "is_offline", lambda: True)
    with pytest.raises(HTTPException) as e:
        api.install("fr", current_user=None)
    assert e.value.status_code == 409
    monkeypatch.setattr(netguard, "is_offline", lambda: False)
    with pytest.raises(HTTPException) as e:
        api.install("ja", current_user=None)
    assert e.value.status_code == 404
    started = []
    monkeypatch.setattr(P, "start_download", started.append)
    assert api.install("fr", current_user=None)["can_manage"] is True and started == ["fr"]


# ---------------------------------------------------------------- never the voice of another language

PERSIAN = "\u0627\u0645\u0631\u0648\u0632 \u0647\u0648\u0627 \u062e\u06cc\u0644\u06cc \u062e\u0648\u0628 \u0627\u0633\u062a \u0648 \u0645\u0646 \u0628\u0647 \u067e\u0627\u0631\u06a9 \u0645\u06cc\u200c\u0631\u0648\u0645."


def test_a_text_without_a_voice_is_not_read(folder, monkeypatch, tmp_path):
    monkeypatch.setattr(V.subprocess, "run", lambda *a, **kw: pytest.fail("a voice of another language spoke"))
    for text in (PERSIAN, "\u4eca\u5929\u5929\u6c14\u5f88\u597d\u3002", "Quand dois-je payer la facture et combien ?"):
        with pytest.raises(V.NoVoice):
            V.voice_service.synthesize(text, str(tmp_path / "a.wav"))
    with pytest.raises(V.NoVoice):
        V.voice_service.synthesize("Bonjour", str(tmp_path / "a.wav"), voice="fr_FR-siwis-medium")


def test_the_api_answers_404_and_leaves_no_file(folder, monkeypatch, tmp_path):
    monkeypatch.setattr(voice_api.vault, "temp_dir", lambda: str(tmp_path))
    for request in ({"text": PERSIAN}, {"text": "Merhaba", "language": "tr"}):
        with pytest.raises(HTTPException) as e:
            voice_api.synthesize(voice_api.SynthesizeRequest(**request), None)
        assert e.value.status_code == 404
    assert [n for n in os.listdir(tmp_path) if n.endswith(".wav")] == []


def test_german_and_english_are_still_read(folder, monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr(V.subprocess, "run", lambda cmd, **kw: asked.append(cmd[cmd.index("--model") + 1]))
    V.voice_service.synthesize("Wann muss ich die Rechnung bezahlen?", str(tmp_path / "a.wav"))
    V.voice_service.synthesize("ok", str(tmp_path / "a.wav"))
    assert asked == [V.VOICE_MODELS["de_DE-thorsten-medium"], V.VOICE_MODELS["en_US-mike-medium"]]


# ---------------------------------------------------------------- Chinese

def test_a_chinese_voice_is_spoken_by_the_program_that_knows_the_characters():
    assert V.speak_command("/x/zh_CN-chaowen-medium.onnx")[-1].endswith("speak_chinese.py")
    assert V.speak_command("/x/fr_FR-siwis-medium.onnx") == V.piper_command()


def test_characters_become_syllables_and_other_signs_stay_in_step():
    pytest.importorskip("pypinyin")
    sentence = "\u94f6\u884c, AB \u5973\u4eba\u53bb\u3002"       # bank, AB, the woman goes
    found = speak_chinese.syllables(sentence)
    assert len(found) == len(sentence)
    assert found[:2] == ["yin2", "hang2"] and found[2:7] == [None] * 5
    assert found[7] == "nv3" and found[9] == "qv4" and found[10] is None


def test_the_text_reaches_piper_as_utf8():
    from app.core import onnx_quiet
    assert "reconfigure(encoding='utf-8')" in onnx_quiet.RUN_QUIET
    code = "import sys; sys.stdin.reconfigure(encoding='utf-8'); print(ascii(sys.stdin.read()))"
    out = subprocess.run([sys.executable, "-c", code], input=PERSIAN.encode("utf-8"), capture_output=True, timeout=60)
    assert out.stdout.decode().strip() == ascii(PERSIAN)


def setup_voices(folder, monkeypatch, tmp_path):
    """A setup folder with the (small) files of the German and the English voice."""
    app = tmp_path / "engine" / "app"
    app.mkdir(parents=True)
    for language in ("en", "de"):
        for f in P.PACKAGES[language]["files"]:
            (app / f["name"]).write_bytes(folder.content[f["name"]])
    monkeypatch.setattr(V, "VOICE_MODELS", {name: str(app / (name + ".onnx")) for name in V.VOICE_MODELS})
    return app


def test_a_later_version_without_the_voices_in_the_setup_loses_nobody_a_voice(folder, monkeypatch, tmp_path):
    app = setup_voices(folder, monkeypatch, tmp_path)
    assert len(P.keep_the_voices_of_the_setup()) == 6 and P.keep_the_voices_of_the_setup() == []
    assert not entry("de")["removable"], "it is still in the setup"
    P.remove("de")
    assert (folder.path / "de_DE-thorsten-medium.onnx").is_file()
    # the update: the folder of the engine is a new one, without the voices
    for f in app.iterdir():
        f.unlink()
    assert V.voice_for_language("de") == "de_DE-thorsten-medium" and V.voice_for_language("en") == V.DEFAULT_VOICE
    assert V.voice_models()["de_DE-thorsten-medium"].startswith(str(folder.path))
    assert entry("de")["installed"] and entry("de")["removable"]
    P.remove("de")
    assert P.keep_the_voices_of_the_setup() == [] and V.voice_for_language("de") is None, "removed stays removed"


def test_a_voice_of_the_setup_that_is_damaged_is_not_copied(folder, monkeypatch, tmp_path):
    app = setup_voices(folder, monkeypatch, tmp_path)
    (app / "de_DE-thorsten-medium.onnx").write_bytes(b"something else")
    P.keep_the_voices_of_the_setup()
    assert not (folder.path / "de_DE-thorsten-medium.onnx").exists() and not list(folder.path.glob("*.part"))
    assert (folder.path / "en_US-mike-medium.onnx").is_file()


def test_the_start_of_the_engine_keeps_the_voices():
    source = (Path(V.__file__).parents[1] / "main.py").read_text(encoding="utf-8")
    assert "voice_packages.keep_the_voices_of_the_setup)" in source


def test_the_second_place_is_tried_when_the_first_one_fails(folder):
    urls = []
    second = fetcher(folder.content)

    def fetch(url, dest, expected, progress, feature, agent):
        urls.append(url)
        if url.startswith("https://huggingface.co/"):
            progress(5)
            raise RuntimeError("503 from the first place")
        second(url, dest, expected, progress, feature, agent)
    P.download("tr", fetch=fetch)
    assert urls[0].startswith("https://huggingface.co/ozgurguler/piper-tr-antalia-medium/resolve/")
    assert urls[1] == "https://github.com/StarkChristian/StarkLLM/releases/download/voices/tr_TR-antalia-medium.onnx.json"
    state = entry("tr")
    assert state["installed"] and state["download"]["done"] == state["size"], "what came from the first place is not counted"


def test_when_no_place_has_the_file_the_error_of_the_first_one_is_shown(folder):
    def fetch(url, *_):
        raise RuntimeError("the first" if "huggingface" in url else "404")
    with pytest.raises(RuntimeError, match="the first"):
        P.download("it", fetch=fetch)


def test_one_switch_decides_whether_the_setup_has_the_voices(tmp_path):
    import importlib.util
    root = Path(__file__).resolve().parents[2]
    if not (root / "packaging" / "bundled_voices.py").is_file():
        pytest.skip("only in the repository (a copy of the backend alone has no packaging)")
    spec = importlib.util.spec_from_file_location("bundled_voices", root / "packaging" / "bundled_voices.py")
    switch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(switch)
    assert set(switch.VOICES) == set(V.VOICE_MODELS)
    for voice in switch.VOICES:
        for ending in switch.ENDINGS:
            (tmp_path / (voice + ending)).write_text("x")
    assert len(switch.apply(tmp_path, True)) == 6 and len(list(tmp_path.iterdir())) == 6
    assert switch.apply(tmp_path, False) == [] and not list(tmp_path.iterdir())
    with pytest.raises(SystemExit):
        switch.apply(tmp_path, True)
    for build in (".github/workflows/native-engine-package.yml", "packaging/macos/build-engine.sh"):
        assert "packaging/bundled_voices.py" in (root / build).read_text(encoding="utf-8"), build


def test_the_turkish_voice_speaks_with_the_calmer_setting(folder, monkeypatch, tmp_path):
    P.download("tr", fetch=fetcher(folder.content))
    P.download("it", fetch=fetcher(folder.content))
    asked = {}
    monkeypatch.setattr(V.subprocess, "run", lambda cmd, **kw: asked.update({Path(cmd[cmd.index("--model") + 1]).stem: cmd}))
    for voice in ("tr_TR-antalia-medium", "it_IT-paola-medium"):
        V.voice_service.synthesize("Merhaba", str(tmp_path / "a.wav"), voice=voice)
    assert asked["tr_TR-antalia-medium"][-4:] == ["--noise-scale", "0.5", "--noise-w-scale", "0.333"]
    assert "--noise-scale" not in asked["it_IT-paola-medium"]
