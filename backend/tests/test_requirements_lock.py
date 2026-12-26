"""requirements.lock is what the engine builds install (pip install --require-hashes): requirements.txt with every package
it needs, each pinned and with the hashes of its files. The two must agree, or a build installs other versions than the
ones written in requirements.txt (or fails)."""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
PIN = re.compile(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?==([^\s;\\]+)")


def _name(n: str) -> str:
    return re.sub(r"[-_.]+", "-", n).lower()


def _pins(text: str) -> dict:
    pins = {}
    for line in text.splitlines():
        m = PIN.match(line.strip())
        if m:
            pins[_name(m.group(1))] = m.group(2)
    return pins


# The engine runs Python 3.11 (Windows, Mac, Docker). The lock also names versions for a newer Python
# ("; python_full_version >= '3.12'"); pip skips those entries there.
NEWER_PYTHON = re.compile(r"python_full_version >= '3\.(1[2-9]|[2-9]\d)")


def _entries(text: str) -> list:
    """(name, version, hashes) for each package of the lock that Python 3.11 installs (a pin line, then its hashes)."""
    entries = []
    for block in re.split(r"\n(?=[A-Za-z0-9])", text):
        m = PIN.match(block.strip())
        if m and not NEWER_PYTHON.search(block.split("\n", 1)[0]):
            entries.append((_name(m.group(1)), m.group(2), re.findall(r"--hash=sha256:[0-9a-f]{64}", block)))
    return entries


def test_every_package_of_requirements_txt_is_in_the_lock_at_the_same_version():
    wanted = _pins((HERE / "requirements.txt").read_text(encoding="utf-8"))
    locked = {n: v for n, v, _ in _entries((HERE / "requirements.lock").read_text(encoding="utf-8"))}
    assert len(wanted) > 20
    wrong = {n: (v, locked.get(n)) for n, v in wanted.items() if locked.get(n) != v}
    assert not wrong, f"make requirements.lock again (see requirements.txt): {wrong}"


def test_every_package_of_the_lock_is_pinned_with_hashes():
    entries = _entries((HERE / "requirements.lock").read_text(encoding="utf-8"))
    assert len(entries) > 50                      # the packages they need are in it too, not only the direct ones
    assert not [n for n, _, hashes in entries if not hashes]
    assert len({n for n, _, _ in entries}) == len(entries)


def test_the_builds_install_the_lock_with_hashes():
    root = HERE.parent
    windows = (root / ".github/workflows/native-engine-package.yml").read_text(encoding="utf-8")
    mac = (root / "packaging/macos/build-engine.sh").read_text(encoding="utf-8")
    docker = (HERE / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"--require-hashes --target \"\$env:PKG\\runtime\\Lib\\site-packages\" -r backend/requirements\.lock", windows)
    assert re.search(r"--require-hashes --target \"\$PKG/runtime/lib/python3\.11/site-packages\" -r \"\$REPO/backend/requirements\.lock\"", mac)
    assert "RUN pip install --no-cache-dir --require-hashes -r requirements.lock" in docker
