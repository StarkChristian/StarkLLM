"""Two measurements for the TinyASR plan of 2.11 (sections 3.3 and 4), next to tools/measure_tinyasr.py, on the same
FLEURS recordings (Google, CC BY 4.0) and TinyASR's pinned library and files:

pauses: does TinyASR's end-of-turn head stop Talk from sending a turn early at a thinking pause ("Send when I stop
    speaking")? Each recording gets a pause of 0.4 to 1.5 s in the middle of its sentence (room tone at the
    recording's own level) and 3 s of room tone at the end. Where the turn ends is decided as Talk decides it
    (turn_detection.TurnTracker: Silero VAD frames, a short pause of 0.3 s where an "ender" may end the turn, a long
    pause that always ends it), with four enders:
      text-whisper  turn_text.finished on what whisper "base" writes of the sound so far (2.10)
      text-tinyasr  turn_text.finished on TinyASR's live text so far
      eou-ask       TinyASR's end-of-turn head, read once at the short pause, as the ender hook reads a model
      eou-any       the head's first "the sentence ends" during the pause, whenever it comes
    and long pauses of 0.8, 1.2, 1.6 and 2.0 s. A turn that ends before the last pause was sent early.

noise: room noise and a television 5, 10 and 20 dB below the speech (de, en, fa, ar): TinyASR's word errors, and
    whisper base, small and large-v3-turbo in English; with a simple noise estimate per recording (Silero VAD's speech
    against its pauses), to choose when English falls back to whisper.

A measurement only (.github/workflows/tinyasr-next.yml, on its own branch): nothing here is part of the app.

    python -m tools.measure_tinyasr clips --clips 12 --out clips.npz
    python -m tools.measure_tinyasr packs --packs packs
    python -m tools.measure_tinyasr_next pauses --lib libtinyasr.so --packs packs --out pauses.json
    python -m tools.measure_tinyasr_next noise --lib libtinyasr.so --packs packs --out noise.json
    python -m tools.measure_tinyasr_next table pauses.json noise.json
"""
import argparse
import ctypes
import json
import os
import sys

import numpy as np

from app.services import turn_detection as td
from app.services import turn_text
from tools import measure_speech_models as msm
from tools import measure_tinyasr as mt

RATE = mt.RATE
PAUSES = (0.4, 0.7, 1.0, 1.5)       # the thinking pause put into the middle of the sentence
LONG = (0.8, 1.2, 1.6, 2.0)         # the pause that always ends a turn (2.10: 0.8 s, Persian 1.2 s)
LEAD, TAIL = 0.3, 3.0               # room tone before the speech and after it
ENDERS = ("text-whisper", "text-tinyasr", "eou-ask", "eou-any")
DBS = (5, 10, 20)
FALLBACK = (10, 15, 20, 25, 30)     # estimated dB below which English would fall back to whisper
SLACK = 0.15                        # TinyASR's own VAD may see a pause a little earlier than ours


# ------------------------------------------------------------------------------------------------ sound

def frame_levels(sound):
    n = len(sound) // td.FRAME
    frames = sound[: n * td.FRAME].reshape(n, td.FRAME)
    return np.sqrt(np.mean(frames * frames, axis=1))


def room_tone(sound, seconds, seed):
    """Room-like noise at the recording's own quiet level (its quietest tenth), so a pause sounds like a pause."""
    level = max(float(np.percentile(frame_levels(sound), 10)), 1e-4)
    rng = np.random.default_rng(seed)
    n = max(1, int(seconds * RATE))
    spectrum = np.fft.rfft(rng.normal(0, 1, n))
    spectrum /= np.sqrt(np.maximum(np.arange(len(spectrum)), 50))
    noise = np.fft.irfft(spectrum, n)
    return (noise * level / max(float(np.sqrt(np.mean(noise ** 2))), 1e-9)).astype(np.float32)


