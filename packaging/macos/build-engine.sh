#!/bin/bash
# The StarkLLM engine for macOS on Apple Silicon as one folder that needs no Docker, no Homebrew and no installed Python
# (the counterpart of .github/workflows/native-engine-package.yml for Windows):
#   runtime/    python-build-standalone 3.11 (relocatable, the Python uv uses) with the backend's packages
#   backend/    the backend code and serve_native.py
#   ui/         the built web UI (frontend/dist, build it first)
#   tesseract/  Tesseract OCR with German, English and orientation data (build-tesseract.sh)
#   models/     the search reranker's model, so nothing is fetched on the user's Mac
# Ad-hoc signatures only: this package is for tests. A package for users is signed with a Developer ID and notarized
# (docs/macos-port-plan.md, P2).
#   packaging/macos/build-engine.sh <new output folder> [<folder with an already built tesseract>]
set -euo pipefail

PKG=${1:?output folder}
TESSERACT=${2:-}
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)

PYTHON_URL=https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.11.18%2B20261124-aarch64-apple-darwin-install_only_stripped.tar.gz
PYTHON_SHA256=e9840948169972436f80241773458cdb95923a639f652c01bdc3f1066e45f113
PYTHON_VERSION=3.11.18

[ "$(uname -sm)" = "Darwin arm64" ] || { echo "this build needs a Mac with Apple Silicon" >&2; exit 1; }
[ -f "$REPO/frontend/dist/index.html" ] || { echo "frontend/dist is missing: run 'npm ci && npm run build' in frontend first" >&2; exit 1; }
# never touches a folder that was there before
[ ! -e "$PKG" ] || { echo "$PKG exists already: name a new folder" >&2; exit 1; }
mkdir -p "$PKG"
PKG=$(cd "$PKG" && pwd)
WORK=$(mktemp -d)

echo "== Python $PYTHON_VERSION"
curl -fsSL --retry 3 -o "$WORK/python.tar.gz" "$PYTHON_URL"
echo "$PYTHON_SHA256  $WORK/python.tar.gz" | shasum -a 256 -c -
tar -xzf "$WORK/python.tar.gz" -C "$WORK"
mv "$WORK/python" "$PKG/runtime"
PY=$PKG/runtime/bin/python3
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1

echo "== backend packages (wheels only: a package without an arm64 wheel stops the build)"
# the wheels for the minimum, macOS 15 (or older), whatever Mac builds: on a newer one pip prefers wheels that need more
"$PY" -m pip install --quiet --disable-pip-version-check --no-compile --only-binary=:all:   --platform macosx_15_0_arm64 --python-version 3.11 --implementation cp --abi cp311 --abi abi3 --abi none   --target "$PKG/runtime/lib/python3.11/site-packages" -r "$REPO/backend/requirements.txt"

echo "== leave out what the engine never loads"
"$PY" -I -B "$HERE/slim_runtime.py" "$PKG/runtime"
# like python311._pth on Windows: the backend code is importable without PYTHONPATH (Python runs with -s -P)
echo ../../../../backend >"$PKG/runtime/lib/python3.11/site-packages/starkllm-backend.pth"

echo "== search reranker model"
"$PY" -c "import sys; from flashrank import Ranker; Ranker(model_name='ms-marco-TinyBERT-L-2-v2', cache_dir=sys.argv[1])" "$PKG/models"
[ -d "$PKG/models/ms-marco-TinyBERT-L-2-v2" ] || { echo "the reranker model is missing" >&2; exit 1; }
find "$PKG/models" -maxdepth 1 -name '*.zip' -delete
# the model's zip was made on a Mac and brings __MACOSX/._* files: macOS takes such names for metadata of other files and
# drops them when the app is copied or unpacked, which breaks the signature of the app
find "$PKG/models" -path '*/__MACOSX/*' -type f -name '._*' -delete
find "$PKG/models" -depth -type d -path '*__MACOSX*' -empty -delete

echo "== backend code and web UI"
mkdir -p "$PKG/backend"
rsync -a --exclude __pycache__ "$REPO/backend/app" "$REPO/backend/alembic" "$REPO/backend/alembic.ini" "$REPO/backend/serve_native.py" "$PKG/backend/"
python3 "$REPO/packaging/bundled_voices.py" "$PKG/backend/app"   # the switch: do the two voices come with the setup?
"$REPO/packaging/build_tinyasr.sh" "$PKG/backend/native"   # 2.11: TinyASR's library from its source, pinned (docs/tinyasr.md)
cp -R "$REPO/frontend/dist" "$PKG/ui"
cp "$REPO/LICENSE" "$REPO/NOTICE" "$REPO/THIRD-PARTY.md" "$PKG/"
VERSION=$(sed -nE 's/.*VERSION: str = "([^"]+)".*/\1/p' "$REPO/backend/app/core/config.py")
[ -n "$VERSION" ] || { echo "the version could not be read" >&2; exit 1; }
COMMIT=${GITHUB_SHA:-$(git -C "$REPO" rev-parse HEAD)}
printf '{\n  "version": "%s",\n  "commit": "%s",\n  "python": "%s",\n  "platform": "mac-arm64"\n}\n' "$VERSION" "$COMMIT" "$PYTHON_VERSION" >"$PKG/engine.json"

echo "== Tesseract"
if [ -n "$TESSERACT" ] && [ -x "$TESSERACT/tesseract" ]; then cp -R "$TESSERACT" "$PKG/tesseract"; else "$HERE/build-tesseract.sh" "$PKG/tesseract"; fi

junk=$(find "$PKG" \( -name '._*' -o -name .DS_Store -o -name __MACOSX \) -print)
if [ -n "$junk" ]; then
  printf 'macOS metadata files in the package:\n%s\n' "$junk" >&2
  exit 1
fi

echo "== ad-hoc signatures and program files"
python3 "$HERE/check_macho.py" "$PKG" --sign

du -sh "$PKG"
