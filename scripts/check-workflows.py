#!/usr/bin/env python3
"""Rules for the GitHub workflows that keep CI light (run by the architecture job of checks.yml).

    python3 scripts/check-workflows.py              check .github/workflows, print what breaks a rule, exit 1 if any
    python3 scripts/check-workflows.py --self-test  the rules on small made-up workflows

Rules:
  cancel   A workflow that starts on pull requests stops its older run when the same pull request gets a newer push:
           a top-level `concurrency:` with `cancel-in-progress:` that is true or depends on the pull request event.
           Workflows that other workflows call (`workflow_call:`) are left out: a concurrency group there would be
           shared with the caller's runs, release runs included. So is the release workflow itself (NEVER_CANCEL):
           a release run is never stopped; it starts on pull requests only to check its own files.

Only the few keys the rules need are read, with plain text matching (no YAML library on every machine).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
NEVER_CANCEL = {"desktop-release.yml"}


def top_block(text, key):
    """The lines under a top-level key (column 0) up to the next top-level key, or None when the key is missing."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(rf"^['\"]?{re.escape(key)}['\"]?:", line):
            block = [line]
            for nxt in lines[i + 1:]:
                if nxt and not nxt[0].isspace() and not nxt.startswith("#"):
                    break
                block.append(nxt)
            return block
    return None


def triggers(text):
    """The event names under `on:` (two spaces in), e.g. {'pull_request', 'workflow_call'}."""
    block = top_block(text, "on") or []
    return {m.group(1) for line in block[1:] if (m := re.match(r"^  ([a-z_]+):", line))}


def cancels_on_pull_requests(text):
    block = top_block(text, "concurrency")
    if not block:
        return False
    for line in block:
        m = re.search(r"cancel-in-progress:\s*(.+?)\s*(#.*)?$", line)
        if m:
            value = m.group(1).strip("'\"")
            return value == "true" or "pull_request" in value
    return False


def problems(files):
    """files: {name: text}. Returns the broken rules as lines of text."""
    out = []
    for name, text in sorted(files.items()):
        on = triggers(text)
        if name in NEVER_CANCEL or "workflow_call" in on:
            continue
        if "pull_request" in on and not cancels_on_pull_requests(text):
            out.append(f"{name}: starts on pull requests but does not stop its older run on a newer push "
                       "(add concurrency with cancel-in-progress for pull requests)")
    return out


def self_test():
    ok = """name: a
on:
  pull_request:
    paths: ['x/**']
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
jobs: {}
"""
    plain_true = "on:\n  pull_request:\nconcurrency:\n  group: g-${{ github.ref }}\n  cancel-in-progress: true\njobs: {}\n"
    missing = "on:\n  workflow_dispatch:\n  pull_request:\n    paths:\n      - a.js\npermissions:\n  contents: read\n"
    never = "on:\n  pull_request:\nconcurrency:\n  group: g\n  cancel-in-progress: false\n"
    called = "on:\n  pull_request:\n  workflow_call:   # called by e2e\njobs: {}\n"
    no_pr = "on:\n  workflow_dispatch:\n  release:\n    types: [published]\n"
    assert triggers(missing) == {"workflow_dispatch", "pull_request"}, triggers(missing)
    assert problems({"ok.yml": ok, "t.yml": plain_true, "called.yml": called, "rel.yml": no_pr}) == []
    assert problems({"desktop-release.yml": never}) == []
    found = problems({"missing.yml": missing, "never.yml": never})
    assert [f.split(":")[0] for f in found] == ["missing.yml", "never.yml"], found
    print("self-test passed")


def main():
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return 0
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(WORKFLOWS.glob("*.yml"))}
    found = problems(files)
    for line in found:
        print(line)
    if found:
        return 1
    print(f"{len(files)} workflows follow the rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