def speech_probs(sound):
    """Silero VAD per 32 ms frame, as TurnTracker reads it (a fresh detector per recording)."""
    detector = td.make_detector()
    n = len(sound) // td.FRAME
    return [detector(sound[i * td.FRAME:(i + 1) * td.FRAME]) for i in range(n)], type(detector).__name__


def pauses_of(probs):
    """[(start s, length s)] of the pauses after speech started, as TurnTracker._decide sees them (the last one is
    the pause after the last speech)."""
    speaking, speech, silence, start, out = False, 0, 0, 0, []
    for i, p in enumerate(probs):
        if not speaking:
            speech = speech + 1 if p >= td.THRESHOLD else 0
            speaking = speech >= max(1, round(td.MIN_SPEECH * RATE / td.FRAME))
            continue
        if p >= td.RELEASE:
            if silence:
                out.append((start, silence))
            silence = 0
            continue
        if silence == 0:
            start = i
        silence += 1
    if speaking and silence:
        out.append((start, silence))
    step = td.FRAME / RATE
    return [(round(s * step, 3), round(n * step, 3)) for s, n in out]


# ------------------------------------------------------------------------------------------------ TinyASR live

def live_events(lib, models, language, sound):
    """[(audio second the push ended at, events)] of a live session, 100 ms at a time."""
    err = ctypes.create_string_buffer(512)
    s = lib.tinyasr_session_new(models, language.encode(), None, 0, 0, err, len(err))
    if not s:
        raise RuntimeError(err.value.decode())
    step, out = int(mt.CHUNK * RATE), []
    keep, _ = mt.as_floats(sound)
    for at in range(0, len(keep), step):
        piece, ptr = mt.as_floats(keep[at:at + step])
        got = lib.tinyasr_session_push(s, ptr, len(piece))
        out.append(((at + len(piece)) / RATE, json.loads(got.decode()) if got else []))
    lib.tinyasr_session_free(s)
    return out


def timed_words(pushes):
    return [(w["text"], w["start"], w["end"]) for _, events in pushes for e in events if e.get("type") == "commit"
            for w in e.get("words") or [] if w.get("text", "").strip()]


def texts_and_eous(pushes):
    """[(second, live text so far)] and [(second, p)] of the end-of-turn head."""
    committed, partial, texts, eous = [], [], [], []
    for second, events in pushes:
        for e in events:
            kind = e.get("type")
            if kind == "commit":
                committed += [w["text"] for w in e.get("words") or []]
                partial = []
            elif kind == "partial":
                partial = [w["text"] for key in ("open", "tail") for w in e.get(key) or []]
            elif kind == "eou":
                eous.append((second, float(e.get("p", 0.0))))
        texts.append((second, " ".join(w.strip() for w in committed + partial if w.strip())))
    return texts, eous


def text_at(texts, second):
    found = ""
    for at, text in texts:
        if at > second + 1e-6:
            break
        found = text
    return found


def with_pause(sound, words, pause, seed):
    """The recording with a pause between its middle words, room tone before and after; None if too few words."""
    if len(words) < 4:
        return None
    k = len(words) // 2
    cut = int(RATE * (words[k - 1][2] + words[k][1]) / 2)
    if not 0 < cut < len(sound):
        return None
    parts = [room_tone(sound, LEAD, seed), sound[:cut], room_tone(sound, pause, seed + 1), sound[cut:],
             room_tone(sound, TAIL, seed + 2)]
    return np.concatenate(parts).astype(np.float32), LEAD + cut / RATE


# ------------------------------------------------------------------------------------------------ deciding

def end_of_turn(pauses, says, long):
    """(pause index, seconds into it) where the turn ends; says(i, start, length) -> seconds into the pause at which
    the ender ends it, or None."""
    for i, (start, length) in enumerate(pauses):
        if length < td.SHORT_PAUSE:
            continue
        early = says(i, start, length)
        if early is not None:
            early = max(td.SHORT_PAUSE, early)
        when = min(x for x in (early, long) if x is not None)
        if when <= length:
            return i, round(when, 3)
    return None


