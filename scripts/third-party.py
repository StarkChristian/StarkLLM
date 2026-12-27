"""Writes THIRD-PARTY.md (every third-party component StarkLLM ships, with licence and link) and
frontend/public/third-party-licenses.txt (the licence texts of the JavaScript in the web UI's bundle).

Run it inside the engine image, from the repository root, after a dependency changed:

    docker run --rm -v "$PWD:/repo" -w /repo <engine image> python scripts/third-party.py

Engine: the packages requirements.txt brings in, read from their own metadata (Windows, macOS and Linux together; the
few that Linux does not have are read from PyPI). Desktop app and web UI: package-lock.json. Everything that is no
Python or npm package is in scripts/third-party.json. backend/tests/test_third_party.py checks that nothing a manifest
names is missing from the file.
"""
import base64
import hashlib
import importlib.metadata as md
import io
import json
import re
import tarfile
import urllib.request
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
EXTRA = json.loads((ROOT / "scripts" / "third-party.json").read_text(encoding="utf-8"))
PLATFORMS = [
    {"sys_platform": "linux", "platform_system": "Linux", "os_name": "posix", "platform_machine": "x86_64"},
    {"sys_platform": "win32", "platform_system": "Windows", "os_name": "nt", "platform_machine": "AMD64"},
    {"sys_platform": "darwin", "platform_system": "Darwin", "os_name": "posix", "platform_machine": "arm64"},
]


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


class Meta:
    """Name, version, requirements and licence of one Python package: installed here, else from PyPI."""

    def __init__(self, name: str):
        try:
            m = md.distribution(name).metadata
            self.name, self.version = m["Name"], m["Version"]
            self.requires = m.get_all("Requires-Dist") or []
            self.expression, self.licence = m.get("License-Expression"), m.get("License")
            self.classifiers = m.get_all("Classifier") or []
            self.urls = dict(u.split(",", 1) for u in (m.get_all("Project-URL") or []) if "," in u)
            self.home = m.get("Home-page")
        except md.PackageNotFoundError:
            i = json.loads(get(f"https://pypi.org/pypi/{name}/json"))["info"]
            self.name, self.version, self.requires = i["name"], i["version"], i["requires_dist"] or []
            self.expression, self.licence = i.get("license_expression"), i.get("license")
            self.classifiers, self.urls, self.home = i["classifiers"], i["project_urls"] or {}, i.get("home_page")

    def licence_text(self) -> str:
        # fixed: the metadata names no licence in a usable form, it was read in the project's licence file
        fixed = EXTRA["python_licences"].get(canonicalize_name(self.name))
        if fixed:
            return fixed
        classifiers = [c.split("::")[-1].strip() for c in self.classifiers if c.startswith("License ::")]
        classifiers = [c for c in classifiers if c != "OSI Approved"]
        short = (self.licence or "").strip()
        text = self.expression or (short if "\n" not in short and len(short) < 80 else "") or " / ".join(classifiers)
        if not text:
            raise SystemExit(f"{self.name}: no licence in its metadata; read its licence file and add it to scripts/third-party.json")
        return text

    def link(self) -> str:
        urls = {k.strip().lower(): v.strip() for k, v in self.urls.items()}
        for key in ("source", "source code", "repository", "github", "homepage", "home", "code"):
            if urls.get(key, "").startswith("http"):
                return urls[key]
        return self.home if (self.home or "").startswith("http") else f"https://pypi.org/project/{self.name}/"


def engine() -> list:
    lines = (ROOT / "backend/requirements.txt").read_text(encoding="utf-8").splitlines()
    direct = [Requirement(line) for line in lines if line.strip() and not line.startswith("#")]
    found, seen = {}, set()
    todo = [(canonicalize_name(r.name), frozenset(r.extras)) for r in direct]
    while todo:
        name, extras = todo.pop()
        if (name, extras) in seen:
            continue
        seen.add((name, extras))
        if name not in found:
            found[name] = Meta(name)
        for text in found[name].requires:
            req = Requirement(text)
            envs = [{**default_environment(), **p, "extra": e} for p in PLATFORMS for e in (extras or {""})]
            if req.marker is None or any(req.marker.evaluate(env) for env in envs):
                todo.append((canonicalize_name(req.name), frozenset(req.extras)))
    names = {canonicalize_name(r.name) for r in direct}
    return [(m.name, m.version, m.licence_text(), m.link(), "yes" if n in names else "") for n, m in sorted(found.items())]


