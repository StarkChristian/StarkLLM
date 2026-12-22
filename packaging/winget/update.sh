#!/bin/sh
# Writes the winget manifests for one StarkLLM release from the GitHub release itself.
#
#   packaging/winget/update.sh 2.6.1          (from anywhere; needs curl and python3, no token)
#
# Result: packaging/winget/manifests/s/StarkChristian/StarkLLM/<version>/ with the version, installer, en-US and
# de-DE locale manifest (schema 1.9.0). InstallerSha256 is the SHA-256 GitHub computed for StarkLLM-v<version>-Setup.exe; when the
# release has a SHA256SUMS file, both must agree. Older version folders are removed (microsoft/winget-pkgs gets one
# version per pull request). Then: python3 packaging/winget/validate.py (schema check) and, on Windows,
# winget validate --manifest <folder>. Submitting to microsoft/winget-pkgs is a separate step: packaging/winget/README.md.
set -eu

[ $# -eq 1 ] || { echo "usage: $0 <version>   (e.g. 2.6.1)" >&2; exit 2; }
VERSION=${1#v}
printf '%s' "$VERSION" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || { echo "version must look like 2.6.1" >&2; exit 2; }

HERE=$(cd "$(dirname "$0")" && pwd)
BASE="$HERE/manifests/s/StarkChristian/StarkLLM"
OUT="$BASE/$VERSION"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

curl -fsSL --proto '=https' -A starkllm-winget-update -H 'Accept: application/vnd.github+json' \
  "https://api.github.com/repos/StarkChristian/StarkLLM/releases/tags/v$VERSION" -o "$TMP/release.json" \
  || { echo "release v$VERSION not found" >&2; exit 1; }

python3 -I - "$TMP/release.json" "$VERSION" "$OUT" <<'PY'
import json, os, re, sys, urllib.request

release_file, version, out = sys.argv[1:4]
r = json.load(open(release_file, encoding="utf-8"))
if r.get("draft") or r.get("prerelease"):
    sys.exit(f"v{version} is a draft or pre-release; winget gets stable releases only")
name = f"StarkLLM-v{version}-Setup.exe"
assets = {a["name"]: a for a in r["assets"]}
if name not in assets:
    sys.exit(f"v{version} has no {name}")
a = assets[name]
m = re.fullmatch(r"sha256:([0-9a-f]{64})", a.get("digest") or "")
if not m:
    sys.exit(f"GitHub reports no SHA-256 digest for {name}")
sha = m.group(1)
if "SHA256SUMS" in assets:
    req = urllib.request.Request(assets["SHA256SUMS"]["browser_download_url"], headers={"User-Agent": "starkllm-winget-update"})
    sums = urllib.request.urlopen(req, timeout=60).read().decode()
    listed = [l.split()[0].lower() for l in sums.splitlines() if l.split()[1:] and l.split()[-1].lstrip("*") == name]
    if listed != [sha]:
        sys.exit(f"SHA256SUMS {listed} and the GitHub digest {sha} disagree for {name}")
url = a["browser_download_url"]
assert url == f"https://github.com/StarkChristian/StarkLLM/releases/download/v{version}/{name}", url
date = (r.get("published_at") or r["created_at"])[:10]
# electron-builder derives the product code from the appId (com.starkllm.desktop), so it is the same in every version;
# the installer writes HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\<ProductCode> (seen in winget.yml).
product_code = "9e630220-96cd-54cc-85f8-33990f1c5667"
schema = "1.9.0"
pkg = "StarkChristian.StarkLLM"
head = lambda kind: f"# yaml-language-server: $schema=https://aka.ms/winget-manifest.{kind}.{schema}.schema.json\n"
files = {
    f"{pkg}.yaml": head("version") + f"""PackageIdentifier: {pkg}
PackageVersion: {version}
DefaultLocale: en-US
ManifestType: version
ManifestVersion: {schema}
""",
    f"{pkg}.installer.yaml": head("installer") + f"""PackageIdentifier: {pkg}
PackageVersion: {version}
InstallerLocale: en-US
Platform:
  - Windows.Desktop
MinimumOSVersion: 10.0.17763.0
InstallerType: nullsoft
Scope: user
InstallModes:
  - interactive
  - silent
  - silentWithProgress
InstallerSwitches:
  Silent: /S /currentuser
  SilentWithProgress: /S /currentuser
UpgradeBehavior: install
ReleaseDate: {date}
Installers:
  - Architecture: x64
    InstallerUrl: {url}
    InstallerSha256: {sha.upper()}
    # the uninstall entry the installer writes (HKCU\\...\\Uninstall\\<ProductCode>), seen in the winget workflow
    ProductCode: '{product_code}'
    AppsAndFeaturesEntries:
      - DisplayName: StarkLLM {version}
        Publisher: Christian Stark
        DisplayVersion: {version}
        ProductCode: '{product_code}'
    InstallationMetadata:
      DefaultInstallLocation: '%LOCALAPPDATA%\\Programs\\StarkLLM'
ManifestType: installer
ManifestVersion: {schema}
""",
    f"{pkg}.locale.en-US.yaml": head("defaultLocale") + f"""PackageIdentifier: {pkg}
PackageVersion: {version}
PackageLocale: en-US
Publisher: Christian Stark
PublisherUrl: https://starkllm.com
PublisherSupportUrl: https://github.com/StarkChristian/StarkLLM/issues
PrivacyUrl: https://starkllm.com/privacy-policy
Author: Christian Stark
PackageName: StarkLLM
PackageUrl: https://starkllm.com
License: Apache-2.0
LicenseUrl: https://github.com/StarkChristian/StarkLLM/blob/main/LICENSE
Copyright: Copyright (c) 2026 Christian Stark
ShortDescription: Private AI assistant for your own documents and letters, running on your PC.
Description: |-
  StarkLLM answers questions about your own documents and letters with the page each answer comes from. Documents,
  chats and AI models stay on your PC: it brings its own engine and runs local models with Ollama, which it can install
  for you. Includes whole-book summaries, an inbox with deadlines and amounts, optional encryption at rest, and updates
  from inside the app.
Moniker: starkllm
Tags:
  - ai
  - assistant
  - chat
  - documents
  - llm
  - local-ai
  - offline
  - ollama
  - privacy
  - rag
ReleaseNotesUrl: https://github.com/StarkChristian/StarkLLM/releases/tag/v{version}
Documentations:
  - DocumentLabel: Manual
    DocumentUrl: https://starkllm.com/manual
ManifestType: defaultLocale
ManifestVersion: {schema}
""",
    # German: what winget shows on a German Windows. Fields that are missing here come from en-US.
    f"{pkg}.locale.de-DE.yaml": head("locale") + f"""PackageIdentifier: {pkg}
PackageVersion: {version}
PackageLocale: de-DE
Publisher: Christian Stark
PublisherUrl: https://starkllm.com/de
PublisherSupportUrl: https://github.com/StarkChristian/StarkLLM/issues
Author: Christian Stark
PackageName: StarkLLM
PackageUrl: https://starkllm.com/de
License: Apache-2.0
LicenseUrl: https://github.com/StarkChristian/StarkLLM/blob/main/LICENSE
Copyright: Copyright (c) 2026 Christian Stark
ShortDescription: Privater KI-Assistent f\u00fcr Ihre eigenen Dokumente und Briefe, der auf Ihrem PC l\u00e4uft.
Description: |-
  StarkLLM beantwortet Fragen zu Ihren eigenen Dokumenten und Briefen und nennt die Seite, von der jede Antwort stammt.
  Dokumente, Chats und KI-Modelle bleiben auf Ihrem PC: StarkLLM bringt seine eigene Engine mit und nutzt lokale Modelle
  mit Ollama, das es f\u00fcr Sie installieren kann. Dazu geh\u00f6ren Zusammenfassungen ganzer B\u00fccher, ein Posteingang mit
  Fristen und Betr\u00e4gen, Verschl\u00fcsselung auf Wunsch und Updates direkt in der App.
Tags:
  - assistent
  - chat
  - datenschutz
  - dokumente
  - ki
  - llm
  - lokal
  - offline
  - ollama
ReleaseNotesUrl: https://github.com/StarkChristian/StarkLLM/releases/tag/v{version}
ManifestType: locale
ManifestVersion: {schema}
""",
}
os.makedirs(out, exist_ok=True)
for fname, text in files.items():
    with open(os.path.join(out, fname), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
print(f"{out}: {name} sha256 {sha} released {date}")
PY

# one version at a time (the newest)
for d in "$BASE"/*/; do
  [ "$(basename "$d")" = "$VERSION" ] || rm -rf "$d"
done
echo "next: python3 $HERE/validate.py"
