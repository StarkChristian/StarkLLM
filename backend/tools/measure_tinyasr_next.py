"""Two measurements for the TinyASR plan of 2.11 (sections 3.3 and 4), next to tools/measure_tinyasr.py, on the same
FLEURS recordings (Google, CC BY 4.0) and TinyASR's pinned library and files:

pauses: does TinyASR's end-of-turn head stop Talk from sending a turn early at a thinking pause ("Send when I stop
    speaking")? Each recording gets a pause of 0.4 to 1.5 s in the middle of its sentence (room tone at the
    recording's own level) and 3 s of room tone at the end. Where the turn ends is decided as Talk decides it
    (turn_detection.TurnTracker: Silero VAD frames, a short pause of 0.3 s where an "ender" may end the turn, a long
    pause that always ends it), with these enders:
      text-whisper  turn_text.finished on what whisper "base" writes of the sound so far, asked at 0.3 s (2.10)
      text-whisper-0.6, text-whisper-0.9  the same text check asked later into the pause
      none          no ender: only the long pause ends a turn
      text-tinyasr  turn_text.finished on TinyASR's live text so far
      eou-ask       TinyASR's end-of-turn head, read once at the short pause, as the ender hook reads a model
      eou-any       the head's first "the sentence ends" during the pause, whenever it comes
    and long pauses of 0.8 to 2.0 s. A turn that ends before the last pause was sent early; the wait is how long
    after the speech really ended the turn ends (seconds into the last pause).

noise: room noise and a television 5, 10 and 20 dB below the speech (de, en, fa, ar): TinyASR's word errors, and
    whisper base, small and large-v3-turbo in English and German; with two noise estimates per recording, to choose
    when a language falls back to whisper: "clip" (Silero VAD's speech against its pauses inside the recording) and
    "lead" (the speech against 1 s of the room before it, as Talk hears the room when the microphone opens).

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
LONG = (0.8, 1.0, 1.2, 1.6, 2.0)    # the pause that always ends a turn (2.10: 0.8 s, Persian 1.2 s)
LEAD, TAIL = 0.3, 3.0               # room tone before the speech and after it
ASK_LATER = (0.6, 0.9)              # the text check asked later into the pause than 2.10 asks it
ENDERS = ("text-whisper", "text-whisper-0.6", "text-whisper-0.9", "none", "text-tinyasr", "eou-ask", "eou-any")
ROOM_LEAD = 1.0                     # seconds of the room before the speech, for the "lead" noise estimate
WHISPER_NOISY = ("en", "de")        # languages whisper is measured in with noise
DBS = (5, 10, 20)
FALLBACK = (10, 15, 20, 25, 30)     # estimated dB below which a language would fall back to whisper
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
    got = lib.tinyasr_session_finish(s)     # the last words of a short recording come only here (ar, ja)
    out.append((len(keep) / RATE, json.loads(got.decode()) if got else []))
    lib.tinyasr_session_free(s)
    return out


def timed_words(pushes):
    def timed(words):
        return [(w["text"], w["start"], w["end"]) for w in words or []
                if w.get("text", "").strip() and w.get("start") is not None and w.get("end") is not None]

    replaced = [e for _, events in pushes for e in events if e.get("type") == "replace"]
    committed = timed([w for _, events in pushes for e in events if e.get("type") == "commit"
                       for w in e.get("words") or []])
    better = timed(replaced[-1].get("words")) if replaced else []
    return better if len(better) >= len(committed) else committed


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

    def text_whisper_at(ask):
        def text_whisper(i, start, length):
            if length < ask:
                return None
            return ask if turn_text.finished(whisper_text(start + ask), language) else None
        return text_whisper

    def text_tinyasr(i, start, length):
        return td.SHORT_PAUSE if turn_text.finished(text_at(texts, start + td.SHORT_PAUSE), language) else None

    def eou_ask(i, start, length):
        seen = [p for t, p in eou_in(start, length) if t <= td.SHORT_PAUSE + mt.CHUNK]
        return td.SHORT_PAUSE if seen and seen[-1] > 0.5 else None

    def eou_any(i, start, length):
        sure = [t for t, p in eou_in(start, length) if p > 0.5]
        return sure[0] if sure else None

    return {"text-whisper": text_whisper_at(td.SHORT_PAUSE),
            **{f"text-whisper-{a}": text_whisper_at(a) for a in ASK_LATER},
            "none": lambda i, start, length: None,
            "text-tinyasr": text_tinyasr, "eou-ask": eou_ask, "eou-any": eou_any}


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


def lead_estimate(sound, lead):
    """dB of the speech above the room heard before it: Silero's speech frames after the lead against the lead."""
    cut = int(lead * RATE)
    probs, _ = speech_probs(sound[cut:])
    power = frame_levels(sound[cut:])[: len(probs)] ** 2
    speech = power[np.array(probs) >= td.THRESHOLD]
    if len(speech) < 3:
        speech = np.array([np.percentile(power, 90)])
    room = float(np.mean(frame_levels(sound[:cut]) ** 2))
    return round(float(10 * np.log10(max(float(np.mean(speech)), 1e-12) / max(room, 1e-12))), 1)


