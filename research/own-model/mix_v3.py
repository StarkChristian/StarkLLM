"""Build the v3 training mix: our own generator plus filtered human-written answers from two open datasets.

    python research/own-model/mix_v3.py --aya AYA.parquet --oasst OASST_READY_TREES.jsonl.gz --out OUT_FOLDER

Inputs are the files of CohereLabs/aya_dataset (data/train-*.parquet, apache-2.0) and OpenAssistant/oasst2
(2023-11-05_oasst2_ready.trees.jsonl.gz, apache-2.0), downloaded by hand; this script makes no network connection.
Writes OUT/train.jsonl, OUT/stats.json (counts, the language split and every reason a row was dropped) and
OUT/samples.md (rows picked at random for reading by hand). Seeded: the same inputs give the same bytes.
Needs pyarrow for the aya file.
"""
import argparse
import gzip
import hashlib
import json
import random
import re
import sys
from functools import lru_cache
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import generate  # noqa: E402
import writing  # noqa: E402

SEED = "starkllm-v3-1"
LANGS = writing.LANGS
AYA_CODES = {"deu": "de", "pes": "fa", "eng": "en", "arb": "ar", "tur": "tr", "spa": "es", "fra": "fr", "ita": "it",
             "por": "pt", "jpn": "ja", "zho": "zh"}
# outside rows per language (about 20 % of the mix), more for the languages v1 broke in or the app's main users
OUTSIDE = {lang: (330 if lang in writing.WEIGHT else 200) for lang in LANGS}
GENERAL = 700  # multi-turn everyday threads (about 5 %), any app language, from oasst2
OWN_QA, OWN_WRITE = 6000, 400  # generate.rows size (all languages) and writing.rows size per weight unit
SYSTEM_CHAT = ("You are StarkLLM, a private assistant on this PC. Answer in the language of the user, plainly and "
               "correctly. If you do not know something, say so; never invent facts.")
LIMITS = {"prompt": (8, 2000), "answer": (60, 2500)}
CJK_LIMITS = {"prompt": (4, 1000), "answer": (25, 1300)}

