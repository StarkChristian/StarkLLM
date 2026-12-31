"""Measures TinyASR (Telegram's on-device speech recognition, Apache-2.0) next to the speech model dictation and Talk
use now (faster-whisper "base"), on the same recordings: word error rate per language, time after letting go, time to
the first live words, memory and size, and which language is heard.

A measurement only (.github/workflows/tinyasr-measure.yml, on its own branch): nothing here is part of the app. The
recordings are FLEURS (Google, CC BY 4.0), read through tools/measure_speech_models.py; TinyASR's library is built
from its source at a pinned commit and its language packs come from Hugging Face at a pinned revision, checked by
their SHA-256.

    cd backend && python -m tools.measure_tinyasr clips --clips 12 --out clips.npz
    python -m tools.measure_tinyasr tinyasr --lib libtinyasr.so --packs packs/ --clips-file clips.npz --out t.json
    python -m tools.measure_tinyasr whisper --clips-file clips.npz --out w.json
    python -m tools.measure_tinyasr table t.json w.json
"""
import argparse
import ctypes
import json
import os
import platform
import sys
import time

import numpy as np

from tools import measure_speech_models as msm

RATE = msm.RATE
# the 14 languages of the app and Ukrainian: FLEURS's name for each
FLEURS = {"en": "en_us", "de": "de_de", "ar": "ar_eg", "es": "es_419", "fa": "fa_ir", "fr": "fr_fr", "hi": "hi_in",
          "id": "id_id", "it": "it_it", "ja": "ja_jp", "pt": "pt_br", "ru": "ru_ru", "tr": "tr_tr", "zh": "cmn_hans_cn",
          "uk": "uk_ua"}
# TinyASR's pack for each (one language per recognition; a pack may hold several)
PACKS = {"en": "en-es-it-pt", "es": "en-es-it-pt", "it": "en-es-it-pt", "pt": "en-es-it-pt", "de": "fr-de",
         "fr": "fr-de", "ar": "ar", "fa": "fa", "hi": "hi-mr-ur", "id": "id-ms", "ja": "ja", "ru": "en-ru-uk",
         "uk": "en-ru-uk", "tr": "tr-az", "zh": "zh"}
CHUNK = 0.1   # seconds of sound per push, as a microphone delivers it live
NOISY = ("de", "en", "fa", "ar")   # also measured with room noise and with a television, 10 dB below the speech
BY_LETTER = {"zh", "ja"}
# the recordings at a fixed revision of the dataset
FLEURS_AT = "https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/"
# TinyASR's files at a fixed revision of TelegramMessenger/TinyASR, each checked by its SHA-256 before it is used
REVISION = "0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239"
FILES = {
    "ar.tzf.gz": "ab77dcb6a17fd2b4b0d0ecf1534f6b1147ab28dbabcd6e5a4c4340bdd5eeb4e3",
    "en-es-it-pt.tzf.gz": "7f2dcfcf16abd076769291aff538afa48ae08697c1ec69b90c7b9896f28b2e20",
    "en-ru-uk.tzf.gz": "5215d4e6c90b9c119f1267862d83833ba5b6ea9c28c5df4ebefe4265e26f2f53",
    "fa.tzf.gz": "88dce8f9af55e337f325834222808017fe5764a35e5a8ac52375b4779808e71f",
    "fr-de.tzf.gz": "bad824503ae2250abab9004e36e863746e540209e01200a2294314e185a6b226",
    "hi-mr-ur.tzf.gz": "e3e961db0dfb0fc7508b70015280a1e7aae97d5a458840ca08b7d475e59a94ed",
    "id-ms.tzf.gz": "5f4dc3a9a59b4ffbac3dfcef3cbd487c1859cb3967f38c1400e7a85230ae7eac",
    "ja.tzf.gz": "a45ae9ceefd835f445129186d305162ee40a2c7603b2c8bd762e4a51cbb303d7",
    "tr-az.tzf.gz": "8c24de3262e4615cb0734a32be7ebf9e48eaddf60d9a9bfd4f95d16bb0691a78",
    "zh.tzf.gz": "533cd1ccf30fc6f4e0308dfa81f80f0323bacc51a927c1850a24e7a8e176bb59",
    "silero_vad.onnx.gz": "4f4fd094f7d05a852d037c5c190c91fd2c0b87047f4f788da63ad7322e7fbc13",
    "tinylid.bin.gz": "40237963d6012b31ac8a62a3efe887f0a1a1a07ed6dd99bf0b3e48b739029876",
}


