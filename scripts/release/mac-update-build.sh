#!/bin/bash
# One version of the Mac app for the update test (.github/workflows/update-test-mac.yml): sets the version everywhere,
# switches the in-app update on (it is off in every release, desktop/platform-features.js) and builds. It changes the
# checkout, so it runs on a throw-away GitHub machine only. Nothing it builds is ever published.
#   scripts/release/mac-update-build.sh <version> <apple|self-signed> <output folder>
# desktop/build/engine-native holds the unpacked engine package, desktop/build/engine-package its name and checksum.
set -euo pipefail
[ "${GITHUB_ACTIONS:-}" = true ] || { echo "only for a throw-away GitHub machine" >&2; exit 1; }
version=$1 signing=$2 out=$3
cd "$(dirname "$0")/../.."

python3 scripts/release/versions.py --set "$version"
python3 - "$version" <<'PY'
import json, re, sys
from pathlib import Path
version = sys.argv[1]
# the engine inside the app says its own version: the same package, renamed (its code is the same in both versions)
engine = Path("desktop/build/engine-native")
info = json.loads((engine / "engine.json").read_text())
info["version"] = version
(engine / "engine.json").write_text(json.dumps(info, indent=2) + "\n")
(engine / "backend/app/core/config.py").write_bytes(Path("backend/app/core/config.py").read_bytes())
# the update, switched on in this checkout only
features = Path("desktop/platform-features.js")
text = features.read_text()
on, n = re.subn(r"^(const OFF = .*), 'appUpdates'", r"\1", text, flags=re.M)
if n == 1:
    features.write_text(on)
PY
(cd desktop && node -e "if (!require('./platform-features').featureOn('appUpdates', 'darwin')) throw new Error('the update is still off')")

cd desktop
rm -rf dist
if [ "$signing" = apple ]; then
  npm run dist:mac
else
  node build/fetch-runtimes.js
  npx electron-builder --config build/mac/update-test-config.js --mac --arm64 --publish never
fi
mkdir -p "$out"
mv dist/*.dmg dist/*.zip dist/latest-mac.yml "$out/"
cat "$out/latest-mac.yml"
