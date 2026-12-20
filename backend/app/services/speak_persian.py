"""The Persian voice "mana" of tiny-ava (Mehdi Allahyari / OncillaAI, CC BY 4.0): onnxruntime and numpy, no other library.

Run as a file of its own by voice_service.speak_command (through onnx_quiet.RUN_QUIET), with Piper's arguments:
the text comes in on stdin, the sound goes to --output_file, sentence by sentence. Three steps: the text as it is said
(persian_text.py), its sounds with the ezafe (persian_reader.py), the voice. Latin words are turned into sounds by the
espeak-ng that Piper brings, and the same voice speaks them.
"""
import argparse
import json
import os
import re
import sys
import wave

import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))      # the engine's `app` package is not needed here

import persian_text                                              # noqa: E402
from persian_reader import Reader                                # noqa: E402

READER_FILE = ".reader.safetensors"          # next to the voice, with its name (voice_packages.py)
MANA = 2                                     # the model has four voices; the recordings of this one are Mana-TTS (CC0)
RATE, CLAUSE = 24000, 160
ENOUGH, TOO_MANY = 250, 380                  # signs spoken at once; the voice stops after 32 seconds of sound
PAUSE = 0.28                                 # seconds after a sentence
MARKS = ",.?!;:"
VOWELS = "aAeoiu"
SOUNDS = {"a": "a", "A": "\u0251", "e": "e", "o": "o", "i": "i", "u": "u", "g": "\u0261", "?": "\u0294", "S": "\u0283",
          "Z": "\u0292", "C": "t\u0283", "j": "d\u0292", "y": "j", **{c: c for c in "pbtdkqfvszxhmnlr"}}
GERMAN = re.compile(r"[\u00e4\u00f6\u00fc\u00df]|(?:ung|ungen|keit|heit|schaft|amt|steuer|kasse|straße|vertrag|schein|bescheid)$|sch", re.I)


def clauses(sentence):
    """The pieces between the marks, and the marks. A very long piece is cut at a space."""
    out = []
    for piece in re.split(f"([{MARKS}])", sentence):
        piece = piece.strip()
        while len(piece) > CLAUSE:
            cut = piece.rfind(" ", 0, CLAUSE)
            cut = cut if cut > 0 else CLAUSE
            out.append(piece[:cut])
            piece = piece[cut:].strip()
        if piece:
            out.append(piece)
    return out


def persian_sounds(words, reader):
    """The sounds of some Persian words: from the reader, but the words of numbers, dates and amounts from the list in
    persian_words.json, with the ezafe the reader heard or the text has."""
    known = persian_text.WORDS["sounds"]
    said = reader(" ".join(words)).split()
    if len(said) != len(words):
        said = [s for w in words for s in (reader(w).split() if persian_text.bare(w) not in known else [w])] if len(words) > 1 else said
        if len(said) != len(words):
            return said
    out = []
    for i, (word, heard) in enumerate(zip(words, said)):
        if word == persian_text.WORDS["and"]:                  # "o" between the parts of a number, as people say it
            near = [persian_text.bare(w) in known for w in words[max(0, i - 1):i + 2]]
            out.append("o" if len(near) == 3 and near[0] and near[2] else heard)
            continue
        sounds = known.get(persian_text.bare(word))
        if sounds:
            joined = re.search("-y?e$", heard) or word[-1] in persian_text.KASRA + persian_text.HAMZA
            heard = sounds + (("-ye" if sounds[-1] in VOWELS else "-e") if joined else "")
        out.append(heard)
    return out


def persian_signs(word):
    """One word -> [(sign of the voice, stress)]: 1 on the last vowel of the word itself, 2 on the ezafe."""
    stem, _, joined = word.partition("-")
    stem = stem[1:] if len(stem) > 1 and stem[0] == "?" and stem[1] in VOWELS else stem
    last = max((i for i, c in enumerate(stem) if c in VOWELS), default=-1)
    return [(SOUNDS[c], 1 if i == last else 2 if i >= len(stem) and c in VOWELS else 0)
            for i, c in enumerate(stem + joined) if c in SOUNDS]


def latin_signs(word, signs):
    """A Latin word -> the same, in German when it looks German, else in English."""
    from piper_tts.phonemize_espeak import EspeakPhonemizer
    word = re.sub(r"(?<=[a-z])(?=[A-Z]{2,})", " ", word)          # StarkLLM: Stark, L L M
    said = "".join("".join(s) for s in EspeakPhonemizer().phonemize("de" if GERMAN.search(word) else "en-us", word))
    return ipa_signs(said, signs)