def enders(language, pauses, texts, eous, whisper_text):
    def eou_in(start, length):
        return [(t - start, p) for t, p in eous if start - SLACK <= t < start + length]

    def text_whisper(i, start, length):
        return td.SHORT_PAUSE if turn_text.finished(whisper_text(start + td.SHORT_PAUSE), language) else None

    def text_tinyasr(i, start, length):
        return td.SHORT_PAUSE if turn_text.finished(text_at(texts, start + td.SHORT_PAUSE), language) else None

    def eou_ask(i, start, length):
        seen = [p for t, p in eou_in(start, length) if t <= td.SHORT_PAUSE + mt.CHUNK]
        return td.SHORT_PAUSE if seen and seen[-1] > 0.5 else None

    def eou_any(i, start, length):
        sure = [t for t, p in eou_in(start, length) if p > 0.5]
        return sure[0] if sure else None

    return {"text-whisper": text_whisper, "text-tinyasr": text_tinyasr, "eou-ask": eou_ask, "eou-any": eou_any}


def measure_pauses(lib_path, packs, clips, threads):
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    whisper = WhisperModel(download_model("base"), device="cpu", compute_type="int8")
    lib = mt.library(lib_path)
    vad = os.path.join(packs, "silero_vad.onnx").encode()
    result = {"engine": "tinyasr", "version": lib.tinyasr_version(), **mt.system(), "pauses": list(PAUSES),
              "long": list(LONG), "short": td.SHORT_PAUSE, "rows": []}
    by_pack = {}
    for language in clips:
        by_pack.setdefault(mt.PACKS[language], []).append(language)
    for pack, languages in by_pack.items():
        err = ctypes.create_string_buffer(512)
        models = lib.tinyasr_load_file(os.path.join(packs, f"{pack}.tzf").encode(), vad, err, len(err))
        if not models:
            raise RuntimeError(f"{pack}: {err.value.decode()}")
        lib.tinyasr_set_threads(models, threads)
        for language in languages:
            for c, (sound, _) in enumerate(clips[language]):
                words = timed_words(live_events(lib, models, language, sound))
                for pause in PAUSES:
                    made = with_pause(sound, words, pause, 1000 * c + int(pause * 10))
                    if made is None:
                        continue
                    audio, gap_at = made
                    probs, detector = speech_probs(audio)
                    pauses = pauses_of(probs)
                    if not pauses:
                        continue
                    texts, eous = texts_and_eous(live_events(lib, models, language, audio))
                    cache = {}

                    def whisper_text(second, audio=audio, cache=cache):
                        key = round(second, 2)
                        if key not in cache:
                            cache[key] = msm.write(whisper, audio[: int(second * RATE)], language=language,
                                                   beam_size=1, vad_filter=False)[0]
                        return cache[key]

                    says = enders(language, pauses, texts, eous, whisper_text)
                    row = {"language": language, "clip": c, "pause": pause, "gap_at": round(gap_at, 2),
                           "detector": detector, "pauses": pauses, "eou": [[round(t, 2), round(p, 3)] for t, p in eous],
                           "ends": {}}
                    for name in ENDERS:
                        for long in LONG:
                            got = end_of_turn(pauses, says[name], long)
                            row["ends"][f"{name}@{long}"] = list(got) if got else None
                    result["rows"].append(row)
            print(language, sum(r["language"] == language for r in result["rows"]), "rows", flush=True)
        lib.tinyasr_free(models)
    return result


# ------------------------------------------------------------------------------------------------ noise

def noise_estimate(sound):
    """dB of the speech above the room: the mean power of Silero's speech frames against its pause frames."""
    probs, _ = speech_probs(sound)
    power = frame_levels(sound)[: len(probs)] ** 2
    probs = np.array(probs)
    speech, room = power[probs >= td.THRESHOLD], power[probs < td.RELEASE]
    if len(speech) < 3 or len(room) < 3:
        room = np.array([np.percentile(power, 10)])
        speech = speech if len(speech) >= 3 else np.array([np.percentile(power, 90)])
    return round(float(10 * np.log10(max(float(np.mean(speech)), 1e-12) / max(float(np.mean(room)), 1e-12))), 1)


