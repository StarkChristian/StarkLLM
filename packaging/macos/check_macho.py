#!/usr/bin/env python3
"""Every program file (Mach-O) of a folder: runs on Apple Silicon, needs no library from outside the folder or macOS,
runs on macOS 15, and has an intact signature. With --sign each file is signed ad-hoc first (tests only; releases are
signed with a Developer ID, docs/macos-port-plan.md P2).

    python3 packaging/macos/check_macho.py <folder> [--sign]
"""
import argparse
import os
import re
import subprocess
import sys

MAGIC = {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"}
MIN_MACOS = (15, 0)
SYSTEM = ("/usr/lib/", "/System/Library/", "@rpath/", "@loader_path", "@executable_path")


def program_files(folder):
    out = []
    for base, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(base, name)
            if os.path.islink(path):
                continue
            with open(path, "rb") as f:
                head = f.read(4)
            if head in MAGIC:
                out.append(path)
    return sorted(out)


def run(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def names(text):
    """The library names of `otool -L` / `otool -D` output (every line but the header with the file's own path)."""
    return [line.strip().split(" (")[0] for line in text.splitlines()[1:] if line.strip() and not line.rstrip().endswith(":")]


def minos(text):
    """The minimum macOS of `vtool -show-build` output."""
    m = re.search(r"^\s*(?:minos|version)\s+(\d+)\.(\d+)", text, re.M)
    return (int(m.group(1)), int(m.group(2))) if m else None


def problems(path):
    found = []
    _, archs = run("lipo", "-archs", path)
    if "arm64" not in archs.split():
        return [f"no arm64 code ({archs.strip()})"]
    own = set(names(run("otool", "-arch", "arm64", "-D", path)[1]))
    for lib in names(run("otool", "-arch", "arm64", "-L", path)[1]):
        if lib not in own and not lib.startswith(SYSTEM):
            found.append(f"needs {lib}")
    need = minos(run("vtool", "-arch", "arm64", "-show-build", path)[1])
    if need and need > MIN_MACOS:
        found.append(f"needs macOS {need[0]}.{need[1]}")
    code, text = run("codesign", "--verify", "--strict", path)
    if code:
        found.append(f"signature: {text.strip()}")
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--sign", action="store_true")
    a = ap.parse_args()
    files = program_files(a.folder)
    if not files:
        sys.exit(f"no program files in {a.folder}")
    if a.sign:
        for path in files:
            code, text = run("codesign", "--force", "--sign", "-", path)
            if code:
                sys.exit(f"could not sign {path}: {text}")
    bad = 0
    universal = 0
    size = 0
    for path in files:
        size += os.path.getsize(path)
        universal += len(run("lipo", "-archs", path)[1].split()) > 1
        for p in problems(path):
            bad += 1
            print(f"{os.path.relpath(path, a.folder)}: {p}")
    print(f"program files: {len(files)} ({size / 1e6:.0f} MB), of them {universal} with Intel code too; problems: {bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
