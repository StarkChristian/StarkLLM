"""THIRD-PARTY.md names every component the manifests bring in, with a licence and a link (scripts/third-party.py)."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "NOTICE").is_file():
    pytest.skip("only in the repository (a copy of the backend alone has no NOTICE)", allow_module_level=True)

ROWS = [[c.strip() for c in line.strip("\n").strip("|").split("|")]
        for line in (ROOT / "THIRD-PARTY.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("| ") and not line.startswith(("| Component", "| ---"))]


def key(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


NAMES = {key(row[0]) for row in ROWS}
FILES = {f.strip() for row in ROWS for f in row[4].split(",")}
SAY = "is not in THIRD-PARTY.md: run scripts/third-party.py (in the engine image, from the repository root)"


def read_json(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def direct_python() -> list:
    lines = (ROOT / "backend/requirements.txt").read_text(encoding="utf-8").splitlines()
    return [re.match(r"[A-Za-z0-9._-]+", line).group() for line in lines if line.strip() and not line.startswith("#")]


def test_every_direct_dependency_of_the_engine():
    assert len(direct_python()) > 20
    for name in direct_python():
        assert key(name) in NAMES, f"{name} {SAY}"


@pytest.mark.parametrize("part", ["desktop", "frontend"])
def test_every_direct_dependency_of_the_desktop_app_and_the_ui(part):
    names = list(read_json(f"{part}/package.json")["dependencies"]) + (["electron"] if part == "desktop" else [])
    for name in names:
        assert key(name) in NAMES, f"{name} {SAY}"


def test_licence_texts_of_the_ui_bundle():
    text = (ROOT / "frontend/public/third-party-licenses.txt").read_text(encoding="utf-8")
    for name in read_json("frontend/package.json")["dependencies"]:
        assert re.search(rf"^{re.escape(name)} \d", text, re.M), f"{name}: no licence text, run scripts/third-party.py"


def test_bundled_runtimes_voices_and_ocr_libraries():
    runtimes = re.findall(r"^    name: '([\w-]+)'", (ROOT / "desktop/build/fetch-runtimes.js").read_text(encoding="utf-8"), re.M)
    assert "uv" in runtimes and "node" in runtimes
    voices = [p.stem for p in (ROOT / "backend/app").glob("*.onnx")]
    for name in runtimes + voices:
        assert key(name) in NAMES, f"{name} (add it to scripts/third-party.json) {SAY}"
    workflow = (ROOT / ".github/workflows/native-engine-package.yml").read_text(encoding="utf-8")
    dlls = set(re.findall(r"'([\w.+-]+\.dll)'", workflow)) - {"libtesseract-5.dll", "libleptonica-6.dll"}  # rows of their own
    assert len(dlls) > 20
    for dll in dlls:
        assert dll in FILES, f"{dll} (add it to scripts/third-party.json) {SAY}"


def test_every_row_has_a_licence_and_a_link():
    assert len(ROWS) > 150
    for row in ROWS:
        assert len(row) == 5 and row[2] and row[3].startswith(("https://", "http://")), row


def test_notice_names_the_file():
    assert "THIRD-PARTY.md" in (ROOT / "NOTICE").read_text(encoding="utf-8")