def conditions(clips, everything):
    """{"quiet": {lang: [(sound, text)]}, "room-10": ..., "tv-10": ...} for the noisy languages."""
    sets = {"quiet": {c: clips[c] for c in mt.NOISY if c in clips}}
    for db in DBS:
        for kind, by in mt.noisy_sets(clips, everything, db).items():
            sets[f"{kind}-{db}"] = by
    return sets


def measure_noise(lib_path, packs, clips, everything, threads, beam):
    lib = mt.library(lib_path)
    vad = os.path.join(packs, "silero_vad.onnx").encode()
    sets = conditions(clips, everything)
    result = {"dbs": list(DBS), **mt.system(), "estimate": {}, "tinyasr": {}, "whisper": {}}
    for language in mt.NOISY:
        if language not in clips:
            continue
        pack = mt.PACKS[language]
        err = ctypes.create_string_buffer(512)
        models = lib.tinyasr_load_file(os.path.join(packs, f"{pack}.tzf").encode(), vad, err, len(err))
        lib.tinyasr_set_threads(models, threads)
        for name, by in sets.items():
            items = by.get(language, [])
            result["estimate"].setdefault(name, {})[language] = [noise_estimate(s) for s, _ in items]
            result["tinyasr"].setdefault(name, {})[language] = [
                list(mt.wer_of(language, [(t, mt.file_pass(lib, models, language, s, beam)[0])])) for s, t in items]
        lib.tinyasr_free(models)
        print(language, {n: round(100 * sum(e for e, _ in v[language]) / max(1, sum(w for _, w in v[language])), 1)
                         for n, v in result["tinyasr"].items() if language in v}, flush=True)
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    msm.BY_LETTER.update(mt.BY_LETTER)
    for model_name in ("base", "small", "large-v3-turbo"):
        model = WhisperModel(download_model(model_name), device="cpu", compute_type="int8")
        for name, by in sets.items():
            got = []
            for s, t in by.get("en", []):
                text = msm.write(model, s, window=msm.short_window(s), beam_size=5, language="en")[0]
                model.feature_extractor(np.zeros(RATE, dtype=np.float32), chunk_length=30)
                got.append(list(mt.wer_of("en", [(t, text)])))
            result["whisper"].setdefault(model_name, {})[name] = got
        print(model_name, {n: round(100 * sum(e for e, _ in v) / max(1, sum(w for _, w in v)), 1)
                           for n, v in result["whisper"][model_name].items()}, flush=True)
        del model
    return result


# ------------------------------------------------------------------------------------------------ tables

def pct(a, b):
    return f"{round(100 * a / b)} %" if b else "-"


def pause_table(data):
    rows = data["rows"]
    print(f"## Early sends at a thinking pause ({len(rows)} recordings, {data['system']})\n")
    print("A turn is early when it ends before the last pause; delay: median seconds into the last pause.\n")
    print("| ender | long pause | " + " | ".join(f"early at {p} s" for p in data["pauses"]) + " | early at any | delay |")
    print("|---|---|" + "---|" * (len(data["pauses"]) + 2))

    def outcome(row, key):
        got = row["ends"].get(key)
        last = len(row["pauses"]) - 1
        return (got is not None and got[0] < last), (got[1] if got and got[0] == last else None)

    for name in ENDERS:
        for long in data["long"]:
            key = f"{name}@{long}"
            cells, early_all, delays = [], 0, []
            for p in data["pauses"]:
                these = [r for r in rows if r["pause"] == p]
                early = sum(outcome(r, key)[0] for r in these)
                cells.append(pct(early, len(these)))
            for r in rows:
                e, d = outcome(r, key)
                early_all += e
                if d is not None:
                    delays.append(d)
            delay = round(float(np.median(delays)), 2) if delays else "-"
            print(f"| {name} | {long} | " + " | ".join(cells) + f" | {pct(early_all, len(rows))} | {delay} |")
    print("\n2.10 is text-whisper at 0.8 s (Persian 1.2 s).\n")
    print("Per language, early sends at 0.7 / 1.0 s (of the recordings):\n")
    keys = ["text-whisper@0.8", "text-whisper@1.2", "eou-any@1.2", "eou-any@1.6", "eou-any@2.0"]
    print("| language | " + " | ".join(keys) + " | eou events |")
    print("|---|" + "---|" * (len(keys) + 1))
    for language in sorted({r["language"] for r in rows}):
        mine = [r for r in rows if r["language"] == language]
        cells = []
        for key in keys:
            part = []
            for p in (0.7, 1.0):
                these = [r for r in mine if r["pause"] == p]
                part.append(f"{sum(outcome(r, key)[0] for r in these)}/{len(these)}")
            cells.append(" / ".join(part))
        events = sum(len(r["eou"]) for r in mine)
        print(f"| {language} | " + " | ".join(cells) + f" | {events} |")
    print()


