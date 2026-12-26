"""The Persian voice as the app speaks it (app/services/speak_persian.py): is the reader of the letters, computed with
numpy, the same as the maker's library; how many ezafe are said; what a speech model hears in everyday answers; how long
it takes until the first sound. Runs on GitHub's machines (.github/workflows/voices.yml), never on a user's PC.

    cd backend && MAKER=/path/to/python-with-transformers python -m tools.persian_check --out voices
"""
import argparse
import json
import os
import subprocess
import sys
import time
import wave

import numpy as np

from app.services import persian_text, voice_packages, voice_service
from tools.measure_voices import distance, words
from tools.persian_samples import load, reading, said_plain

HERE = os.path.dirname(os.path.abspath(__file__))
ANSWERS = os.path.join(os.path.dirname(HERE), "tests", "fixtures", "spoken_fa", "answers.json")
MAKER = """
import json, sys
from transformers import T5ForConditionalGeneration
import torch
model = T5ForConditionalGeneration.from_pretrained("mehdi-hf/persian-g2p-tiny", revision="3f6994c82e52628fe948102a7009d281fc9aa99d").eval()
out = []
for text in json.load(open(sys.argv[1], encoding="utf-8")):
    ids = torch.tensor([[b + 3 for b in text.encode("utf-8")] + [1]])
    with torch.no_grad():
        best = model.generate(ids, attention_mask=torch.ones_like(ids), num_beams=1, do_sample=False, max_new_tokens=400)[0].tolist()
    out.append(bytes(i - 3 for i in best if 3 <= i <= 258).decode("utf-8", "ignore").strip())
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"))
"""


def level(frames):
    """(loudest point, mean level) of 16-bit sound in dB below full level; silence is -120."""
    sound = np.frombuffer(frames, dtype="<i2").astype(np.float64) / 32768
    db = lambda v: round(20 * float(np.log10(max(float(v), 1e-6))), 1)
    return (db(np.abs(sound).max(initial=0)), db(np.sqrt(np.mean(sound ** 2)) if len(sound) else 0))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="voices")
    out = parser.parse_args().out
    os.makedirs(out, exist_ok=True)
    report = []

    def tell(line):
        report.append(line)
        print(line, flush=True)

    voice_packages.download("fa")                              # the files as the app fetches them, with their checksums
    voice = voice_packages.PACKAGES["fa"]["voice"]
    model = voice_service.voice_models()[voice]
    sys.path.append(os.path.dirname(os.path.abspath(persian_text.__file__)))
    import speak_persian as S
    start = time.perf_counter()
    reader = S.Reader(model[:-len(".onnx")] + S.READER_FILE)
    tell(f"- opening the reader: {time.perf_counter() - start:.2f} s")

    with open(ANSWERS, encoding="utf-8") as f:
        answers = json.load(f)
    everyday = json.loads(load("fa_everyday.json"))
    lines = [c for t in [a["text"] for a in answers] + [s["text"] for s in everyday] for line in persian_text.spoken(t).split("\n")
             for c in S.clauses(line) if len(c) > 1 and not any("A" <= x <= "z" for x in c)]
    start = time.perf_counter()
    own = [reader(c) for c in lines]
    tell(f"- the reader: {len(lines)} pieces in {time.perf_counter() - start:.1f} s")
    with open("lines.json", "w", encoding="utf-8") as f:
        json.dump(lines, f)
    subprocess.run([os.environ["MAKER"], "-c", MAKER, "lines.json", "maker.json"], check=True)
    with open("maker.json", encoding="utf-8") as f:
        theirs = json.load(f)
    other = [(c, a, b) for c, a, b in zip(lines, own, theirs) if a != b]
    tell(f"- the same as the maker's library: {len(lines) - len(other)} of {len(lines)}")
    for case in other[:10]:
        tell(f"  - {case}")

    said_all = total = 0
    tell("\n| sentence | wrong sounds % | ezafe said | not said | heard |\n|---|---|---|---|---|")
    for i, s in enumerate(everyday, 1):
        heard = " ".join(" ".join(S.persian_sounds(c.split(), reader)) for line in persian_text.spoken(s["text"]).split("\n")
                         for c in S.clauses(line) if c not in S.MARKS)
        r = reading(s["said"], said_plain(heard))
        got, _, of = r["ezafe"].split()
        said_all, total = said_all + int(got), total + int(of)
        tell(f"| {i} | {r['wrong_sounds']} | {r['ezafe']} | {', '.join(r['missing'])} | {heard} |")
    tell(f"\n**Ezafe: {said_all} of {total}**\n")

    tell("Latin words: " + "; ".join(f"{w} = {' '.join(''.join(x for x, _ in p) for p in S.latin_signs(w))}" for w in (
        "StarkLLM", "Christian", "starkllm", "GmbH", "IBAN", "Rechnung", "Finanzamt", "Microsoft", "Berlin", "Qwen", "Excel", "invoice", "Wi")) + "\n")

    from faster_whisper import WhisperModel
    ear = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    tell("| answer | seconds to make | seconds of sound | loudest point dB | mean level dB | wrong letters % | heard |\n|---|---|---|---|---|---|---|")
    for i, a in enumerate([*({"text": s["text"], "spoken": persian_text.spoken(s["text"])} for s in everyday[:3]), *answers], 1):
        wav = os.path.join(out, f"answer-{i:02}.wav")
        start = time.perf_counter()
        voice_service.voice_service.synthesize(a["text"], wav, voice)
        took = time.perf_counter() - start
        with wave.open(wav) as w:
            length = w.getnframes() / w.getframerate()
            top, mean = level(w.readframes(w.getnframes()))
        heard = " ".join(s.text.strip() for s in ear.transcribe(wav, language="fa", beam_size=5)[0])
        want, got = "".join(words(a["spoken"], "fa")), "".join(words(persian_text.spoken(heard), "fa"))
        tell(f"| {i} | {took:.2f} | {length:.1f} | {top} | {mean} | {round(100 * distance(want, got) / len(want))} | {heard} |")

    long = " ".join(persian_text.spoken(a["text"]).replace("\n", " ") for a in answers) * 3
    wav = os.path.join(out, "long.wav")
    start = time.perf_counter()
    voice_service.voice_service.synthesize(long, wav, voice)
    with wave.open(wav) as w:
        tell(f"\n- a long answer of {len(long)} characters at once: {time.perf_counter() - start:.1f} s for {w.getnframes() / w.getframerate():.0f} s of sound")
    first = []
    for _ in range(5):
        start = time.perf_counter()
        voice_service.voice_service.synthesize(everyday[0]["text"], wav, voice)
        first.append(time.perf_counter() - start)
    os.remove(wav)
    tell(f"- the first sentence, five times ({os.cpu_count()} cores): {', '.join(f'{t:.2f}' for t in first)} s")
    with open(os.path.join(out, "persian-app.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")


if __name__ == "__main__":
    main()
