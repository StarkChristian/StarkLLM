"""The engine's Tesseract is the one the reading measurements were made with: version 5.5 (the macOS engine and the
engine image), with the pinned tessdata_fast reading files (backend/tessdata.sha256: the same files as the macOS
engine, which names Russian, Hindi and Indonesian by their git id; 10 of them also pinned so by the Windows package). Between two Tesseract versions single facts on Arabic, Persian and handwritten pages move
(eval/poor-scans/results/baseline.md), so a change of version must be a change of its own.

Skipped where Tesseract is not required (a developer PC); CI sets STARKLLM_REQUIRE_OCR, in the engine image and in the
macOS suite."""
import hashlib
import os
import re
import subprocess
from pathlib import Path

import pytest

from app.services import ocr_languages, ocr_service

PINNED = Path(__file__).resolve().parents[1] / "tessdata.sha256"

required = pytest.mark.skipif(not os.getenv("STARKLLM_REQUIRE_OCR"), reason="Tesseract is only required in CI")


def _pinned() -> dict:
    """file name -> sha256, from tessdata.sha256 (the format of sha256sum)."""
    lines = [l.split() for l in PINNED.read_text(encoding="ascii").splitlines() if l.strip()]
    return {name: digest for digest, name in lines}


def _tessdata_folder() -> Path:
    cmd = ocr_service._tesseract().pytesseract.tesseract_cmd or "tesseract"
    folder = ocr_languages.tessdata_arg(cmd)
    args = [cmd, "--list-langs"] + (["--tessdata-dir", folder] if folder else [])
    out = subprocess.run(args, capture_output=True, text=True, timeout=60).stdout
    found = re.search(r'languages in "([^"]+)"', out)
    assert found, out
    return Path(found.group(1))


def test_the_pinned_list_names_every_language_the_app_reads():
    names = {n.removesuffix(".traineddata") for n in _pinned()}
    assert names == set(ocr_languages.BUNDLED) | {"eng", "osd"}
    assert all(re.fullmatch(r"[0-9a-f]{64}", d) for d in _pinned().values())


@required
def test_tesseract_is_version_5_5():
    version = ocr_service.OcrService().status()["version"]
    assert version and version.startswith("5.5."), version


@required
def test_the_reading_files_are_the_pinned_ones():
    folder = _tessdata_folder()
    for name, digest in _pinned().items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest, name
