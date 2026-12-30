"""How many tokens a model really makes of the same texts in every app language (2.10, fix F4 of
docs/design/speed-and-routing-2.10.md): the engine estimates Arabic script at 1.2 characters per token for every model,
which fits Qwen's tokenizer but may be far too large for Gemma's.

Material: the documents of `eval/retrieval/packs/<lang>/` (the same four documents in ten languages). For every model and
document one request to Ollama's /api/chat with the document as the user's message and one answer token; Ollama's
`prompt_eval_count` minus the count of a one-letter message (the chat template) is the document's size in tokens.

Only Python's standard library; talks to the Ollama given with --ollama and to nothing else; downloads nothing (a model
that is not installed is reported and skipped):

    python token_counts.py --ollama http://127.0.0.1:11434 --models gemma3:4b,qwen3:4b-instruct --out results

Results: `<out>/token-counts.json` (every document: characters by script, tokens) and `<out>/token-counts.md`
(characters per token per model and language). No text of a document is written to the results.
"""
import argparse
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PACKS = HERE.parent / "retrieval" / "packs"
DOCS = ["01-contract.md", "02-law-summary.md", "03-letter.md", "04-sms.md"]
SCRIPTS = {
    "arabic": "[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]",
    "cjk": "[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uff00-\uffef]",
    "cyrillic": "[\u0400-\u04ff]",
    "indic": "[\u0900-\u109f\u1780-\u17ff]",
    "digit": r"\d",
    "space": r"\s",
}


def script_counts(text: str) -> dict:
    out = {name: len(re.findall(pattern, text)) for name, pattern in SCRIPTS.items()}
    out["latin_and_other"] = len(text) - sum(out.values())
    return out


def post(base: str, path: str, body: dict, timeout: float = 900) -> dict:
    request = urllib.request.Request(f"{base}{path}", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def get(base: str, path: str) -> dict:
    with urllib.request.urlopen(f"{base}{path}", timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def count(base: str, model: str, text: str, window: int) -> dict:
    data = post(base, "/api/chat", {"model": model, "messages": [{"role": "user", "content": text}], "stream": False,
                                    "think": False, "keep_alive": "10m",
                                    "options": {"num_predict": 1, "num_ctx": window, "temperature": 0}})
    return {"prompt_tokens": data.get("prompt_eval_count"), "cached_tokens": data.get("prompt_eval_cached_count"),
            "load_seconds": round((data.get("load_duration") or 0) / 1e9, 2)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ollama", default="http://127.0.0.1:11434")
    ap.add_argument("--models", default="gemma3:4b,qwen3:4b-instruct")
    ap.add_argument("--langs", default=",".join(sorted(p.name for p in PACKS.iterdir() if p.is_dir())))
    ap.add_argument("--window", type=int, default=16384)
    ap.add_argument("--out", default=str(HERE / "results"))
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    installed = {m["name"] for m in get(args.ollama, "/api/tags").get("models", [])}
    report = {"ollama": get(args.ollama, "/api/version").get("version"), "date": time.strftime("%Y-%m-%d %H:%M"),
              "window": args.window, "rows": [], "skipped": []}
    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        if model not in installed and f"{model}:latest" not in installed:
            report["skipped"].append(model)
            print(f"{model}: not installed, skipped (nothing is downloaded)", flush=True)
            continue
        template = count(args.ollama, model, "a", args.window)["prompt_tokens"] or 0
        for lang in args.langs.split(","):
            for name in DOCS:
                path = PACKS / lang / name
                if not path.exists():
                    continue
                text = path.read_text(encoding="utf-8")
                got = count(args.ollama, model, text, args.window)
                tokens = (got["prompt_tokens"] or 0) - (template - 1)
                row = {"model": model, "lang": lang, "doc": name, "chars": len(text), "scripts": script_counts(text),
                       "tokens": tokens, **got, "template_tokens": template}
                report["rows"].append(row)
                print(f"{model} {lang} {name}: {len(text)} chars, {tokens} tokens, {len(text) / max(1, tokens):.2f} chars/token",
                      flush=True)
    (out / "token-counts.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# Tokens per language (Ollama {report['ollama']}, {report['date']})", "",
             "| language | " + " | ".join(sorted({r["model"] for r in report["rows"]})) + " |",
             "|---|" + "---|" * len({r["model"] for r in report["rows"]})]
    for lang in sorted({r["lang"] for r in report["rows"]}):
        cells = []
        for model in sorted({r["model"] for r in report["rows"]}):
            mine = [r for r in report["rows"] if r["lang"] == lang and r["model"] == model]
            chars, tokens = sum(r["chars"] for r in mine), sum(r["tokens"] for r in mine)
            cells.append(f"{chars / max(1, tokens):.2f} chars/token ({tokens} tokens)")
        lines.append(f"| {lang} | " + " | ".join(cells) + " |")
    if report["skipped"]:
        lines += ["", "Not installed, skipped: " + ", ".join(report["skipped"])]
    (out / "token-counts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"written: {out / 'token-counts.md'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except urllib.error.URLError as e:
        print(f"Ollama not reached: {e}", file=sys.stderr)
        sys.exit(2)
