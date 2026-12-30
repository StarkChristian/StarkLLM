#!/usr/bin/env bash
# Runs several arms of one eval on the SAME runner, one after the other, so they share the CPU: the A/A of the eval
# build (run 52471931206) gave byte-identical answers on the same CPU model and different ones on another model.
#
#   eval/tools/arm_loop.sh "A B C"
#   eval/tools/arm_loop.sh "main:1,2,3 main2:4,5,6 keep:1,2,3"     (3-seed gate: one engine start per seed)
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
#   ENGINE_LOG_GREP  the lines of the engine's log kept in engine-<arm>.log (grep -E, case ignored; default
#              error|traceback|warning)
#   EVAL_TODAY the engine's date, YYYY-MM-DD (default: the UTC date when this loop starts). Every arm's engine starts
#              its clock at 00:05 of that day (libfaketime in the container only), so all arms see the same "today"
#              in the home's dates and the chat's "Today is", also when the run goes past midnight. "off": the real
#              clock.
#   SEEDS      seeds for arms written without ":seeds" (comma or space separated; default none). With seeds, every
#              arm's checkout gets eval/tools/seed_patch.py, and per seed a fresh engine with STARKLLM_EVAL_SEED runs
#              $ARM_RUN with $SEED set (logs engine-<arm>-s<seed>.log). Without seeds, one start as before ($SEED empty).
#   EVAL_TEMPERATURE  STARKLLM_EVAL_TEMPERATURE of the engine with seeds: 0 (default) or "model" (the product's own)
# Every arm runs even when an earlier one failed; the exit code is 1 if any arm failed.
set -u
arms=${1:?usage: arm_loop.sh "A B C"}
: "${MAIN_REF:?}" "${MODEL:?}" "${ARM_PATCH:?}" "${ARM_RUN:?}"
out=${ARM_OUT:-eval-runs}
today=${EVAL_TODAY:-$(date -u +%F)}
mkdir -p "$out"
export API=http://127.0.0.1:8000
failed=""
# one fresh engine of the built image: $1 the seed ("" without seeds), $2 the log name. 0 when $ARM_RUN went well.
engine_run() {
  local seed=$1 log=$2 ok=1 key
  local extra=()
  [ -n "$seed" ] && extra=(-e "STARKLLM_EVAL_SEED=$seed" -e "STARKLLM_EVAL_TEMPERATURE=${EVAL_TEMPERATURE:-0}")
  key=$(openssl rand -hex 32)
  echo "::add-mask::$key"
  docker run -d --name engine --network host --env-file "$ARM_ENV_FILE" \
    -e SECRET_KEY="$key" -e OLLAMA_BASE_URL=http://127.0.0.1:11434 -e STARKLLM_EVAL_BUILD=1 \
    -e DEFAULT_TEXT_MODEL="$MODEL" "${extra[@]}" "${clock[@]}" "starkllm-backend:eval-$ARM" >/dev/null || ok=0
  [ "$ok" = 1 ] && [ "$today" != off ] && echo "engine clock: $(docker exec engine date -u +%F 2>/dev/null) (asked $today)"
  for _ in $(seq 120); do curl -fs "$API/health" >/dev/null && break; sleep 3; done
  curl -fs "$API/health" >/dev/null || ok=0
  [ "$ok" = 1 ] && { SEED="$seed" STARKLLM_EVAL_SECRET="$key" bash -c "$ARM_RUN" || ok=0; }
  docker logs engine 2>&1 | grep -iE "${ENGINE_LOG_GREP:-error|traceback|warning}" | tail -n 2000 > "$out/$log" || true
  docker rm -f engine >/dev/null 2>&1 || true
  [ "$ok" = 1 ]
}

for spec in $arms; do
  ARM=${spec%%:*}
  seeds=$( { [ "$spec" != "$ARM" ] && echo "${spec#*:}"; } || echo "${SEEDS:-}")
  seeds=${seeds//,/ }
  export ARM
  echo "::group::arm $ARM${seeds:+ seeds $seeds}"
  export ARM_ENV_FILE="$out/engine-env-$ARM.txt"
  : > "$ARM_ENV_FILE"
  { grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ *//'; nproc; } > "$out/cpu-$ARM.txt"
  ok=1
  rm -rf backend && git checkout "$MAIN_REF" -- backend || ok=0
  [ "$ok" = 1 ] && { grep -q 'STARKLLM_EVAL_BUILD' backend/app/core/eval_build.py || { echo "no eval build in $MAIN_REF"; ok=0; }; }
  [ "$ok" = 1 ] && { bash -c "$ARM_PATCH" || ok=0; }
  [ "$ok" = 1 ] && [ -n "$seeds" ] && { python3 eval/tools/seed_patch.py backend/app/core/eval_build.py || ok=0; }
  [ "$ok" = 1 ] && git diff --stat "$MAIN_REF" -- backend
  [ "$ok" = 1 ] && { docker build -q -t "starkllm-backend:eval-$ARM" ./backend >/dev/null || ok=0; }
  clock=()
  if [ "$ok" = 1 ] && [ "$today" != off ]; then
    printf 'FROM starkllm-backend:eval-%s\nRUN apt-get update -qq && apt-get install -y -qq --no-install-recommends faketime >/dev/null && rm -rf /var/lib/apt/lists/*\n' "$ARM" \
      | docker build -q -t "starkllm-backend:eval-$ARM" - >/dev/null || ok=0
    clock=(-e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e "FAKETIME=@$today 00:05:00"
           -e FAKETIME_DONT_FAKE_MONOTONIC=1)
  fi
  if [ "$ok" = 1 ]; then
    if [ -z "$seeds" ]; then
      engine_run "" "engine-$ARM.log" || ok=0
    else
      for s in $seeds; do engine_run "$s" "engine-$ARM-s$s.log" || ok=0; done
    fi
  fi
  [ "$ok" = 1 ] || failed="$failed $ARM"
  echo "::endgroup::"
  echo "arm $ARM: $([ "$ok" = 1 ] && echo done || echo FAILED)"
done
git checkout "$MAIN_REF" -- backend >/dev/null 2>&1 || true
[ -z "$failed" ] || { echo "failed arms:$failed"; exit 1; }
