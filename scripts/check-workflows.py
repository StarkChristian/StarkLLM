#!/usr/bin/env python3
"""Rules for the GitHub workflows that keep CI light (run by the architecture job of checks.yml).

    python3 scripts/check-workflows.py              check .github/workflows, print what breaks a rule, exit 1 if any
    python3 scripts/check-workflows.py --self-test  the rules on small made-up workflows

Rules:
  cancel   A workflow that starts on pull requests stops its older run when the same pull request gets a newer push,
           and never stops a run on main: a top-level `concurrency:` with
           `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` (a plain `true` would also cancel the run
           of an earlier merge to main, a scheduled run or a run started by hand).
           Workflows that other workflows call (`workflow_call:`) are left out: a concurrency group there would be
           shared with the caller's runs, release runs included. So is the release workflow itself (NEVER_CANCEL):
           a release run is never stopped; it starts on pull requests only to check its own files.
  once     A workflow that another pull request workflow calls (`uses: ./.github/workflows/x.yml`) does not also
           start on its own for the same pull request: its own `pull_request` paths share no path with the
           caller's, so the same package is not built twice on the same push.
  drafts   The heavy Windows and macOS workflows (HEAVY) do not run for draft pull requests: every job without
           `needs:` has the draft condition, and `ready_for_review` is among the pull request types, so marking a
           draft as ready starts them. Checks (and with it the required gate) runs for drafts as before.
  push     A `push:` trigger names its branches one by one (main, or one named branch); no pattern such as 'ci/**'.
           Work branches are checked by their pull request; a pattern would run the same workflows a second time
           for every push to a matching branch.
  download The package workflows (PACKAGES) fetch files with .github/scripts/download.ps1, which tries again when the
           server or the network fails; a plain `Invoke-WebRequest ... -OutFile` fails the whole build on one 503.
  main     The Mac app workflow (ON_MAIN) also runs for main itself, on a schedule or on pushes to main: a merge that
           combines branches never had a pull request of its own.
  results  The signing dry runs (DRY_RUNS) upload only results: every `path:` of an upload-artifact step is a folder
           named `...-results`. The test-signed installer and the test certificate never leave the runner.

Only the few keys the rules need are read, with plain text matching (no YAML library on every machine).
"""
import fnmatch
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
NEVER_CANCEL = {"desktop-release.yml"}
HEAVY = {"desktop-windows.yml", "native-desktop-e2e.yml", "native-engine.yml", "windows-trust.yml", "desktop-mac.yml",
         "mac-suites.yml"}
CANCEL_PR = "${{github.event_name=='pull_request'}}"
DRAFT_IF = "github.event_name != 'pull_request' || !github.event.pull_request.draft"
PACKAGES = {"native-engine-package.yml"}
ON_MAIN = {"desktop-mac.yml"}
DRY_RUNS = {"signing-dry-run.yml", "signing-dry-run-mac.yml"}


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


def pr_paths(text):
    """The `paths:` of the pull_request trigger: a list, or None when every pull request starts the workflow."""
    block = top_block(text, "on") or []
    inside, paths, listing = False, None, False
    for line in block[1:]:
        if re.match(r"^  [a-z_]+:", line):
            inside = line.startswith("  pull_request:")
            continue
        if not inside:
            continue
        m = re.match(r"^    paths:\s*(\[.*\])?\s*(#.*)?$", line)
        if m:
            paths, listing = [], not m.group(1)
            if m.group(1):
                paths = [x.strip().strip("'\"") for x in m.group(1)[1:-1].split(",") if x.strip()]
            continue
        item = re.match(r"^      - ['\"]?([^'\"#]+?)['\"]?\s*(#.*)?$", line)
        if listing and item:
            paths.append(item.group(1))
        elif re.match(r"^    \S", line):
            listing = False
    return paths


def called(text):
    return set(re.findall(r"uses:\s*\./\.github/workflows/([\w.-]+\.yml)", text))


