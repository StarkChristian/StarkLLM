#!/usr/bin/env python3
"""Collects the source code of the GPL and LGPL parts that a StarkLLM release ships (see NOTICE and docs/source-offer.md).

    python3 scripts/release/gpl_sources.py --check                 the manifest is well formed and agrees with requirements.txt
    python3 scripts/release/gpl_sources.py --out sources           download every source, check it, write <out>/SHA256SUMS-sources
    python3 scripts/release/gpl_sources.py --out sources --print   the same, and print the values for a new manifest line

The manifest is scripts/release/gpl-sources.json. Each entry is one of:
  "url"    a source archive at a fixed address: its SHA-256 is pinned, a different file stops the run
  "pypi"   the source distribution of a Python package: its SHA-256 is pinned
  "git"    one commit of a repository: the commit is fetched and checked, then written as a .tar.gz
Files of the release are named source-<name>-<version>.<ending>. SHA256SUMS-sources lists them in sha256sum format; it is a
file of its own, so SHA256SUMS (what the install scripts check) does not change.
"""
import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "scripts" / "release" / "gpl-sources.json"
SHA = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
NAME = re.compile(r"^[a-z0-9][a-z0-9.+-]*$")
KINDS = ("url", "pypi", "git")


def load(path=MANIFEST):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def problems(entries, requirements=None):
    """What is wrong with the manifest (a list of sentences; empty when it is fine)."""
    found = []
    seen = set()
    for e in entries:
        who = f"{e.get('name')} {e.get('version')}"
        kind = e.get("kind")
        if kind not in KINDS:
            found.append(f"{who}: kind must be one of {KINDS}")
            continue
        if not NAME.match(str(e.get("name", ""))) or not e.get("version"):
            found.append(f"{who}: name and version are needed")
        if (e.get("name"), e.get("version")) in seen:
            found.append(f"{who}: twice")
        seen.add((e.get("name"), e.get("version")))
        if not e.get("licence") or not e.get("why"):
            found.append(f"{who}: licence and why are needed")
        if kind == "git":
            if not str(e.get("url", "")).startswith("https://"):
                found.append(f"{who}: url must be https")
            if not COMMIT.match(str(e.get("commit", ""))):
                found.append(f"{who}: commit must be 40 hex characters")
        else:
            if kind == "url" and not str(e.get("url", "")).startswith("https://"):
                found.append(f"{who}: url must be https")
            if not SHA.match(str(e.get("sha256", ""))):
                found.append(f"{who}: sha256 must be 64 hex characters")
    if requirements is not None:
        m = re.search(r"^piper-tts==(\S+)", requirements, re.M)
        piper = [e for e in entries if e.get("kind") == "pypi" and e.get("name") == "piper-tts"]
        if m and (len(piper) != 1 or piper[0]["version"] != m.group(1)):
            found.append(f"piper-tts is {m.group(1)} in requirements.txt: the manifest must hold exactly that version")
    return found


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "starkllm-source-offer"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def pypi_sdist(name, version):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=60) as r:
        files = [u for u in json.load(r)["urls"] if u["packagetype"] == "sdist"]
    if len(files) != 1:
        raise SystemExit(f"{name} {version}: expected one source distribution on PyPI, found {len(files)}")
    return files[0]["url"]


def git_archive(url, commit, prefix, dest):
    """The files of one commit as a .tar.gz that does not depend on the time or the machine."""
    work = Path(tempfile.mkdtemp(prefix="gpl-src-"))
    try:
        run = lambda *a: subprocess.run(a, cwd=work, check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        run("git", "init", "-q")
        run("git", "fetch", "-q", "--depth", "1", url, commit)
        got = run("git", "rev-parse", "FETCH_HEAD")
        if got != commit:
            raise SystemExit(f"{url}: asked for {commit}, got {got}")
        tar = subprocess.run(["git", "archive", "--format=tar", f"--prefix={prefix}/", "FETCH_HEAD"], cwd=work, check=True,
                             capture_output=True).stdout
        with open(dest, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz:
            gz.write(tar)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def file_name(e):
    if e["kind"] == "git":
        return f"source-{e['name']}-{e['version']}.tar.gz"
    ending = re.search(r"(\.tar\.(?:gz|xz|bz2)|\.zip)$", e.get("url") or e.get("filename") or "")
    return f"source-{e['name']}-{e['version']}{ending.group(1) if ending else '.tar.gz'}"


def collect(entries, out, show=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for e in entries:
        dest = out / file_name(e)
        if e["kind"] == "git":
            git_archive(e["url"], e["commit"], f"{e['name']}-{e['version']}", dest)
            digest = sha256_of(dest)  # fixed by the commit; recorded for the release
        else:
            url = pypi_sdist(e["name"], e["version"]) if e["kind"] == "pypi" else e["url"]
            if e["kind"] == "pypi":
                dest = out / f"source-{e['name']}-{e['version']}.tar.gz"
            download(url, dest)
            digest = sha256_of(dest)
            if show:
                print(f'{e["name"]} {e["version"]}: "sha256": "{digest}"  ({dest.stat().st_size} bytes)')
            elif digest != e["sha256"]:
                raise SystemExit(f"{e['name']} {e['version']}: {url} has the SHA-256 {digest}, the manifest says {e['sha256']}")
        if tarfile.is_tarfile(dest):
            with tarfile.open(dest) as t:
                if not t.getmembers():
                    raise SystemExit(f"{dest.name} is empty")
        lines.append(f"{digest}  {dest.name}\n")
        print(f"ok {dest.name} {dest.stat().st_size} bytes")
    (out / "SHA256SUMS-sources").write_text("".join(lines), encoding="utf-8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--print", dest="show", action="store_true")
    args = ap.parse_args(argv)
    entries = load()
    bad = problems(entries, (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8"))
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    if args.out:
        collect(entries, args.out, args.show)
    elif args.check:
        print(f"gpl-sources.json: {len(entries)} sources, well formed")
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
