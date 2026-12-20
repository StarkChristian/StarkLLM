"""Words of StarkLLM's own Persian texts that the reader (persian-g2p-tiny) says in another way than the dictionary. The
dictionary is English Wiktionary (CC BY-SA 4.0), as machine-readable by kaikki.org: the pronunciation marked "Iran". A word
counts only when all its entries have the same reading there. Nothing is copied into the app by this tool: a person takes
single readings from the list into app/services/persian_words.json. Runs on GitHub's machines.

    cd backend && python -m tools.persian_words_check --out voices
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
import unicodedata
import urllib.request

from app.services import persian_text, voice_packages, voice_service

DICTIONARY = "https://kaikki.org/dictionary/Persian/kaikki.org-dictionary-Persian.jsonl"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IPA = (("t\u0361\u0283", "C"), ("d\u0361\u0292", "j"), ("\u0283", "S"), ("\u0292", "Z"), ("j", "y"), ("\u0252", "A"), ("\u0251", "A"), ("\u00e6", "a"), ("\u0266", "h"),
       ("\u0294", "?"), ("\u0261", "g"), ("\u0262", "q"), ("\u0263", "q"), ("\u0281", "q"), ("\u03c7", "x"), ("\u0279", "r"), ("\u027e", "r"), ("\u026b", "l"),
       ("\u028b", "v"), ("\u014b", "n"), ("\u0274", "n"), ("\u0254", "o"), ("\u025b", "e"), ("\u026a", "i"), ("\u028a", "u"))


def sounds(ipa):
    """"[qae.r...]" -> "qarArdAd": Iranian IPA in the letters of the reader."""
    said = unicodedata.normalize("NFD", ipa).replace("d\u0361\u0292", "\x01").replace("t\u0361\u0283", "C")
    for a, b in IPA[2:]:
        said = said.replace(a, b)
    return re.sub("[^A-Za-z?]", "", said.replace("\x01", "j"))


def same(word):
    """What is compared: glottal stops at the beginning, doubled letters and the final sound of ow do not count."""
    return re.sub(r"(.)\1", r"\1", re.sub("^\\?", "", word)).replace("ow", "o").replace("ov", "o").replace("ei", "ey")


def plain(word):
    return re.sub("[\u064b-\u0655]", "", persian_text._letters(word))


def dictionary():
    found = collections.defaultdict(set)
    with urllib.request.urlopen(DICTIONARY, timeout=300) as f:
        for line in f:
            entry = json.loads(line)
            for s in entry.get("sounds") or []:
                if "Iran" in (s.get("tags") or []) and "formal" in s["tags"] and s.get("ipa"):
                    found[plain(entry["word"])].add(sounds(s["ipa"]))
    return found


def texts():
    with open(os.path.join(ROOT, "frontend", "src", "i18n", "fa.json"), encoding="utf-8") as f:
        yield from json.load(f).values()
    for pattern in ("frontend/help/fa/*.md", "backend/tests/fixtures/*/fa-*.txt"):
        for path in sorted(glob.glob(os.path.join(ROOT, *pattern.split("/")))):
            with open(path, encoding="utf-8") as f:
                yield f.read()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="voices")
    out = parser.parse_args().out
    os.makedirs(out, exist_ok=True)
    voice_packages.PACKAGES["fa"]["offered"] = True            # only in this process
    voice_packages.download("fa")
    model = voice_service.voice_models()[voice_packages.PACKAGES["fa"]["voice"]]
    sys.path.append(os.path.dirname(os.path.abspath(persian_text.__file__)))
    import speak_persian as S
    reader, known = S.Reader(model[:-len(".onnx")] + S.READER_FILE), dictionary()
    read = collections.defaultdict(collections.Counter)
    pieces = {c for text in texts() if isinstance(text, str) for line in persian_text.spoken(text).split("\n") for c in S.clauses(line)
              if c not in S.MARKS and not re.search("[A-Za-z]", c)}
    for piece in sorted(pieces):
        words = piece.split()
        said = S.persian_sounds(words, reader)
        if len(said) == len(words):
            for w, s in zip(words, said):
                read[w if w == persian_text.WORDS["ones"][9] else plain(w)][re.sub("-y?e$", "", s)] += 1
    # "no" and "nine" are written alike: in our texts, and in sentences where it is known which one is meant
    no, nine = persian_text.WORDS["no"], persian_text.WORDS["ones"][9]
    print("no and nine in our texts:", dict(read.get(no, {})), dict(read.get(nine, {})))
    with open(os.path.join(os.path.dirname(__file__), "voice_samples", "fa_nine.json"), encoding="utf-8") as f:
        sentences = json.load(f)
    wrong = 0
    for sentence, expected in sentences:
        clauses = [c.split() for line in persian_text.spoken(sentence).split("\n") for c in S.clauses(line) if c not in S.MARKS]
        got = [s.partition("-")[0] for words in clauses for w, s in zip(words, S.persian_sounds(words, reader)) if persian_text.bare(w) in (no, nine)]
        if got != expected.split():
            wrong += 1
            print("other:", sentence, got)
    print(len(sentences), "sentences with no or nine,", wrong, "wrong")
    for said in persian_text.WORDS["joined_pairs"].values():
        print("pair:", said, " ".join(S.persian_sounds(said.split(), reader)), "| without the sign:",
              " ".join(reader(re.sub("[\u064b-\u0655]", "", said)).split()))
    rows = []
    checked = 0
    for word, ways in read.items():
        if not known.get(word):
            continue
        checked += sum(ways.values())
        right = {same(k) for k in known[word]}
        wrong = {w: n for w, n in ways.items() if same(w) not in right}
        if wrong:
            rows.append((sum(wrong.values()), sum(ways.values()), word, sorted(known[word]), wrong))
    rows.sort(key=lambda r: -r[0])
    with open(os.path.join(out, "words.json"), "w", encoding="utf-8") as f:
        json.dump({"pieces": len(pieces), "words": sum(sum(w.values()) for w in read.values()), "in_the_dictionary": checked, "other": rows}, f, ensure_ascii=False)
    print(len(pieces), "pieces;", checked, "words compared;", sum(r[0] for r in rows), "said in another way")
    for r in rows[:150]:
        print(r)


if __name__ == "__main__":
    main()