def with_room_before(sound, db, seed, kind, other=None):
    """ROOM_LEAD s of the room, then the speech in it: room noise or another person speaking (a television) so many
    dB below the speech, or for "quiet" the recording's own quiet level."""
    lead = int(ROOM_LEAD * RATE)
    if kind == "quiet":
        return np.concatenate([room_tone(sound, ROOM_LEAD, seed), sound]).astype(np.float32)
    whole = np.concatenate([np.zeros(lead, dtype=np.float32), sound])
    if kind == "room":
        rng = np.random.default_rng(seed)
        spectrum = np.fft.rfft(rng.normal(0, 1, len(whole)))
        spectrum /= np.sqrt(np.maximum(np.arange(len(spectrum)), 50))
        noise = np.fft.irfft(spectrum, len(whole))
    else:
        noise = np.tile(other, int(np.ceil(len(whole) / len(other))))[: len(whole)]
    scale = np.sqrt(np.mean(sound ** 2)) / (max(float(np.sqrt(np.mean(noise ** 2))), 1e-9) * 10 ** (db / 20))
    return np.clip(whole + noise * scale, -1, 1).astype(np.float32)


def conditions(clips, everything):
    """{"quiet": {lang: [(sound with the room before it, text)]}, "room-10": ..., "tv-10": ...} for the noisy
    languages; the recognisers get the sound after the room (sound[lead:])."""
    other = next((everything[c] for c in ("ja", "it", "zh") if c in everything), None)
    sets = {}
    for name, kind, db in [("quiet", "quiet", None)] + [(f"{k}-{d}", k, d) for d in DBS for k in ("room", "tv")]:
        if kind == "tv" and not other:
            continue
        for language in mt.NOISY:
            for i, (sound, text) in enumerate(clips.get(language, [])):
                made = with_room_before(sound, db, 7000 + i, kind, other[i % len(other)][0] if other else None)
                sets.setdefault(name, {}).setdefault(language, []).append((made, text))
    return sets


def measure_noise(lib_path, packs, clips, everything, threads, beam):
    lib = mt.library(lib_path)
    vad = os.path.join(packs, "silero_vad.onnx").encode()
    sets = conditions(clips, everything)
    result = {"dbs": list(DBS), **mt.system(), "lead": ROOM_LEAD, "estimate": {}, "estimate_lead": {},
              "tinyasr": {}, "whisper": {}}
    cut = int(ROOM_LEAD * RATE)
    for language in mt.NOISY:
        if language not in clips:
            continue
        pack = mt.PACKS[language]
        err = ctypes.create_string_buffer(512)
        models = lib.tinyasr_load_file(os.path.join(packs, f"{pack}.tzf").encode(), vad, err, len(err))
        lib.tinyasr_set_threads(models, threads)
        for name, by in sets.items():
            items = by.get(language, [])
            result["estimate"].setdefault(name, {})[language] = [noise_estimate(s[cut:]) for s, _ in items]
            result["estimate_lead"].setdefault(name, {})[language] = [lead_estimate(s, ROOM_LEAD) for s, _ in items]
            result["tinyasr"].setdefault(name, {})[language] = [
                list(mt.wer_of(language, [(t, mt.file_pass(lib, models, language, s[cut:], beam)[0])]))
                for s, t in items]
        lib.tinyasr_free(models)
        print(language, {n: round(100 * sum(e for e, _ in v[language]) / max(1, sum(w for _, w in v[language])), 1)
                         for n, v in result["tinyasr"].items() if language in v}, flush=True)
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    msm.BY_LETTER.update(mt.BY_LETTER)
    for model_name in ("base", "small", "large-v3-turbo"):
        model = WhisperModel(download_model(model_name), device="cpu", compute_type="int8")
        for language in WHISPER_NOISY:
            for name, by in sets.items():
                got = []
                for s, t in by.get(language, []):
                    s = s[cut:]
                    text = msm.write(model, s, window=msm.short_window(s), beam_size=5, language=language)[0]
                    model.feature_extractor(np.zeros(RATE, dtype=np.float32), chunk_length=30)
                    got.append(list(mt.wer_of(language, [(t, text)])))
                result["whisper"].setdefault(model_name, {}).setdefault(language, {})[name] = got
            print(model_name, language, {n: round(100 * sum(e for e, _ in v) / max(1, sum(w for _, w in v)), 1)
                                         for n, v in result["whisper"][model_name][language].items()}, flush=True)
        del model
    return result


