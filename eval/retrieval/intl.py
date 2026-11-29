"""Cross-language retrieval eval (StarkLLM 2.7, fix27/intl): questions in Arabic, Persian, Chinese and Japanese about
English letters, next to the six Latin-script personas, so a change for one group does not hurt the other.

Material: the scenario kit 2.6.1 (`--kit`, default ~/scenario-kit-2.6.1). Each persona (de, en, es, fr, it, tr) is one
workspace with its documents (letters as PDF and PNG, an e-book as the distractor; the recording is left out, it needs
the speech model). Questions:

* the persona's own questions from `<lang>/expected.json` that have source files (follow-ups and image or web questions
  are left out); those without a source are the "not in the documents" questions;
* the 12 questions of `intl/expected-intl.json`, asked in the English workspace. The kit does not name their source
  files, so INTL_SOURCES below gives them (the same letters as the English question with the same facts).

hit@1 / hit@3: the passage at rank 1 / one of the first 3 comes from one of the question's source files. The passages
come from RAGService.query_merged, the chat's call (5 passages, hybrid search).

Chunks are made once per persona with the engine's own pipeline (PDF text, OCR of the PNGs, the e-book by chapter;
semantic chunking with nomic-embed-text) and cached in `--out`, so every embedding model sees the same passages.

Variants per embedding model (`--models`, `--variants`):

    plain     the search as in 2.7 (no query bridge, no multilingual reranker)
    bridge    plus the query bridge: a question in another script than the documents is also searched with its
              translation into the documents' language, made by the chat model (`--chat-model`)
    rerank    plain plus the multilingual reranker (needs STARKLLM_MULTILINGUAL_RERANKER_DIR)
    bridge_rerank   both

Run it in the engine image with the worktree mounted and a local Ollama that has the models:

    docker run --rm --network host -v "$PWD:/repo" -v ~/scenario-kit-2.6.1:/kit:ro -v /path/to/reranker:/reranker \
      -e OLLAMA_BASE_URL=http://172.17.0.1:11434 -e STARKLLM_MULTILINGUAL_RERANKER_DIR=/reranker \
      -w /repo/eval/retrieval ghcr.io/starkchristian/starkllm-backend:<version> \
      python intl.py --kit /kit --models nomic-embed-text,bge-m3 --variants plain,bridge

Variants may set the weight of the untranslated question: `bridge@0.25` (default RAGService.BRIDGE_ORIGINAL_WEIGHT).

Results: `<out>/intl-results.json` and `<out>/intl-results.md` (`--name`; not committed, the numbers are in README.md).
"""
import argparse
import json
import os
import pathlib
import statistics
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "backend"))

PERSONAS = ["en", "de", "fr", "es", "it", "tr"]
LATIN = ["de", "en", "fr", "es", "it", "tr"]
INTL = ["ar", "fa", "zh", "ja"]
SKIP_EXT = {".wav", ".mp3", ".m4a"}

EN_DECEMBER = ["08-workhub-payment-reminder.pdf", "01-brightwater-energy-bill.png",
               "03-skyline-mobile-corrected-bill.pdf", "07-smilewell-dental-invoice.pdf"]
INTL_SOURCES = {
    "ar-01": EN_DECEMBER, "zh-01": EN_DECEMBER,
    "ar-02": ["09-tax-recovery-final-notice.png"], "zh-02": ["09-tax-recovery-final-notice.png"],
    "ar-03": ["06-castlegate-rent-increase.pdf"], "ja-01": ["06-castlegate-rent-increase.pdf"],
    "fa-01": ["04-harbourline-insurance-renewal.pdf"], "ja-02": ["04-harbourline-insurance-renewal.pdf"],
    "fa-02": ["05-national-tax-office-statement.pdf"],
    "fa-03": ["03-skyline-mobile-corrected-bill.pdf", "02-skyline-mobile-bill-november.pdf"],
    "zh-03": ["07-smilewell-dental-invoice.pdf"],
    "ja-03": [],  # car insurance: not in the documents
}


