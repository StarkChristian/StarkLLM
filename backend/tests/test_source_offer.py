"""The source offer for the GPL parts (NOTICE, docs/source-offer.md) names the version of piper-tts that the engine ships."""
import json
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


def notice_section():
    start = NOTICE.index("Source code of the GPL and LGPL parts (and a written offer)")
    return NOTICE[start:NOTICE.index("The search reranker", start)].strip()


def test_the_docker_image_carries_the_offer():
    # the build context of the image is backend/, so NOTICE itself is not in it: this file is a copy of the section
    assert (ROOT / "backend" / "SOURCE-OFFER.txt").read_text(encoding="utf-8").strip() == notice_section()
    assert "COPY SOURCE-OFFER.txt /usr/share/doc/starkllm/SOURCE-OFFER.txt" in (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")


def test_every_source_of_the_release_is_named_in_the_offer():
    entries = json.loads((ROOT / "scripts" / "release" / "gpl-sources.json").read_text(encoding="utf-8"))
    assert entries
    for e in entries:
        spelled = {"jbigkit": "jbig-kit"}.get(e["name"], e["name"])
        assert spelled in NOTICE.lower(), f"{e['name']} is not named in NOTICE"
        assert (e.get("commit") or e["version"]) in NOTICE, f"{e['name']} {e.get('commit') or e['version']} is not in NOTICE"
        assert f"source-{e['name']}-" in DOC, f"{e['name']} is not in the release files named in docs/source-offer.md"


def test_no_open_words_and_one_licence_for_ffmpeg():
    # the text that goes into the image is final: nothing "to be confirmed"; the offer is to anyone; one licence for the FFmpeg libraries
    for name, text in (("NOTICE", notice_section()), ("docs/source-offer.md", DOC), ("THIRD-PARTY.md", THIRD)):
        assert "to be confirmed" not in text, f"{name} still has an open word"
    assert "anyone can ask" in notice_section() and "anyone can ask" in DOC
    assert "received that version" not in notice_section()
    for name, text in (("NOTICE", NOTICE), ("docs/source-offer.md", DOC), ("THIRD-PARTY.md", THIRD)):
        assert "GPL v3 or later" in text or "GPL-3.0-or-later as linked with x264 and x265" in text, f"{name}: FFmpeg with x264/x265 not named as GPL"
        assert "LGPL v3 or later, as built" not in text and "LGPL-3.0-or-later as built" not in text


def test_the_source_files_are_attached_only_by_hand():
    text = (ROOT / ".github" / "workflows" / "source-offer.yml").read_text(encoding="utf-8")
    on = text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "workflow_dispatch:" in on and "release:" not in on
    assert "${{" not in "".join(l for l in text.splitlines() if l.strip().startswith("run:") or "gh release" in l)