def npm(part: str, extra=()) -> list:
    """The packages of a package-lock.json that reach the user: its dependencies and theirs (and `extra` from the
    development dependencies, such as Electron), as (name, lock entry, direct)."""
    lock = json.loads((ROOT / part / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    direct = {**lock[""].get("dependencies", {}), **{e: "" for e in extra}}
    found, todo = {}, [("", n) for n in direct]
    while todo:
        base, name = todo.pop()
        # Node's lookup: the folder of the package that asks, then its parents
        path = f"{base}/node_modules/{name}" if base else f"node_modules/{name}"
        while path not in lock and base:
            base = base.rpartition("/node_modules/")[0]
            path = f"{base}/node_modules/{name}" if base else f"node_modules/{name}"
        if path not in lock or path in found:
            continue
        found[path] = (name, lock[path], name in direct and path == f"node_modules/{name}")
        if name not in extra:  # Electron's own npm dependencies only fetch it; they are not in the app
            todo += [(path, n) for n in lock[path].get("dependencies", {})]
    return [found[p] for p in sorted(found)]


def npm_rows(entries) -> list:
    rows = []
    for name, entry, direct in entries:
        if not entry.get("license"):
            raise SystemExit(f"{name}: no licence in package-lock.json")
        rows.append((name, entry["version"], entry["license"], f"https://www.npmjs.com/package/{name}", "yes" if direct else ""))
    return rows


def ui_licence_texts(entries) -> str:
    parts = ["Licence texts of the third-party JavaScript in StarkLLM's web UI (written by scripts/third-party.py).\n"
             "Every other component: THIRD-PARTY.md in the source code, https://github.com/StarkChristian/StarkLLM\n"]
    for name, entry, _ in entries:
        data = get(entry["resolved"])
        algorithm, digest = entry["integrity"].split("-", 1)
        if hashlib.new(algorithm, data).digest() != base64.b64decode(digest):
            raise SystemExit(f"{name}: the package is not the one in package-lock.json")
        texts = []
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for member in tar.getmembers():
                if member.isfile() and re.fullmatch(r"[^/]+/(licen[cs]e|copying|notice)[^/]*", member.name, re.I):
                    texts.append(tar.extractfile(member).read().decode("utf-8").replace("\r\n", "\n").strip())
        if not texts:
            raise SystemExit(f"{name}: no licence file in the package")
        line = "=" * 78
        parts.append("\n".join([line, f"{name} {entry['version']} ({entry['license']})", line, "", *texts, ""]))
    return "\n".join(parts)


def table(rows, last: str) -> str:
    lines = [f"| Component | Version | Licence | Link | {last} |", "| --- | --- | --- | --- | --- |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in row) + " |")
    return "\n".join(lines)


def main() -> None:
    ui = npm("frontend")
    out = [
        "# Third-party components",
        "",
        "Every third-party component that StarkLLM's engine, desktop app and web UI ship, with its licence and where it",
        "comes from. Written by `scripts/third-party.py` from the components' own metadata and `scripts/third-party.json`;",
        "do not edit it by hand. StarkLLM itself is licensed under the Apache License 2.0 (`LICENSE`).",
        "",
        "Versions of packages that another package brings in are the ones at the time of writing; a release's exact list",
        "is its SBOM (`sbom-*.cdx.json`). Licence texts: the `*.dist-info` folders of the engine, the `LICENSE*` files of",
        "the other parts, and `third-party-licenses.txt` for the web UI. Source code of the GPL and LGPL parts, with a written",
        "offer: `NOTICE` and `docs/source-offer.md`.",
    ]
    groups = {}
    for c in EXTRA["components"]:
        groups.setdefault(c["part"], []).append((c["name"], c.get("version", ""), c["licence"], c["link"], c.get("where", "")))
    out += ["", "## Engine: Python packages", "", table(engine(), "Direct")]
    out += ["", "## Desktop app: npm packages", "", table(npm_rows(npm("desktop", extra=("electron",))), "Direct")]
    out += ["", "## Web UI: npm packages", "", table(npm_rows(ui), "Direct")]
    for part, rows in groups.items():
        out += ["", f"## {part}", "", table(rows, "Where")]
    (ROOT / "THIRD-PARTY.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    (ROOT / "frontend/public/third-party-licenses.txt").write_text(ui_licence_texts(ui), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
