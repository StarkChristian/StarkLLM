#!/bin/zsh
# The iOS check of .github/workflows/ios.yml, run on our own Mac (owner's decision of 15 Dec: no paid GitHub runner).
# It tests the commit that is checked out and, with a pull request number, posts the result there as a comment.
#
#   mobile/ios/scripts/mac-check.sh            # run only
#   mobile/ios/scripts/mac-check.sh 551        # run and comment on pull request 551
#
# The Simulators: by name in IPHONE_SIM / IPAD_SIM (default iPhone 17, iPad Pro 11-inch (M5)), picked on the newest
# iOS that has them by scripts/ci-simulator.py.
# The relay tests of StarkLink need Node.js (STARKLLM_NODE or node on the PATH); without it they are skipped, and
# the comment says so.
set -u
cd "${0:A:h}/.."
PR="${1:-}"
OUT="${TMPDIR:-/tmp}/starkllm-mac-check"
mkdir -p "$OUT"
SHA=$(git rev-parse HEAD)
XCODE=$(xcodebuild -version | head -1)

if command -v xcodegen >/dev/null; then xcodegen generate -q
elif [ -x ~/bin/xcodegen ]; then ~/bin/xcodegen generate -q
else echo "xcodegen not found"; exit 2; fi

IPHONE=$(python3 scripts/ci-simulator.py iPhone "${IPHONE_SIM:-iPhone 17}" "" 2>/dev/null)
IPAD=$(python3 scripts/ci-simulator.py iPad "${IPAD_SIM:-iPad Pro 11-inch (M5)}" "" 2>/dev/null)

typeset -a rows
fails=0
step() { # name log command...
  local name=$1 log=$2; shift 2
  "$@" >"$OUT/$log" 2>&1
  local rc=$?
  local counts=$(grep -hoE "Test run with [0-9]+ tests? in [0-9]+ suites? (passed|failed)|Executed [1-9][0-9]* tests?, with [0-9]+ failures?" "$OUT/$log" | sed -E 's/Test run with //' | sort -u | paste -sd ';' - | sed 's/;/; /g')
  local skipped=$(grep -c "skipped: \"Node.js not found" "$OUT/$log")
  [ $rc -ne 0 ] && fails=$((fails + 1))
  rows+=("| $name | $([ $rc -eq 0 ] && echo PASS || echo FAIL) | ${counts:-none}$([ "$skipped" -gt 0 ] && echo "; Node.js missing: relay tests skipped") |")
  echo "$name: $([ $rc -eq 0 ] && echo PASS || echo "FAIL (log: $OUT/$log)")"
}

rm -rf build/MacCheck
step "Unit tests, iPhone (${IPHONE_SIM:-iPhone 17})" iphone.log xcodebuild test -project StarkLLM.xcodeproj -scheme StarkLLM -destination "$IPHONE" -derivedDataPath build/MacCheck
step "Unit tests, iPad (${IPAD_SIM:-iPad Pro 11-inch (M5)})" ipad.log xcodebuild test -project StarkLLM.xcodeproj -scheme StarkLLM -destination "$IPAD" -derivedDataPath build/MacCheck
step "Low screen, right to left" rtl.log xcodebuild test-without-building -project StarkLLM.xcodeproj -scheme StarkLLM -destination "$IPHONE" -derivedDataPath build/MacCheck -only-testing:StarkLLMTests/LowScreenTests -testLanguage fa
# every control on every screen has a text and is large enough to touch
step "Accessibility of the controls" controls.log xcodebuild test -project StarkLLM.xcodeproj -scheme StarkLLMAudit -destination "$IPHONE" -derivedDataPath build/MacCheck -only-testing:StarkLLMUITests/ControlsTests
# Node.js where RelayTests looks for it too; the relay's packages as in CI (npm ci)
for n in "${STARKLLM_NODE:-}" "$(command -v node)" ~/tools/node/bin/node /opt/homebrew/bin/node /usr/local/bin/node; do
  [ -n "$n" ] && [ -x "$n" ] && { export STARKLLM_NODE="$n"; break; }
done
if [ -n "${STARKLLM_NODE:-}" ]; then
  (cd ../../relay && PATH="${STARKLLM_NODE:h}:$PATH" npm ci --no-audit --no-fund >"$OUT/npm.log" 2>&1) || echo "npm ci failed: $OUT/npm.log"
  NODE_VERSION=$("$STARKLLM_NODE" --version)
fi
step "StarkCore package" core.log zsh -c "cd Packages/StarkCore && swift test"
step "StarkLink package" link.log zsh -c "cd Packages/StarkLink && swift test"

verdict=$([ $fails -eq 0 ] && echo PASS || echo FAIL)
body="### iOS check on our own Mac: $verdict

Commit \`$SHA\`, $XCODE, $(sw_vers -productName) $(sw_vers -productVersion), Node.js ${NODE_VERSION:-missing}.

| Step | Result | Tests |
|---|---|---|
${(F)rows}

Run with \`mobile/ios/scripts/mac-check.sh\`; it runs the steps of the \`ios\` workflow, whose GitHub job is skipped (no macOS runner)."
print -r -- "$body" >"$OUT/comment.md"
echo "$verdict; summary in $OUT/comment.md"
if [ -n "$PR" ]; then gh pr comment "$PR" --body-file "$OUT/comment.md"; fi
[ $fails -eq 0 ]
