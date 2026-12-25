#!/usr/bin/env python3
"""Writes the Homebrew cask for one StarkLLM release from the GitHub release itself.

    python3 packaging/homebrew/update.py 2.9.0 [--out Casks/starkllm.rb]     (no token, no extra packages)

Takes the template starkllm.rb next to this file and sets version and sha256. The sha256 is the SHA-256 GitHub
computed for StarkLLM-v<version>-mac-arm64.dmg; the release must also list the file in SHA256SUMS, and both must agree
(the same rule as scripts/install/install.sh). Without --out the result is printed.

Exit codes: 0 done, 1 error, 3 the release has no Mac file (nothing is written).
--check FILE checks a finished cask instead (the workflow does this before it touches the tap).
"""
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "starkllm.rb")
REPO = "StarkChristian/StarkLLM"
AGENT = "starkllm-homebrew-update"
VERSION_RE = r"[0-9]+\.[0-9]+\.[0-9]+"
ZEROS = "0" * 64


class NoMacFile(Exception):
    pass


def dmg_name(version):
    return f"StarkLLM-v{version}-mac-arm64.dmg"


def fetch(url):
    if not url.startswith("https://"):
        raise ValueError(f"not https: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=60).read()


def sha_from_release(release, version, read=fetch):
    """The SHA-256 of the dmg of a final release; GitHub's digest and SHA256SUMS must agree."""
    if release.get("draft") or release.get("prerelease"):
        raise ValueError(f"v{version} is a draft or pre-release; Homebrew gets final releases only")
    if release.get("tag_name") != f"v{version}":
        raise ValueError(f"release is {release.get('tag_name')}, not v{version}")
    name = dmg_name(version)
    assets = {a["name"]: a for a in release.get("assets", [])}
    if name not in assets:
        raise NoMacFile(f"v{version} has no {name}")
    asset = assets[name]
    want = f"https://github.com/{REPO}/releases/download/v{version}/{name}"
    if asset.get("browser_download_url") != want:
        raise ValueError(f"unexpected download address {asset.get('browser_download_url')}")
    m = re.fullmatch(r"sha256:([0-9a-f]{64})", asset.get("digest") or "")
    if not m:
        raise ValueError(f"GitHub reports no SHA-256 digest for {name}")
    sha = m.group(1)
    if "SHA256SUMS" not in assets:
        raise ValueError(f"v{version} has no SHA256SUMS")
    sums = read(assets["SHA256SUMS"]["browser_download_url"]).decode()
    listed = [parts[0].lower() for parts in (line.split() for line in sums.splitlines())
              if len(parts) >= 2 and parts[-1].lstrip("*") == name]
    if listed != [sha]:
        raise ValueError(f"SHA256SUMS {listed} and the GitHub digest {sha} disagree for {name}")
    return sha


def render(template, version, sha):
    """The template with version and sha256 set; exactly one line of each must be there."""
    if not re.fullmatch(VERSION_RE, version) or not re.fullmatch(r"[0-9a-f]{64}", sha) or sha == ZEROS:
        raise ValueError("version must look like 2.9.0 and sha256 must be 64 lower-case hex digits")
    out, n1 = re.subn(r'(?m)^  version "[^"]*"$', f'  version "{version}"', template)
    out, n2 = re.subn(r'(?m)^  sha256 "[0-9a-f]{64}"$', f'  sha256 "{sha}"', out)
    if (n1, n2) != (1, 1):
        raise ValueError("the template must have exactly one version line and one sha256 line")
    # the comment block above the cask describes the template, not the published file
    body = out[out.index('cask "starkllm" do'):]
    head = (f"# StarkLLM {version} for Homebrew. Written by packaging/homebrew/update.py of\n"
            f"# https://github.com/{REPO} after the release; do not edit by hand.\n")
    return head + body


def check(text, released=True):
    """Problems of a cask text, as a list of sentences (empty: fine)."""
    problems = []
    version = re.findall(r'(?m)^  version "([^"]*)"$', text)
    sha = re.findall(r'(?m)^  sha256 "([^"]*)"$', text)
    if len(version) != 1 or not re.fullmatch(VERSION_RE, version[0]):
        problems.append("exactly one version line like 2.9.0 is needed")
    if len(sha) != 1 or not re.fullmatch(r"[0-9a-f]{64}", sha[0]):
        problems.append("exactly one sha256 line with 64 lower-case hex digits is needed")
    if released and (version == ["0.0.0"] or sha == [ZEROS]):
        problems.append("version or sha256 is still the placeholder of the template")
    url = (f'url "https://github.com/{REPO}/releases/download/v#{{version}}/StarkLLM-v#{{version}}-mac-arm64.dmg",\n'
           f'      verified: "github.com/{REPO}/"')
    if url not in text:
        problems.append("the url must be the dmg of the GitHub release of this version")
    for needed in ('cask "starkllm" do', 'app "StarkLLM.app"', "depends_on arch: :arm64",
                   'depends_on macos: ">= :sequoia"', "strategy :github_latest"):
        if needed not in text:
            problems.append(f"missing: {needed}")
    if re.search(r"(?m)^\s*auto_updates\b", text):
        problems.append("auto_updates must not be set: the Mac app does not update itself")
    if re.search(r"(?m)^\s*(preflight|postflight|installer|pkg|binary|uninstall)\b", text):
        problems.append("the cask only copies StarkLLM.app; no scripts, installers or packages")
    if "http://" in text or not text.rstrip().endswith("end") or not text.isascii():
        problems.append("https only, ASCII only, and the file ends with 'end'")
    return problems


def main(argv):
    if len(argv) == 2 and argv[0] == "--check":
        with open(argv[1], encoding="utf-8") as f:
            text = f.read()
        problems = check(text, released=os.path.abspath(argv[1]) != TEMPLATE)
        for p in problems:
            print("PROBLEM", p)
        print(f"{argv[1]}: {len(problems)} problem(s)")
        return 1 if problems else 0
    if not argv or len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "--out"):
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    version = argv[0].removeprefix("v")
    if not re.fullmatch(VERSION_RE, version):
        print("version must look like 2.9.0", file=sys.stderr)
        return 2
    try:
        release = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/tags/v{version}"))
        sha = sha_from_release(release, version)
        with open(TEMPLATE, encoding="utf-8") as f:
            text = render(f.read(), version, sha)
        problems = check(text)
        if problems:
            raise ValueError("; ".join(problems))
    except NoMacFile as e:
        print(f"{e}: no cask written", file=sys.stderr)
        return 3
    except Exception as e:  # network, GitHub, or a rule above: one clear line, nothing written
        print(f"error: {e}", file=sys.stderr)
        return 1
    if len(argv) == 3:
        os.makedirs(os.path.dirname(os.path.abspath(argv[2])), exist_ok=True)
        with open(argv[2], "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"{argv[2]}: StarkLLM {version}, {dmg_name(version)} sha256 {sha}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
