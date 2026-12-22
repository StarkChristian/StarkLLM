"""Compares the speech models dictation could use: word error rate per language, time, memory, size.

Runs on GitHub's machines (.github/workflows/speech-models.yml), not on a user's PC: it downloads the models and
recordings of people reading single sentences (FLEURS by Google, licence CC BY 4.0, ten languages of StarkLLM), and
speaks a few sentences with names through StarkLLM's two built-in voices.

    cd backend && python -m tools.measure_speech_models --model small --clips 12 --out small.json
    python -m tools.measure_speech_models --table results/*.json

Standard library, numpy and what the engine has already. Nothing here is part of the app.
"""
import argparse
import csv
import io
import json
import math
import os
import platform
import re
import sys
import tarfile
import time
import unicodedata
import urllib.request

import numpy as np

RATE = 16000
FLEURS = "https://huggingface.co/datasets/google/fleurs/resolve/main/data/"
LANGUAGES = {"en": "en_us", "zh": "cmn_hans_cn", "es": "es_419", "ar": "ar_eg", "fr": "fr_fr",
             "tr": "tr_tr", "de": "de_de", "ja": "ja_jp", "fa": "fa_ir", "it": "it_it"}
BY_LETTER = {"zh", "ja"}  # written without spaces: errors are counted per character
# sentences with names the speech model does not know; the words that must come back
NAMES = [
    ("de", "Kannst du bitte die Webseite StarkLLM.com mal aufmachen?", ["webseite", "starkllm", "aufmachen"]),
    ("de", "Was steht im Vertrag Wohnung Lindenallee bei StarkLLM?", ["vertrag", "lindenallee", "starkllm"]),
    ("de", "Suche in der Mappe Steuer 2025 nach dem Brief von Vattenfall.", ["steuer", "2025", "vattenfall"]),
    ("en", "Please open the website StarkLLM.com for me.", ["open", "website", "starkllm"]),
    ("en", "What does StarkLLM say about the Lindenallee contract?", ["starkllm", "lindenallee", "contract"]),
]
HOTWORDS = "StarkLLM, StarkLLM.com, Wohnung Lindenallee, Steuer 2025, Vattenfall"
VOICES = {"de": "de_DE-thorsten-medium", "en": "en_US-mike-medium"}


# ------------------------------------------------------------------------------------------------ word error rate

_SAME = {"\u0643": "\u06a9", "\u064a": "\u06cc", "\u0649": "\u06cc", "\u0629": "\u0647", "\u0623": "\u0627",
         "\u0625": "\u0627", "\u0622": "\u0627", "\u0624": "\u0648", "\u0626": "\u06cc"}


def words(text, language):
    """What is compared: lower case, no punctuation, digits as 0-9, one form for letters Arabic and Persian write in two."""
    text = unicodedata.normalize("NFKC", text or "").casefold()
    out = []
    for c in text:
        if c in "\u200c\u200d\u0640" or unicodedata.category(c) == "Mn":
            continue
        if c.isdigit():
            c = str(unicodedata.digit(c, c))
        c = _SAME.get(c, c)
        out.append(c if c.isalnum() else " ")
    text = re.sub(r"\s+", " ", "".join(out)).strip()
    return list(text.replace(" ", "")) if language in BY_LETTER else text.split()


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


# ------------------------------------------------------------------------------------------------ recordings