def fetch_packs(folder):
    """The pinned files, each checked by its SHA-256, and unpacked next to the .gz."""
    import gzip
    import hashlib
    import shutil
    import urllib.request
    os.makedirs(folder, exist_ok=True)
    for name, sha in FILES.items():
        path = os.path.join(folder, name)
        url = f"https://huggingface.co/TelegramMessenger/TinyASR/resolve/{REVISION}/models/{name}"
        with urllib.request.urlopen(url, timeout=300) as r, open(path, "wb") as f:
            shutil.copyfileobj(r, f)
        with open(path, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
        if got != sha:
            raise SystemExit(f"{name}: SHA-256 {got}, expected {sha}")
        with gzip.open(path, "rb") as src, open(path[:-3], "wb") as dst:
            shutil.copyfileobj(src, dst)
        print(name, "ok", flush=True)


def wer_of(language, pairs):
    """(errors, words) of [(wanted, got)], counted as measure_speech_models does (per character in zh and ja)."""
    errors = total = 0
    for want, got in pairs:
        w = msm.words(want, language)
        errors += min(msm.distance(w, msm.words(got, language)), len(w) * 2)
        total += len(w)
    return errors, total


# ------------------------------------------------------------------------------------------------ the recordings

def fetch_clips(languages, count, out):
    msm.FLEURS = FLEURS_AT
    msm.LANGUAGES.update(FLEURS)
    msm.BY_LETTER.update(BY_LETTER)
    arrays, texts = {}, {}
    for language in languages:
        clips = msm.recordings_of(language, count)
        for i, (sound, text) in enumerate(clips):
            arrays[f"{language}_{i}"] = sound.astype(np.float32)
            texts[f"{language}_{i}"] = text
        print(language, len(clips), "clips", flush=True)
    np.savez_compressed(out, texts=json.dumps(texts, ensure_ascii=False), **arrays)


def load_clips(path):
    data = np.load(path)
    texts = json.loads(str(data["texts"]))
    by_language = {}
    for key, text in texts.items():
        language = key.rsplit("_", 1)[0]
        by_language.setdefault(language, []).append((data[key], text))
    return by_language


def with_speech(sound, other, db):
    """The sound with another person speaking (a television in the room), so many decibels below the speech."""
    other = np.tile(other, int(np.ceil(len(sound) / len(other))))[: len(sound)]
    power = np.sqrt(np.mean(sound ** 2)) / (np.sqrt(np.mean(other ** 2)) * 10 ** (db / 20))
    return np.clip(sound + other * power, -1, 1).astype(np.float32)


def noisy_sets(clips, everything, db=10):
    """{"room": {language: [(sound, text)]}, "tv": {...}} for the NOISY languages that are measured: room noise, and
    another person speaking in a language that is not measured with noise (Japanese or Italian), 10 dB below."""
    other = next((everything[c] for c in ("ja", "it", "zh") if c in everything), None)
    sets = {"room": {}, "tv": {}}
    for language in NOISY:
        for i, (sound, text) in enumerate(clips.get(language, [])):
            sets["room"].setdefault(language, []).append((msm.with_noise(sound, db, i), text))
            if other:
                sets["tv"].setdefault(language, []).append((with_speech(sound, other[i % len(other)][0], db), text))
    return {kind: by for kind, by in sets.items() if by}


def memory_mb():
    return msm.memory_mb()


def system():
    return {"system": f"{platform.system()} {platform.machine()}", "cpus": os.cpu_count(), "python": sys.version.split()[0]}


# ------------------------------------------------------------------------------------------------ TinyASR

def library(path):
    lib = ctypes.CDLL(path)
    p, s, u32, size = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_size_t
    floats = ctypes.POINTER(ctypes.c_float)
    signatures = {
        "tinyasr_version": (u32, []),
        "tinyasr_load_file": (p, [s, s, ctypes.c_char_p, size]),
        "tinyasr_set_threads": (None, [p, u32]),
        "tinyasr_free": (None, [p]),
        "tinyasr_file_new": (p, [p, s, u32, ctypes.c_char_p, size]),
        "tinyasr_file_push": (None, [p, floats, size]),
        "tinyasr_file_finish": (None, [p]),
        "tinyasr_file_next": (s, [p]),
        "tinyasr_file_free": (None, [p]),
        "tinyasr_session_new": (p, [p, s, p, u32, ctypes.c_int, ctypes.c_char_p, size]),
        "tinyasr_session_push": (s, [p, floats, size]),
        "tinyasr_session_finish": (s, [p]),
        "tinyasr_session_free": (None, [p]),
        "tinylid_load": (p, [ctypes.c_char_p, size]),
        "tinylid_set_vad": (ctypes.c_int32, [p, ctypes.c_char_p, size]),
        "tinylid_set_threads": (None, [p, u32]),
        "tinylid_detect": (ctypes.c_int32, [p, floats, size, s, ctypes.c_char_p, size, ctypes.POINTER(ctypes.c_float)]),
        "tinylid_free": (None, [p]),
    }
    for name, (result, args) in signatures.items():
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, args
    return lib


def as_floats(sound):
    sound = np.ascontiguousarray(sound, dtype=np.float32)
    return sound, sound.ctypes.data_as(ctypes.POINTER(ctypes.c_float))


def file_pass(lib, models, language, sound, beam):
    """The whole recording after letting go: (text, seconds)."""
    err = ctypes.create_string_buffer(512)
    started = time.perf_counter()
    f = lib.tinyasr_file_new(models, language.encode(), beam, err, len(err))
    if not f:
        raise RuntimeError(err.value.decode())
    keep, ptr = as_floats(sound)
    lib.tinyasr_file_push(f, ptr, len(keep))
    lib.tinyasr_file_finish(f)
    parts = []
    while True:
        out = lib.tinyasr_file_next(f)
        if out is None:
            break
        parts += [piece["text"] for piece in json.loads(out.decode())]
    lib.tinyasr_file_free(f)
    return " ".join(t.strip() for t in parts if t.strip()), time.perf_counter() - started


def words_of(events):
    found = []
    for e in events:
        for key in ("words", "open", "tail"):
            found += [w.get("text", "") for w in e.get(key) or []]
    return [w for w in found if w.strip()]


def stream_pass(lib, models, language, sound):
    """Live, 100 ms at a time: (final text, audio second the first words showed at, compute seconds per audio second,
    slowest push in seconds)."""
    err = ctypes.create_string_buffer(512)
    s = lib.tinyasr_session_new(models, language.encode(), None, 0, 0, err, len(err))
    if not s:
        raise RuntimeError(err.value.decode())
    step, committed, first, busy, slowest = int(CHUNK * RATE), [], None, 0.0, 0.0
    keep, _ = as_floats(sound)
    for at in range(0, len(keep), step):
        piece, ptr = as_floats(keep[at:at + step])
        started = time.perf_counter()
        out = lib.tinyasr_session_push(s, ptr, len(piece))
        took = time.perf_counter() - started
        busy, slowest = busy + took, max(slowest, took)
        events = json.loads(out.decode()) if out else []
        committed += [w["text"] for e in events if e.get("type") == "commit" for w in e.get("words") or []]
        if first is None and words_of(events):
            first = (at + len(piece)) / RATE + took
    started = time.perf_counter()
    out = lib.tinyasr_session_finish(s)
    busy += time.perf_counter() - started
    events = json.loads(out.decode()) if out else []
    replaced = [e for e in events if e.get("type") == "replace"]
    if replaced:
        committed = [w["text"] for w in replaced[-1].get("words") or []]
    else:
        committed += [w["text"] for e in events if e.get("type") == "commit" for w in e.get("words") or []]
    lib.tinyasr_session_free(s)
    text = " ".join(w.strip() for w in committed if w.strip())
    return text, first, busy / (len(keep) / RATE), slowest


def folder_sizes(packs, pack):
    gz = os.path.join(packs, f"{pack}.tzf.gz")
    raw = os.path.join(packs, f"{pack}.tzf")
    return round(os.path.getsize(gz) / 2 ** 20, 1), round(os.path.getsize(raw) / 2 ** 20, 1)


def detect_languages(lib, packs, clips):
    """tinylid among the 15 languages, as Talk would ask it: right / of, per language."""
    with open(os.path.join(packs, "tinylid.bin"), "rb") as f:
        blob = f.read()
    lid = lib.tinylid_load(blob, len(blob))
    with open(os.path.join(packs, "silero_vad.onnx"), "rb") as f:
        vad = f.read()
    lib.tinylid_set_vad(lid, vad, len(vad))
    candidates = ",".join(FLEURS).encode()
    result, took = {}, 0.0
    for language, items in clips.items():
        right = 0
        for sound, _ in items:
            keep, ptr = as_floats(sound)
            out, p = ctypes.create_string_buffer(32), ctypes.c_float(0)
            started = time.perf_counter()
            ok = lib.tinylid_detect(lid, ptr, len(keep), candidates, out, len(out), ctypes.byref(p))
            took += time.perf_counter() - started
            right += ok == 1 and out.value.decode().split("-")[0] == language
        result[language] = [right, len(items)]
    lib.tinylid_free(lid)
    return result, took


def measure_tinyasr(lib_path, packs, clips, sets, threads, beam):
    lib = library(lib_path)
    result = {"engine": "tinyasr", "version": lib.tinyasr_version(), "threads": threads, "beam": beam, **system(),
              "packs": {}, "languages": {}}
    vad = os.path.join(packs, "silero_vad.onnx").encode()
    by_pack = {}
    for language in clips:
        by_pack.setdefault(PACKS[language], []).append(language)
    for pack, languages in by_pack.items():
        err = ctypes.create_string_buffer(512)
        before = memory_mb()
        started = time.perf_counter()
        models = lib.tinyasr_load_file(os.path.join(packs, f"{pack}.tzf").encode(), vad, err, len(err))
        if not models:
            raise RuntimeError(f"{pack}: {err.value.decode()}")
        load = time.perf_counter() - started
        lib.tinyasr_set_threads(models, threads)
        gz, raw = folder_sizes(packs, pack)
        file_pass(lib, models, languages[0], np.zeros(RATE, dtype=np.float32), beam)   # warm up
        result["packs"][pack] = {"gz_mib": gz, "mib": raw, "load_s": round(load, 2), "memory_mb": memory_mb() - before}
        for language in languages:
            row = {"clips": len(clips[language]), "seconds": round(sum(len(s) for s, _ in clips[language]) / RATE, 1)}
            files, streams, after, firsts, rtfs, slow, samples = [], [], [], [], [], [], []
            for i, (sound, text) in enumerate(clips[language]):
                got, took = file_pass(lib, models, language, sound, beam)
                live, first, rtf, slowest = stream_pass(lib, models, language, sound)
                files.append((text, got))
                streams.append((text, live))
                after.append(took)
                firsts.append(first)
                rtfs.append(rtf)
                slow.append(slowest)
                if i < 2:
                    samples.append([text, got, live])
            noise = {kind: wer_of(language, [(t, file_pass(lib, models, language, s, beam)[0]) for s, t in by[language]])
                     for kind, by in sets.items() if language in by}
            if noise:
                row["noise"] = {kind: round(100 * ne / max(1, nw), 1) for kind, (ne, nw) in noise.items()}
            e, w = wer_of(language, files)
            se, sw = wer_of(language, streams)
            heard = [f for f in firsts if f is not None]
            row.update({"errors": e, "words": w, "wer": round(100 * e / max(1, w), 1),
                        "stream_errors": se, "stream_wer": round(100 * se / max(1, sw), 1),
                        "after_s_median": round(float(np.median(after)), 3), "after_s_max": round(max(after), 3),
                        "first_words_s_median": round(float(np.median(heard)), 2) if heard else None,
                        "stream_rtf_median": round(float(np.median(rtfs)), 3), "slowest_push_s": round(max(slow), 3),
                        "samples": samples})
            result["languages"][language] = row
            print(language, row["wer"], row["stream_wer"], row["after_s_median"], row["first_words_s_median"], flush=True)
        lib.tinyasr_free(models)
    result["language_found"], result["language_s"] = detect_languages(lib, packs, clips)
    return result


# ------------------------------------------------------------------------------------------------ the model of today

def measure_whisper(clips, sets, name="base", compute="int8", auto=True):
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    msm.BY_LETTER.update(BY_LETTER)
    folder = download_model(name)
    before = memory_mb()
    started = time.perf_counter()
    model = WhisperModel(folder, device="cpu", compute_type=compute)
    load = time.perf_counter() - started
    msm.write(model, np.zeros(RATE, dtype=np.float32), language="en", beam_size=1)
    result = {"engine": f"whisper-{name}", "compute": compute, **system(), "size_mb": msm.folder_mb(folder),
              "load_s": round(load, 2), "languages": {}}
    found = {}

    def write(sound, language=None):
        got, took, info = msm.write(model, sound, window=msm.short_window(sound), beam_size=5, language=language)
        model.feature_extractor(np.zeros(RATE, dtype=np.float32), chunk_length=30)  # the window stays set otherwise
        return got, took, info

    for language, items in clips.items():
        given, heard, after, right = [], [], [], 0
        for sound, text in items:
            got, took, _ = write(sound, language)
            given.append((text, got))
            after.append(took)
            if auto:
                said, _, info = write(sound)
                heard.append((text, said))
                right += info.language == language
        e, w = wer_of(language, given)
        row = {"clips": len(items), "errors": e, "words": w, "wer": round(100 * e / max(1, w), 1),
               "after_s_median": round(float(np.median(after)), 3), "after_s_max": round(max(after), 3),
               "samples": [[t, g] for t, g in given[:2]]}
        if auto:
            row["auto_wer"] = round(100 * wer_of(language, heard)[0] / max(1, w), 1)
            found[language] = [right, len(items)]
        noise = {kind: wer_of(language, [(t, write(s, language)[0]) for s, t in by[language]]) for kind, by in sets.items() if language in by}
        if noise:
            row["noise"] = {kind: round(100 * e / max(1, w), 1) for kind, (e, w) in noise.items()}
        result["languages"][language] = row
        print(language, row["wer"], row.get("auto_wer"), row.get("noise"), row["after_s_median"], flush=True)
    result["language_found"] = found
    result["memory_mb"] = memory_mb() - before
    return result


# ------------------------------------------------------------------------------------------------ the table

def table(paths):
    rows = [json.load(open(p, encoding="utf-8")) for p in paths]
    codes = [c for c in FLEURS if any(c in r["languages"] for r in rows)]
    print("| system | engine | " + " | ".join(codes) + " | all |")
    print("|" + "---|" * (len(codes) + 3))
    for r in rows:
        cells, errors, total = [], 0, 0
        for c in codes:
            row = r["languages"].get(c)
            cells.append(f"{row['wer']:.0f}" if row else "")
            if row:
                errors, total = errors + row["errors"], total + row["words"]
        print(f"| {r['system']} | {r['engine']} | " + " | ".join(cells) + f" | {100 * errors / max(1, total):.1f} |")
    print("\nWord error rate in %, per character for zh and ja. Time after letting go (median s), live first words (median audio s):\n")
    for r in rows:
        print(f"- {r['system']} {r['engine']}: " + "; ".join(
            f"{c} {row['after_s_median']}" + (f" / live {row.get('first_words_s_median')} (stream WER {row.get('stream_wer')}, x{row.get('stream_rtf_median')} realtime)"
                                              if "stream_wer" in row else f" (auto language WER {row.get('auto_wer')})")
            for c, row in r["languages"].items()))
        if "packs" in r:
            print("  packs: " + "; ".join(f"{k} {v['gz_mib']} MiB gz / {v['mib']} MiB, {v['memory_mb']} MB memory, load {v['load_s']} s" for k, v in r["packs"].items()))
        else:
            print(f"  model: {r['size_mb']} MB on disk, {r['memory_mb']} MB memory, load {r['load_s']} s")
        if r.get("language_found"):
            print("  language found: " + ", ".join(f"{c} {v[0]}/{v[1]}" for c, v in r["language_found"].items()))
    noisy = [r for r in rows if any("noise" in row for row in r["languages"].values())]
    if noisy:
        print("\nWith noise 10 dB below the speech, word error rate in % (quiet / room noise / television):\n")
        print("| system | engine | " + " | ".join(NOISY) + " |")
        print("|" + "---|" * (len(NOISY) + 2))
        for r in noisy:
            cells = []
            for c in NOISY:
                row = r["languages"].get(c) or {}
                n = row.get("noise") or {}
                cells.append(f"{row.get('wer', 0):.0f} / {n.get('room', 0):.0f} / {n.get('tv', 0):.0f}" if row else "")
            print(f"| {r['system']} | {r['engine']} | " + " | ".join(cells) + " |")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["clips", "packs", "tinyasr", "whisper", "table"])
    p.add_argument("files", nargs="*")
    p.add_argument("--languages", default=",".join(FLEURS))
    p.add_argument("--clips", type=int, default=12)
    p.add_argument("--clips-file", default="clips.npz")
    p.add_argument("--lib", default="")
    p.add_argument("--packs", default="packs")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--beam", type=int, default=4)
    p.add_argument("--model", default="base", help="whisper: base, small or large-v3-turbo")
    p.add_argument("--no-auto", action="store_true", help="whisper: only with the language given")
    p.add_argument("--out", default="")
    a = p.parse_args()
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    languages = [c for c in a.languages.split(",") if c]
    if a.what == "clips":
        return fetch_clips(languages, a.clips, a.out or a.clips_file)
    if a.what == "packs":
        return fetch_packs(a.packs)
    if a.what == "table":
        return table(a.files)
    everything = load_clips(a.clips_file)
    clips = {k: v for k, v in everything.items() if k in languages}
    sets = noisy_sets(clips, everything)
    result = measure_tinyasr(a.lib, a.packs, clips, sets, a.threads, a.beam) if a.what == "tinyasr" \
        else measure_whisper(clips, sets, a.model, auto=not a.no_auto)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
