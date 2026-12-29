#!/bin/bash
# One scenario of docs/macos-test-plan.md on a runner that may have run another one before it
# (.github/workflows/desktop-mac.yml: the scenarios run one after another in ONE job, because every job needs a
# macOS runner of its own and GitHub has few). The runner is first put back to what a fresh one looks like for the
# app: nothing of the app runs, its folders are gone, only the list of models is there.
#   bash .github/scripts/mac-scenario.sh <daily|safety|privacy|endurance>     needs APP and RUNNER_TEMP
set -u -o pipefail
name="$1"
data="$HOME/Library/Application Support/StarkLLM"

# nothing of an earlier scenario runs any more (the app, its engine, Ollama, the recorders of the privacy scenario)
/usr/bin/pkill -9 -f "$APP/Contents/" 2>/dev/null || true
/usr/bin/pkill -9 -f ollama 2>/dev/null || true
/usr/bin/sudo /usr/bin/pkill -INT tcpdump 2>/dev/null || true
/usr/bin/sudo /usr/bin/pkill -INT fs_usage 2>/dev/null || true
sleep 2
# the small disk of the safety scenario
[ -d /Volumes/SmallDisk ] && { /usr/bin/hdiutil detach /Volumes/SmallDisk -force >/dev/null 2>&1 || true; }
# everything the app keeps for the user of this Mac
rm -rf "$data" "$HOME/Library/Caches/StarkLLM" "$HOME/Library/Caches/com.starkllm.desktop" "$HOME/Library/Logs/StarkLLM" \
  "$HOME/Library/Saved Application State/com.starkllm.desktop.savedState" "$HOME/Library/HTTPStorages/com.starkllm.desktop" \
  "$HOME/Documents/StarkLLM Knowledge Base" "$RUNNER_TEMP/letters"
rm -f "$HOME/Library/Preferences/com.starkllm.desktop.plist"
/usr/bin/defaults delete com.starkllm.desktop >/dev/null 2>&1 || true
mkdir -p "$data"
echo '{"text":"qwen2.5:1.5b","embedding":"nomic-embed-text","vision":"qwen2.5:1.5b"}' >"$data/models.json"

PYTHONDONTWRITEBYTECODE=1 "$APP/Contents/Resources/engine-native/runtime/bin/python3" -I -B .github/scripts/mac-letters.py "$RUNNER_TEMP/letters" || exit 1
mkdir -p out
node ".github/scripts/mac-$name.mjs" "$APP" "$RUNNER_TEMP/letters" "$PWD/out/$name" | tee "result-$name.txt"
code=$?
# the engine's logs of this scenario, before the next one removes the folder (uploaded with out/)
mkdir -p "out/$name"
for f in engine.log engine-native.log; do [ -f "$data/$f" ] && cp "$data/$f" "out/$name/$f"; done
{ echo "### $name"; echo; echo '```'; grep '^\[' "result-$name.txt"; echo '```'; } >>"$GITHUB_STEP_SUMMARY"
exit $code