# ------------------------------------------------------------------------------------------------ tables

def pct(a, b):
    return f"{round(100 * a / b)} %" if b else "-"


def outcome(row, key):
    """(sent early, wait in s after the speech really ended or None)."""
    got = row["ends"].get(key)
    last = len(row["pauses"]) - 1
    return (got is not None and got[0] < last), (got[1] if got and got[0] == last else None)


def pause_table(data):
    rows = data["rows"]
    print(f"## Early sends at a thinking pause ({len(rows)} recordings, {data['system']})\n")
    print("Early: the turn ends at the thinking pause. Wait: seconds from the real end of the speech (as the VAD sees "
          "it) to the end of the turn, median and 90th percentile, of the turns not sent early.\n")
    print("| ender | long pause | " + " | ".join(f"early at {p} s" for p in data["pauses"])
          + " | early at any | wait median | wait p90 |")
    print("|---|---|" + "---|" * (len(data["pauses"]) + 3))
    enders = [e for e in ENDERS if any(f"{e}@" in k for k in rows[0]["ends"])] if rows else []
    for name in enders:
        for long in data["long"]:
            key = f"{name}@{long}"
            cells, early_all, waits = [], 0, []
            for p in data["pauses"]:
                these = [r for r in rows if r["pause"] == p]
                cells.append(pct(sum(outcome(r, key)[0] for r in these), len(these)))
            for r in rows:
                e, d = outcome(r, key)
                early_all += e
                if d is not None:
                    waits.append(d)
            med = round(float(np.median(waits)), 2) if waits else "-"
            p90 = round(float(np.percentile(waits, 90)), 2) if waits else "-"
            print(f"| {name} | {long} | " + " | ".join(cells) + f" | {pct(early_all, len(rows))} | {med} | {p90} |")
    print("\n2.10 is text-whisper at 0.8 s (Persian 1.2 s).\n")
    print("Per language, early sends at 0.7 / 1.0 s (of the recordings):\n")
    keys = [k for k in ("text-whisper@0.8", "text-whisper-0.9@1.2", "none@1.0", "none@1.2", "eou-any@1.6")
            if rows and k in rows[0]["ends"]]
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


def wer(pairs):
    e, w = sum(p[0] for p in pairs), sum(p[1] for p in pairs)
    return round(100 * e / max(1, w), 1)


def noise_table(data):
    whisper = {m: (by if "quiet" not in by else {"en": by}) for m, by in data["whisper"].items()}
    names = list(data["tinyasr"])
    print(f"## Noise ({data['system']}): word errors in %\n")
    print("| engine | language | " + " | ".join(names) + " |")
    print("|---|---|" + "---|" * len(names))
    for language in mt.NOISY:
        if language in data["tinyasr"]["quiet"]:
            print(f"| tinyasr | {language} | " + " | ".join(str(wer(data["tinyasr"][n][language])) for n in names) + " |")
    for model, by_language in whisper.items():
        for language, by in by_language.items():
            print(f"| whisper-{model} | {language} | " + " | ".join(str(wer(by[n])) for n in names) + " |")
    estimates = [k for k in ("estimate", "estimate_lead") if k in data]
    languages = sorted({lang for by in whisper.values() for lang in by})
    for kind in estimates:
        label = "inside the recording" if kind == "estimate" else f"against {data.get('lead', 1.0)} s of room before it"
        for language in languages:
            print(f"\nNoise estimate ({label}) in dB, median (min-max), {language}:\n")
            for n in names:
                est = data[kind][n].get(language, [])
                if est:
                    print(f"- {n}: {round(float(np.median(est)), 1)} ({min(est)}-{max(est)})")
            print(f"\n{language} with a fallback to whisper when this estimate is below the threshold "
                  "(all conditions together):\n")
            models = [m for m in whisper if language in whisper[m]]
            print("| threshold dB | quiet recordings falling back | " + " | ".join(f"WER with {m}" for m in models) + " |")
            print("|---|---|" + "---|" * len(models))
            alone = wer([p for n in names for p in data["tinyasr"][n][language]])
            print("| none (TinyASR only) | 0 | " + " | ".join(str(alone) for _ in models) + " |")
            for limit in FALLBACK:
                cells = []
                for model in models:
                    pairs = []
                    for n in names:
                        for i, est in enumerate(data[kind][n][language]):
                            pairs.append(whisper[model][language][n][i] if est < limit
                                         else data["tinyasr"][n][language][i])
                    cells.append(str(wer(pairs)))
                quiet = data[kind]["quiet"][language]
                print(f"| {limit} | {sum(e < limit for e in quiet)}/{len(quiet)} | " + " | ".join(cells) + " |")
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
