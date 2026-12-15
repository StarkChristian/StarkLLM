#!/usr/bin/env python3
"""The gate job of checks.yml must wait for every other job, so that requiring "gate" on main requires them all.

    python3 scripts/release/check_gate.py        (from the repository root; exit 1 when a job is missing)

Rules
  1. checks.yml has a job named gate with `if: always()` (it must run even when a job it needs failed)
  2. gate needs every other job of checks.yml, except the report-only jobs in REPORT_ONLY
  3. gate needs no job that does not exist
"""
import re
import sys
from pathlib import Path

WORKFLOW = Path(".github/workflows/checks.yml")
REPORT_ONLY = {"style"}


def jobs(text):
    """{job name: the lines of its block} for the top-level jobs of a workflow (two-space indented keys)."""
    out, current, inside = {}, None, False
    for line in text.splitlines():
        if re.match(r"^jobs:\s*$", line):
            inside = True
            continue
        if not inside:
            continue
        if re.match(r"^\S", line):
            break
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*(#.*)?$", line)
        if m:
            current = m.group(1)
            out[current] = []
        elif current:
            out[current].append(line)
    return out


def needs_of(block):
    text = "\n".join(block)
    m = re.search(r"^    needs:\s*\[([^\]]*)\]", text, re.M)
    if m:
        return {n.strip() for n in m.group(1).split(",") if n.strip()}
    m = re.search(r"^    needs:\s*([A-Za-z0-9_-]+)\s*$", text, re.M)
    if m:
        return {m.group(1)}
    m = re.search(r"^    needs:\s*\n((?:      - .+\n?)+)", text + "\n", re.M)
    if m:
        return {l.strip()[2:].strip() for l in m.group(1).splitlines() if l.strip()}
    return set()


def problems(text):
    all_jobs = jobs(text)
    if "gate" not in all_jobs:
        return ["checks.yml has no gate job"]
    gate = all_jobs["gate"]
    found = []
    if not any(re.match(r"^    if:\s*always\(\)\s*$", l) for l in gate):
        found.append("gate must have `if: always()`")
    needs = needs_of(gate)
    expected = set(all_jobs) - {"gate"} - REPORT_ONLY
    for name in sorted(expected - needs):
        found.append(f"gate does not need the job {name}: add it to gate's needs")
    for name in sorted(needs - set(all_jobs)):
        found.append(f"gate needs {name}, which is not a job of checks.yml")
    return found


def main():
    found = problems(WORKFLOW.read_text(encoding="utf-8"))
    for p in found:
        print(f"::error file={WORKFLOW}::{p}")
    if found:
        return 1
    print("gate: needs every job of checks.yml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
