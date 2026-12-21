#!/usr/bin/env python3
"""Splits the backend tests into parts that run side by side in backend-tests.yml, so no part comes near the time limit.

    python3 scripts/ci/backend_test_parts.py list 2 4       the test files of part 2 of 4, one per line
    python3 scripts/ci/backend_test_parts.py check 4 ids    every test file is in exactly one of the 4 parts, the
                                                            workflow runs parts 1..4, and every test pytest found
                                                            (ids = output of `pytest --collect-only -q`) is in a part
    python3 scripts/ci/backend_test_parts.py seconds a.xml  seconds per test file from pytest's --junitxml reports,
                                                            as the JSON that backend-test-seconds.json holds

A part is a list of whole test files; the order inside a part is the alphabetical order the single run had. The split
is the same on every machine for the same commit: the files are weighed (measured seconds from
backend-test-seconds.json; a file without a measurement counts as the middle one of the measured files, and with no
measurements at all as its number of tests), the heaviest file goes first, always into the lightest part.
"""
import json
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
SECONDS = Path(__file__).resolve().with_name("backend-test-seconds.json")
WORKFLOW = ROOT / ".github" / "workflows" / "backend-tests.yml"
# what backend-tests.yml always left out: a script that needs a running app, not a test file
NOT_TESTS = {"tests/run_rigorous_e2e.py"}


def test_files(backend=BACKEND):
    """The files pytest collects from backend/tests (its default names), relative to backend/, sorted."""
    found = set()
    for pattern in ("test_*.py", "*_test.py"):
        found.update(p.relative_to(backend).as_posix() for p in (backend / "tests").rglob(pattern))
    return sorted(found - NOT_TESTS)


def weights(files, seconds=None, backend=BACKEND):
    if seconds is None:
        seconds = json.loads(SECONDS.read_text(encoding="utf-8")) if SECONDS.exists() else {}
    known = [seconds[f] for f in files if f in seconds]
    if known:
        middle = statistics.median(known)
        return {f: max(float(seconds.get(f, middle)), 0.1) for f in files}
    count = lambda f: len(re.findall(r"^\s*(?:async\s+)?def test_", (backend / f).read_text(encoding="utf-8"), re.M))
    return {f: float(max(count(f), 1)) for f in files}


def split(files, weight, parts):
    """parts lists of files; every file in exactly one; heaviest first into the lightest part (lowest number wins)."""
    out, load = [[] for _ in range(parts)], [0.0] * parts
    for f in sorted(files, key=lambda f: (-weight[f], f)):
        i = min(range(parts), key=lambda i: (load[i], i))
        out[i].append(f)
        load[i] += weight[f]
    return [sorted(p) for p in out]


def workflow_problems(parts, text=None):
    """The matrix of backend-tests.yml must run exactly the parts 1..parts, with the same total everywhere."""
    text = WORKFLOW.read_text(encoding="utf-8") if text is None else text
    found = []
    m = re.search(r"^\s+part:\s*\[([0-9,\s]+)\]", text, re.M)
    listed = [int(n) for n in m.group(1).split(",")] if m else []
    if listed != list(range(1, parts + 1)):
        found.append(f"backend-tests.yml runs the parts {listed}, expected 1..{parts}")
    m = re.search(r"^\s+PARTS:\s*(\d+)\s*$", text, re.M)
    if not m or int(m.group(1)) != parts:
        found.append(f"backend-tests.yml must set PARTS: {parts}")
    return found


def collected_files(ids_text):
    """The file part of every test id in the output of `pytest --collect-only -q`."""
    return {line.split("::", 1)[0].strip().replace("\\", "/") for line in ids_text.splitlines() if "::" in line}


def same_file(a, b):
    return a == b or a.endswith("/" + b) or b.endswith("/" + a)


def check_problems(parts, ids_text=None, files=None, weight=None, workflow_text=None):
    files = test_files() if files is None else files
    found = workflow_problems(parts, workflow_text)
    lists = split(files, weights(files) if weight is None else weight, parts)
    seen = [f for p in lists for f in p]
    if sorted(seen) != sorted(files) or len(seen) != len(set(seen)):
        found.append("the parts together are not exactly the test files, each once")
    if ids_text is not None:
        got = collected_files(ids_text)
        if not got:
            found.append("pytest listed no tests")
        for g in sorted(got):
            if not any(same_file(g, f) for f in seen):
                found.append(f"pytest found tests in {g}, which is in no part")
    return found


def seconds_per_file(reports, files=None):
    """{test file: seconds} from junit reports; the time of a test is its setup, call and teardown."""
    files = test_files() if files is None else files
    by_stem = {Path(f).stem: f for f in files}
    out = {}
    for report in reports:
        for case in ET.parse(report).iter("testcase"):
            f = next((by_stem[p] for p in case.get("classname", "").split(".") if p in by_stem), None)
            if f:
                out[f] = out.get(f, 0.0) + float(case.get("time") or 0)
    return {f: round(s, 1) for f, s in sorted(out.items())}


def main(argv):
    if len(argv) == 3 and argv[0] == "list":
        part, parts = int(argv[1]), int(argv[2])
        if not 1 <= part <= parts:
            sys.exit(f"part {part} of {parts} does not exist")
        files = test_files()
        print("\n".join(split(files, weights(files), parts)[part - 1]))
        return 0
    if len(argv) in (2, 3) and argv[0] == "check":
        parts = int(argv[1])
        ids = Path(argv[2]).read_text(encoding="utf-8") if len(argv) == 3 else None
        found = check_problems(parts, ids)
        for p in found:
            print(p)
        if not found:
            files = test_files()
            w = weights(files)
            sizes = ", ".join(f"{len(p)} files ({sum(w[f] for f in p):.0f})" for p in split(files, w, parts))
            tests = f", {sum(1 for l in ids.splitlines() if '::' in l)} tests found by pytest" if ids else ""
            print(f"{len(files)} test files, each in exactly one of {parts} parts: {sizes}{tests}")
        return 1 if found else 0
    if len(argv) >= 2 and argv[0] == "seconds":
        print(json.dumps(seconds_per_file(argv[1:]), indent=0))
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
