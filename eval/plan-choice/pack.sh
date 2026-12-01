#!/bin/sh
# The zip for the test laptop: the desktop app's source and this evaluation at the current commit.
#   eval/plan-choice/pack.sh [folder]
set -e
cd "$(dirname "$0")/../.."
out="${1:-.}"
mkdir -p "$out"
sha=$(git rev-parse HEAD)
git diff --quiet HEAD || { echo 'there are changes that are not committed' >&2; exit 1; }
git archive --format=zip --prefix=starkllm-eval-plans/ --add-virtual-file="starkllm-eval-plans/COMMIT.txt:$sha" \
  -o "$out/starkllm-eval-plans.zip" HEAD desktop eval/plan-choice LICENSE NOTICE
sha256sum "$out/starkllm-eval-plans.zip"
