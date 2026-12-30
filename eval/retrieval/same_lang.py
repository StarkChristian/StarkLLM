"""Same-language retrieval eval (2.8.1, fix/fa-retrieval): does every piece an answer needs reach the prompt?

The MSI model comparison of 12 Dec 2026 (2.8.1-beta.1, qwen3:8b, nomic-embed-text) asked the Persian P9 ("for each of
the five SMS: scam or not?") and the answer got 24 of 38 pieces, but not the third piece of 04-sms.md (SMS 4 and 5).
In German all three were there. This eval measures that for the model-compare pack in all ten app languages.

Material: `packs/<lang>/` (en, de and fa as the owner wrote them; zh, es, ar, fr, ja, tr, it built natively from
them, same structure and the same roles of facts). Per language: the four documents, `questions.json` (P1-P12 as a
user types them) and `needs.json`: per question the pieces a correct answer needs, as [file, anchor] (a short text of
the clause, the section or the message; the piece that holds it) or [file, "#cN"] (the N-th piece of the file). For
fa, de and en the needs are the MSI key of 12 Dec 2026 (~/msi-cov, 2.8.1-beta.1: the minimal pieces each answer needs,
found from the answers); this eval's pieces are the same as the app's there (38, 47 and 51).

Path: the real one. The documents are chunked with the engine's pipeline (semantic chunking with nomic-embed-text, once,
cached in --out, so every embedding model sees the same pieces) and the question goes through
`retrieval_plan.retrieve` (window of --window tokens, local Ollama: k=24 and "best" mode when the pack does not fit
whole) and so through `RAGService.query_merged`. For every needed piece: sent or not, and its rank in the search's list.

Cross-language cases (--cross): a question of language A about the documents of language B, through the query
bridge with --chat-model; its translations are cached in --out so a before/after comparison sees the same text.

Run it in the engine image, one container with its own Ollama (the server's rule: one container, 3 GB, 2 CPUs):

    docker run --rm --memory 3g --cpus 2 -v "$PWD:/repo" -v <ollama binary and libs> -v <models>:/ollama:ro \
      -e OLLAMA_MODELS=/ollama/models -w /repo/eval/retrieval <engine image> \
      sh -c "ollama serve & sleep 3; python same_lang.py --models nomic-embed-text,bge-m3 --name before"

Embedding models of the 2.10 test (Topol job K-T4): `--models nomic-embed-text,embeddinggemma,embeddinggemma+p,
qwen3-embedding:0.6b,qwen3-embedding:0.6b+p` ("+p": with the prefixes of the model card, see PROMPTS). The summary also
gives per model the seconds to index all packs, to embed one question, and the size Ollama loaded it with.

Results: `<out>/<name>.json`, `<out>/<name>-costs.json` and `<out>/<name>.md` (not committed; the numbers are in README.md).
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
PACKS = HERE / "packs"
sys.path.insert(0, str(REPO / "backend"))

LANGS = ["en", "zh", "es", "ar", "fr", "pt", "de", "ja", "tr", "fa", "it"]   # by speakers, as the app's pickers
LANGS = [lang for lang in LANGS if (PACKS / lang).is_dir()]
# The prefixes the model cards of the newer embedding models ask for, as (question, passage). The engine sends none
# (2.10 embedding test, docs/design/speed-and-routing-2.10.md section 6): "<model>+p" in --models runs a model with
# them, the plain name without, so the test shows what the prefixes are worth before the engine would add them.
PROMPTS = {
    "embeddinggemma": ("task: search result | query: ", "title: none | text: "),
    "qwen3-embedding": ("Instruct: Given a question, retrieve the passages of documents that answer it\nQuery: ", ""),
    "nomic-embed-text": ("search_query: ", "search_document: "),
}
DOCS = ["01-contract.md", "02-law-summary.md", "03-letter.md", "04-sms.md"]
# question language > document language, the questions whose wording does not depend on the pack's own facts
CROSS = ["fa>de:P9", "fa>de:P7", "zh>en:P9", "zh>en:P10", "ar>fr:P9", "ar>fr:P7", "en>ja:P9", "en>ja:P10",
         "de>fa:P9", "tr>es:P9"]


def prompts_of(model: str):
    """(name for Ollama, question prefix, passage prefix) of a --models entry."""
    if not model.endswith("+p"):
        return model, "", ""
    base = model[:-2]
    family = next((f for f in PROMPTS if base.split(":")[0].split("/")[-1].startswith(f)), None)
    if family is None:
        raise SystemExit(f"no prefixes known for {base}: one of {', '.join(PROMPTS)}")
    return (base, *PROMPTS[family])


def with_prompts(llm_service) -> None:
    """The engine's embedding calls with the prefixes of a "+p" model, for this test only."""
    one, many = llm_service.generate_embeddings, llm_service.generate_embeddings_batch

    def embed(model, prompt, *a, **k):
        base, question, _ = prompts_of(model)
        return one(base, question + prompt, *a, **k)

    def batch(model, prompts):
        base, _, passage = prompts_of(model)
        return many(base, [passage + p for p in prompts])
    llm_service.generate_embeddings, llm_service.generate_embeddings_batch = embed, batch


