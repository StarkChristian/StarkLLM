"""The source offer for the GPL parts (NOTICE, docs/source-offer.md) names the version of piper-tts that the engine ships."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "NOTICE").is_file():
    pytest.skip("only in the repository (a copy of the backend alone has no NOTICE)", allow_module_level=True)

NOTICE = (ROOT / "NOTICE").read_text(encoding="utf-8")
DOC = (ROOT / "docs" / "source-offer.md").read_text(encoding="utf-8")
THIRD = (ROOT / "THIRD-PARTY.md").read_text(encoding="utf-8")
PIPER = re.search(r"^piper-tts==(\S+)", (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8"), re.M).group(1)
PIPER_COMMIT = "d38c23a6bfcd8f35341a01f44136883a622402bd"
ESPEAK_COMMIT = "724808c5a83f9ef95fdd0db886ba7ba537ff224a"


@pytest.mark.parametrize("name, text", [("NOTICE", NOTICE), ("docs/source-offer.md", DOC)])
def test_offer_names_the_shipped_version(name, text):
    assert f"piper-tts {PIPER}" in text, f"{name} does not name piper-tts {PIPER}: update the versions, commits and hashes"
    assert f"v{PIPER}" in text, f"{name} does not name the tag v{PIPER}"
    for commit in (PIPER_COMMIT, ESPEAK_COMMIT):
        assert commit in text, f"{name} does not name the commit {commit}"
    assert f"piper_tts-{PIPER}.dist-info" in text


def test_offer_says_how_to_ask():
    for text in (NOTICE, DOC):
        assert "info@starkllm.com" in text
        assert "three years" in text


def test_third_party_list_names_the_sources():
    assert f"{PIPER} (tag v{PIPER})" in THIRD
    assert PIPER_COMMIT in THIRD and ESPEAK_COMMIT in THIRD
    assert "docs/source-offer.md" in THIRD


def test_the_builds_check_the_licence_text():
    # a build that takes out the *.dist-info folders (or never ships NOTICE) would take the licence text with it
    assert "'licenses' in f.parts" in (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "'licenses' in f.parts" in (ROOT / ".github" / "workflows" / "native-engine-package.yml").read_text(encoding="utf-8")
    assert "'licenses' in f.parts" in (ROOT / "packaging" / "macos" / "smoke-engine.sh").read_text(encoding="utf-8")
    assert "NOTICE" in (ROOT / "packaging" / "macos" / "build-engine.sh").read_text(encoding="utf-8")
    assert "Copy-Item LICENSE, NOTICE, THIRD-PARTY.md" in (ROOT / ".github" / "workflows" / "native-engine-package.yml").read_text(encoding="utf-8")
