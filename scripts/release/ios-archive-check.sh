#!/bin/bash
# What a TestFlight build of the iPhone app would hold: archives the Release configuration without a signature and
# checks it. It uploads nothing, uses no certificate and no Apple account (docs/testflight-checklist.md).
#   scripts/release/ios-archive-check.sh <build number> [<new output folder>]
# Needs Xcode and XcodeGen (on the PATH or in ~/bin). The archive cannot be uploaded or installed.
set -euo pipefail
build=${1:?build number, for example 2}
[[ $build =~ ^[1-9][0-9]*$ ]] || { echo "the build number is a whole number, for example 2" >&2; exit 2; }
out=${2:-$(mktemp -d)/ios-archive}
[ ! -e "$out" ] || { echo "$out exists already: name a new folder" >&2; exit 2; }
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$(dirname "$0")/../../mobile/ios"
gen=$(command -v xcodegen || echo "$HOME/bin/xcodegen")
[ -x "$gen" ] || { echo "XcodeGen is missing (mobile/ios/README.md)" >&2; exit 2; }
"$gen" generate -q
echo "archiving, about two minutes; log: $out/archive.log"
xcodebuild archive -project StarkLLM.xcodeproj -scheme StarkLLM -destination 'generic/platform=iOS' \
  -archivePath "$out/StarkLLM.xcarchive" -derivedDataPath "$out/derived" \
  CODE_SIGNING_ALLOWED=NO CURRENT_PROJECT_VERSION="$build" -quiet >"$out/archive.log" 2>&1 \
  || { grep -E 'error:' "$out/archive.log" | head -20 >&2; echo "the archive failed" >&2; exit 1; }

python3 -I - "$out/StarkLLM.xcarchive/Products/Applications/StarkLLM.app" "$build" project.yml <<'PY'
import plistlib, re, sys
from pathlib import Path
app, build = Path(sys.argv[1]), sys.argv[2]
project = Path(sys.argv[3]).read_text(encoding="utf-8")
version = re.search(r'MARKETING_VERSION:\s*"?([\d.]+)', project).group(1)
languages = set(re.search(r"XCSTRINGS_LANGUAGES_TO_COMPILE:\s*(.+)", project).group(1).split())
problems = []
load = lambda p: plistlib.loads(p.read_bytes())
def want(ok, text):
    print(("ok    " if ok else "WRONG ") + text)
    if not ok:
        problems.append(text)
parts = {app: "com.starkllm.app", app / "PlugIns/StarkLLMShare.appex": "com.starkllm.app.share", app / "PlugIns/StarkLLMWidget.appex": "com.starkllm.app.widget"}
for part, bundle in parts.items():
    info = load(part / "Info.plist")
    want(info["CFBundleIdentifier"] == bundle, f"{part.name}: bundle {info['CFBundleIdentifier']}")
    want((info["CFBundleShortVersionString"], info["CFBundleVersion"]) == (version, build), f"{part.name}: version {info['CFBundleShortVersionString']} ({info['CFBundleVersion']})")
    manifest = part / "PrivacyInfo.xcprivacy"
    privacy = load(manifest) if manifest.exists() else None
    want(bool(privacy) and not privacy.get("NSPrivacyTracking") and not privacy.get("NSPrivacyCollectedDataTypes"), f"{part.name}: privacy manifest, no tracking, nothing collected")
info = load(app / "Info.plist")
found = {p.stem for p in app.glob("*.lproj")} - {"Base"}
want(found == languages, f"languages: {' '.join(sorted(found))}")
for key in ("NSCameraUsageDescription", "NSFaceIDUsageDescription", "NSMicrophoneUsageDescription", "NSLocalNetworkUsageDescription"):
    want(bool(info.get(key)), f"{key} is there")
want(b"StarkPairURL" not in (app / "StarkLLM").read_bytes(), "the pairing link for tests is not in the Release build")
print(f"      built with {info['DTSDKName']}, Xcode {info['DTXcode']}, from iOS {info['MinimumOSVersion']}")
size = sum(p.stat().st_size for p in app.rglob("*") if p.is_file()) / 1e6
print(f"      {size:.0f} MB before Apple's packing")
exempt = info.get("ITSAppUsesNonExemptEncryption")
print("      encryption: " + ("not answered in the Info.plist, App Store Connect asks for every build" if exempt is None else f"ITSAppUsesNonExemptEncryption = {exempt}"))
sys.exit(1 if problems else 0)
PY
