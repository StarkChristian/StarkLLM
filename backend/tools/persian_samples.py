"""Persian voices that may be used: each reads the same three everyday sentences (a date, an amount, a name), so that a
person can listen, and the reading itself is checked. Persian does not write its short vowels nor the "ezafe", the
short -e that joins two words: what turns the letters into sounds decides whether a sentence sounds right.

Runs on GitHub's machines (.github/workflows/voices.yml), never on a user's PC. Nothing here is part of the app.

    cd backend && python -m tools.persian_samples --out voices

voice_samples/fa_everyday.json: "said" is how a person says it, written the way persian-g2p-tiny writes sounds
(A = long a, S = sh, C = ch, Z = zh, ? = glottal stop, -e / -ye = ezafe); "marked" is the text with its vowel signs.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.request
import wave

import numpy as np

from tools.measure_voices import HERE, distance, fetch, words

HUB = "https://huggingface.co/"
TINY_AVA = HUB + "mehdi-hf/tiny-ava/resolve/3640815e1b1b428421b48f4a4b760e678f27dd39/onnx/tiny-ava-v2"
READER = HUB + "spaces/mehdi-hf/tiny-ava-demo/resolve/main/assets/g2p/g2p_"       # persian-g2p-tiny (MIT) as 8-bit ONNX
SOUNDS = {"a": "a", "A": "\u0251", "e": "e", "o": "o", "i": "i", "u": "u", "g": "\u0261", "?": "\u0294", "S": "\u0283",
          "Z": "\u0292", "C": "t\u0283", "j": "d\u0292", "y": "j", **{c: c for c in "pbtdkqfvszxhmnlr"}}
VOWELS = "aAeoiu"


def load(name):
    with open(os.path.join(HERE, "voice_samples", name), encoding="utf-8") as f:
        return f.read()


def numbers(text):
    """Digits as words."""
    from unicode_rbnf import RbnfEngine
    engine = RbnfEngine.for_language("fa")

    def word(m):
        found = engine.format_number(int(unicodedata.normalize("NFKC", m.group(0)).translate(str.maketrans(
            "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9", "0123456789"))))
        return getattr(found, "text", found)
    return re.sub(r"\d+", word, text)


class Reader:
    """persian-g2p-tiny: letters -> sounds with the ezafe, greedy."""

    def __init__(self):
        import onnxruntime as ort
        for part in ("encoder", "decoder"):
            urllib.request.urlretrieve(READER + part + ".onnx", f"voice-files/g2p_{part}.onnx")
        self.enc, self.dec = (ort.InferenceSession(f"voice-files/g2p_{p}.onnx", providers=["CPUExecutionProvider"]) for p in ("encoder", "decoder"))

    def __call__(self, text):
        ids = np.array([[b + 3 for b in text.encode("utf-8")] + [1]], dtype=np.int64)
        mask = np.ones_like(ids)
        hidden = self.enc.run(None, {"input_ids": ids, "attention_mask": mask})[0]
        out = [0]
        for _ in range(400):
            logits = self.dec.run(None, {"decoder_input_ids": np.array([out], dtype=np.int64), "encoder_hidden_states": hidden,
                                         "encoder_attention_mask": mask})[0]
            best = int(logits[0, -1].argmax())
            if best == 1:
                break
            out.append(best)
        return bytes(i - 3 for i in out[1:] if 3 <= i <= 258).decode("utf-8", "ignore").strip()


def clauses(text):
    """The pieces between the punctuation marks, and the marks."""
    return [p.strip() for p in re.split("([.,!?;:\u060c\u061b\u061f])", text) if p.strip()]


def sounds_of(text, reader):
    return " ".join(p if len(p) == 1 else reader(p) for p in clauses(text))


def espeak(text):
    from piper_tts.phonemize_espeak import EspeakPhonemizer
    return " ".join("".join(s) for s in EspeakPhonemizer().phonemize("fa", text))


def with_ezafe(text, reader):
    """The text with the ezafe written where persian-g2p-tiny hears one, so that espeak-ng (Piper) says it too: a kasra,
    or the small hamze on a final -e. The other words and the digits stay as they are."""
    out = []
    for piece in clauses(text):
        tokens = piece.split()
        spoken = [numbers(t).split() for t in tokens]
        sounds = reader(" ".join(w for s in spoken for w in s)).split() if len(piece) > 1 else []
        if len(sounds) == sum(map(len, spoken)):
            at = 0
            for i, words_of in enumerate(spoken):
                at += len(words_of)
                joined = re.search("-(ye|e)$", sounds[at - 1])
                last, before = tokens[i][-1], tokens[i][-2:-1]
                if not joined or last in "\u0654\u0650\u06c0" or not last.isalpha() or (last == "\u06cc" and before in ("\u0627", "\u0648")):
                    continue
                tokens[i] += "\u0654" if joined.group(1) == "ye" and last == "\u0647" else "\u0650"
        out.append(" ".join(tokens))
    return re.sub(r" (?=[.,!?;:\u060c\u061b\u061f])", "", " ".join(out))


def plain(sounds):
    """One spelling for both ways of writing sounds, to compare them."""
    s = unicodedata.normalize("NFC", sounds)
    for a, b in (("t\u0283", "C"), ("d\u0292", "J"), ("\u0283", "S"), ("\u0292", "Z"), ("j", "y"), ("J", "j"), ("\u0251", "A"), ("\u0252", "A"),
                 ("\u00e6", "a"), ("\u025b", "e"), ("\u0254", "o"), ("\u027e", "r"), ("\u0279", "r"), ("\u0262", "q"), ("\u0263", "q"),
                 ("\u03c7", "x"), ("\u0261", "g")):
        s = s.replace(a, b)
    return re.sub(r"[^A-Za-z ]", "", s).split()


def said_plain(said):
    return [re.sub("[^A-Za-z]", "", w) for w in said.split() if re.search("[A-Za-z]", w)]


def reading(said, heard):
    """Wrong sounds in percent, and at how many places the ezafe was said."""
    gold, got = said_plain(said), heard
    wrong = round(100 * distance("".join(gold), "".join(got)) / len("".join(gold)))
    # the words are put next to each other at the least cost; then: does the word end in the joining -e?
    n, m = len(gold), len(got)
    cost = [[(i + j, None) for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            same = distance(gold[i - 1], got[j - 1]) / max(len(gold[i - 1]), len(got[j - 1]))
            cost[i][j] = min((cost[i - 1][j - 1][0] + same, "both"), (cost[i - 1][j][0] + 1, "gold"), (cost[i][j - 1][0] + 1, "got"), key=lambda c: c[0])
    pair, i, j = {}, n, m
    while i and j:
        step = cost[i][j][1]
        if step == "both":
            pair[i - 1] = got[j - 1]
        i, j = i - (step != "got"), j - (step != "gold")
    joined = [k for k, w in enumerate(w for w in said.split() if re.search("[A-Za-z]", w)) if re.search("-(y?e)$", w)]
    ends = [k for k in joined if pair.get(k, "").endswith("ye" if gold[k].endswith("ye") else "e")]
    return {"wrong_sounds": wrong, "ezafe": f"{len(ends)} of {len(joined)}", "missing": [gold[k] + " -> " + pair.get(k, "") for k in joined if k not in ends]}


def piper(model, text, wav, speaker=None, calm=False):
    more = [] if speaker is None else ["--speaker", str(speaker)]
    more += ["--noise-scale", "0.5", "--noise-w-scale", "0.333"] if calm else []      # less change from run to run
    subprocess.run([sys.executable, "-m", "piper_tts", "--model", model, "--output_file", wav, *more], input=text.encode("utf-8"),
                   check=True, env={**os.environ, "PYTHONUTF8": "1"}, timeout=300)


class TinyAva:
    def __init__(self):
        import onnxruntime as ort
        for end in (".onnx", ".json"):
            urllib.request.urlretrieve(TINY_AVA + end, "voice-files/tiny-ava-v2" + end)
        with open("voice-files/tiny-ava-v2.json", encoding="utf-8") as f:
            self.ids = {s: i for i, s in enumerate(json.load(f)["symbols"])}
        self.session = ort.InferenceSession("voice-files/tiny-ava-v2.onnx", providers=["CPUExecutionProvider"])

    def __call__(self, said, wav, voice=2):
        symbols, stress = ["<bos>"], [0]
        for word in said.replace("\u060c", ",").split():
            if len(word) == 1 and not word.isalpha():
                symbols.append(word)
                stress.append(0)
                continue
            if symbols[-1] not in ("<bos>", ",", ".", "?", "!"):
                symbols.append("<sp>")
                stress.append(0)
            stem, _, joined = word.partition("-")
            stem = stem[1:] if len(stem) > 1 and stem[0] == "?" and stem[1] in VOWELS else stem
            last = max((i for i, c in enumerate(stem) if c in VOWELS), default=-1)
            for i, c in enumerate(stem + joined):
                if c in SOUNDS:
                    symbols.append(SOUNDS[c])
                    stress.append(1 if i == last else 2 if i >= len(stem) and c in VOWELS else 0)
        tokens = np.array([[self.ids[s] for s in symbols + ["<eos>"]]], dtype=np.int64)
        one = lambda v: np.array([v], dtype=np.float32)
        audio = self.session.run(["audio"], {"tokens": tokens, "stress": np.array([stress + [0]], dtype=np.int64), "voice": np.array([voice], dtype=np.int64),
                                             "speed": one(1), "pitch_shift": one(0), "pitch_range": one(1)})[0].reshape(-1)
        with wave.open(wav, "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", ""))
            w.writeframes((np.clip(audio, -0.99, 0.99) * 32767).astype("<i2").tobytes())


def join(parts, wav):
    """The sentences one after the other, with a short pause."""
    sound = []
    for p in parts:
        with wave.open(p) as w:
            rate, frames = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        sound += [frames, np.zeros(int(rate * 0.6), dtype="<i2")]
    with wave.open(wav, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(np.concatenate(sound).tobytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="voices")
    out = parser.parse_args().out
    for folder in (out, "voice-files", "parts"):
        os.makedirs(folder, exist_ok=True)
    sentences = json.loads(load("fa_everyday.json"))
    reader, report = Reader(), []
    read = [sounds_of(numbers(s["text"]), reader) for s in sentences]
    signs = [with_ezafe(s["text"], reader) for s in sentences]
    print("with the ezafe written:", signs)
    for s, r, marked in zip(sentences, read, signs):
        for way, heard in (("espeak-ng", plain(espeak(s["text"]))), ("espeak-ng, ezafe written by persian-g2p-tiny", plain(espeak(marked))),
                           ("espeak-ng, vowel signs by hand", plain(espeak(s["marked"]))), ("persian-g2p-tiny", said_plain(r))):
            report.append({"way": way, "sentence": s["text"], "heard": " ".join(heard), **reading(s["said"], heard)})
            print(json.dumps(report[-1], ensure_ascii=False), flush=True)

    alifthi = fetch("fa_IR-alifthi-medium", "voice-files")[0]
    reza = fetch("fa_IR-reza_ibrahim-medium", "voice-files")[0]
    ava = TinyAva()
    everything = sentences
    sentences = [s for s in sentences if s.get("listen", True)]
    ways = {"1-alifthi-mana-plain": lambda i, w: piper(alifthi, sentences[i]["text"], w, 2),
            "2-alifthi-mana-with-ezafe": lambda i, w: piper(alifthi, signs[i], w, 2),
            "2b-alifthi-mana-with-ezafe-calm": lambda i, w: piper(alifthi, signs[i], w, 2, True)}
    for number, speaker, name in ((3, 1, "gptinformal"), (4, 3, "man4"), (5, 4, "man12"), (6, 5, "man27"), (7, 6, "man40")):
        ways[f"{number}-alifthi-{name}-with-ezafe-calm"] = lambda i, w, speaker=speaker: piper(alifthi, signs[i], w, speaker, True)
    ways["8-tiny-ava-mana"] = lambda i, w: ava(read[i], w)
    ways["9-ava-82m"] = None                                 # made by its own program in the workflow
    ways["open-reza-ibrahim-plain"] = lambda i, w: piper(reza, sentences[i]["text"], w)
    ways["open-reza-ibrahim-with-ezafe"] = lambda i, w: piper(reza, signs[i], w)

    from faster_whisper import WhisperModel
    ear = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    want = words(numbers(" ".join(s["text"] for s in sentences)), "fa")
    rows = ["| sample | wrong words % | wrong letters % | heard |", "|---|---|---|---|"]
    for name, make in ways.items():
        try:
            parts = [f"parts/{name}-{i}.wav" for i in range(len(sentences))]
            for i, part in enumerate(parts):
                if make:
                    make(i, part)
            wav = os.path.join(out, f"fa-{name}.wav")
            join(parts, wav)
            heard = " ".join(s.text.strip() for s in ear.transcribe(wav, language="fa", beam_size=5)[0])
            got = words(numbers(heard), "fa")
            rows.append(f"| {name} | {round(100 * distance(want, got) / len(want))} | "
                        f"{round(100 * distance(''.join(want), ''.join(got)) / len(''.join(want)))} | {heard} |")
        except Exception as e:
            rows.append(f"| {name} | {str(e)[:200]} | | |")
        print(rows[-1], flush=True)
    rows += ["", "| read by | sentence | wrong sounds % | ezafe said | not said |", "|---|---|---|---|---|"]
    rows += [f"| {r['way']} | {[s['text'] for s in everything].index(r['sentence']) + 1} | {r['wrong_sounds']} | {r['ezafe']} | {', '.join(r['missing'])} |" for r in report]
    with open(os.path.join(out, "persian.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
