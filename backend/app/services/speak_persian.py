"""The Persian voice "mana" of tiny-ava (Mehdi Allahyari / OncillaAI, CC BY 4.0): onnxruntime and numpy, no other library.

Run as a file of its own by voice_service.speak_command (through onnx_quiet.RUN_QUIET), with Piper's arguments:
the text comes in on stdin, the sound goes to --output_file, sentence by sentence. Three steps: the text as it is said
(persian_text.py), its sounds with the ezafe (persian_reader.py), the voice. Latin words are read by the espeak-ng
that Piper brings and said with Persian sounds.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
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
    """The sounds of some Persian words: from the reader, but the words of numbers, dates and amounts, and those it says
    wrongly, from the lists in persian_words.json, with the ezafe the reader heard or the text has."""
    known, numbers = persian_text.KNOWN, persian_text.WORDS["sounds"]
    said = reader(" ".join(words)).split()
    if len(said) != len(words):
        said = [s for w in words for s in (reader(w).split() if persian_text.bare(w) not in known else [w])] if len(words) > 1 else said
        if len(said) != len(words):
            return said
    out = []
    for i, (word, heard) in enumerate(zip(words, said)):
        if word == persian_text.WORDS["and"]:                  # "o" between the parts of a number, as people say it
            near = [persian_text.bare(w) in numbers for w in words[max(0, i - 1):i + 2]]
            out.append("o" if len(near) == 3 and near[0] and near[2] else heard)
            continue
        sounds = known.get(persian_text.bare(word))
        if word == persian_text.WORDS["no"]:
            heard = sounds                                         # never joined to the next word
        elif sounds:
            joined = (re.search("-y?e$", heard) or word[-1] in persian_text.KASRA + persian_text.HAMZA
                      or sounds[-1] == "?" and heard[-1:] == "e"                   # "Soruye?ye": Soru?-e
                      or sounds[-1] == "u" and word[-1] == "\u06cc")               # menu-ye is written with a letter
            heard = sounds + (("-ye" if sounds[-1] in VOWELS else "-e") if joined else "")
        elif "\u0634" in word and "S" not in heard:
            heard = heard.replace("sh", "S")                       # the reader sometimes writes it the English way
        elif "\u0698" in word:
            heard = heard.replace("zh", "Z")
        out.append(heard)
    return out


def persian_signs(word):
    """One word -> [(sign of the voice, stress)]: 1 on the last vowel of the word itself, 2 on the ezafe."""
    stem, _, joined = word.partition("-")
    stem = stem[1:] if len(stem) > 1 and stem[0] == "?" and stem[1] in VOWELS else stem
    last = max((i for i, c in enumerate(stem) if c in VOWELS), default=-1)
    return [(SOUNDS[c], 1 if i == last else 2 if i >= len(stem) and c in VOWELS else 0)
            for i, c in enumerate(stem + joined) if c in SOUNDS]


def latin_signs(word):
    """A Latin word as a Persian speaker says it, in Persian sounds: the voice was trained on them, and says the English
    ones badly. Known names from the list, capitals letter by letter, the rest as espeak-ng reads German or English."""
    names, letters, out = persian_text.WORDS["names"], persian_text.WORDS["letters"], []
    parts = [word] if word.lower() in names else re.findall(r"[A-Z]{2,}(?![a-z])|[A-Z]?[^A-Z]+|[A-Z]", word)       # Stark, LLM
    for part in parts:
        if part.lower() in names:
            out += names[part.lower()].split()
        elif len(part) == 1 or part.isupper() and (len(part) < 5 or not re.search("[AEIOU]", part)):
            out += [letters[c] for c in part.lower() if c in letters]
        else:
            from piper_tts.phonemize_espeak import EspeakPhonemizer
            said = "".join("".join(s) for s in EspeakPhonemizer().phonemize("de" if GERMAN.search(part) else "en-us", part))
            out += in_persian_sounds(said).split()
    return [persian_signs(w) for w in out]


# sounds as espeak-ng writes them -> Persian ones, the longest first
_AS = {"t\u0283": "C", "d\u0292": "j", "ts": "ts", "e\u026a": "ey", "a\u026a": "Ay", "\u0254\u026a": "oy", "\u0254\u00f8": "oy", "o\u028a": "o",
       "a\u028a": "Ao", "i\u0259": "iye", "j": "y", "w": "v", "\u03b8": "s", "\u00f0": "z", "\u0283": "S", "\u0292": "Z", "\u014b\u0261": "ng",
       "\u014bk": "nk", "\u014b": "ng", "\u0261": "g", "g": "g", "\u0279": "r", "\u0281": "r", "\u027e": "r", "\u00e7": "S", "\u025a": "er",
       "\u025c": "er", "\u0250": "A", "\u0259": "e", "\u1d7b": "i", "\u026a": "i", "y": "u", "\u028f": "u", "\u025b": "e", "\u00e6": "a",
       "\u028c": "A", "\u0251": "A", "\u0252": "A", "a": "A", "\u0254": "o", "\u028a": "u", "\u00f8": "o", "\u0153": "o", "\u0294": "",
       **{c: c for c in "pbtdkfvszhmnlreiou"}, "x": "x"}


def in_persian_sounds(said):
    out, i = "", 0
    said = re.sub("[\u02c8\u02cc\u02d0\u032f\u0329]", "", unicodedata.normalize("NFC", said))     # espeak-ng writes c and its cedilla apart
    while i < len(said):
        length = 2 if said[i:i + 2] in _AS else 1
        out += " " if said[i] == " " else _AS.get(said[i:i + length], "")
        i += length
    # no word begins with two consonants: "estArk", "keris"
    return " ".join(re.sub("^s(?=[^aAeoiu])", "?es", re.sub("^([pbtdkgf])(?=[rl])", r"\1e", w)) for w in re.sub("er(?=r)", "e", out).split())


def sentence_signs(sentence, reader, latin=latin_signs):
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
                words += latin(run)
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


def loud(sound):
    """As loud as Piper makes its voices: the loudest point of a piece at the full level (at most four times as loud).
    Without it Persian was about 10 dB quieter than the German voice."""
    return np.clip(sound * min(4.0, 0.99 / max(float(np.abs(sound).max(initial=0)), 1e-6)), -0.99, 0.99)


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
        return (loud(sound) * 32767).astype("<i2")


def speak(text, reader, voice, write, speed=1.0):
    """write() gets the sound of one piece after the other: what is ready can be heard before the rest is."""
    for line in persian_text.spoken(text).split("\n"):
        for piece in sentence_signs(line, reader):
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
