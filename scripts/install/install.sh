#!/bin/sh
# StarkLLM installer for macOS, from the terminal.
#
#   curl -fsSL https://starkllm.com/install.sh | sh
#   curl -fsSL https://starkllm.com/install.sh | sh -s -- --version 2.7.0 --no-run
#
# Safer, in two steps (download, read, then run):
#
#   curl -fsSL -o install.sh https://starkllm.com/install.sh
#   less install.sh
#   sh install.sh --no-run
#
# STATUS: StarkLLM for Mac starts with 2.9.0 (Apple silicon). For a release without a Mac file, this script says so.
#
# What it does: asks the GitHub API (no token) for the latest stable release of StarkChristian/StarkLLM (or --version),
# picks the file for this Mac (Apple silicon: arm64, Intel: x64; a universal file is used when there is no own one),
# downloads it over HTTPS, checks its SHA-256 against the published checksum (SHA256SUMS of the release, or the digest
# GitHub computed for the file), checks the Apple code signature (codesign --verify --deep --strict, signed with a
# "Developer ID Application" certificate of Christian Stark) and the notarization (spctl --assess: "Notarized Developer
# ID"), and only then copies StarkLLM.app to /Applications. It never removes the quarantine attribute, never turns off
# Gatekeeper and never uses sudo: if /Applications is not writable it stops and suggests --dir "$HOME/Applications".
#
# Options: --version X.Y.Z   install that release instead of the latest one
#          --no-run          download and verify only; prints where the checked file is
#          --dir DIR         install StarkLLM.app into DIR (default /Applications)
#          --quiet           print only errors and the result
# Exit codes: 0 installed (or verified with --no-run), 1 error, 3 no Mac version in this release yet.
#
# Release file names this script expects (set them in the Mac build): StarkLLM-v<version>-mac-arm64.dmg,
# StarkLLM-v<version>-mac-x64.dmg or StarkLLM-v<version>-mac-universal.dmg (.zip works too).
# Source and tests: https://github.com/StarkChristian/StarkLLM/tree/main/scripts/install (docs/install-terminal.md).

set -eu

REPO="StarkChristian/StarkLLM"
DOWNLOAD_PREFIX="https://github.com/$REPO/releases/download/"
SIGNER_NAME="Christian Stark"   # in the "Developer ID Application: <name> (<team id>)" authority
TEAM_ID="BNZAX6P33N"            # the team in the signature is checked too
MIN_MACOS=15    # minimumSystemVersion in desktop/package.json
UA="StarkLLM-install-script"
T=$(printf '\t')

VERSION="${STARKLLM_VERSION:-}"
NO_RUN=0
QUIET=0
DEST_DIR="/Applications"
TMP=""
MOUNT=""

say() { [ "$QUIET" = 1 ] || printf '%s\n' "$*"; }
ok() { [ "$QUIET" = 1 ] || printf '  [ok] %s\n' "$*"; }
fail() { printf '\nStarkLLM: %s\n' "$*" >&2; exit 1; }

cleanup() {
  if [ -n "$MOUNT" ]; then hdiutil detach -quiet "$MOUNT" >/dev/null 2>&1 || true; fi
  if [ -n "$TMP" ] && [ "$NO_RUN" = 0 ]; then rm -rf "$TMP"; fi
}

usage() {
  sed -n '2,30p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//' || true
}

# The release as tab-separated lines: "tag <tag>", "prerelease <true|false>", "asset <name> <url> <digest> <size>".
# macOS: JavaScript for Automation (always there). Elsewhere (the tests on Linux): python3.
# /usr/bin/python3 is not used on a Mac: without the developer tools it opens an install dialog.
release_lines() {
  if command -v osascript >/dev/null 2>&1; then
    osascript -l JavaScript -e '
      function run(argv) {
        ObjC.import("Foundation");
        var s = $.NSString.stringWithContentsOfFileEncodingError(argv[0], $.NSUTF8StringEncoding, null).js;
        var d = JSON.parse(s), out = ["tag\t" + d.tag_name, "prerelease\t" + d.prerelease];
        (d.assets || []).forEach(function (a) { out.push(["asset", a.name, a.browser_download_url, a.digest || "", a.size].join("\t")); });
        return out.join("\n");
      }' "$1"
  else
    python3 -I -c '
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
print("tag\t%s" % d["tag_name"]); print("prerelease\t%s" % str(d.get("prerelease", False)).lower())
for a in d.get("assets", []):
    print("\t".join(["asset", a["name"], a["browser_download_url"], a.get("digest") or "", str(a["size"])]))' "$1"
  fi
}

