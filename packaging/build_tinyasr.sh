#!/usr/bin/env bash
# TinyASR's library (docs/tinyasr.md, 2.11) from its source at the pinned commit, for the engine packages: Windows
# (.github/workflows/native-engine-package.yml) and macOS (packaging/macos/build-engine.sh). The same commit as
# .github/workflows/tinyasr.yml, THIRD-PARTY.md and NOTICE. The engine finds the library in backend/native
# (backend/app/services/tinyasr.py, library_path). Needs git and a Rust toolchain.
# Usage: packaging/build_tinyasr.sh <folder>   (the library and its licence go there)
set -euo pipefail
REPO=https://github.com/dkaraush/tinyasr
COMMIT=c2e03f26442ab2e4b9e14c3919a85eede2f86d84
OUT="$1"
WORK="$(mktemp -d)"
git clone -q --filter=blob:none --no-checkout "$REPO" "$WORK/tinyasr"
cd "$WORK/tinyasr"
MSYS_NO_PATHCONV=1 git sparse-checkout set --no-cone '/Cargo.toml' '/src/' '/include/' '/LICENSE'
git checkout -q "$COMMIT"
test "$(git rev-parse HEAD)" = "$COMMIT"
cargo rustc -q --lib --release --features c-api --crate-type cdylib
mkdir -p "$OUT"
found=0
for lib in tinyasr.dll libtinyasr.dylib libtinyasr.so; do
  if [ -f "target/release/$lib" ]; then cp "target/release/$lib" "$OUT/"; found=1; echo "tinyasr library: $lib ($(wc -c < "target/release/$lib") bytes)"; fi
done
test "$found" = 1
cp LICENSE "$OUT/tinyasr-LICENSE"
rm -rf "$WORK"
