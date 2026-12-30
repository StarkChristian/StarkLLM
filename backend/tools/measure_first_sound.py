"""How soon the first sentence of an answer is heard: Piper with a process per part (before J4) against the voice kept
loaded (services/piper_worker.py). Every voice that is installed reads the same three short parts, as Talk mode asks for
them one after the other; the times come from voice_service.last_timing.

    cd backend && python -m tools.measure_first_sound            # the built-in voices
    cd backend && python -m tools.measure_first_sound --voices de_DE-thorsten-medium --rounds 3

Never downloads anything and needs no network (run it with `docker run --network none`). Prints one JSON line per voice
and way of speaking, then a short table. Nothing here is part of the app.
"""
import argparse
import json
import os
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services import piper_worker, voice_service as V  # noqa: E402

PARTS = {
    "de": ["Gern, ich schaue mir den Brief an.", "Die Frist endet am 31. M\u00e4rz.", "Soll ich eine kurze Antwort entwerfen?"],
    "en": ["Sure, I will look at the letter.", "The deadline is the 31st of March.", "Shall I draft a short reply for you?"],
    "fr": ["Bien s\u00fbr, je regarde la lettre.", "Le d\u00e9lai se termine le 31 mars.", "Voulez-vous une courte r\u00e9ponse ?"],
    "es": ["Claro, miro la carta.", "El plazo termina el 31 de marzo.", "\u00bfQuiere que escriba una respuesta corta?"],
    "it": ["Certo, guardo la lettera.", "Il termine scade il 31 marzo.", "Vuole che scriva una breve risposta?"],
    "tr": ["Tabii, mektuba bak\u0131yorum.", "S\u00fcre 31 Mart'ta doluyor.", "K\u0131sa bir cevap yazay\u0131m m\u0131?"],
}


WAYS = ("process", "worker", "warmed")     # before J4; the voice loaded at the first part; loaded when Talk mode opened


def loaded(seconds: float = 60) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end and not all(w.load_ms is not None for w in piper_worker.POOL._workers.values()):
        time.sleep(0.05)


def measure(voice: str, parts: list, way: str) -> dict:
    os.environ["STARKLLM_PIPER_WORKER"] = "0" if way == "process" else "1"
    piper_worker.POOL.close_all()        # each round starts cold
    service = V.VoiceService()
    if way == "warmed":
        service.prepare_voice(voice)
        loaded()
    times, paths, memory = [], [], 0
    with tempfile.TemporaryDirectory() as folder:
        for n, part in enumerate(parts):
            service.synthesize(part, os.path.join(folder, f"{n}.wav"), voice)
            times.append(service.last_timing["total_ms"])
            paths.append(service.last_timing["path"])
            memory = max(memory, service.last_timing.get("worker_mb") or 0)
    piper_worker.POOL.close_all()
    return {"voice": voice, "way": way, "first_ms": times[0], "next_ms": times[1:], "paths": paths, "worker_mb": memory}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--voices", nargs="*", help="voice ids (default: the voices installed for the languages above)")
    parser.add_argument("--rounds", type=int, default=2)
    args = parser.parse_args()
    voices = args.voices or [v["id"] for v in V.available_voices() if V._voice_language(v["id"]) in PARTS]
    rows = []
    for voice in voices:
        parts = PARTS.get(V._voice_language(voice), PARTS["en"])
        for way in WAYS:
            runs = [measure(voice, parts, way) for _ in range(args.rounds)]
            for run in runs:
                print(json.dumps(run))
            rows.append((voice, way, statistics.median(r["first_ms"] for r in runs),
                         statistics.median(t for r in runs for t in r["next_ms"]), max(r["worker_mb"] for r in runs)))
    # worker MB: the most memory one kept-running voice used (0 for "process", where nothing stays running)
    print(f"\n{'voice':28} {'way':8} {'first part ms':>14} {'next parts ms':>14} {'worker MB':>10}")
    for voice, way, first, rest, memory in rows:
        print(f"{voice:28} {way:8} {first:14.0f} {rest:14.0f} {memory:10d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