def questions(kit: pathlib.Path):
    out = []
    for lang in PERSONAS:
        data = json.loads((kit / lang / "expected.json").read_text(encoding="utf-8"))
        for q in data["questions"]:
            if q.get("follow_up_of") or q.get("attach") or q.get("web_search"):
                continue
            src = [s for s in q.get("sources") or [] if os.path.splitext(s)[1].lower() not in SKIP_EXT]
            if q.get("sources") and not src:
                continue  # only the recording answers it
            out.append({"id": q["id"], "lang": lang, "persona": lang, "q": q["q"], "sources": src})
    data = json.loads((kit / "intl" / "expected-intl.json").read_text(encoding="utf-8"))
    for q in data["questions"]:
        out.append({"id": q["id"], "lang": q["lang"], "persona": data.get("against_lang", "en"), "q": q["q"],
                    "sources": INTL_SOURCES[q["id"]]})
    return out


def chunk_persona(rag, kit: pathlib.Path, lang: str, cache: pathlib.Path):
    path = cache / f"chunks-{lang}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    chunks, metas, ids = [], [], []
    for f in sorted((kit / lang / "docs").iterdir()):
        if f.suffix.lower() in SKIP_EXT:
            continue
        t = time.time()
        c, m, i = rag._process_file_to_chunks(str(f))
        for x in m:
            x["file_name"] = f.name
        print(f"  {lang} {f.name}: {len(c)} passages in {time.time() - t:.0f} s", flush=True)
        chunks += c
        metas += m
        ids += i
    data = {"chunks": chunks, "metas": metas, "ids": ids}
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", default=os.path.expanduser("~/scenario-kit-2.6.1"))
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--models", default="nomic-embed-text")
    ap.add_argument("--variants", default="plain,bridge")
    ap.add_argument("--chat-model", default="qwen2.5:7b", help="the model that translates the question (bridge)")
    ap.add_argument("--only", default="", help="comma-separated question languages, e.g. ar,fa,zh,ja")
    ap.add_argument("--name", default="intl-results.json", help="file name of the results (the summary: .md)")
    args = ap.parse_args()
    kit = pathlib.Path(args.kit)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    work = tempfile.mkdtemp(prefix="fix27-intl-")
    os.chdir(work)  # the engine keeps its data (vector store, logs) in ./data
    from app.services import reranker as ml
    from app.services import source_quality
    from app.services import query_bridge
    from app.services.rag_service import rag_service, RAGService

    real_ready = ml.ready
    default_weight = RAGService.BRIDGE_ORIGINAL_WEIGHT
    default_rerank_text = RAGService.RERANK_WITH_BRIDGE
    qs = questions(kit)
    if args.only:
        keep = set(args.only.split(","))
        qs = [q for q in qs if q["lang"] in keep]
    personas = list(dict.fromkeys(q["persona"] for q in qs))
    corpora = {lang: chunk_persona(rag_service, kit, lang, out) for lang in personas}

    rows = []
    for mi, model in enumerate([m for m in args.models.split(",") if m]):
        rag_service.embedding_model = model
        t = time.time()
        for pi, lang in enumerate(personas):
            c = corpora[lang]
            col = rag_service.get_or_create_collection(100 * (mi + 1) + pi, 1)
            if col.count() == 0:
                rag_service._embed_and_store(col, c["chunks"], [dict(m) for m in c["metas"]], c["ids"], lang)
        print(f"{model}: indexed in {time.time() - t:.0f} s", flush=True)
        for v in [x for x in args.variants.split(",") if x]:
            want_rerank = "rerank" in v
            if want_rerank and not ml.installed():
                print(f"skip {v}: reranker not installed")
                continue
            ml.ready = real_ready if want_rerank else (lambda: False)
            query_bridge.ENABLED = v.startswith("bridge")
            # "bridge@0.25": the weight of the untranslated question's results (RAGService.BRIDGE_ORIGINAL_WEIGHT)
            RAGService.BRIDGE_ORIGINAL_WEIGHT = float(v.split("@")[1]) if "@" in v else default_weight
            # "bridge_rerank_tr": the multilingual reranker reads the translation instead of the question
            RAGService.RERANK_WITH_BRIDGE = "_tr" in v
            for q in qs:
                wid = 100 * (mi + 1) + personas.index(q["persona"])
                t = time.perf_counter()
                ws, _ = rag_service.query_merged(wid, 1, q["q"], use_kb=False, n_results=5,
                                                 translate_model=args.chat_model)
                took = time.perf_counter() - t
                got = [(r.get("metadata") or {}).get("file_name") or "" for r in ws]
                src = set(q["sources"])
                quality = source_quality.assess(ws, q["q"])
                notice = source_quality.no_good_source(ws, q["q"], strict_document_mode=False)
                rows.append({
                    "model": model, "variant": v, **q, "seconds": round(took, 3), "got": got,
                    "hit1": bool(src) and bool(got) and got[0] in src,
                    "hit3": bool(src) and any(g in src for g in got[:3]),
                    "bridge": (ws[0].get("_bridge_query") if ws else None),
                    "best_vector": quality.get("best") if quality.get("signal") == "vector" else None,
                    "best_rerank": quality.get("best") if quality.get("signal") == "reranker" else None,
                    "weak": quality["weak"], "notice": bool(notice),
                })
                r = rows[-1]
                print(json.dumps({k: r[k] for k in ("model", "variant", "id", "hit1", "hit3", "weak", "notice", "bridge")},
                                 ensure_ascii=False), flush=True)
    ml.ready = real_ready
    RAGService.BRIDGE_ORIGINAL_WEIGHT = default_weight
    RAGService.RERANK_WITH_BRIDGE = default_rerank_text
    (out / args.name).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    write_summary(out, rows, args.name.replace(".json", ".md"))


