#!/usr/bin/env python3
"""Rules every pull request must meet before it can merge (run by the gate job of checks.yml).

    python3 scripts/release/pr_rules.py --pr 123     (from the repository root, with GH_TOKEN and REPO set;
                                                      exit 1 when a rule is broken)

Rules
  1. Messages: no commit message of the pull request, and neither its title nor its description, contains a
     co-author trailer, a "generated with" credit line, or a marker that skips CI (FORBIDDEN, any case).
  2. Second review: a pull request that changes a path listed in second-review-paths.txt carries the label
     second-review-ok. The label is added after a second review; the gate is run again when labels change
     (pr-rules-refresh.yml).

Everything is read from the GitHub API when the gate runs, so a re-run sees the current labels, title and text.
"""
import argparse
import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATHS_FILE = HERE / "second-review-paths.txt"
LABEL = "second-review-ok"
# written in pieces so that this file's own history never trips the rule
FORBIDDEN = ("co-authored" + "-by", "generated " + "with", "[skip" + " ci]", "[ci" + " skip]", "[no" + " ci]",
             "[skip" + " actions]", "[actions" + " skip]", "skip-checks" + ": true")
MAX_FILES = 3000    # the pull request files API lists at most this many
MAX_COMMITS = 250   # the pull request commits API lists at most this many


def load_patterns(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def sensitive(files, patterns):
    """The changed files that need a second review."""
    return [f for f in files if any(fnmatch.fnmatchcase(f, p) for p in patterns)]


def message_problems(where, text):
    low = (text or "").lower()
    return [f"{where} contains \"{word}\"" for word in FORBIDDEN if word in low]


def problems(commits, title, body, files, labels, patterns):
    """commits: [(sha, message)]; files: changed paths, or None when the list is incomplete. Returns broken rules."""
    out = message_problems("the title", title) + message_problems("the description", body)
    if len(commits) >= MAX_COMMITS:
        out.append(f"more than {MAX_COMMITS - 1} commits: the messages cannot all be checked; split the pull request")
    for sha, message in commits:
        out += message_problems(f"commit {sha[:9]}", message)
    if LABEL not in labels:
        if files is None:
            out.append(f"too many changed files to check for a second review: the label {LABEL} is needed")
        else:
            hits = sensitive(files, patterns)
            if hits:
                shown = ", ".join(hits[:10]) + (f" and {len(hits) - 10} more" if len(hits) > 10 else "")
                out.append(f"changes paths that need a second review ({shown}): the label {LABEL} is needed")
    return out


def gh(path):
    """All pages of a GitHub API list (or one object), as Python data."""
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", path], check=True, capture_output=True, text=True)
    pages = json.loads(out.stdout)
    if pages and isinstance(pages[0], list):
        return [item for page in pages for item in page]
    return pages[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pr", required=True)
    args = ap.parse_args()
    repo = os.environ["REPO"]
    pr = gh(f"repos/{repo}/pulls/{args.pr}")
    commits = [(c["sha"], c["commit"]["message"]) for c in gh(f"repos/{repo}/pulls/{args.pr}/commits?per_page=100")]
    files = [f["filename"] for f in gh(f"repos/{repo}/pulls/{args.pr}/files?per_page=100")]
    labels = {label["name"] for label in pr.get("labels", [])}
    found = problems(commits, pr.get("title"), pr.get("body"), None if len(files) >= MAX_FILES else files, labels,
                     load_patterns(PATHS_FILE.read_text(encoding="utf-8")))
    for line in found:
        print(f"::error::{line}")
    if found:
        return 1
    print(f"pull request rules met ({len(commits)} commits, {len(files)} files, labels: {sorted(labels) or 'none'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