def loaded_size(llm_service, model: str):
    """The size Ollama has the model loaded with (memory and graphics memory), in GB, or None."""
    from app.core import netguard
    try:
        running = netguard.get(f"{llm_service.base_url}/api/ps", feature="ollama", timeout=5).json().get("models") or []
        found = next((m for m in running if (m.get("name") or "").split(":")[0] == prompts_of(model)[0].split(":")[0]), None)
        return round((found.get("size") or 0) / 1e9, 2) if found else None
    except Exception:
        return None


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*#>]", "", text or "")).strip().lower()


def chunk_pack(rag, lang: str, cache: pathlib.Path):
    """The pack's pieces, made once with the engine's pipeline. Files carry an upload prefix as in the app."""
    path = cache / f"chunks-{lang}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"pack-{lang}-"))
    chunks, metas, ids = [], [], []
    for i, name in enumerate(DOCS):
        f = tmp / f"{i:04d}a1b2_{name}"
        shutil.copy(PACKS / lang / name, f)
        c, m, d = rag._process_file_to_chunks(str(f))
        for x in m:
            x["file_name"] = name
        chunks += c
        metas += m
        ids += d
    data = {"chunks": chunks, "metas": metas, "ids": ids}
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"  {lang}: {len(chunks)} pieces", flush=True)
    return data


def needed(lang: str, corpus: dict) -> dict:
    """question id > list of (anchor, piece id) of the pieces an answer needs."""
    needs = json.loads((PACKS / lang / "needs.json").read_text(encoding="utf-8"))
    texts = [(i, m.get("file_name"), norm(c)) for i, c, m in zip(corpus["ids"], corpus["chunks"], corpus["metas"])]
    out = {}
    for qid, lst in needs.items():
        pieces = []
        for name, anchor in lst:
            if anchor.startswith("#c"):  # a piece by its number in the file (1-based), as the MSI key names them
                hit = [i for i, m in zip(corpus["ids"], corpus["metas"])
                       if m.get("file_name") == name and str(m.get("chunk")) == anchor[2:]]
            else:
                hit = [i for i, f, t in texts if f == name and norm(anchor) in t]
            if not hit:
                print(f"  WARN {lang} {qid}: anchor not in one piece: {name} / {anchor}", flush=True)
                continue
            pieces.append((anchor, hit[0]))
        out[qid] = pieces
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--models", default="nomic-embed-text")
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--cross", default=",".join(CROSS), help="'' for none")
    ap.add_argument("--chat-model", default="qwen2.5:3b", help="translates the cross-language questions (bridge)")
    ap.add_argument("--window", type=int, default=16384, help="the chat model's window (MSI qwen3:8b: k=24)")
    ap.add_argument("--name", default="same-lang")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    work = tempfile.mkdtemp(prefix="same-lang-")
    os.chdir(work)  # the engine keeps its data (vector store, logs) in ./data
    from app.services import neighbours, retrieval_plan
    from app.services import reranker as ml
    from app.services.rag_service import rag_service

    ml.ready = lambda: False  # the multilingual reranker is an optional download; the default install has none
    retrieval_plan.window = lambda *a, **k: args.window
    langs = [x for x in args.langs.split(",") if x]
    cross = [x for x in args.cross.split(",") if x]
    doc_langs = list(dict.fromkeys(langs + [c.split(":")[0].split(">")[1] for c in cross]))
    rag_service.embedding_model = "nomic-embed-text"
    from app.services.llm_service import llm_service
    llm_service.generate_embeddings("nomic-embed-text", "ready?")  # fails here, not as a silent chunking fallback
    with_prompts(llm_service)
    corpora = {lang: chunk_pack(rag_service, lang, out) for lang in doc_langs}
    needs = {lang: needed(lang, corpora[lang]) for lang in doc_langs}

    # the bridge's translations, cached: the same text before and after a change (the decision to translate is not)
    from app.services import query_bridge
    cache_path = out / "translations.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    real_translate = query_bridge.translate

    def cached_translate(question, target, model, chat):
        key = f"{model}|{target}|{question}"
        if key not in cache:
            cache[key] = real_translate(question, target, model, chat)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        return cache[key]

    query_bridge.translate = cached_translate
    captured = {}
    real_merged = rag_service.query_merged

    def capture(*a, **k):
        ws, kb = real_merged(*a, **k)
        captured["ranked"] = [r.get("id") for r in ws]
        return ws, kb

    rag_service.query_merged = capture

    cases = [(lang, lang, qid) for lang in langs for qid in sorted(needs[lang], key=lambda x: int(x[1:]))]
    cases += [(c.split(">")[0], c.split(":")[0].split(">")[1], c.split(":")[1]) for c in cross]
    rows, costs = [], []
    for mi, model in enumerate([m for m in args.models.split(",") if m]):
        rag_service.embedding_model = model
        t = time.time()
        wid = {}
        for li, lang in enumerate(doc_langs):
            wid[lang] = 1000 * (mi + 1) + li
            col = rag_service.get_or_create_collection(wid[lang], 1)
            if col.count() == 0:
                c = corpora[lang]
                rag_service._embed_and_store(col, c["chunks"], [dict(m) for m in c["metas"]], c["ids"], lang)
        print(f"{model}: indexed in {time.time() - t:.0f} s", flush=True)
        t1 = time.perf_counter()
        llm_service.generate_embeddings(model, "Wann muss ich die Miete spätestens bezahlen?")
        costs.append({"model": model, "indexed_seconds": round(time.time() - t, 1),
                      "question_seconds": round(time.perf_counter() - t1, 2), "loaded_gb": loaded_size(llm_service, model)})
        for qlang, dlang, qid in cases:
            q = json.loads((PACKS / qlang / "questions.json").read_text(encoding="utf-8"))[qid]
            captured.clear()
            t = time.perf_counter()
            ws, _ = retrieval_plan.retrieve(
                rag_service, model="qwen3:8b", provider="ollama", base_url=None, workspace_id=wid[dlang], user_id=1,
                query_text=q, use_kb=False, translate_model=args.chat_model)
            took = time.perf_counter() - t
            sent = [r.get("id") for r in ws]
            ranked = captured.get("ranked") or []
            # chat.py then adds the neighbouring pieces into the found ones' text (services/neighbours.py)
            texts = dict(zip(corpora[dlang]["ids"], corpora[dlang]["chunks"]))
            joined = "\n".join(r.get("content") or "" for r in neighbours.with_neighbours(
                [dict(r) for r in ws], wid[dlang], 1))
            pieces = []
            for anchor, pid in needs[dlang][qid]:
                pieces.append({"anchor": anchor, "id": pid, "sent": pid in sent,
                               "with_neighbours": pid in sent or texts[pid] in joined,
                               "rank": ranked.index(pid) + 1 if pid in ranked else None})
            where = {i: f"{m.get('file_name')} c{m.get('chunk')}" for i, m in
                     zip(corpora[dlang]["ids"], corpora[dlang]["metas"])}
            rows.append({"model": model, "qlang": qlang, "dlang": dlang, "qid": qid, "seconds": round(took, 2),
                         "sent_pieces": [where.get(i, i) for i in sent],
                         "ranked_pieces": [where.get(i, i) for i in ranked],
                         "kept_chars": [len(r.get("content") or "") for r in ws],
                         "pieces": pieces, "sent": len(sent), "total": len(corpora[dlang]["ids"]),
                         "bridge": next((r.get("_bridge_query") for r in ws if r.get("_bridge_query")), None)})
            got = sum(p["sent"] for p in pieces)
            print(f"{model} {qlang}>{dlang} {qid}: {got}/{len(pieces)} needed sent of {len(sent)}/{rows[-1]['total']}"
                  f" ranks {[p['rank'] for p in pieces]}", flush=True)
    (out / f"{args.name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{args.name}-costs.json").write_text(json.dumps(costs, indent=1), encoding="utf-8")
    write_summary(out / f"{args.name}.md", rows, costs)


