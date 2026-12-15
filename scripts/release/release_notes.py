#!/usr/bin/env python3
"""RELEASE_NOTES.md has a section for every published version, and the GitHub release text comes from it.

    python3 scripts/release/release_notes.py                 check against the tags of this clone (git tag)
    python3 scripts/release/release_notes.py --remote        check against the tags on origin (git ls-remote; CI)
    python3 scripts/release/release_notes.py body 2.8.1      print the GitHub release text of 2.8.1
    python3 scripts/release/release_notes.py title 2.8.1     print the GitHub release title of 2.8.1

A section starts with a line "## Version X.Y.Z — what it brings" (newest first) and ends at the next "## " line.

Rules of the check
  1. the version in desktop/package.json has a section (a test build X.Y.Z-beta.N does not need one yet)
  2. every version tag vX.Y.Z has a section, except the tags in NOT_PUBLISHED (tags without a public release)
  3. no version has two sections, and no section is empty
  4. the sections are ordered newest first

Background: the notes of 2.7.1 to 2.8.0 were missing for ten days (roadmap Q1, issue #555).
To publish: gh release create vX.Y.Z --title "$(... title X.Y.Z)" --notes "$(... body X.Y.Z)", or --notes-file.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTES = "RELEASE_NOTES.md"
HEADING = re.compile(r"^## Version (\d+\.\d+\.\d+)\s*(?:[—–-]\s*(.*?))?\s*$")
FINAL = re.compile(r"^\d+\.\d+\.\d+$")
TEST_BUILD = re.compile(r"^\d+\.\d+\.\d+-beta\.\d+$")

# Tags that never became a public release, so they need no section of their own.
NOT_PUBLISHED = {
    "1.0.0-beta": "the research beta, described under 'Before 2.0'",
    "2.1.0": "tagged, never published (2.1.2 was the release)",
    "2.1.1": "tagged, never published (2.1.2 was the release)",
    "2.2.0": "tagged, never published (2.2.1 was the release)",
}

FOOTER = ("\n\n---\n\nNotes of every version: "
          "[RELEASE_NOTES.md](https://github.com/StarkChristian/StarkLLM/blob/main/RELEASE_NOTES.md).")


def sections(text):
    """[(version, title, body)] in file order. body is the text between the heading and the next '## ' line."""
    out, current = [], None
    for line in text.splitlines():
        if line.startswith("## "):
            if current:
                out.append(current)
            m = HEADING.match(line)
            current = [m.group(1), (m.group(2) or "").strip(), []] if m else None
        elif current:
            current[2].append(line)
    if current:
        out.append(current)
    return [(v, t, "\n".join(b).strip()) for v, t, b in out]


def version_key(v):
    return tuple(int(x) for x in v.split("."))


def problems(text, current, tags):
    """[problem] for the notes text, the desktop version and the version tags (without the leading v)."""
    found = []
    secs = sections(text)
    have = [v for v, _, _ in secs]
    for v in sorted({v for v in have if have.count(v) > 1}):
        found.append(f"{NOTES}: version {v} has more than one section")
    for v, _, body in secs:
        if not body:
            found.append(f"{NOTES}: the section of {v} is empty")
    for a, b in zip(have, have[1:]):
        if version_key(a) <= version_key(b):
            found.append(f"{NOTES}: {a} comes before {b}; newest first")
    if FINAL.match(current or "") and current not in have:
        found.append(f"{NOTES}: no section '## Version {current} — ...' for the version in desktop/package.json")
    for tag in sorted(set(tags), key=lambda t: [int(x) if x.isdigit() else x for x in re.split(r"[.-]", t)]):
        if tag in NOT_PUBLISHED or TEST_BUILD.match(tag) or tag in have:
            continue
        found.append(f"{NOTES}: no section for the tag v{tag}")
    return found


def local_tags(root):
    out = subprocess.run(["git", "tag", "-l", "v*"], cwd=root, capture_output=True, text=True, check=True).stdout
    return [t[1:] for t in out.split()]


def remote_tags(root):
    out = subprocess.run(["git", "ls-remote", "--tags", "--refs", "origin", "refs/tags/v*"], cwd=root,
                         capture_output=True, text=True, check=True).stdout
    return [line.split("refs/tags/v", 1)[1] for line in out.splitlines() if "refs/tags/v" in line]


def section_of(text, version):
    for v, title, body in sections(text):
        if v == version:
            return title, body
    raise SystemExit(f"{NOTES} has no section for {version}")


def release_title(text, version):
    """The title of the GitHub release, as the earlier releases had it: 'StarkLLM X.Y.Z — what it brings'."""
    title, _ = section_of(text, version)
    return f"StarkLLM {version}" + (f" — {title}" if title else "")


def release_body(text, version):
    """The text of the GitHub release: the section with its heading, and a link to all notes."""
    title, body = section_of(text, version)
    heading = f"## Version {version}" + (f" — {title}" if title else "")
    return f"{heading}\n\n{body}{FOOTER}"


def main(argv):
    text = (ROOT / NOTES).read_text(encoding="utf-8")
    if len(argv) == 2 and argv[0] in ("body", "title"):
        version = argv[1].lstrip("v")
        print(release_title(text, version) if argv[0] == "title" else release_body(text, version))
        return 0
    if argv not in ([], ["--remote"]):
        print(__doc__)
        return 2
    current = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8")).get("version")
    tags = remote_tags(ROOT) if argv == ["--remote"] else local_tags(ROOT)
    found = problems(text, current, tags)
    for p in found:
        print(f"::error file={NOTES}::{p}")
    if found:
        return 1
    print(f"{NOTES}: a section for {current} and for each of {len(tags)} version tags (or a reason why not)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
