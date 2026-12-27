#!/usr/bin/env python3
"""Checks the winget manifests in packaging/winget/manifests without Windows.

    python3 packaging/winget/validate.py [--online]     (needs PyYAML and jsonschema)

* every manifest against the official JSON schema of its ManifestType and ManifestVersion (downloaded from
  microsoft/winget-cli, the schemas `winget validate` uses)
* the three files of a version agree on PackageIdentifier and PackageVersion, the version folder matches
* the installer URL is the GitHub release asset of that version and the SHA-256 is 64 hex digits, upper case
* --online: InstallerSha256 equals the SHA-256 GitHub computed for the release asset (no download of the installer)

On Windows, `winget validate --manifest <folder>` is the final word; .github/workflows/winget.yml runs it and installs.
"""
import json
import os
import re
import sys
import urllib.request

import jsonschema
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "manifests")
SCHEMA_URL = "https://raw.githubusercontent.com/microsoft/winget-cli/master/schemas/JSON/manifests/v{v}/manifest.{t}.{v}.json"


class Loader(yaml.SafeLoader):
    """YAML 1.1 would turn 2026-11-28 into a date; winget reads it as text."""


Loader.yaml_implicit_resolvers = {k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:timestamp"]
                                  for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}

_schemas = {}


def schema(kind, version):
    key = (kind, version)
    if key not in _schemas:
        req = urllib.request.Request(SCHEMA_URL.format(t=kind, v=version), headers={"User-Agent": "starkllm-winget-validate"})
        _schemas[key] = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8-sig"))
    return _schemas[key]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "starkllm-winget-validate", "Accept": "application/vnd.github+json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def main():
    online = "--online" in sys.argv[1:]
    problems, checked = [], 0
    for dirpath, _, files in os.walk(ROOT):
        manifests = sorted(f for f in files if f.endswith(".yaml"))
        if not manifests:
            continue
        folder_version = os.path.basename(dirpath)
        docs, extra_locales = {}, []
        for f in manifests:
            path = os.path.join(dirpath, f)
            with open(path, encoding="utf-8") as fh:
                doc = yaml.load(fh, Loader=Loader)
            kind = doc.get("ManifestType")
            errors = sorted(jsonschema.Draft7Validator(schema(kind, doc.get("ManifestVersion"))).iter_errors(doc), key=str)
            for e in errors:
                problems.append(f"{path}: {'/'.join(map(str, e.path))}: {e.message}")
            if kind == "locale":
                # more languages (de-DE ...): any number, none of them the default one
                extra_locales.append((path, doc))
            else:
                docs[kind] = doc
            checked += 1
            if doc.get("PackageVersion") != folder_version:
                problems.append(f"{path}: PackageVersion {doc.get('PackageVersion')} but folder {folder_version}")
        if set(docs) != {"version", "installer", "defaultLocale"}:
            problems.append(f"{dirpath}: expected version, installer and defaultLocale manifests, found {sorted(docs)}")
            continue
        ids = {d["PackageIdentifier"] for d in docs.values()} | {d.get("PackageIdentifier") for _, d in extra_locales}
        seen = {docs["defaultLocale"]["PackageLocale"]}
        if docs["version"].get("DefaultLocale") != docs["defaultLocale"]["PackageLocale"]:
            problems.append(f"{dirpath}: DefaultLocale is not the locale of the defaultLocale manifest")
        for path, d in extra_locales:
            loc = d.get("PackageLocale")
            if loc in seen:
                problems.append(f"{path}: locale {loc} is there twice")
            seen.add(loc)
            if not path.endswith(f".locale.{loc}.yaml"):
                problems.append(f"{path}: file name does not match PackageLocale {loc}")
        if len(ids) != 1:
            problems.append(f"{dirpath}: PackageIdentifier differs: {ids}")
        v = folder_version
        for inst in docs["installer"]["Installers"]:
            want = f"https://github.com/StarkChristian/StarkLLM/releases/download/v{v}/StarkLLM-v{v}-Setup.exe"
            if inst["InstallerUrl"] != want:
                problems.append(f"{dirpath}: InstallerUrl {inst['InstallerUrl']} (expected {want})")
            if not re.fullmatch(r"[0-9A-F]{64}", inst["InstallerSha256"]):
                problems.append(f"{dirpath}: InstallerSha256 must be 64 upper-case hex digits")
            if online:
                rel = get(f"https://api.github.com/repos/StarkChristian/StarkLLM/releases/tags/v{v}")
                digest = next((a.get("digest") for a in rel["assets"] if a["name"] == f"StarkLLM-v{v}-Setup.exe"), None)
                if digest != "sha256:" + inst["InstallerSha256"].lower():
                    problems.append(f"{dirpath}: InstallerSha256 differs from the GitHub digest {digest}")
        print(f"{dirpath}: {', '.join(manifests)}")
    for p in problems:
        print("PROBLEM", p)
    print(f"{checked} manifest(s) checked against the winget schema, {len(problems)} problem(s)" + (" (online hash check)" if online else ""))
    return 1 if problems or not checked else 0


if __name__ == "__main__":
    sys.exit(main())
