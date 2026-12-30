"""How well the engine's OCR reads the Cyrillic test pages with each set of reading languages (Ukrainian R4).

    python eval/tools/ocr_cyrillic.py backend/tests/fixtures/ocr_cyrillic --out ocr.json [--md ocr.md]

Run inside the engine image (its Tesseract and reading files, its own reading path: ocr_service.OcrService.read_image
with a fixed language list, no vision model). Every page (ruNN = Russian, ukNN = Ukrainian, the exact text beside it
as .txt) is read with exactly rus+eng, rus+ukr+eng and ukr+eng (the engine's switch to every installed language of a
page's script is turned off for these), and once as the engine reads it for a user who chose rus+eng ("auto": a page
Tesseract takes for Cyrillic is read with every installed Cyrillic language, ocr_service.script_languages). Per set and page group (Russian, Ukrainian without uk04,
uk04 alone): character error rate (edit distance / characters of the exact text, spaces folded), how many of the
letters that only one language has came out (ы э ъ ё; і ї є ґ), dates and amounts read exactly, seconds per page
(median, p90). Question it answers: may a Cyrillic page be read with Ukrainian added (rus+ukr+eng) without Russian
pages getting worse?
"""
import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

SETS = ("rus+eng", "rus+ukr+eng", "ukr+eng", "auto rus+eng")
LETTERS = {"ru": "ыэъё", "uk": "іїєґ"}
DATE = re.compile(r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b")
AMOUNT = re.compile(r"\b\d{1,3}(?:[ \u00a0.]\d{3})*,\d{2}\b")


def fold(text):
    return " ".join((text or "").replace("\u00a0", " ").split())


def distance(a, b):
    """Levenshtein distance, two rows."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def values(text):
    t = fold(text)
    return [m.group(0) for m in DATE.finditer(t)] + [m.group(0).replace("\u00a0", " ") for m in AMOUNT.finditer(t)]


def score(ref, hyp, lang):
    r, h = fold(ref), fold(hyp)
    vals = values(ref)
    letters = {c: (r.lower().count(c), min(r.lower().count(c), h.lower().count(c))) for c in LETTERS[lang]}
    return {"cer": distance(r, h) / max(1, len(r)), "values": len(vals), "values_exact": sum(v in h for v in vals),
            "letters": letters}


def group(name):
    return "uk04" if name.startswith("uk04") else name[:2]


def summary(rows):
    out = {}
    for s in SETS:
        for g in ("ru", "uk", "uk04"):
            rs = [r for r in rows if r["set"] == s and r["group"] == g]
            if not rs:
                continue
            secs = sorted(r["seconds"] for r in rs)
            letters = {}
            for r in rs:
                for c, (n, got) in r["letters"].items():
                    a, b = letters.get(c, (0, 0))
                    letters[c] = (a + n, b + got)
            out["%s %s" % (s, g)] = {
                "pages": len(rs), "cer_mean": statistics.mean(r["cer"] for r in rs),
                "cer_max": max(r["cer"] for r in rs),
                "values_exact": "%d/%d" % (sum(r["values_exact"] for r in rs), sum(r["values"] for r in rs)),
                "letters": {c: "%d/%d" % (got, n) for c, (n, got) in letters.items()},
                "s_median": statistics.median(secs), "s_p90": secs[min(len(secs) - 1, int(0.9 * len(secs)))]}
    return out


def markdown(summ):
    lines = ["| set | pages | CER mean | CER max | dates/amounts exact | letters | s median | s p90 |", "|---" * 8 + "|"]
    for k, v in summ.items():
        lines.append("| %s | %d | %.2f %% | %.2f %% | %s | %s | %.1f | %.1f |" % (
            k, v["pages"], 100 * v["cer_mean"], 100 * v["cer_max"], v["values_exact"],
            " ".join("%s %s" % kv for kv in v["letters"].items()), v["s_median"], v["s_p90"]))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--out", required=True)
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    sys.path.insert(0, "/app")
    from PIL import Image
    from app.services.ocr_service import OcrService
    pages = sorted(p for p in Path(a.folder).iterdir() if p.suffix in (".png", ".jpg") and p.with_suffix(".txt").exists())
    rows = []
    for s in SETS:
        svc = OcrService(s.split()[-1])
        if not s.startswith("auto"):
            svc.script_languages = lambda script: []  # exactly these languages, whatever the page's script
        print("%s: reads with %s, installed %s" % (s, svc.status().get("languages"), svc.status().get("installed")),
              flush=True)
        for p in pages:
            ref = p.with_suffix(".txt").read_text(encoding="utf-8")
            t0 = time.time()
            result = svc.read_image(Image.open(p))
            text = result.text
            row = {"set": s, "page": p.name, "group": group(p.name), "seconds": round(time.time() - t0, 2),
                   **score(ref, text, p.name[:2]), "text": text, "read_with": result.languages, "script": result.script}
            rows.append(row)
            print("%-12s %-22s CER %5.2f %%  %4.1fs" % (s, p.name, 100 * row["cer"], row["seconds"]), flush=True)
    summ = summary(rows)
    Path(a.out).write_text(json.dumps({"summary": summ, "pages": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    md = markdown(summ)
    print(md)
    if a.md:
        Path(a.md).write_text(md + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
