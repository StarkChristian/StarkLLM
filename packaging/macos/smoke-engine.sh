#!/bin/bash
# Shows that the macOS engine package (build-engine.sh) runs on its own: unpacked into a new folder, started with an
# empty environment (no Homebrew, no other Python), fully offline, with the open-files limit of an app started from the
# Finder (256). Then: /health with German OCR, web UI, database, the German OCR sample, ChromaDB, Piper -> Whisper, and
# a downloaded OCR language. The last two fetch their model once, as on Windows.
#   packaging/macos/smoke-engine.sh <StarkLLM-engine-...-mac-arm64.tar.gz>
set -euo pipefail

ARCHIVE=${1:?engine package}
PORT=${PORT:-8765}
ROOT=$(mktemp -d)
DIR=$ROOT/unpacked
USER_DIR=$ROOT/user-StarkLLM
mkdir -p "$DIR" "$USER_DIR" "$ROOT/kb" "$ROOT/home" "$ROOT/pycache"
/usr/bin/tar -xzf "$ARCHIVE" -C "$DIR"
PY=$DIR/runtime/bin/python3
CLEAN=(env -i PATH=/usr/bin:/bin "HOME=$ROOT/home" "TMPDIR=${TMPDIR:-/tmp}" "PYTHONPYCACHEPREFIX=$ROOT/pycache")
# As the desktop app starts it (native-engine.js): not -I, because a child that Python starts itself (multiprocessing)
# takes -I over, then ignores PYTHONPYCACHEPREFIX and writes its bytecode into the package.
RUN=("$PY" -s -P -X utf8 -u)
file_list() { (cd "$DIR" && find . -type f | sort); }
file_list >"$ROOT/before.txt"

echo "== the engine starts, fully offline"
(
  ulimit -Sn 256
  cd "$USER_DIR"
  exec "${CLEAN[@]}" STARKLLM_STATIC_DIR="$DIR/ui" KB_DATA_DIR="$ROOT/kb" OLLAMA_BASE_URL=http://127.0.0.1:11434 \
    SECRET_KEY=ci-only-secret STARKLLM_OFFLINE=1 STARKLLM_CODE_RUNNER=off STARKLLM_PYCACHE="$ROOT/pycache" \
    "${RUN[@]}" "$DIR/backend/serve_native.py" --port "$PORT"
) >"$ROOT/engine.log" 2>&1 &
ENGINE=$!
trap 'kill $ENGINE 2>/dev/null || true' EXIT
START=$SECONDS
HEALTH=
for _ in $(seq 1 150); do
  kill -0 $ENGINE 2>/dev/null || break
  HEALTH=$(curl -fsS "http://127.0.0.1:$PORT/health" 2>/dev/null) && break
  sleep 2
done
tail -20 "$ROOT/engine.log"
[ -n "$HEALTH" ] || { echo "the engine from the package did not answer" >&2; exit 1; }
echo "answered after $((SECONDS - START)) s: $HEALTH"
echo "$HEALTH" | "$PY" -I -B -c 'import json,sys; o=json.load(sys.stdin)["ocr"]; sys.exit(0 if o["available"] and "deu" in o["languages"] else 1)' || { echo "no German OCR" >&2; exit 1; }
curl -fsS "http://127.0.0.1:$PORT/" | grep -q '<title>StarkLLM</title>' || { echo "the web UI is not served" >&2; exit 1; }
[ -f "$USER_DIR/data/starkllm.db" ] || { echo "the database is not in the user folder" >&2; exit 1; }
grep 'open files limit' "$ROOT/engine.log" || { echo "the open-files limit was not raised" >&2; exit 1; }
echo "memory of the engine: $(($(ps -o rss= -p $ENGINE) / 1024)) MB"
kill $ENGINE
wait $ENGINE 2>/dev/null || true
if [ -s "$USER_DIR/data/network_log.jsonl" ]; then
  cat "$USER_DIR/data/network_log.jsonl"
  echo "the engine tried to reach the internet while fully offline" >&2
  exit 1
fi
echo "fully offline: no connection attempt"

TESS=(STARKLLM_TESSERACT="$DIR/tesseract/tesseract" TESSDATA_PREFIX="$DIR/tesseract/tessdata")
cd "$ROOT/home"
echo "== OCR reads the German sample exactly"
"${CLEAN[@]}" "${TESS[@]}" "${RUN[@]}" -m app.services.ocr_service

echo "== ChromaDB, Piper, PDF, voice input and pandas load; ChromaDB adds and finds"
"${CLEAN[@]}" "${RUN[@]}" - "$ROOT/chroma" <<'PY'
import sys
import chromadb
c = chromadb.PersistentClient(path=sys.argv[1])
col = c.get_or_create_collection("check")
col.add(ids=["1", "2"], documents=["Rechnung Stadtwerke", "invoice"], embeddings=[[0.1, 0.2, 0.3], [0.3, 0.2, 0.1]])
assert col.count() == 2
r = col.query(query_embeddings=[[0.1, 0.2, 0.3]], n_results=1)
assert r["ids"][0] == ["1"], r
from piper_tts import PiperVoice
import importlib.metadata as md
t = [f for f in md.distribution('piper-tts').files if f.name == 'COPYING' and 'licenses' in f.parts]
assert t and 'GNU GENERAL PUBLIC LICENSE' in t[0].read_text(encoding='utf-8'), 'the GPL text of piper-tts is not in the package'
import pypdfium2, faster_whisper, av, pandas, numpy
# the time zones of "what time is it in Tehran" (backend/app/services/world_time.py), from the package and not from macOS
import tzdata, zoneinfo
from datetime import datetime, timedelta
zoneinfo.reset_tzpath([])
assert datetime(2026, 7, 1, tzinfo=zoneinfo.ZoneInfo("Asia/Tehran")).utcoffset() == timedelta(hours=3, minutes=30)
print("ok")
PY

echo "== voice: Piper speaks German, Whisper reads it back"
"${CLEAN[@]}" "${RUN[@]}" -m app.services.voice_service

echo "== one more OCR language, the way Settings adds it (Portuguese: the app's own languages are bundled)"
"${CLEAN[@]}" "${TESS[@]}" "${RUN[@]}" -c "from app.services import ocr_languages as o; from app.services.ocr_service import OcrService; o.install('nld'); o.save(['eng', 'deu', 'nld']); st = OcrService().status(); print(st); assert set(st['languages']) >= {'eng', 'deu', 'nld'}, st; assert set(st['installed']) >= {'fra', 'spa', 'ita', 'por', 'tur', 'ara', 'fas', 'chi_sim', 'jpn'}, st"
[ -e "$ROOT/home/data/tessdata/deu.traineddata" ] || { echo "the bundled German data is not next to the downloaded pack" >&2; exit 1; }

echo "== nothing was written into the package (it would break the signature of the app)"
file_list >"$ROOT/after.txt"
diff "$ROOT/before.txt" "$ROOT/after.txt"
echo "the engine package works on its own"
