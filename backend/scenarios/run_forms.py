"""Measures "What do I put here?" (docs/design/pdf-forms.md, part 1) against a running engine: every question of
forms.FORM_QUESTIONS, scored with the checks of run.py. Run it before and after a change to the explanation (R4).

    python3 backend/scenarios/make_forms.py forms-folder
    python3 backend/scenarios/run_forms.py --forms forms-folder --secret <engine SECRET_KEY> --out forms-results.json
        [--api http://127.0.0.1:18000] [--model qwen2.5:3b] [--only id,id] [--check-fields]

--check-fields only reads the forms and compares the boxes the engine finds with forms.py (no model needed).
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scenarios.forms import FORMS, FORM_QUESTIONS  # noqa: E402
from scenarios.run import Api, check  # noqa: E402

LANGUAGE = {"de": "de", "en": "en", "tr": "tr", "fa": "fa"}


def field_problems(file_name, form) -> list:
    """What the engine read differently from the form as it was written: missing boxes, wrong labels or kinds."""
    want = {name: (label, kind, extra) for name, label, kind, extra in FORMS[file_name]["fields"]}
    got = {f["name"]: f for f in form.get("fields", [])}
    problems = [f"{file_name}: {name} not found" for name in want if name not in got]
    for name, (label, kind, extra) in want.items():
        f = got.get(name)
        if not f:
            continue
        label_wanted = extra.get("tooltip") or label
        if f["label"] != label_wanted:
            problems.append(f"{file_name}: {name} label {f['label']!r}, wanted {label_wanted!r}")
        kind_wanted = "text" if kind == "readonly" else kind
        if f["kind"] != kind_wanted or (kind == "readonly") != f["read_only"]:
            problems.append(f"{file_name}: {name} kind {f['kind']} read_only {f['read_only']}, wanted {kind}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:18000")
    ap.add_argument("--secret", required=True)
    ap.add_argument("--forms", required=True)
    ap.add_argument("--out", default="forms-results.json")
    ap.add_argument("--model")
    ap.add_argument("--only")
    ap.add_argument("--check-fields", action="store_true")
    args = ap.parse_args()

    api = Api(args.api, args.secret)
    ws_id = api.call("POST", "/api/v1/workspaces/", {"name": f"Forms {time.strftime('%H:%M:%S')}"})["id"]
    report = {"model": args.model, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "workspace_id": ws_id,
              "fields": [], "answers": []}

    forms, docs = {}, {}
    for file_name in FORMS:
        r = api.upload(ws_id, Path(args.forms) / file_name)
        doc_id = r.get("id") or r.get("document_id") or (r.get("document") or {}).get("id")
        docs[file_name] = doc_id
        deadline = time.time() + 120
        while time.time() < deadline:   # the form is read from the file: it is there as soon as the upload is saved
            form = api.call("GET", f"/api/v1/documents/{ws_id}/documents/{doc_id}/form")
            if form.get("fields"):
                break
            time.sleep(2)
        forms[file_name] = form
        report["fields"] += field_problems(file_name, form)
    print(f"fields: {len(report['fields'])} problems", *report["fields"], sep="\n  ", flush=True)
    if args.check_fields:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
        return

    only = set(args.only.split(",")) if args.only else None
    for q in FORM_QUESTIONS:
        if only and q["id"] not in only:
            continue
        field = next((f for f in forms[q["form"]].get("fields", []) if f["name"] == q["field"]), None)
        if field is None:
            report["answers"].append({"id": q["id"], "ok": False, "failed": ["field not found"]})
            print(f"FAIL      {q['id']:20} field not found", flush=True)
            continue
        body = {"field_id": field["id"], "question": q["q"], "language": LANGUAGE.get(q.get("lang"), "de"),
                "provider": "ollama"}
        if args.model:
            body["model"] = args.model
        t0 = time.time()
        try:
            answer = api.call("POST", f"/api/v1/documents/{ws_id}/documents/{docs[q['form']]}/form/explain",
                              body, raw_text=True)
        except Exception as e:
            answer = f"ERROR {e}"
        seconds = round(time.time() - t0)
        failed, notes = check(q, answer, [], [])
        report["answers"].append({"id": q["id"], "tests": q["tests"], "field": field["label"], "q": q["q"],
                                  "answer": answer, "seconds": seconds, "ok": not failed, "failed": failed,
                                  "notes": notes})
        print(f"{'PASS' if not failed else 'FAIL'} {seconds:4}s {q['id']:20} {'; '.join(failed + notes)[:160]}",
              flush=True)
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))

    passed = sum(a["ok"] for a in report["answers"])
    print(f"\n{passed}/{len(report['answers'])} explanations pass; {len(report['fields'])} field problems")
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
