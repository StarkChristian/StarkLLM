#!/usr/bin/env python3
"""The release issue template (.github/ISSUE_TEMPLATE/release.md) is made from RELEASE_CHECKLIST.md, never by hand.

    python3 scripts/release/release_issue.py            check; exit 1 when the template is not the one the checklist makes
    python3 scripts/release/release_issue.py --write    write the template from the checklist

Every "## " section of the checklist that has checkboxes becomes a section of the template with the same boxes (and
their indented sub-points). A last section "Tag" says that the tag is made only after every box above is ticked.
So a release is opened as an issue ("New issue" -> "Release"), the boxes are ticked one by one, and the tag comes last.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKLIST = "RELEASE_CHECKLIST.md"
TEMPLATE = ".github/ISSUE_TEMPLATE/release.md"

HEAD = """---
name: Release
about: One issue per desktop release X.Y.Z; tick every box before the tag is made
title: "Release X.Y.Z"
---

<!-- Made from RELEASE_CHECKLIST.md by scripts/release/release_issue.py; change the checklist, then run
     python3 scripts/release/release_issue.py --write. The CI check (architecture job) fails when the two differ. -->

Version: **X.Y.Z**
Release pull request: #
Owner's OK to publish: (link to the comment)

An item may be skipped only with the owner's explicit OK, written into the release pull request and linked here.
"""

TAG = """
## Tag

- [ ] Every box above is ticked, or its skip has the owner's OK linked here.
- [ ] Only now: the tag `vX.Y.Z` on the merge commit of the release pull request.
"""


def render(checklist):
    """The template text for the checklist text."""
    out, section, items, in_item = [HEAD], None, [], False

    def flush():
        if section and items:
            out.append(f"\n## {section}\n\n" + "\n".join(items) + "\n")

    for line in checklist.splitlines():
        if line.startswith("## "):
            flush()
            section, items, in_item = line[3:].strip(), [], False
        elif line.startswith("- [ ] "):
            items.append(line.rstrip())
            in_item = True
        elif in_item and line.startswith("  ") and line.strip():
            items.append(line.rstrip())
        else:
            in_item = False
    flush()
    out.append(TAG)
    return "".join(out)


def main(argv):
    want = render((ROOT / CHECKLIST).read_text(encoding="utf-8"))
    path = ROOT / TEMPLATE
    if argv == ["--write"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(want, encoding="utf-8", newline="\n")
        print(f"wrote {TEMPLATE}")
        return 0
    if argv:
        print(__doc__)
        return 2
    have = path.read_text(encoding="utf-8") if path.exists() else ""
    if have.replace("\r\n", "\n") != want:
        print(f"::error file={TEMPLATE}::{TEMPLATE} does not match {CHECKLIST}; run "
              "python3 scripts/release/release_issue.py --write")
        return 1
    print(f"{TEMPLATE} matches {CHECKLIST}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
