#!/usr/bin/env python3
"""One version source for the desktop release: desktop/package.json. Every other place must say the same.

    python3 scripts/release/versions.py               check; exit 1 and the places that disagree
    python3 scripts/release/versions.py --set 2.8.2   write the version into the source and every copy, then check

Places that must equal desktop/package.json "version" (the desktop app, its engine and its interface ship together):
  desktop/package-lock.json    "version" and packages[""].version
  backend/app/core/config.py   VERSION (shown by /health and the About page)
  frontend/package.json        "version"
  frontend/package-lock.json   "version" and packages[""].version

The version must be a final version (2.8.1) or a test build (2.8.1-beta.1), the rule of desktop/build/check-version.js.

README.md says the version nowhere (title, package names and links name the latest release, with `<version>` in the
file names). If a version is written next to a StarkLLM name or in the title ("StarkLLM Desktop v2.8.4",
"StarkLLM-v2.8.4-Setup.exe", "(v2.8.4)"), it must equal the source, so a stale README fails the check.

The phone apps have their own versions and store build numbers (Android versionName/versionCode in
mobile/android/app/build.gradle.kts, iOS MARKETING_VERSION/CURRENT_PROJECT_VERSION in mobile/ios/project.yml). They
are released on their own and so are not compared with the desktop version; this script only checks that each is
present and well formed (X.Y.Z and a whole build number).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "desktop/package.json"
ALLOWED = re.compile(r"^\d+\.\d+\.\d+(-beta\.\d+)?$")
CONFIG_PY = "backend/app/core/config.py"
CONFIG_RE = re.compile(r'^(\s*VERSION:\s*str\s*=\s*")([^"]*)(")', re.M)
README = "README.md"
# a version written next to the product name ("StarkLLM Desktop v2.8.4", "StarkLLM-v2.8.4-Setup.exe") or in a
# parenthesis ("(v2.8.4)"); "v<version>" and a version in the prose ("before 2.7.1") are not matched
README_VERSION_RE = re.compile(
    r"StarkLLM(?:[ -]Desktop)?[ -]v?(\d+\.\d+\.\d+(?:-beta\.\d+)?)|\(v(\d+\.\d+\.\d+(?:-beta\.\d+)?)\)")
ANDROID = "mobile/android/app/build.gradle.kts"
IOS = "mobile/ios/project.yml"
PACKAGES = (("desktop/package.json", False), ("desktop/package-lock.json", True),
            ("frontend/package.json", False), ("frontend/package-lock.json", True))


def read(root, rel):
    return (Path(root) / rel).read_text(encoding="utf-8")


def package_versions(root, rel, lock=False):
    data = json.loads(read(root, rel))
    out = {rel: data.get("version")}
    if lock:
        out[f'{rel} packages[""]'] = data.get("packages", {}).get("", {}).get("version")
    return out


def desktop_places(root):
    """{place: version} for every place that must equal the source."""
    places = {}
    places.update(package_versions(root, "desktop/package-lock.json", lock=True))
    m = CONFIG_RE.search(read(root, CONFIG_PY))
    places[f"{CONFIG_PY} VERSION"] = m.group(2) if m else None
    places.update(package_versions(root, "frontend/package.json"))
    places.update(package_versions(root, "frontend/package-lock.json", lock=True))
    return places


def mobile_versions(root):
    """[(app, version, build number, problem or None)] for the phone apps that exist."""
    found = []
    if (Path(root) / ANDROID).exists():
        text = read(root, ANDROID)
        name = re.search(r'^\s*versionName\s*=\s*"([^"]*)"', text, re.M)
        code = re.search(r"^\s*versionCode\s*=\s*(\S+)", text, re.M)
        found.append(("Android", name and name.group(1), code and code.group(1)))
    if (Path(root) / IOS).exists():
        text = read(root, IOS)
        name = re.search(r'^\s*MARKETING_VERSION:\s*"?([^"\s]*)"?', text, re.M)
        code = re.search(r'^\s*CURRENT_PROJECT_VERSION:\s*"?([^"\s]*)"?', text, re.M)
        found.append(("iOS", name and name.group(1), code and code.group(1)))
    result = []
    for app, name, code in found:
        problem = None
        if not name or not re.match(r"^\d+\.\d+\.\d+$", name):
            problem = f"{app} version {name!r} is not X.Y.Z"
        elif not code or not code.isdigit():
            problem = f"{app} build number {code!r} is not a whole number"
        result.append((app, name, code, problem))
    return result


def readme_problems(root, source):
    """The README must not name a version other than the source (it names none, but may name the current one)."""
    if not (Path(root) / README).exists():
        return []
    found = []
    for m in README_VERSION_RE.finditer(read(root, README)):
        version = m.group(1) or m.group(2)
        if version != source:
            found.append(f"{README} names {version!r} ({m.group(0)!r}), {SOURCE} says {source!r}; "
                         "say <version> or link to the latest release instead")
    return found


def problems(root):
    """(source version, [problem])."""
    source = json.loads(read(root, SOURCE)).get("version")
    found = []
    if not source or not ALLOWED.match(source):
        found.append(f"{SOURCE}: {source!r} is not a version like 2.8.1 or 2.8.1-beta.1")
    for place, version in desktop_places(root).items():
        if version != source:
            found.append(f"{place} says {version!r}, {SOURCE} says {source!r}")
    for _app, _name, _code, problem in mobile_versions(root):
        if problem:
            found.append(problem)
    found.extend(readme_problems(root, source))
    return source, found


def set_version(root, version):
    """Write version into the source and every copy, touching nothing else in those files."""
    if not ALLOWED.match(version):
        raise SystemExit(f"{version!r} is not a version like 2.8.1 or 2.8.1-beta.1")
    root = Path(root)
    for rel, lock in PACKAGES:
        text = read(root, rel)
        # the top-level "version" (two-space indent) and, in a lock file, the one of packages[""]
        text = re.sub(r'^(  "version": ")[^"]*(")', rf"\g<1>{version}\g<2>", text, count=1, flags=re.M)
        if lock:
            text = re.sub(r'(\n    "": \{\n(?:      [^\n]*\n)*?      "version": ")[^"]*(")',
                          rf"\g<1>{version}\g<2>", text, count=1)
        (root / rel).write_text(text, encoding="utf-8", newline="\n")
    text = read(root, CONFIG_PY)
    (root / CONFIG_PY).write_text(CONFIG_RE.sub(rf"\g<1>{version}\g<3>", text, count=1),
                                  encoding="utf-8", newline="\n")


def main(argv):
    if len(argv) == 2 and argv[0] == "--set":
        set_version(ROOT, argv[1])
    elif argv:
        print(__doc__)
        return 2
    source, found = problems(ROOT)
    for p in found:
        print(f"::error::{p}")
    if found:
        print("Fix: python3 scripts/release/versions.py --set X.Y.Z (RELEASE_CHECKLIST.md)")
        return 1
    print(f"desktop version {source} everywhere")
    for app, name, code, _ in mobile_versions(ROOT):
        print(f"{app} app {name} (build {code}), released on its own")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