sha256_of() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1; else sha256sum "$1" | cut -d' ' -f1; fi
}

size_of() { wc -c < "$1" | tr -d ' '; }

fetch() {  # fetch URL FILE: HTTPS only, TLS 1.2 or newer
  curl -fsSL --proto '=https' --tlsv1.2 -A "$UA" -o "$2" "$1"
}

# Checks StarkLLM.app: signature, signer, notarization. $1 = path of the .app
verify_app() {
  app="$1"
  [ -d "$app" ] || fail "StarkLLM.app was not found in the downloaded file."
  codesign --verify --deep --strict --verbose=2 "$app" >/dev/null 2>&1 \
    || fail "The code signature of StarkLLM.app is not valid (codesign --verify --deep --strict). It was NOT installed."
  info=$(codesign -dv --verbose=4 "$app" 2>&1 || true)
  printf '%s\n' "$info" | grep -q "^Authority=Developer ID Application: .*$SIGNER_NAME" \
    || fail "StarkLLM.app is not signed with the Developer ID of $SIGNER_NAME. It was NOT installed."
  if [ -n "$TEAM_ID" ]; then
    printf '%s\n' "$info" | grep -q "^TeamIdentifier=$TEAM_ID\$" \
      || fail "StarkLLM.app has an unexpected Apple team id. It was NOT installed."
  fi
  ok "Signature valid: $(printf '%s\n' "$info" | sed -n 's/^Authority=\(Developer ID Application: .*\)$/\1/p' | head -n 1)"
  gk=$(spctl --assess --type execute --verbose=4 "$app" 2>&1 || true)
  case "$gk" in
    *accepted*"Notarized Developer ID"*) ok "Gatekeeper: accepted, notarized by Apple" ;;
    *) fail "Gatekeeper does not accept StarkLLM.app as notarized (spctl: $(printf '%s' "$gk" | tr '\n' ' ')). It was NOT installed." ;;
  esac
}

main() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --version) [ $# -ge 2 ] || fail "--version needs a value, e.g. --version 2.7.0"; VERSION="$2"; shift 2 ;;
      --version=*) VERSION="${1#*=}"; shift ;;
      --no-run|--download-only) NO_RUN=1; shift ;;
      --dir) [ $# -ge 2 ] || fail "--dir needs a folder"; DEST_DIR="$2"; shift 2 ;;
      --dir=*) DEST_DIR="${1#*=}"; shift ;;
      --quiet|-q) QUIET=1; shift ;;
      -h|--help) usage; exit 0 ;;
      *) fail "Unknown option: $1 (see --help)" ;;
    esac
  done
  [ "${STARKLLM_NORUN:-}" = 1 ] && NO_RUN=1
  [ "${STARKLLM_QUIET:-}" = 1 ] && QUIET=1

  # --- 1. This computer
  os=$(uname -s)
  # Tests only: lets the Linux test run the release lookup and the "coming soon" path. It never skips a check.
  [ "${STARKLLM_INSTALL_ASSUME_MACOS:-}" = 1 ] && os=Darwin
  if [ "$os" != Darwin ]; then
    fail "This script is for macOS. On Windows use PowerShell: irm https://starkllm.com/install.ps1 | iex (there is no Linux version)."
  fi
  arch=$(uname -m)
  if [ "$arch" = x86_64 ] && [ "$(sysctl -n sysctl.proc_translated 2>/dev/null || echo 0)" = 1 ]; then
    arch=arm64   # this shell runs under Rosetta on Apple silicon: install the native version
  fi
  case "$arch" in
    arm64|aarch64) arch=arm64 ;;
    x86_64|amd64) arch=x64 ;;
    *) fail "Unsupported processor: $arch" ;;
  esac
  if command -v sw_vers >/dev/null 2>&1; then
    major=$(sw_vers -productVersion | cut -d. -f1)
    [ "$major" -ge "$MIN_MACOS" ] || fail "StarkLLM needs macOS $MIN_MACOS or newer (this Mac has $(sw_vers -productVersion))."
  fi

  # --- 2. Which release
  if [ -n "$VERSION" ]; then
    VERSION=${VERSION#v}
    printf '%s' "$VERSION" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || fail "--version must look like 2.7.0 (got '$VERSION')."
    api="https://api.github.com/repos/$REPO/releases/tags/v$VERSION"
  else
    api="https://api.github.com/repos/$REPO/releases/latest"   # newest release that is neither draft nor pre-release
  fi
  TMP=$(mktemp -d "${TMPDIR:-/tmp}/starkllm-install.XXXXXX")
  trap cleanup EXIT
  trap 'exit 1' INT TERM
  say "Looking up the StarkLLM release on GitHub..."
  code=$(curl -sSL --proto '=https' --tlsv1.2 -A "$UA" -H 'Accept: application/vnd.github+json' \
         -o "$TMP/release.json" -w '%{http_code}' "$api") || fail "Could not reach the GitHub API."
  case "$code" in
    200) ;;
    404) fail "Release v$VERSION was not found on https://github.com/$REPO/releases." ;;
    403|429) fail "GitHub limits requests without sign-in (60 per hour per address). Wait a while and try again." ;;
    *) fail "The GitHub API answered with HTTP $code." ;;
  esac
  release_lines "$TMP/release.json" > "$TMP/release.tsv" || fail "Could not read the release information."
  tag=$(sed -n "s/^tag$T//p" "$TMP/release.tsv")
  ver=${tag#v}
  [ "$(sed -n "s/^prerelease$T//p" "$TMP/release.tsv")" = true ] && say "Note: v$ver is a pre-release."

  name=""
  for candidate in "StarkLLM-v$ver-mac-$arch.dmg" "StarkLLM-v$ver-mac-universal.dmg" \
                   "StarkLLM-v$ver-mac-$arch.zip" "StarkLLM-v$ver-mac-universal.zip"; do
    if grep -q "^asset$T$candidate$T" "$TMP/release.tsv"; then name=$candidate; break; fi
  done
  if [ -z "$name" ] && [ "$arch" != arm64 ] && grep -q "^asset${T}StarkLLM-v$ver-mac-arm64\." "$TMP/release.tsv"; then
    fail "StarkLLM for Mac needs Apple silicon (M1 or newer); this Mac has an Intel processor."
  fi
  if [ -z "$name" ]; then
    printf '\n%s\n' "The Mac version of StarkLLM is coming soon. Release v$ver has no Mac file yet."
    printf '%s\n' "News and the Windows version: https://starkllm.com/download"
    exit 3
  fi
  line=$(grep "^asset$T$name$T" "$TMP/release.tsv" | head -n 1)
  url=$(printf '%s\n' "$line" | cut -f3)
  digest=$(printf '%s\n' "$line" | cut -f4)
  size=$(printf '%s\n' "$line" | cut -f5)
  case "$url" in
    "${DOWNLOAD_PREFIX}v$ver/"*) ;;
    *) fail "Unexpected download address: $url" ;;
  esac

  # --- 3. Expected checksum
  expected=""
  source=""
  sums=$(grep "^asset${T}SHA256SUMS$T" "$TMP/release.tsv" | head -n 1 | cut -f3 || true)
  if [ -n "$sums" ]; then
    fetch "$sums" "$TMP/SHA256SUMS" || fail "Could not download SHA256SUMS."
    expected=$(awk -v n="$name" '{ f = $2; sub(/^\*/, "", f); if (f == n && $1 ~ /^[0-9A-Fa-f]+$/ && length($1) == 64) print tolower($1) }' "$TMP/SHA256SUMS" | head -n 1)
    [ -n "$expected" ] || fail "SHA256SUMS of v$ver has no line for $name."
    source=SHA256SUMS
  fi
  gh_sha=$(printf '%s' "$digest" | sed -n 's/^sha256:\([0-9a-f]\{64\}\)$/\1/p')
  if [ -n "$gh_sha" ]; then
    if [ -n "$expected" ] && [ "$expected" != "$gh_sha" ]; then
      fail "SHA256SUMS and GitHub disagree about $name. Do not install; please report it to info@starkllm.com."
    fi
    if [ -z "$expected" ]; then expected=$gh_sha; source=GitHub; fi
  fi
  [ -n "$expected" ] || fail "No SHA-256 checksum is published for $name, so it cannot be verified."

  # --- 4. Download and check the checksum
  file="$TMP/$name"
  say "Downloading StarkLLM $ver for $arch ($((size / 1048576)) MB) from GitHub..."
  fetch "$url" "$file" || fail "Download failed."
  [ "$(size_of "$file")" = "$size" ] || fail "The download is incomplete. Please try again."
  got=$(sha256_of "$file")
  if [ "$got" != "$expected" ]; then
    rm -f "$file"
    fail "SHA-256 mismatch for $name (expected $expected, got $got). The file was deleted; it was NOT installed."
  fi
  ok "SHA-256 $got ($source)"

  # --- 5. Apple signature and notarization
  case "$name" in
    *.dmg)
      gk=$(spctl --assess --type open --context context:primary-signature --verbose=4 "$file" 2>&1 || true)
      case "$gk" in
        *accepted*) ok "Disk image accepted by Gatekeeper" ;;
        *) fail "Gatekeeper does not accept the disk image (spctl: $(printf '%s' "$gk" | tr '\n' ' ')). It was NOT installed." ;;
      esac
      MOUNT="$TMP/mnt"
      mkdir -p "$MOUNT"
      hdiutil attach -nobrowse -readonly -noautoopen -mountpoint "$MOUNT" "$file" >/dev/null \
        || { MOUNT=""; fail "Could not open the disk image."; }
      app="$MOUNT/StarkLLM.app"
      ;;
    *.zip)
      mkdir -p "$TMP/unzipped"
      ditto -x -k "$file" "$TMP/unzipped" || fail "Could not unpack $name."
      app="$TMP/unzipped/StarkLLM.app"
      ;;
  esac
  verify_app "$app"

  if [ "$NO_RUN" = 1 ]; then
    printf '%s\n' "Verified file: $file"
    printf '%s\n' "Open it in Finder and drag StarkLLM to Applications, or run this script again without --no-run."
    exit 0
  fi

  # --- 6. Install
  if pgrep -x StarkLLM >/dev/null 2>&1; then
    fail "StarkLLM is running. Quit it (StarkLLM > Quit) and run this again."
  fi
  [ -d "$DEST_DIR" ] || mkdir -p "$DEST_DIR" || fail "Could not create $DEST_DIR."
  if [ ! -w "$DEST_DIR" ]; then
    fail "$DEST_DIR is not writable for this user. Run again as an administrator account, or install for yourself only: sh install.sh --dir \"\$HOME/Applications\""
  fi
  dest="$DEST_DIR/StarkLLM.app"
  staging="$DEST_DIR/.StarkLLM.app.installing"
  rm -rf "$staging"
  say "Copying StarkLLM.app to $DEST_DIR..."
  ditto "$app" "$staging" || fail "Copying to $DEST_DIR failed."
  verify_app "$staging" >/dev/null
  rm -rf "$dest"
  mv "$staging" "$dest"
  printf '%s\n' "StarkLLM $ver is installed in $dest"
  printf '%s\n' "Open it from Launchpad, or run: open -a \"$dest\""
}

main "$@"