def shared_paths(mine, theirs):
    """Paths of `mine` that a pull request matching `theirs` can also touch (None means every path)."""
    if mine is None or theirs is None:
        return ["(every path)"]
    return [p for p in mine if any(p == q or fnmatch.fnmatchcase(p, q) for q in theirs)]


def jobs_without_needs(text):
    """{job: its `if:` value or ''} for the jobs (two spaces in, under `jobs:`) that have no `needs:`."""
    block = top_block(text, "jobs") or []
    jobs, current = {}, None
    for line in block[1:]:
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*(#.*)?$", line)
        if m:
            current = m.group(1)
            jobs[current] = {"needs": False, "if": ""}
            continue
        k = re.match(r"^    (needs|if):\s*(.*?)\s*(#.*)?$", line)
        if current and k:
            jobs[current][k.group(1)] = True if k.group(1) == "needs" else k.group(2)
    return {j: v["if"] for j, v in jobs.items() if not v["needs"]}


def skips_drafts(text):
    """None when the workflow runs only for ready pull requests, else what is missing."""
    block = top_block(text, "on") or []
    pr = "\n".join(block)
    m = re.search(r"^  pull_request:\n((?:    .*\n?)*)", pr + "\n", re.M)
    types = re.search(r"types:\s*\[([^\]]*)\]", m.group(1)) if m else None
    if not types or "ready_for_review" not in types.group(1):
        return "ready_for_review is not among the pull request types"
    bad = sorted(j for j, cond in jobs_without_needs(text).items() if cond != DRAFT_IF)
    return f"jobs without the draft condition: {', '.join(bad)}" if bad else None


def push_patterns(text):
    """The branch names with a pattern character under `on: push: branches:` (flow or block list)."""
    return [n for n in push_branches(text) if any(c in n for c in "*?[!")]


def push_branches(text):
    """The branch names under `on: push: branches:` (flow or block list)."""
    block = "\n".join(top_block(text, "on") or []) + "\n"
    m = re.search(r"^  push:\n((?:    .*\n|      .*\n)*)", block, re.M)
    if not m:
        return []
    body = m.group(1)
    names = []
    flow = re.search(r"^    branches:\s*\[([^\]]*)\]", body, re.M)
    if flow:
        names = [n.strip().strip("'\"") for n in flow.group(1).split(",") if n.strip()]
    else:
        lst = re.search(r"^    branches:\s*\n((?:      - .*\n)*)", body, re.M)
        if lst:
            names = [re.sub(r"\s*#.*$", "", l.split("- ", 1)[1]).strip().strip("'\"") for l in lst.group(1).splitlines()]
    return names


def cancels_on_pull_requests(text):
    block = top_block(text, "concurrency")
    if not block:
        return False
    for line in block:
        m = re.search(r"cancel-in-progress:\s*(.+?)\s*(#.*)?$", line)
        if m:
            return re.sub(r"\s+", "", m.group(1).strip("'\"")) == CANCEL_PR
    return False


def uploads(text):
    """The paths of the upload-artifact steps: `path: x` or the lines of a `path: |` block."""
    out, lines = [], text.splitlines()
    for n, line in enumerate(lines):
        if "actions/upload-artifact" not in line:
            continue
        for m in range(n + 1, len(lines)):
            if re.match(r"\s*-\s", lines[m]):
                break  # the next step
            key = re.match(r"(\s*)path:\s*(.*?)\s*(?:#.*)?$", lines[m])
            if not key:
                continue
            if key.group(2) not in ("|", ">", ""):
                out.append(key.group(2))
                break
            indent = len(key.group(1))
            for k in range(m + 1, len(lines)):
                if lines[k].strip() and len(lines[k]) - len(lines[k].lstrip()) <= indent:
                    break
                if lines[k].strip():
                    out.append(lines[k].strip())
            break
    return out


def problems(files):
    """files: {name: text}. Returns the broken rules as lines of text."""
    out = []
    for name, text in sorted(files.items()):
        on = triggers(text)
        if name in NEVER_CANCEL or "workflow_call" in on:
            continue
        if "pull_request" in on and not cancels_on_pull_requests(text):
            out.append(f"{name}: starts on pull requests, so it must stop older runs of a pull request and only those "
                       "(use cancel-in-progress: ${{ github.event_name == 'pull_request' }})")
    for name, text in sorted(files.items()):
        pats = push_patterns(text)
        if pats:
            out.append(f"{name}: runs on pushes to every branch matching {', '.join(pats)} "
                       "(name the branches; work branches are checked by their pull request)")
    for name in sorted(PACKAGES & files.keys()):
        plain = [n for n, line in enumerate(files[name].splitlines(), 1)
                 if re.search(r"\bInvoke-WebRequest\b.*-OutFile\b", line) and not line.lstrip().startswith("#")]
        if plain:
            out.append(f"{name}: downloads without tries again (line {', '.join(map(str, plain))}); "
                       "use & .github/scripts/download.ps1 -Url ... -OutFile ...")
    for name in sorted(ON_MAIN & files.keys()):
        if "schedule" not in triggers(files[name]) and "main" not in push_branches(files[name]):
            out.append(f"{name}: never runs for main itself (add a schedule, or push: branches: [main])")
    for name in sorted(DRY_RUNS & files.keys()):
        bad = [p for p in uploads(files[name]) if not re.search(r"-results/?$", p.strip("'\""))]
        if bad:
            out.append(f"{name}: uploads more than results ({', '.join(bad)}); only a folder named ...-results, "
                       "never the test-signed installer or the test certificate")
    for name in sorted(HEAVY & files.keys()):
        missing = skips_drafts(files[name])
        if missing:
            out.append(f"{name}: runs for draft pull requests ({missing})")
    for caller, text in sorted(files.items()):
        if "pull_request" not in triggers(text):
            continue
        for name in sorted(called(text)):
            if name not in files or "pull_request" not in triggers(files[name]):
                continue
            both = shared_paths(pr_paths(files[name]), pr_paths(text))
            if both:
                out.append(f"{name}: starts on its own for pull requests that {caller} already runs it for "
                           f"({', '.join(both)}); leave these paths to {caller}")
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
    spaced = ok.replace("${{ github.event_name == 'pull_request' }}", "${{github.event_name=='pull_request'}}")
    assert problems({"ok.yml": ok, "s.yml": spaced, "called.yml": called, "rel.yml": no_pr}) == []
    assert problems({"desktop-release.yml": never}) == []
    found = problems({"missing.yml": missing, "never.yml": never, "t.yml": plain_true})
    assert [f.split(":")[0] for f in found] == ["missing.yml", "never.yml", "t.yml"], found

    package = "on:\n  pull_request:\n    paths: ['backend/**', '.github/scripts/dlls.py']\n  workflow_call:\n"
    own_only = "on:\n  pull_request:\n    paths:\n      - '.github/scripts/dlls.py'  # only here\n  workflow_call:\n"
    e2e = ("on:\n  pull_request:\n    paths: ['desktop/**', 'backend/**']\n" + ok.split("\n", 4)[4]
           + "  package:\n    uses: ./.github/workflows/package.yml\n")
    assert pr_paths(package) == ["backend/**", ".github/scripts/dlls.py"]
    assert pr_paths(own_only) == [".github/scripts/dlls.py"] and pr_paths(called) is None
    twice = problems({"package.yml": package, "e2e.yml": e2e})
    assert len(twice) == 1 and twice[0].startswith("package.yml:") and "backend/**" in twice[0], twice
    assert problems({"package.yml": own_only, "e2e.yml": e2e}) == []
    assert problems({"package.yml": no_pr + "  workflow_call:\n", "e2e.yml": e2e}) == []

    heavy_ok = ("on:\n  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n    paths: ['desktop/**']\n"
                "concurrency:\n  group: g\n  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\njobs:\n"
                f"  build:\n    if: {DRAFT_IF}   # drafts\n    runs-on: windows-latest\n"
                "  test:\n    needs: build\n    runs-on: windows-latest\n")
    assert jobs_without_needs(heavy_ok) == {"build": DRAFT_IF}
    assert problems({"windows-trust.yml": heavy_ok}) == []
    no_type = heavy_ok.replace(", ready_for_review", "")
    no_if = heavy_ok.replace(f"    if: {DRAFT_IF}   # drafts\n", "")
    found = problems({"windows-trust.yml": no_type, "native-engine.yml": no_if, "other.yml": no_if})
    assert len(found) == 2 and "ready_for_review" in found[1] and "build" in found[0], found

    ci_push = "on:\n  push:\n    branches: [main, 'ci/**']\n    paths: ['desktop/**']\n  workflow_dispatch:\n"
    block_push = "on:\n  push:\n    branches:\n      - main\n      - 'feat/*'   # x\n"
    named = "on:\n  push:\n    branches: [main, feat/read-aloud-voices]\n  release:\n    types: [published]\n"
    assert push_patterns(ci_push) == ["ci/**"] and push_patterns(block_push) == ["feat/*"]
    assert push_patterns(named) == [] and push_patterns(no_pr) == []
    found = problems({"a.yml": ci_push, "b.yml": block_push, "c.yml": named})
    assert [f.split(":")[0] for f in found] == ["a.yml", "b.yml"], found

    plain_get = "on:\n  workflow_dispatch:\njobs:\n  p:\n    steps:\n      - run: |\n          Invoke-WebRequest $env:U -OutFile $f\n"
    helper = plain_get.replace("Invoke-WebRequest $env:U -OutFile $f", "& .github/scripts/download.ps1 -Url $env:U -OutFile $f")
    probe = plain_get.replace("-OutFile $f", "-UseBasicParsing")
    found = problems({"native-engine-package.yml": plain_get, "other.yml": plain_get})
    assert len(found) == 1 and "line 7" in found[0] and "download.ps1" in found[0], found
    assert problems({"native-engine-package.yml": helper}) == problems({"native-engine-package.yml": probe}) == []
    pr_only = "on:\n  pull_request:\n  workflow_dispatch:\n"
    nightly = "on:\n  pull_request:\n  schedule:\n    - cron: '30 2 * * *'\n"
    pushed = "on:\n  push:\n    branches: [main]\n"
    def on_main(files):
        return [f for f in problems(files) if "never runs for main" in f]
    assert [f.split(":")[0] for f in on_main({"desktop-mac.yml": pr_only, "other.yml": pr_only})] == ["desktop-mac.yml"]
    assert on_main({"desktop-mac.yml": nightly}) == on_main({"desktop-mac.yml": pushed}) == []
    dry = ("on:\n  workflow_dispatch:\njobs:\n  w:\n    steps:\n      - uses: actions/upload-artifact@x # v7\n"
           "        with:\n          name: r\n          path: ${{ runner.temp }}/release-work/out/\n          retention-days: 3\n")
    block = dry.replace("path: ${{ runner.temp }}/release-work/out/", "path: |\n            a-results/\n            dist/x.exe")
    good = dry.replace("release-work/out/", "signing-results/")
    assert uploads(dry) == ["${{ runner.temp }}/release-work/out/"] and uploads(block) == ["a-results/", "dist/x.exe"]
    found = problems({"signing-dry-run.yml": dry, "signing-dry-run-mac.yml": block, "other.yml": dry})
    assert [f.split(":")[0] for f in found] == ["signing-dry-run-mac.yml", "signing-dry-run.yml"], found
    assert "dist/x.exe" in found[0] and "a-results/" not in found[0], found
    assert problems({"signing-dry-run.yml": good}) == []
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