def write_summary(path: pathlib.Path, rows, costs=None):
    models = list(dict.fromkeys(r["model"] for r in rows))
    langs = [lang for lang in LANGS if any(r["qlang"] == lang == r["dlang"] for r in rows)]
    lines = ["# Same-language retrieval: needed pieces sent at k=24", "",
             "Cells: needed pieces sent / needed (questions with every needed piece sent).", "",
             "| model | " + " | ".join(langs) + " | all | cross |", "|---|" + "---|" * (len(langs) + 2)]

    def cell(rs, key):
        if not rs:
            return "-"
        need = sum(len(r["pieces"]) for r in rs)
        got = sum(p[key] for r in rs for p in r["pieces"])
        full = sum(all(p[key] for p in r["pieces"]) for r in rs)
        return f"{got}/{need} ({full}/{len(rs)})"

    for key, label in (("sent", ""), ("with_neighbours", " + neighbours")):
        for m in models:
            same = [r for r in rows if r["model"] == m and r["qlang"] == r["dlang"]]
            cross = [r for r in rows if r["model"] == m and r["qlang"] != r["dlang"]]
            lines.append(f"| {m}{label} | " + " | ".join(cell([r for r in same if r["qlang"] == lang], key)
                                                         for lang in langs)
                         + f" | {cell(same, key)} | {cell(cross, key)} |")
    if costs:
        lines += ["", "| model | all packs indexed, s | one question, s | loaded size, GB |", "|---|---|---|---|"]
        lines += [f"| {c['model']} | {c['indexed_seconds']} | {c['question_seconds']} | {c['loaded_gb']} |" for c in costs]
    lines += ["", "## Missed pieces (rank in the search's list)", ""]
    for r in rows:
        miss = [p for p in r["pieces"] if not p["sent"]]
        if miss:
            lines.append(f"- {r['model']} {r['qlang']}>{r['dlang']} {r['qid']}: "
                         + "; ".join(f"{p['anchor']} (rank {p['rank']}"
                                     + (", neighbour)" if p["with_neighbours"] else ")") for p in miss))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:6 + 2 * len(models)]))


if __name__ == "__main__":
    main()
