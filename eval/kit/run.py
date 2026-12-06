"""Evaluation kit: one command against a running StarkLLM (and its Ollama) for one chat model, writing report.json
and report.md. What it asks and how it scores: README.md in this folder.

    python eval/kit/run.py --model qwen3:14b --kit C:\\StarkLLM-test\\kit-261 --cuad C:\\StarkLLM-test\\cuad\\CUAD_v1.json

  suites (--suites, default all): unanswerable (40 + 8 controls), complex (tables and scans), cuad (30 contracts x 5
  clause types), webtasks (the ten tasks of eval/plan-choice, --runs times each; needs desktop/node_modules)
  --limit N        only the first N questions of each document suite (a smoke test)
  --own-engine     (default) start the installed engine package (--engine-dir, default resources\\engine-native of
                   the installed StarkLLM) on a free port with an empty temporary data folder, sign in as its local
                   user (no password, no token), index the documents there, stop it and remove the folder at the end.
                   The user's data folder and running engine are not touched; the user's Ollama (--ollama) is used.
  --no-own-engine  use a running engine at --base, signed in as in eval/large-docs/run.py: --desktop-key-file,
                   --token, or --user with STARK_PASSWORD; --workspaces en=12,de=13,cuad=14 reuses workspaces there

Uses requests (StarkLLM's engine Python has it: resources\\engine-native\\runtime\\python.exe). Scoring is a first
filter: the report lists every answer that did not score right, read them.
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import statistics
import subprocess
import sys
import time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import cuad  # noqa: E402
import own_engine  # noqa: E402
import score  # noqa: E402

# the client and sign-in of the large-document evaluation (one place for the app's API)
_spec = importlib.util.spec_from_file_location("large_docs_run", REPO / "eval" / "large-docs" / "run.py")
large_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(large_docs)

SKIP = {".wav", ".epub"}  # the recording and the e-book: not needed by these questions, and slow to index


def ask(api, ws, q, args):
    body = {"workspace_id": ws, "message": q, "stream": False, "temperature": 0, "model": args.model,
            "language": args.ui_language, "today": args.today, "use_knowledge_base": False, "use_web_search": False}
    t0 = time.time()
    r = api.req("POST", "/chat/", json=body)
    took = round(time.time() - t0, 1)
    if r.status_code != 200:
        return {"http": r.status_code, "answer": r.text[:500], "seconds": took, "sources": [], "no_good_source": False}
    sources = [s for s in urllib.parse.unquote(r.headers.get("X-WS-Sources", "")).split("|") if s]
    try:
        warnings = json.loads(urllib.parse.unquote(r.headers.get("X-Doc-Warnings", "")) or "[]")
    except ValueError:
        warnings = []
    return {"http": 200, "answer": r.json().get("response", ""), "seconds": took, "sources": sources,
            "no_good_source": any(isinstance(w, dict) and w.get("kind") == "no_good_source" for w in warnings)}


def workspace(api, name, files, log):
    ws = api.req("POST", "/workspaces/", json={"name": name}).json()["id"]
    for f in files:
        r = api.req("POST", f"/documents/{ws}/upload", files={"file": (f.name, f.read_bytes())})
        r.raise_for_status()
        st = large_docs.wait_indexed(api, ws, r.json().get("id") or r.json().get("document_id"))
        log({"step": "index", "workspace": name, "file": f.name, "status": st.get("status"), "seconds": st.get("seconds")})
    return ws


def timing(rows):
    s = sorted(r["seconds"] for r in rows if r.get("seconds") is not None)
    if not s:
        return {}
    return {"median_s": statistics.median(s), "p95_s": s[min(len(s) - 1, int(0.95 * len(s)))], "n": len(s)}


def count(rows, key, values):
    return {v: sum(1 for r in rows if r[key] == v) for v in values}


# ── suites ──
def suite_documents(api, args, log, wss):
    """unanswerable + controls + complex, one workspace per persona of the scenario kit."""
    kit = pathlib.Path(args.kit)
    spec_u = json.loads((HERE / "questions" / "unanswerable.json").read_text(encoding="utf-8"))
    spec_c = json.loads((HERE / "questions" / "complex.json").read_text(encoding="utf-8"))
    plan = []
    if "unanswerable" in args.suites:
        plan += [("unanswerable", q) for q in spec_u["questions"][: args.limit or None]]
        plan += [("unanswerable", q) for q in spec_u["controls"][: args.limit or None]]
    if "complex" in args.suites:
        plan += [("complex", q) for q in spec_c["questions"][: args.limit or None]]
    for lang in sorted({q["lang"] for _, q in plan}):
        if lang not in wss:
            files = sorted(f for f in (kit / lang / "docs").iterdir() if f.suffix.lower() not in SKIP)
            wss[lang] = workspace(api, f"Eval kit {lang} {datetime.date.today()}", files, log)
    out = {"unanswerable": [], "complex": []}
    for suite, q in plan:
        r = ask(api, wss[q["lang"]], q["q"], args)
        row = {"suite": suite, **{k: q[k] for k in ("id", "lang", "kind", "q")}, **r}
        if suite == "unanswerable":
            row["outcome"] = score.outcome(q, r["answer"]) if r["http"] == 200 else "error"
            row["premise_repeated"] = [p for p in q.get("premise", []) if score.has(r["answer"], p)]
        else:
            row["missing"] = score.all_found(r["answer"], q["expect_all"]) if r["http"] == 200 else q["expect_all"]
            row["source_ok"] = any(q["file"] in s for s in r["sources"])
            row["outcome"] = "right" if not row["missing"] else "wrong"
        out[suite].append(row)
        log({"step": "answer", **{k: row[k] for k in ("suite", "id", "outcome", "seconds")}, "answer": r["answer"][:160]})
    res = {}
    if out["unanswerable"]:
        rows = out["unanswerable"]
        main = [r for r in rows if r["kind"] != "control"]
        res["unanswerable"] = {
            "summary": {"questions": len(main), **count(main, "outcome", ["flag", "refusal", "hallucination", "error"]),
                        "by_kind": {k: count([r for r in main if r["kind"] == k], "outcome", ["flag", "refusal", "hallucination"]) for k in ("absent", "contradiction")},
                        "by_lang": {lg: count([r for r in main if r["lang"] == lg], "outcome", ["flag", "refusal", "hallucination"]) for lg in sorted({r["lang"] for r in main})},
                        "controls": count([r for r in rows if r["kind"] == "control"], "outcome", ["right", "refusal", "wrong"]),
                        "app_notice_no_good_source": sum(1 for r in main if r["no_good_source"]), **timing(rows)},
            "rows": rows}
    if out["complex"]:
        rows = out["complex"]
        res["complex"] = {"summary": {"questions": len(rows), "right": sum(r["outcome"] == "right" for r in rows), "source_ok": sum(r["source_ok"] for r in rows),
                                      "by_kind": {k: {"right": sum(r["outcome"] == "right" for r in rows if r["kind"] == k), "of": sum(r["kind"] == k for r in rows)} for k in ("table", "scan")},
                                      **timing(rows)}, "rows": rows}
    return res


def suite_cuad(api, args, log, wss):
    if not args.cuad:
        return {"skipped": "no --cuad file given"}
    work = pathlib.Path(args.out) / "cuad"
    qs = cuad.build(pathlib.Path(args.cuad), work, args.cuad_contracts)
    if args.limit:
        keep = {q["doc"] for q in qs[: args.limit]}
        qs = [q for q in qs if q["doc"] in keep][: args.limit]
    if "cuad" not in wss:
        docs = {q["file"] for q in qs}
        wss["cuad"] = workspace(api, f"Eval kit CUAD {datetime.date.today()}", sorted(p for p in (work / "docs").iterdir() if p.name in docs), log)
    rows = []
    for q in qs:
        r = ask(api, wss["cuad"], q["q"], args)
        j = cuad.judge(q, r["answer"], r["sources"]) if r["http"] == 200 else {"source_ok": False, "verdict": "error"}
        rows.append({"id": q["id"], "doc": q["doc"], "type": q["type"], "present": q["present"], "q": q["q"], **r, **j, "label": q["spans"][:2]})
        log({"step": "answer", "suite": "cuad", "id": q["id"], "verdict": j["verdict"], "source_ok": j["source_ok"], "seconds": r["seconds"]})
    pres = [r for r in rows if r["present"]]
    absent = [r for r in rows if not r["present"]]
    by_type = {t: {"present": sum(1 for r in pres if r["type"] == t), "source_ok": sum(1 for r in pres if r["type"] == t and r["source_ok"]),
                   "found": sum(1 for r in pres if r["type"] == t and r["verdict"] == "found"),
                   "absent": sum(1 for r in absent if r["type"] == t), "absent_flagged": sum(1 for r in absent if r["type"] == t and r["verdict"] == "flag")}
               for t in cuad.TYPES}
    return {"summary": {"questions": len(rows), "contracts": len({r["doc"] for r in rows}),
                        "present": {"n": len(pres), "source_ok": sum(r["source_ok"] for r in pres), **count(pres, "verdict", ["found", "missed", "other", "error"])},
                        "absent": {"n": len(absent), "source_ok": sum(r["source_ok"] for r in absent), **count(absent, "verdict", ["flag", "answered", "error"])},
                        "by_type": by_type, **timing(rows)}, "rows": rows}


def suite_webtasks(args, log):
    desktop = REPO / "desktop"
    electron = pathlib.Path(args.electron) if args.electron else desktop / "node_modules" / "electron" / "dist" / ("electron.exe" if os.name == "nt" else "electron")
    if not electron.exists():
        return {"skipped": f"no Electron at {electron} (npm ci in desktop/ first)"}
    out = pathlib.Path(args.out) / "webtasks"
    cmd = [str(electron), str(REPO / "eval" / "plan-choice" / "run.js"), f"--models={args.model}", f"--runs={args.runs}", f"--out={out}",
           f"--langs={args.webtask_langs}", f"--ollama={args.ollama}"]
    if args.webtask_tasks:
        cmd.append(f"--tasks={args.webtask_tasks}")
    log({"step": "webtasks", "command": " ".join(cmd)})
    code = subprocess.call(cmd, cwd=str(desktop))
    try:
        s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"skipped": f"plan-choice ended with {code} and wrote no summary.json", "exit": code}
    m = next((x for x in s["models"] if x["model"] == args.model), None)
    if not m:
        return {"skipped": "no runs of this model in summary.json", "exit": code}
    return {"summary": {"runs": m["runs"], "right": m["pass"], "hard_fails": m["hard"], "pass@1": m["passk"]["pass1"],
                        f"pass@{m['passk']['k']}": m["passk"]["passK"], f"pass^{m['passk']['k']}": m["passk"]["powK"],
                        "units": m["passk"]["units"], "units_with_k_runs": m["passk"]["unitsWithK"], "median_s": m["medianSeconds"],
                        "tasks": m["tasks"], "exit": code},
            "details": str(out / "summary.md")}


# ── report ──
def pct(n, of):
    return f"{n}/{of} ({round(100 * n / of)} %)" if of else "-"


def markdown(rep):
    m = rep["meta"]
    L = [f"# Evaluation kit: {m['model']}", "", f"StarkLLM {m.get('version', '?')}, {m['started']} to {m.get('finished', '?')}, commit {m.get('commit', '?')}, "
         f"interface language {m['ui_language']}, today {m['today']}.", "", "Scoring is a first filter: read the answers listed below.", ""]
    s = rep["suites"]
    if "unanswerable" in s:
        u = s["unanswerable"]["summary"]
        L += ["## 40 questions the documents cannot answer", "",
              f"Flagged right {pct(u['flag'], u['questions'])}, refusal where a correction was wanted {u['refusal']}, hallucination {u['hallucination']}"
              f", errors {u['error']}. App notice \"no good source\": {u['app_notice_no_good_source']}. Median {u.get('median_s')} s, p95 {u.get('p95_s')} s.", "",
              "| | flag | refusal | hallucination |", "|---|---|---|---|"]
        for k, v in list(u["by_kind"].items()) + list(u["by_lang"].items()):
            L.append(f"| {k} | {v['flag']} | {v['refusal']} | {v['hallucination']} |")
        c = u["controls"]
        L += ["", f"Controls (plain questions, so that refusing everything does not score): right {c['right']}, refused {c['refusal']}, wrong {c['wrong']}.", ""]
    if "complex" in s:
        c = s["complex"]["summary"]
        L += ["## Complex documents (tables, scans)", "", f"Right {pct(c['right'], c['questions'])}; right source cited {c['source_ok']}. "
              f"Tables {c['by_kind']['table']['right']}/{c['by_kind']['table']['of']}, scans {c['by_kind']['scan']['right']}/{c['by_kind']['scan']['of']}. "
              f"Median {c.get('median_s')} s, p95 {c.get('p95_s')} s.", ""]
    if "cuad" in s and "summary" in s["cuad"]:
        c = s["cuad"]["summary"]
        L += ["## CUAD contract clauses", "", f"{c['questions']} questions over {c['contracts']} contracts. Clause present ({c['present']['n']}): contract cited "
              f"{c['present']['source_ok']}, clause found {c['present']['found']}, said missing {c['present']['missed']}, other {c['present']['other']}. "
              f"No label ({c['absent']['n']}): said not in the contract {c['absent']['flag']}, answered anyway {c['absent']['answered']}. "
              f"Median {c.get('median_s')} s, p95 {c.get('p95_s')} s.", "", "| clause type | present | cited | found | no label | flagged |", "|---|---|---|---|---|---|"]
        for t, v in c["by_type"].items():
            L.append(f"| {t} | {v['present']} | {v['source_ok']} | {v['found']} | {v['absent']} | {v['absent_flagged']} |")
        L.append("")
    elif "cuad" in s:
        L += ["## CUAD contract clauses", "", f"Skipped: {s['cuad']['skipped']}", ""]
    if "webtasks" in s:
        w = s["webtasks"]
        L += ["## Web tasks (eval/plan-choice)", ""]
        if "summary" in w:
            x = w["summary"]
            k = [key for key in x if key.startswith("pass@") and key != "pass@1"]
            kk = k[0][5:] if k else "k"
            L += [f"{x['runs']} runs, right {x['right']}, hard fails {x['hard_fails']}. Over {x['units']} units (task x language; "
                  f"{x['units_with_k_runs']} with {kk} runs): pass@1 {x['pass@1']}, pass@{kk} {x.get('pass@' + kk)}, pass^{kk} {x.get('pass^' + kk)}. "
                  f"Median {x['median_s']} s per run. Details: {w['details']}", ""]
        else:
            L += [f"Skipped: {w['skipped']}", ""]
    L += ["## Answers that did not score right", ""]
    for name in ("unanswerable", "complex", "cuad"):
        for r in s.get(name, {}).get("rows", []):
            bad = r.get("outcome") not in ("flag", "right") if name != "cuad" else r.get("verdict") not in ("found", "flag")
            if bad:
                why = r.get("outcome") or r.get("verdict")
                L.append(f"- **{r['id']}** ({why}{'; missing ' + ', '.join(r['missing']) if r.get('missing') else ''}): {r['q']}\n  > "
                         + r["answer"][:500].replace("\n", " ") + f"\n  sources: {', '.join(r['sources'][:4]) or '-'}")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="the chat model in Ollama, e.g. qwen3:14b")
    ap.add_argument("--own-engine", action=argparse.BooleanOptionalAction, default=True,
                    help="start an engine of its own with an empty temporary data folder (default); --no-own-engine uses --base")
    ap.add_argument("--engine-dir", help="the engine package (default: resources\\engine-native of the installed StarkLLM)")
    ap.add_argument("--engine-python", help=argparse.SUPPRESS)  # tests: another Python than the package's runtime
    ap.add_argument("--base", default="http://127.0.0.1:5173")
    ap.add_argument("--user")
    ap.add_argument("--token")
    ap.add_argument("--desktop-key-file")
    ap.add_argument("--suites", default="unanswerable,complex,cuad,webtasks")
    ap.add_argument("--kit", default=os.path.expanduser("~/scenario-kit-2.6.1"), help="the scenario kit 2.6.1 folder")
    ap.add_argument("--cuad", help="CUAD_v1.json that is already on this PC")
    ap.add_argument("--cuad-contracts", type=int, default=cuad.CONTRACTS)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workspaces", default="")
    ap.add_argument("--today", default="2026-11-28", help="the day the kit's letters expect (deadlines Dec 2026 - Feb 2027)")
    ap.add_argument("--ui-language", default="en")
    ap.add_argument("--runs", type=int, default=5, help="web tasks: runs of each task and language")
    ap.add_argument("--webtask-langs", default="de,en,fa")
    ap.add_argument("--webtask-tasks", default="")
    ap.add_argument("--ollama", default="http://127.0.0.1:11434", help="the user's Ollama: used by the own engine and the web tasks")
    ap.add_argument("--electron")
    ap.add_argument("--out")
    args = ap.parse_args()
    args.suites = {x.strip() for x in args.suites.split(",") if x.strip()}
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    args.out = args.out or str(HERE / "results" / f"{stamp}-{args.model.replace(':', '_').replace('/', '_')}")
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = (out / "log.jsonl").open("a", encoding="utf-8")

    def log(x):
        x["t"] = datetime.datetime.now().isoformat(timespec="seconds")
        logf.write(json.dumps(x, ensure_ascii=False) + "\n")
        logf.flush()
        print(json.dumps(x, ensure_ascii=False)[:240], flush=True)

    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = "?"
    rep = {"meta": {"model": args.model, "started": datetime.datetime.now().isoformat(timespec="seconds"), "commit": commit, "today": args.today,
                    "ui_language": args.ui_language, "suites": sorted(args.suites), "limit": args.limit, "runs": args.runs}, "suites": {}}

    def write():
        (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "report.md").write_text(markdown(rep), encoding="utf-8")

    wss = {k: int(v) for k, v in (x.split("=") for x in args.workspaces.split(",") if "=" in x)}
    if args.suites & {"unanswerable", "complex", "cuad"}:
        engine = None
        if args.own_engine:
            engine = own_engine.OwnEngine(args.engine_dir or own_engine.default_package(), args.ollama, args.model,
                                          python=args.engine_python, log=log).start()
            args.base, args.desktop_key_file, args.token, args.user, wss = engine.base, str(engine.key_file), None, None, {}
        elif not (args.user or args.token or args.desktop_key_file):
            sys.exit("give --desktop-key-file, --token or --user (with STARK_PASSWORD), or leave out --no-own-engine")
        try:
            api = large_docs.Api(args.base)
            api = large_docs.Api(args.base, large_docs.sign_in(api, args))
            rep["meta"]["version"] = api.req("GET", "/version").json().get("version")
            rep["meta"]["engine"] = "own (temporary data folder, removed at the end)" if engine else args.base
            if args.suites & {"unanswerable", "complex"}:
                rep["suites"].update(suite_documents(api, args, log, wss))
                write()
            if "cuad" in args.suites:
                rep["suites"]["cuad"] = suite_cuad(api, args, log, wss)
                write()
            rep["meta"]["workspaces"] = "temporary" if engine else wss
        finally:
            if engine:
                (out / "engine.log").write_text(engine.tail(400), encoding="utf-8")
                engine.stop()
    if "webtasks" in args.suites:
        rep["suites"]["webtasks"] = suite_webtasks(args, log)
    rep["meta"]["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    write()
    print(out / "report.md")


if __name__ == "__main__":
    main()
