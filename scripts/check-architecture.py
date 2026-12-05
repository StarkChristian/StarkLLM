"""Architecture guards: stop the code from growing new giant files, giant functions and cross-layer imports.

Today's offenders are listed in scripts/architecture-budget.json with their size at the time; they may shrink but not
grow (apart from "grace_lines", a small allowance for pull requests that were already open when the budget was
written; set it to 0 once those are merged). Anything new has to stay inside the limits. Run from the repository root:

    python3 scripts/check-architecture.py             exit 1 and the places when a rule is broken
    python3 scripts/check-architecture.py --baseline  write the budget file from the current tree (only after a
                                                      split made files smaller, never to let a file grow)

Rules
  1. files     a source file has at most MAX_FILE_LINES lines (listed files: at most their budget)
  2. functions a Python function in backend/app has at most MAX_FUNCTION_LINES lines (listed ones: their budget)
  3. layers    backend/app/services, core and db do not import app.api; core and db do not import app.services;
               desktop/*-core.js and platform-features.js do not require electron (they are the pure, testable cores);
               frontend/src/utils does not import from components
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

BUDGET_FILE = Path("scripts/architecture-budget.json")
MAX_FILE_LINES = 800
MAX_FUNCTION_LINES = 150

# Source code only: generated files, translations, fixtures, lock files and tests are not counted.
SOURCE = re.compile(
    r"^(backend/app/.+\.py"
    r"|frontend/src/.+\.(js|jsx|css)"
    r"|desktop/[^/]+\.(js|html)"
    r"|relay/[^/]+\.js"
    r"|mobile/android/app/src/main/.+\.kt"
    r"|mobile/ios/.+\.swift)$"
)
NOT_SOURCE = re.compile(r"(/i18n/|/locales?/|/locale_data/|\.min\.js$|/tests?/|Tests?/)")

PY_LAYERS = [
    # (folder, forbidden import prefix)
    ("backend/app/services/", "app.api"),
    ("backend/app/core/", "app.api"),
    ("backend/app/db/", "app.api"),
    ("backend/app/core/", "app.services"),
    ("backend/app/db/", "app.services"),
]
ELECTRON_FREE = re.compile(r"^desktop/([\w-]+-core|platform-features)\.js$")
REQUIRE_ELECTRON = re.compile(r"""require\(\s*['"]electron['"]\s*\)|from\s+['"]electron['"]""")
UTILS_TO_COMPONENTS = re.compile(r"""(?:from|import)\s*\(?\s*['"](\.\./)+components/""")


def tracked():
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if Path(p).is_file()]


def line_count(path):
    with open(path, "rb") as f:
        return sum(1 for _ in f)


def file_sizes(files):
    return {p: line_count(p) for p in files if SOURCE.match(p) and not NOT_SOURCE.search(p)}


def function_sizes(files):
    sizes = {}
    for p in files:
        if not (p.startswith("backend/app/") and p.endswith(".py")):
            continue
        try:
            tree = ast.parse(Path(p).read_text(encoding="utf-8-sig"))
        except SyntaxError as e:
            print(f"{p}: cannot parse ({e})", file=sys.stderr)
            continue

        def walk(node, prefix):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    name = f"{prefix}{child.name}"
                    if not isinstance(child, ast.ClassDef):
                        sizes[f"{p}::{name}"] = child.end_lineno - child.lineno + 1
                    walk(child, name + ".")
                else:
                    walk(child, prefix)

        walk(tree, "")
    return sizes


def imported_modules(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8-sig"))
    pkg = path[len("backend/"):-3].replace("/", ".").split(".")[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = ".".join(pkg[: len(pkg) - node.level + 1])
                mod = f"{base}.{node.module}" if node.module else base
            else:
                mod = node.module or ""
            yield mod
            if mod in ("app", "app.services"):  # "from app import api", "from app.services import x"
                for a in node.names:
                    yield f"{mod}.{a.name}"


def layer_breaks(files):
    found = {}
    for p in files:
        if p.endswith(".py"):
            for folder, forbidden in PY_LAYERS:
                if p.startswith(folder):
                    for mod in imported_modules(p):
                        if mod == forbidden or mod.startswith(forbidden + "."):
                            found.setdefault(p, set()).add(mod)
        elif ELECTRON_FREE.match(p) and REQUIRE_ELECTRON.search(Path(p).read_text(encoding="utf-8")):
            found.setdefault(p, set()).add("electron")
        elif p.startswith("frontend/src/utils/") and p.endswith((".js", ".jsx")):
            for m in UTILS_TO_COMPONENTS.finditer(Path(p).read_text(encoding="utf-8")):
                found.setdefault(p, set()).add("components")
    return {p: sorted(v) for p, v in sorted(found.items())}


def main():
    files = tracked()
    sizes, funcs, layers = file_sizes(files), function_sizes(files), layer_breaks(files)
    if "--baseline" in sys.argv:
        budget = {
            "_note": "Written by scripts/check-architecture.py --baseline. Listed items may shrink, never grow; "
                     "remove an entry once it is inside the general limit.",
            "max_file_lines": MAX_FILE_LINES,
            "max_function_lines": MAX_FUNCTION_LINES,
            "grace_lines": 0,
            "files": {p: n for p, n in sorted(sizes.items()) if n > MAX_FILE_LINES},
            "functions": {k: n for k, n in sorted(funcs.items()) if n > MAX_FUNCTION_LINES},
            "layer_exceptions": layers,
        }
        BUDGET_FILE.write_text(json.dumps(budget, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {BUDGET_FILE}: {len(budget['files'])} files, {len(budget['functions'])} functions, "
              f"{len(layers)} layer exceptions")
        return 0

    budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
    errors, shrunk = [], []
    grace = budget.get("grace_lines", 0)
    for p, n in sorted(sizes.items()):
        limit = budget["files"][p] + grace if p in budget["files"] else budget["max_file_lines"]
        if n > limit:
            errors.append(f"{p}: {n} lines, budget {limit}. Split it (move a part into its own module) instead of growing it.")
        elif p in budget["files"] and n < budget["files"][p]:
            shrunk.append(f"{p}: {budget['files'][p]} -> {n}")
    for k, n in sorted(funcs.items()):
        limit = budget["functions"][k] + grace if k in budget["functions"] else budget["max_function_lines"]
        if n > limit:
            errors.append(f"{k}: function of {n} lines, budget {limit}. Move steps into helper functions.")
        elif k in budget["functions"] and n < budget["functions"][k]:
            shrunk.append(f"{k}: {budget['functions'][k]} -> {n}")
    allowed = budget["layer_exceptions"]
    for p, mods in layers.items():
        for m in mods:
            if m not in allowed.get(p, []):
                errors.append(f"{p}: imports {m}, which this layer must not use (see the rules in scripts/check-architecture.py).")
    if shrunk:
        print("smaller than their budget (lower it with --baseline after the change is merged):\n  " + "\n  ".join(shrunk))
    if errors:
        print("architecture rules broken:\n  " + "\n  ".join(errors))
        return 1
    print(f"architecture ok: {len(sizes)} source files, {len(funcs)} Python functions checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