_LIKE = {"\u0281": "\u027e", "\u0250\u032f": "\u0250", "y": "u\u02d0", "\u00f8": "\u025c\u02d0", "\u0153": "\u025b", "\u00e7": "\u0283",
         "\u028f": "\u028a", "\u0252": "\u0251\u02d0", "g": "\u0261", "\u02d0": "", "\u027b": "\u0279", "\u026b": "l", "\u0254\u00f8": "\u0254\u026a"}


def ipa_signs(said, signs):
    """Sounds as espeak-ng writes them -> [(sign of the voice, stress)]; the longest sign that fits is taken."""
    out, stress, i = [], 0, 0
    while i < len(said):
        if said[i] in "\u02c8\u02cc":
            stress = 1 if said[i] == "\u02c8" else 2
        elif said[i] == " ":
            out.append(("<sp>", 0))
        else:
            found = next((said[i:i + n] for n in (3, 2, 1) if said[i:i + n] in signs and said[i:i + n] not in MARKS), None)
            like = next((said[i:i + n] for n in (2, 1) if said[i:i + n] in _LIKE), None) if not found else None
            found, length = (found, len(found)) if found else (_LIKE[like], len(like)) if like else ("", 1)
            if found in signs:
                vowel = found[0] in "\u0259\u0250\u025a\u1d7bi\u026a\u025b\u00e6\u028c\u0251\u0254\u028au\u025ceao"
                out.append((found, stress if vowel else 0))
                stress = 0 if vowel else stress
            i += length
            continue
        i += 1
    return out


def sentence_signs(sentence, reader, signs, latin=latin_signs):
    """One sentence -> a list of pieces the voice can speak at once, each [(sign, stress)]."""
    pieces, now = [], []
    for part in clauses(sentence):
        if part in MARKS:
            now.append((part, 0))
            if len(now) > ENOUGH:
                pieces.append(now)
                now = []
            continue
        words = []
        for run in re.findall(r"[A-Za-z\u00c0-\u024f'][\w']*|[^A-Za-z\u00c0-\u024f']+", part):
            if run[0].isalpha() and run[0] < "\u0250" or run[0] == "'":
                words.append(latin(run, signs))
            elif re.search(r"\w", run):
                words += [persian_signs(w) for w in persian_sounds(run.split(), reader)]
        for word in filter(None, words):
            if now and now[-1][0] not in MARKS:
                now.append(("<sp>", 0))
            now += word
        while len(now) > TOO_MANY:             # cut between two words
            cut = max((i for i, (s, _) in enumerate(now[:TOO_MANY]) if s == "<sp>"), default=TOO_MANY)
            pieces.append(now[:cut])
            now = now[cut:] if now[cut][0] != "<sp>" else now[cut + 1:]
    return pieces + ([now] if any(s not in MARKS for s, _ in now) else [])


class Mana:
    def __init__(self, model):
        import onnxruntime
        with open(model + ".json", encoding="utf-8") as f:
            self.signs = {s: i for i, s in enumerate(json.load(f)["symbols"])}
        self.session = onnxruntime.InferenceSession(model, providers=["CPUExecutionProvider"])

    def __call__(self, piece, speed=1.0):
        piece = [("<bos>", 0), *piece, ("<eos>", 0)]
        one = lambda v: np.array([v], dtype=np.float32)
        sound = self.session.run(["audio"], {
            "tokens": np.array([[self.signs[s] for s, _ in piece]], dtype=np.int64),
            "stress": np.array([[n for _, n in piece]], dtype=np.int64), "voice": np.array([MANA], dtype=np.int64),
            "speed": one(speed), "pitch_shift": one(0), "pitch_range": one(1)})[0].reshape(-1)
        return (np.clip(sound, -0.99, 0.99) * 32767).astype("<i2")


def speak(text, reader, voice, write, speed=1.0):
    """write() gets the sound of one piece after the other: what is ready can be heard before the rest is."""
    for line in persian_text.spoken(text).split("\n"):
        for piece in sentence_signs(line, reader, voice.signs):
            write(voice(piece, speed).tobytes())
        write(bytes(2 * int(RATE * PAUSE / speed)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--output_file", required=True)
    parser.add_argument("--length-scale", type=float, default=1.0, help="like Piper: 0.8 is faster, 1.2 slower")
    args, _ = parser.parse_known_args()
    speed = min(1.3, max(0.6, 1 / args.length_scale))          # beyond that the voice swallows sounds
    sys.stdin.reconfigure(encoding="utf-8")                    # Windows would read the text in its own character set
    reader, voice = Reader(args.model[:-len(".onnx")] + READER_FILE), Mana(args.model)
    with wave.open(args.output_file, "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        speak(sys.stdin.read(), reader, voice, out.writeframesraw, speed)


if __name__ == "__main__":
    main()