def noise_table(data):
    def wer(pairs):
        e, w = sum(p[0] for p in pairs), sum(p[1] for p in pairs)
        return round(100 * e / max(1, w), 1)

    names = list(data["tinyasr"])
    print(f"## Noise ({data['system']}): word errors in %\n")
    print("| engine | language | " + " | ".join(names) + " |")
    print("|---|---|" + "---|" * len(names))
    for language in mt.NOISY:
        if language in data["tinyasr"]["quiet"]:
            print(f"| tinyasr | {language} | " + " | ".join(str(wer(data["tinyasr"][n][language])) for n in names) + " |")
    for model, by in data["whisper"].items():
        print(f"| whisper-{model} | en | " + " | ".join(str(wer(by[n])) for n in names) + " |")
    print("\nNoise estimate in dB, median (min-max), English:\n")
    for n in names:
        est = data["estimate"][n].get("en", [])
        if est:
            print(f"- {n}: {np.median(est)} ({min(est)}-{max(est)})")
    print("\nEnglish with a fallback to whisper when the estimate is below the threshold (all conditions together):\n")
    print("| threshold dB | quiet recordings falling back | " + " | ".join(f"WER with {m}" for m in data["whisper"]) + " |")
    print("|---|---|" + "---|" * len(data["whisper"]))
    print("| none (TinyASR only) | 0 | " + " | ".join(
        str(wer([p for n in names for p in data["tinyasr"][n]["en"]])) for _ in data["whisper"]) + " |")
    for limit in FALLBACK:
        cells = []
        for model, by in data["whisper"].items():
            pairs = []
            for n in names:
                for i, est in enumerate(data["estimate"][n]["en"]):
                    pairs.append(by[n][i] if est < limit else data["tinyasr"][n]["en"][i])
            cells.append(str(wer(pairs)))
        quiet = data["estimate"]["quiet"]["en"]
        back = sum(e < limit for e in quiet)
        print(f"| {limit} | {back}/{len(quiet)} | " + " | ".join(cells) + " |")
    print()


def table(paths):
    for path in paths:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("system", f"{data.get('os', '')} {data.get('machine', '')}".strip())
        if "rows" in data:
            pause_table(data)
        else:
            noise_table(data)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["pauses", "noise", "table"])
    p.add_argument("files", nargs="*")
    p.add_argument("--languages", default=",".join(mt.FLEURS))
    p.add_argument("--clips-file", default="clips.npz")
    p.add_argument("--lib", default="")
    p.add_argument("--packs", default="packs")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--beam", type=int, default=4)
    p.add_argument("--out", default="")
    a = p.parse_args()
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    if a.what == "table":
        return table(a.files)
    everything = mt.load_clips(a.clips_file)
    clips = {k: v for k, v in everything.items() if k in a.languages.split(",")}
    result = measure_pauses(a.lib, a.packs, clips, a.threads) if a.what == "pauses" \
        else measure_noise(a.lib, a.packs, clips, everything, a.threads, a.beam)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
