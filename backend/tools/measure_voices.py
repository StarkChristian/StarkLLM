"""Compares the voices StarkLLM could read aloud with: every voice reads one everyday paragraph (voice_samples/), Whisper
large-v3-turbo writes it down, and the wrong words are counted. The sound files are kept, so that a person can listen.

Runs on GitHub's machines (.github/workflows/voices.yml), not on a user's PC: it downloads the voices and the model.

    cd backend && python -m tools.measure_voices --out voices

The number says whether a listener can understand the words, not whether the voice is pleasant; Whisper itself makes
mistakes too (Persian: 26 of 100 words of real people). Nothing here is part of the app.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REVISION = "c6f97394e50f7b497d4c739188a49a0f1b532767"      # rhasspy/piper-voices
PIPER = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REVISION}/"
HUB = "https://huggingface.co/"
ELSEWHERE = {      # Piper voices that are not in the collection of Piper: the address without .onnx / .onnx.json
    "fa_IR-mana-medium": HUB + "MahtaFetrat/Mana-Persian-Piper/resolve/main/fa_IR-mana-medium",
    "fa_IR-alifthi-medium": HUB + "alifthi/persian-TTS/resolve/6187d7638c4f22ec8b1ab79a07f7f369ffd94661/onnx/model",
    "tr_TR-antalia-medium": HUB + "ozgurguler/piper-tr-antalia-medium/resolve/22b2a016887632416c2a5fb2de515c3957077e47/tr_TR-antalia-medium",
}
BY_LETTER = {"zh", "ja"}
# voice, may it be used in a free app and commercially (the recordings and every voice it was trained from), extra arguments
VOICES = [
    ("fa_IR-alifthi-medium", "yes: CC BY 4.0, recordings CC0, CC BY 4.0 and MIT, base LibriTTS-R", ["--speaker", "2"]),
    ("fa_IR-reza_ibrahim-medium", "open: CC0 in the model card, no licence on the page of the recordings", []),
    ("fa_IR-mana-medium", "open: trained on from a voice of a podcast without proven consent", []),
    ("fa_IR-amir-medium", "no: podcast without proven consent", []),
    ("ar_JO-clartts-medium", "yes", []),
    ("zh_CN-chaowen-medium", "yes", []),
    ("ja_JP-kokoro-medium", "yes", []),
    ("fr_FR-siwis-medium", "yes", []),
    ("fr_FR-mls-medium", "yes", []),
    ("es_ES-davefx-medium", "yes", []),
    ("es_ES-sharvard-medium", "yes", ["--speaker", "1"]),
    ("it_IT-paola-medium", "yes", []),
    ("it_IT-serena-medium", "yes", []),
    ("tr_TR-antalia-medium", "yes: CC BY 4.0, speaker agreed in writing, base LJSpeech", []),
    ("tr_TR-antalia-medium", "the same, calmer", ["--noise-scale", "0.5", "--noise-w-scale", "0.333"]),
    ("tr_TR-dfki-medium", "no: recordings not for commercial use", []),
    ("de_DE-thorsten-medium", "yes", []),
    ("en_US-mike-medium", "yes", []),
]
_SAME = {"\u0643": "\u06a9", "\u064a": "\u06cc", "\u0649": "\u06cc", "\u0629": "\u0647", "\u0623": "\u0627",
         "\u0625": "\u0627", "\u0622": "\u0627", "\u0624": "\u0648", "\u0626": "\u06cc"}


def words(text, language):
    """What is compared: lower case, no punctuation, one form for letters Arabic and Persian write in two."""
    out = []
    for c in unicodedata.normalize("NFKC", text or "").casefold():
        if c in "\u200c\u200d\u0640" or unicodedata.category(c) == "Mn":
            continue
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


def fetch(voice, folder):
    language, name, quality = voice.split("-")
    base = ELSEWHERE.get(voice) or f"{PIPER}{language.split('_')[0]}/{language}/{name}/{quality}/{voice}"
    path = os.path.join(folder, voice + ".onnx")
    for end in (".onnx", ".onnx.json"):
        urllib.request.urlretrieve(base + end, os.path.join(folder, voice + end))
    with open(path, "rb") as f:
        return path, hashlib.sha256(f.read()).hexdigest()


def speak(command, path, text, wav, more):
    started = time.perf_counter()
    subprocess.run(command + ["--model", path, "--output_file", wav, *more], input=text.encode("utf-8"), check=True,
                   env={**os.environ, "PYTHONUTF8": "1"}, timeout=600)
    took = time.perf_counter() - started
    with wave.open(wav) as w:
        return took, w.getnframes() / w.getframerate()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="voices")
    parser.add_argument("--only", default="", help="languages, for example fa,tr")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    os.makedirs("voice-files", exist_ok=True)
    from faster_whisper import WhisperModel
    ear = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    plain = [sys.executable, "-m", "piper_tts"]
    rows = []
    for voice, allowed, more in VOICES:
        language = voice[:2]
        if args.only and language not in args.only.split(","):
            continue
        with open(os.path.join(HERE, "voice_samples", language + ".txt"), encoding="utf-8") as f:
            text = f.read().strip()
        ways = [(voice + ("-calm" if "--noise-scale" in more else ""), plain)]
        if language == "zh":       # with the word list the app uses, and with Piper's own model
            ways = [(voice, [sys.executable, os.path.join(HERE, "..", "app", "services", "speak_chinese.py")]), (voice + "-g2pw", plain)]
        try:
            path, digest = fetch(voice, "voice-files")
            size = round((os.path.getsize(path) + os.path.getsize(path + ".json")) / 1e6)
        except Exception as e:
            rows.append({"voice": voice, "allowed": allowed, "error": str(e)[:200]})
            continue
        for name, command in ways:
            row = {"voice": name, "allowed": allowed, "mb": size, "sha256": digest}
            try:
                wav = os.path.join(args.out, name + ".wav")
                took, seconds = speak(command, path, text, wav, more)
                heard = " ".join(s.text.strip() for s in ear.transcribe(wav, language=language, beam_size=5)[0])
                said = words(text, language)
                got = words(heard, language)
                row.update(wrong=round(100 * distance(said, got) / len(said)),
                           letters=round(100 * distance("".join(said), "".join(got)) / len("".join(said))), seconds=round(seconds, 1),
                           s_per_s=round(took / seconds, 2), heard=heard)
            except Exception as e:
                row["error"] = str(e)[:300]
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    with open(os.path.join(args.out, "voices.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    lines = ["| voice | MB | may be used | wrong words % | wrong letters % | s of sound | s per s |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r['voice']} | {r.get('mb', '')} | {r['allowed']} | {r.get('wrong', r.get('error'))} | {r.get('letters', '')} | {r.get('seconds', '')} | {r.get('s_per_s', '')} |" for r in rows]
    with open(os.path.join(args.out, "table.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
