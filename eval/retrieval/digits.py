"""Does a local model read numbers in Arabic-Indic and Persian digits right? (2.8.1, services/digit_notes.py)

Topol, 12 Dec 2026: the right Arabic piece was sent and qwen3:14b still read the rent "\u0661\u0662\u0660\u0660" as 1300. This eval
takes numbers from the ar and fa packs (packs/<lang>/, the pieces as the app cuts them: chunks-<lang>.json from
same_lang.py), gives the model the piece and asks for the number after the words before it, in Latin digits.
Three forms of the piece: as written ("raw"), with the Latin form next to each number ("notes", what the app sends
since 2.8.1) and with Latin digits only ("latin"). Score: answers equal to the number (marks ignored).

    python digits.py --out /out --model qwen2.5:3b --per-lang 40

Needs Ollama at OLLAMA_BASE_URL; runs in the engine image as same_lang.py (see there).
"""
import argparse
import json
import os
import random
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "backend"))
from app.services import digit_notes  # noqa: E402
from app.services.locale_rules import normalize_digits  # noqa: E402

NATIVE = "\u0660-\u0669\u06f0-\u06f9"
NUMBER = re.compile(f"[{NATIVE}](?:[{NATIVE}]|[\u066b\u066c,./](?=[{NATIVE}]))*")
WORD = re.compile(r"[^\W\d_]+")


def ask(model: str, context: str, cue: str) -> str:
    prompt = (f"Text:\n{context}\n\nIn the text, which number comes right after \"{cue}\"? "
              "Answer with the number only, written with the digits 0-9.")
    body = json.dumps({"model": model, "prompt": prompt, "stream": False,
                       "options": {"temperature": 0, "num_predict": 24, "num_ctx": 4096}}).encode()
    req = urllib.request.Request(os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434") + "/api/generate",
                                 data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["response"]


def digits_only(text: str) -> str:
    return re.sub(r"\D", "", normalize_digits(text))


def cases(chunks: dict, per_lang: int, seed: int):
    """(piece, cue, expected) for numbers of two or more digits whose three words before them occur once in the piece."""
    out = []
    for text in chunks["chunks"]:
        for m in NUMBER.finditer(text):
            if len(digits_only(m.group(0))) < 2:
                continue
            words = WORD.findall(text[max(0, m.start() - 80):m.start()])[-3:]
            if len(words) < 2:
                continue
            cue = " ".join(words)
            if text.count(words[-1]) != 1:
                continue
            out.append((text, cue, digits_only(m.group(0))))
    random.Random(seed).shuffle(out)
    return out[:per_lang]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results")
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--langs", default="ar,fa")
    ap.add_argument("--per-lang", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    forms = {"raw": lambda t: t, "notes": digit_notes.annotate, "latin": normalize_digits}
    rows, table = [], {}
    for lang in args.langs.split(","):
        chunks = json.load(open(os.path.join(args.out, f"chunks-{lang}.json"), encoding="utf-8"))
        for text, cue, want in cases(chunks, args.per_lang, args.seed):
            for name, form in forms.items():
                got = ask(args.model, form(text), cue)
                ok = digits_only(got.split("\n")[0]) == want
                rows.append({"lang": lang, "form": name, "cue": cue, "want": want, "got": got.strip()[:40], "ok": ok})
                table.setdefault((lang, name), []).append(ok)
            print(lang, want, {r["form"]: r["ok"] for r in rows[-3:]}, flush=True)
    json.dump(rows, open(os.path.join(args.out, f"digits-{args.model.replace(':', '_')}.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)
    print("| lang | " + " | ".join(forms) + " |")
    for lang in args.langs.split(","):
        print(f"| {lang} | " + " | ".join(f"{sum(table[(lang, n)])}/{len(table[(lang, n)])}" for n in forms) + " |")


if __name__ == "__main__":
    main()
