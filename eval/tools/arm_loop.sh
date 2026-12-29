#!/usr/bin/env bash
# Runs several arms of one eval on the SAME runner, one after the other, so they share the CPU: the A/A of the eval
# build (run 52471931206) gave byte-identical answers on the same CPU model and different ones on another model.
#
#   eval/tools/arm_loop.sh "A B C"
#
# Per arm: backend/ is put back to $MAIN_REF, $ARM_PATCH changes it for the arm, the engine image is built, a fresh
# engine (eval build: STARKLLM_EVAL_BUILD=1, its own new key, no data of an earlier arm) is started, $ARM_RUN asks the
# questions, the engine is removed. Ollama (127.0.0.1:11434, started by the job) stays up for every arm.
#
# Environment:
#   MAIN_REF   the engine commit (must hold the eval build)
#   MODEL      the answer model (DEFAULT_TEXT_MODEL of the engine)
#   ARM_PATCH  shell command run per arm from the repository root with $ARM set; it may change backend/ (or check
#              out another ref into it) and may write extra engine settings (NAME=value lines) to "$ARM_ENV_FILE"
#   ARM_RUN    shell command run per arm with $ARM, $API and $STARKLLM_EVAL_SECRET set
#   ARM_OUT    folder for cpu-<arm>.txt and engine-<arm>.log (default eval-runs)
# Every arm runs even when an earlier one failed; the exit code is 1 if any arm failed.
set -u
arms=${1:?usage: arm_loop.sh "A B C"}
: "${MAIN_REF:?}" "${MODEL:?}" "${ARM_PATCH:?}" "${ARM_RUN:?}"
out=${ARM_OUT:-eval-runs}
mkdir -p "$out"
export API=http://127.0.0.1:8000
failed=""
for ARM in $arms; do
  export ARM
  echo "::group::arm $ARM"
  export ARM_ENV_FILE="$out/engine-env-$ARM.txt"
  : > "$ARM_ENV_FILE"
  { grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ *//'; nproc; } > "$out/cpu-$ARM.txt"
  ok=1
  rm -rf backend && git checkout "$MAIN_REF" -- backend || ok=0
  [ "$ok" = 1 ] && { grep -q 'STARKLLM_EVAL_BUILD' backend/app/core/eval_build.py || { echo "no eval build in $MAIN_REF"; ok=0; }; }
  [ "$ok" = 1 ] && { bash -c "$ARM_PATCH" || ok=0; }
  [ "$ok" = 1 ] && git diff --stat "$MAIN_REF" -- backend
  [ "$ok" = 1 ] && { docker build -q -t "starkllm-backend:eval-$ARM" ./backend >/dev/null || ok=0; }
  if [ "$ok" = 1 ]; then
    key=$(openssl rand -hex 32)
    echo "::add-mask::$key"
    docker run -d --name engine --network host --env-file "$ARM_ENV_FILE" \
      -e SECRET_KEY="$key" -e OLLAMA_BASE_URL=http://127.0.0.1:11434 -e STARKLLM_EVAL_BUILD=1 \
      -e DEFAULT_TEXT_MODEL="$MODEL" "starkllm-backend:eval-$ARM" >/dev/null || ok=0
    for _ in $(seq 120); do curl -fs "$API/health" >/dev/null && break; sleep 3; done
    curl -fs "$API/health" >/dev/null || ok=0
    [ "$ok" = 1 ] && { STARKLLM_EVAL_SECRET="$key" bash -c "$ARM_RUN" || ok=0; }
    docker logs engine 2>&1 | grep -iE "error|traceback|warning" | tail -n 200 > "$out/engine-$ARM.log" || true
    docker rm -f engine >/dev/null 2>&1 || true
  fi
  [ "$ok" = 1 ] || failed="$failed $ARM"
  echo "::endgroup::"
  echo "arm $ARM: $([ "$ok" = 1 ] && echo done || echo FAILED)"
done
git checkout "$MAIN_REF" -- backend >/dev/null 2>&1 || true
[ -z "$failed" ] || { echo "failed arms:$failed"; exit 1; }