# ---- what a row must not hold
MARKUP = re.compile(r"```|^\s*\|.*\|\s*$|^#{1,6} |<[a-z/][^>]{0,40}>|\$\$|\\\[|\\begin\{", re.M | re.I)
URL = re.compile(r"https?://|www\.\w", re.I)
PERSONAL = {
    "e-mail": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b"),
    "phone": re.compile(r"(?<![\w.])(?:\+|00)\d[\d ()/.-]{7,}\d|(?<!\d)0\d{2,4}[ /-]\d{4,9}(?!\d)"),
    "card": re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
    "handle": re.compile(r"(?<![\w@])@[A-Za-z_][\w]{2,}"),
    "street": re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]+(?:straße|strasse|str\.|weg|gasse|allee|platz) \d+|\b\d+ [A-Z][a-z]+ "
                         r"(?:Street|St\.|Avenue|Ave\.|Road|Rd\.|Lane)\b"),
}
# digits of two scripts side by side (Persian 60 written right next to Latin 60): a broken copy
MIXED_DIGITS = re.compile(r"[0-9][\u0660-\u0669\u06f0-\u06f9]|[\u0660-\u0669\u06f0-\u06f9][0-9]|[\u0660-\u0669][\u06f0-\u06f9]|[\u06f0-\u06f9][\u0660-\u0669]")
# a list of titles in quotes with their authors ("X" von Y): such lists from chat data are often made up
TITLE_LINE = re.compile(r'^\s*(?:[-*•]|\d+[.)])?\s*["“„«][^"”“»\n]{2,80}["”“»]\s+(?:von|by|de|di|par|tarafından)\s', re.M)
# text copied with hard line breaks inside sentences (a line ends without a stop and the next goes on in lower case)
HARD_WRAP = re.compile(r"[^\s.!?:;\u3002\uff01\uff1f\u061f\u060c,]\s*\n(?=[a-zà-ÿ])")
TOPICS = json.loads((HERE / "topics_v3.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def topic_pattern(lang: str):
    """Health, law and tax words of a language (topics_v3.json), and English ones too (they often stand in other texts)."""
    latin, other = [], []
    for code in {lang, "en"}:
        for w in TOPICS.get(code, "").split():
            (latin if re.match(r"[a-zà-ÿğışçöü]", w) else other).append(re.escape(w))
    parts = ([r"\b(?:" + "|".join(latin) + ")"] if latin else []) + (["|".join(other)] if other else [])
    return re.compile("|".join(parts), re.I)


PT_SIGNS = re.compile(r"ã|õ|ç|\b(?:não|você|está|são|também|isso|uma|para)\b", re.I)


def luhn(digits: str) -> bool:
    nums = [int(c) for c in digits][::-1]
    return sum(n if i % 2 == 0 else (n * 2 - 9 if n * 2 > 9 else n * 2) for i, n in enumerate(nums)) % 10 == 0


def personal(text: str) -> str:
    """The kind of personal data a text seems to hold, '' when none."""
    for kind, rx in PERSONAL.items():
        for m in rx.finditer(text):
            if kind == "card" and not luhn(re.sub(r"\D", "", m[0])):
                continue
            return kind
    return ""


def right_language(lang: str, text: str) -> bool:
    found = common.app_eval().language_of(text, lang)
    if lang == "pt":  # the detector has no word list for Portuguese
        return found in ("", "es", "other") and bool(PT_SIGNS.search(text)) or found == "pt"
    return found == lang or (found == "" and lang in ("de", "en", "es", "fr", "it", "tr") and len(text) < 200)


def reason(lang: str, prompt: str, answer: str, forbidden: dict) -> str:
    """Why a pair is dropped ('' when it is kept). The checks run in this order; the first that fails is counted."""
    low, high = (CJK_LIMITS if lang in writing.CJK else LIMITS)["prompt"]
    if not low <= len(prompt) <= high:
        return "prompt length"
    low, high = (CJK_LIMITS if lang in writing.CJK else LIMITS)["answer"]
    if not low <= len(answer) <= high:
        return "answer length"
    both = prompt + "\n" + answer
    if MARKUP.search(both):
        return "markup or code"
    if URL.search(both):
        return "web address"
    kind = personal(both)
    if kind:
        return "personal data: " + kind
    if not right_language(lang, answer):
        return "language of the answer"
    if MIXED_DIGITS.search(both):
        return "digits of two scripts mixed"
    if len(HARD_WRAP.findall(answer)) >= 2:
        return "hard line breaks inside sentences"
    if len(TITLE_LINE.findall(answer)) >= 4:
        return "list of titles (often made up)"
    if common.app_eval().repeats(answer):
        return "repeats"
    if topic_pattern(lang).search(both):
        return "health, law or tax"
    if any(s in both for s in forbidden["strings"]):
        return "letter task names"  # names, firms, places and subjects of the 15 letter tasks stay out of training
    return ""


# ---- the two outside sources

def aya_pairs(path: Path, drops: Counter) -> list:
    import pyarrow.parquet as pq
    table = pq.read_table(path, columns=["inputs", "targets", "language_code", "annotation_type"]).to_pylist()
    out = []
    for i, r in enumerate(table):
        lang = AYA_CODES.get(r["language_code"])
        if not lang:
            drops["aya: other language"] += 1
            continue
        out.append({"source": "aya", "lang": lang, "turns": [r["inputs"].strip(), r["targets"].strip()],
                    "rank": 0 if r["annotation_type"] == "original-annotations" else 1, "key": f"aya-{i}"})
    return out


BAD_LABELS = {"pii": 0.0, "spam": 0.0, "hate_speech": 0.0, "sexual_content": 0.0, "not_appropriate": 0.2,
              "lang_mismatch": 0.2, "fails_task": 0.3, "toxicity": 0.4}


def oasst_flag(m: dict) -> str:
    """Why a message of oasst2 is not used ('' when it may be)."""
    if m.get("deleted") or not m.get("review_result") or m.get("synthetic"):
        return "not reviewed, deleted or synthetic"
    labels = m.get("labels") or {}
    for name, most in BAD_LABELS.items():
        if labels.get(name, {}).get("value", 0.0) > most:
            return "flag: " + ("personal data (pii)" if name == "pii" else name)
    if labels.get("quality", {}).get("value", 1.0) < 0.5:
        return "flag: low quality"
    return ""


def oasst_pairs(path: Path, drops: Counter) -> tuple:
    """First turns (the prompt and its top-ranked answer) and multi-turn threads that follow the top answer at each step."""
    firsts, threads = [], []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            tree = json.loads(line)
            prompt = tree["prompt"]
            lang = prompt.get("lang")
            if lang not in LANGS:
                drops["oasst2: other language"] += 1
                continue
            path_msgs, node = [prompt], prompt
            while node.get("replies"):
                ranked = [r for r in node["replies"] if r.get("rank") is not None] or node["replies"]
                best = min(ranked, key=lambda r: r.get("rank") if r.get("rank") is not None else 99)
                if best["role"] == "assistant" and best.get("rank") not in (0, None):
                    break
                path_msgs.append(best)
                node = best
            flags = [oasst_flag(m) for m in path_msgs]
            if len(path_msgs) < 2 or path_msgs[1]["role"] != "assistant" or path_msgs[1].get("rank") != 0:
                drops["oasst2: no top-ranked answer"] += 1
                continue
            if flags[0] or flags[1]:
                drops["oasst2: " + (flags[0] or flags[1])] += 1
                continue
            quality = (path_msgs[1].get("labels") or {}).get("quality", {}).get("value", 0.5)
            firsts.append({"source": "oasst2", "lang": lang, "turns": [path_msgs[0]["text"].strip(), path_msgs[1]["text"].strip()],
                           "rank": 1 - quality, "key": path_msgs[1]["message_id"]})
            good = 2
            while good < len(path_msgs) and not flags[good]:
                good += 1
            good -= good % 2  # end on an answer
            if good >= 4:
                threads.append({"source": "oasst2", "lang": lang, "turns": [m["text"].strip() for m in path_msgs[:min(good, 6)]],
                                "rank": 1 - quality, "key": "t-" + path_msgs[1]["message_id"]})
    return firsts, threads


def keep(pairs: list, forbidden: dict, drops: Counter, seen: set) -> list:
    out = []
    for p in pairs:
        prompts, answers = p["turns"][0::2], p["turns"][1::2]
        why = ""
        for q, a in zip(prompts, answers):
            why = reason(p["lang"], q, a, forbidden)
            if why:
                break
        norm = re.sub(r"\W+", " ", p["turns"][0].lower()).strip()
        if not why and norm in seen:
            why = "same question twice"
        if why:
            drops[f"{p['source']}: {why}"] += 1
            continue
        seen.add(norm)
        out.append(p)
    return out


def pick(pairs: list, want: int, salt: str) -> list:
    """The best-ranked first (aya: original annotations; oasst2: the highest quality), a fixed shuffle within a rank."""
    order = lambda p: (round(p["rank"], 1), hashlib.sha256(f"{SEED}-{salt}-{p['key']}".encode()).hexdigest())  # noqa: E731
    return sorted(pairs, key=order)[:want]


def as_row(p: dict, kind: str, n: int) -> dict:
    msgs = [{"role": "system", "content": SYSTEM_CHAT}]
    for i, t in enumerate(p["turns"]):
        msgs.append({"role": "user" if i % 2 == 0 else "assistant", "content": t})
    return {"id": f"train-{kind}-{p['lang']}-{n:05d}", "split": "train", "lang": p["lang"], "qlang": p["lang"],
            "kind": "chat", "source": p["source"], "part": kind, "question": p["turns"][0], "document": "",
            "answer": p["turns"][-1], "messages": msgs}


# ---- our own rows

def own_rows(drops: Counter, own_write: int = OWN_WRITE) -> list:
    forbidden = writing.banned()
    qa = []
    for row in generate.rows("train", size=OWN_QA):
        text = row["document"] + "\n" + row["question"] + "\n" + row["answer"]
        if writing.clashes(text, forbidden):
            drops["own questions: letter task names or numbers"] += 1
            continue
        row = dict(row, source="own", part="refuse" if row["expect"] == "missing" else "qa")
        qa.append(row)
    letters = [dict(r, source="own", part="write") for r in writing.rows("train", size=own_write, forbidden=forbidden)]
    return qa + letters


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--aya", type=Path, required=True)
    p.add_argument("--oasst", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--own-write", type=int, default=OWN_WRITE,
                   help="letters per weight unit from writing.py (v3: 400; v3.1: 100, as many letters as v2)")
    p.add_argument("--samples", type=int, default=5, help="rows per language and part in samples.md")
    args = p.parse_args()
    drops, forbidden, seen = Counter(), writing.banned(), set()
    for split in ("eval",):  # the held-out questions never come back as training questions
        for row in generate.rows(split):
            seen.add(re.sub(r"\W+", " ", row["question"].lower()).strip())
    firsts, threads = oasst_pairs(args.oasst, drops)
    aya = aya_pairs(args.aya, drops)
    raw = Counter((x["source"], x["lang"]) for x in firsts + aya)
    firsts, aya = keep(firsts, forbidden, drops, seen), keep(aya, forbidden, drops, seen)
    threads = keep(threads, forbidden, drops, set())
    outside, short = [], {}
    for lang in LANGS:
        pool = [x for x in firsts + aya if x["lang"] == lang]
        chosen = pick(pool, OUTSIDE[lang], lang)
        short[lang] = OUTSIDE[lang] - len(chosen)
        outside += [as_row(x, "outside", i + 1) for i, x in enumerate(chosen)]
    used = {r["question"] for r in outside}
    general = [as_row(x, "general", i + 1) for i, x in enumerate(pick([t for t in threads if t["turns"][0] not in used], GENERAL, "general"))]
    own = own_rows(drops, args.own_write)
    rows = sorted(own + outside + general, key=lambda r: hashlib.sha256(f"{SEED}-{r['id']}".encode()).hexdigest())
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "train.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    by = lambda key: dict(sorted(Counter(key(r) for r in rows).items()))  # noqa: E731
    stats = {"seed": SEED, "own_write": args.own_write, "rows": len(rows), "by_part": by(lambda r: r["part"]), "by_source": by(lambda r: r["source"]),
             "by_language": {lang: dict(sorted(Counter(r["part"] for r in rows if r["lang"] == lang).items())) for lang in LANGS},
             "outside_raw_pairs": {f"{s}/{lang}": n for (s, lang), n in sorted(raw.items())},
             "outside_short_of_target": {k: v for k, v in short.items() if v},
             "dropped": dict(sorted(drops.items(), key=lambda kv: -kv[1]))}
    (args.out / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rnd, lines = random.Random(SEED), ["# v3 mix: rows to read by hand\n"]
    groups = defaultdict(list)
    for r in rows:
        groups[(r["lang"], r["part"])].append(r)
    for (lang, part), items in sorted(groups.items()):
        lines.append(f"\n## {lang} / {part} ({len(items)} rows)\n")
        for r in rnd.sample(items, min(args.samples, len(items))):
            lines.append(f"\n### {r['id']} ({r['source']})\n\n**User:** {r['question'][:700]}\n\n**Answer:** {r['answer'][:900]}\n")
    (args.out / "samples.md").write_text("".join(lines), encoding="utf-8")
    print(json.dumps({k: stats[k] for k in ("rows", "by_part", "by_source", "outside_short_of_target")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