def write_summary(out, rows, name="intl-summary.md"):
    combos = list(dict.fromkeys((r["model"], r["variant"]) for r in rows))
    langs = [l for l in INTL + LATIN if any(r["lang"] == l for r in rows)]
    lines = ["# Cross-language retrieval eval", "",
             "| model | variant | " + " | ".join(langs) + " | intl (ar fa zh ja) | Latin (6) |",
             "|---|---|" + "---|" * (len(langs) + 2)]
    for m, v in combos:
        rs = [r for r in rows if r["model"] == m and r["variant"] == v and r["sources"]]
        cells = []
        for lang in langs:
            lr = [r for r in rs if r["lang"] == lang]
            cells.append(f"{sum(r['hit1'] for r in lr)}/{sum(r['hit3'] for r in lr)} of {len(lr)}")
        def tot(group):
            g = [r for r in rs if r["lang"] in group]
            if not g:
                return "-"
            return f"{sum(r['hit1'] for r in g)}/{sum(r['hit3'] for r in g)} of {len(g)}"
        lines.append(f"| {m} | {v} | " + " | ".join(cells) + f" | {tot(INTL)} | {tot(LATIN)} |")
    lines += ["", "Cells: hit@1/hit@3 of the questions with a source file.", "",
              "## \"No good source\" (questions without a source / with one)", ""]
    for m, v in combos:
        rs = [r for r in rows if r["model"] == m and r["variant"] == v]
        un = [r for r in rs if not r["sources"]]
        an = [r for r in rs if r["sources"]]
        lines.append(f"- {m} {v}: notice on {sum(r['notice'] for r in un)} of {len(un)} unanswerable "
                     f"({', '.join(r['id'] for r in un if r['notice']) or '-'}); wrongly on "
                     f"{sum(r['notice'] for r in an)} of {len(an)} answerable "
                     f"({', '.join(r['id'] for r in an if r['notice']) or '-'})")
    lines += ["", "## Time per question (query_merged)", ""]
    for m, v in combos:
        s = [r["seconds"] for r in rows if r["model"] == m and r["variant"] == v]
        si = [r["seconds"] for r in rows if r["model"] == m and r["variant"] == v and r["lang"] in INTL]
        lines.append(f"- {m} {v}: median {statistics.median(s) * 1000:.0f} ms"
                     + (f", intl questions median {statistics.median(si) * 1000:.0f} ms" if si else ""))
    lines += ["", "## Misses", ""]
    for r in rows:
        if r["sources"] and not r["hit1"]:
            lines.append(f"- {r['model']} {r['variant']} {r['id']} ({r['q']}): wanted {', '.join(r['sources'][:2])}; "
                         f"got {', '.join(r['got'][:3])}" + (f"; bridge \"{r['bridge']}\"" if r.get("bridge") else ""))
    (out / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:4 + len(combos)]))


if __name__ == "__main__":
    main()