def recordings_of(language, count):
    """[(sound, text)]: one recording per sentence, 2 to 12 seconds, read from the start of the test archive only."""
    from faster_whisper.audio import decode_audio
    base = FLEURS + LANGUAGES[language] + "/"
    with urllib.request.urlopen(base + "test.tsv", timeout=120) as r:
        rows = list(csv.reader(io.TextIOWrapper(r, "utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    text = {row[1]: (row[0], row[2]) for row in rows if len(row) > 5}
    found, seen = [], set()
    with urllib.request.urlopen(base + "audio/test.tar.gz", timeout=300) as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
        for member in tar:
            name = os.path.basename(member.name)
            if name not in text or text[name][0] in seen:
                continue
            sound = decode_audio(io.BytesIO(tar.extractfile(member).read()), sampling_rate=RATE)
            if not 2 * RATE <= len(sound) <= 12 * RATE:
                continue
            seen.add(text[name][0])
            found.append((sound, text[name][1]))
            if len(found) >= count:
                break
    return found


def with_noise(sound, db, seed):
    """The sound with room-like noise (more low than high tones), so many decibels below the speech."""
    rng = np.random.default_rng(seed)
    spectrum = np.fft.rfft(rng.normal(0, 1, len(sound)))
    spectrum /= np.sqrt(np.maximum(np.arange(len(spectrum)), 50))
    noise = np.fft.irfft(spectrum, len(sound))
    power = np.sqrt(np.mean(sound ** 2)) / (np.sqrt(np.mean(noise ** 2)) * 10 ** (db / 20))
    return np.clip(sound + noise * power, -1, 1).astype(np.float32)


def speak(text, voice):
    import tempfile
    from app.services.voice_service import voice_service
    from faster_whisper.audio import decode_audio
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "s.wav")
        voice_service.synthesize(text, path, voice)
        return decode_audio(path, sampling_rate=RATE)


# ------------------------------------------------------------------------------------------------ measuring

def memory_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1e6)
    except ImportError:
        return 0


def folder_mb(path):
    return round(sum(os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(path) for f in files) / 1e6)


def write(model, sound, window=30, **options):
    started = time.perf_counter()
    segments, info = model.transcribe(sound, condition_on_previous_text=False, chunk_length=window, **options)
    text = " ".join(s.text.strip() for s in segments)
    return text, time.perf_counter() - started, info


def short_window(sound):
    return min(30, max(8, math.ceil(len(sound) / RATE) + 2))


def measure(name, count, languages, compute, full):
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    folder = download_model(name)
    before = memory_mb()
    started = time.perf_counter()
    model = WhisperModel(folder, device="cpu", compute_type=compute)
    loading = time.perf_counter() - started
    started = time.perf_counter()
    write(model, np.zeros(RATE, dtype=np.float32), language="en", beam_size=1)
    result = {"model": name, "compute": compute, "system": f"{platform.system()} {platform.machine()}", "cpus": os.cpu_count(),
              "size_mb": folder_mb(folder), "load_s": round(loading, 1), "first_s": round(time.perf_counter() - started, 1),
              "languages": {}}
    variants = {"as_before": dict(beam_size=5)}
    variants["language"] = dict(beam_size=5, language=True)
    variants["short"] = dict(beam_size=5, language=True, short=True)
    if full:
        variants["beam1"] = dict(beam_size=1, language=True)
        variants["noise"] = dict(beam_size=5, language=True, noise=True)
        variants["short_noise"] = dict(beam_size=5, language=True, noise=True, short=True)
    for language in languages:
        clips = recordings_of(language, count)
        row = {"clips": len(clips), "seconds": round(sum(len(s) for s, _ in clips) / RATE, 1), "variants": {}}
        heard = {"whole": [0, 0], "three": [0, 0], "two": [0, 0]}
        for i, (sound, _) in enumerate(clips):
            for part, length in (("whole", None), ("three", 3), ("two", 2)):
                probs = dict(model.detect_language(audio=sound[: length * RATE] if length else sound)[2])
                heard[part][0] += max(probs, key=probs.get) == language
                # a person who uses the app in this language and also speaks the three nearest ones the model may mix up
                heard[part][1] += probs.get(language, 0) >= 0.9
        row["language_right"] = {k: v[0] for k, v in heard.items()}
        row["language_sure"] = {k: v[1] for k, v in heard.items()}
        for variant, options in variants.items():
            options = dict(options)
            noise, short = options.pop("noise", False), options.pop("short", False)
            if options.pop("language", False):
                options["language"] = language
            errors = total = 0
            seconds, samples = 0.0, []
            for i, (sound, text) in enumerate(clips):
                if noise:
                    sound = with_noise(sound, 10, i)
                got, took, _ = write(model, sound, window=short_window(sound) if short else 30, **options)
                model.feature_extractor(np.zeros(RATE, dtype=np.float32), chunk_length=30)  # the window stays set otherwise
                want = words(text, language)
                errors += min(distance(want, words(got, language)), len(want) * 2)
                total += len(want)
                seconds += took
                if i < 2:
                    samples.append([text, got])
            row["variants"][variant] = {"errors": errors, "words": total, "wer": round(100 * errors / max(1, total), 1),
                                        "time": round(seconds, 1), "samples": samples}
        result["languages"][language] = row
        print(language, {k: (v["wer"], v["time"]) for k, v in row["variants"].items()}, flush=True)
    names = []
    for language, text, wanted in NAMES:
        sound = speak(text, VOICES[language])
        line = {"said": text}
        for kind, options in (("plain", {}), ("hotwords", {"hotwords": HOTWORDS}), ("prompt", {"initial_prompt": HOTWORDS + "."})):
            for where, s in (("clean", sound), ("noise", with_noise(sound, 5, 7))):
                got = write(model, s, beam_size=5, language=language, **options)[0]
                line[f"{kind}_{where}"] = [sum(w in got.casefold() for w in wanted), got]
        line["of"] = len(wanted)
        names.append(line)
    # names must not appear where nobody said them
    quiet = {"silence": np.zeros(4 * RATE, dtype=np.float32), "noise": (np.random.default_rng(1).normal(0, 0.02, 4 * RATE)).astype(np.float32)}
    result["invented_with_hotwords"] = {k: write(model, v, beam_size=5, language="de", hotwords=HOTWORDS, vad_filter=True)[0] for k, v in quiet.items()}
    result["names"] = names
    result["memory_mb"] = memory_mb() - before
    return result


def table(paths):
    rows = [json.load(open(p, encoding="utf-8")) for p in paths]
    rows.sort(key=lambda r: (r["system"], r["size_mb"]))
    codes = list(LANGUAGES)
    print("| system | model | MB on disk | MB memory | load s | " + " | ".join(codes) + " | all | s per s | variant |")
    print("|" + "---|" * (len(codes) + 8))
    for r in rows:
        for variant in next(iter(r["languages"].values()))["variants"]:
            cells, errors, total, took, length = [], 0, 0, 0.0, 0.0
            for c in codes:
                row = r["languages"].get(c)
                if not row:
                    cells.append("")
                    continue
                v = row["variants"][variant]
                cells.append(f"{v['wer']:.0f}")
                errors, total = errors + v["errors"], total + v["words"]
                took, length = took + v["time"], length + row["seconds"]
            print(f"| {r['system']} | {r['model']} {r['compute']} | {r['size_mb']} | {r['memory_mb']} | {r['load_s']} | " + " | ".join(cells)
                  + f" | {100 * errors / total:.1f} | {took / length:.2f} | {variant} |")
    print("\nLanguage found (of all ~100), right / sure (0.90), clips of: whole sentence, first 3 s, first 2 s\n")
    for r in rows:
        print(f"- {r['system']} {r['model']}: " + "; ".join(
            f"{c} " + " ".join(f"{row['language_right'][k]}/{row['language_sure'][k]}" for k in ("whole", "three", "two")) + f" of {row['clips']}"
            for c, row in r["languages"].items()))
    print("\nNames (words that came back):\n")
    for r in rows:
        kinds = [k for k in r["names"][0] if k not in ("said", "of")]
        print(f"- {r['system']} {r['model']}: " + ", ".join(f"{k} {sum(n[k][0] for n in r['names'])}/{sum(n['of'] for n in r['names'])}" for k in kinds)
              + f"; invented on silence/noise: {r['invented_with_hotwords']}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="base")
    p.add_argument("--compute", default="int8")
    p.add_argument("--clips", type=int, default=12)
    p.add_argument("--languages", default=",".join(LANGUAGES))
    p.add_argument("--full", action="store_true", help="also noise and beam 1")
    p.add_argument("--out", default="")
    p.add_argument("--table", nargs="*")
    a = p.parse_args()
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    if a.table:
        return table(a.table)
    result = measure(a.model, a.clips, [c for c in a.languages.split(",") if c], a.compute, a.full)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in result.items() if k != "languages"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
