"""End-to-end check of the cross-language questions (scenario test §49) through the engine's real chat endpoint.

Uploads the English persona's documents of the scenario kit (not the recording) into a fresh workspace of a throw-away
engine database, asks the 12 questions of `intl/expected-intl.json` through POST /api/v1/chat/ with the given chat
model (English interface, the day of the test round), and checks each answer roughly:

* language: language_of(answer) is the language of the question;
* facts: the amounts (£...) of the expected lines appear in the answer; none of `must_not` does;
* ja-03 (no car insurance): no £ amount at all.

The verdict is a first filter, not the scoring of a test round: read the answers (written to `--out`).

    docker run --rm --network host -v "$PWD:/repo" -v ~/scenario-kit-2.6.1:/kit:ro \
      -e OLLAMA_BASE_URL=http://172.17.0.1:11434 -w /repo/eval/retrieval \
      ghcr.io/starkchristian/starkllm-backend:<version> python intl_answers.py --kit /kit --model qwen2.5:7b
"""
import argparse
import json
import os
import pathlib
import re
import sys
import tempfile
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "backend"))

NAMES = {"ar": "Arabic", "fa": "Persian", "zh": "Chinese", "ja": "Japanese"}
AMOUNT = re.compile(r"£\s?[0-9][0-9,]*\.[0-9]{2}")


def norm(amount: str) -> str:
    return amount.replace(" ", "").replace(",", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", default=os.path.expanduser("~/scenario-kit-2.6.1"))
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--today", default="2026-11-28")
    ap.add_argument("--name", default="intl-answers")
    args = ap.parse_args()
    kit = pathlib.Path(args.kit)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    os.chdir(tempfile.mkdtemp(prefix="fix27-answers-"))  # the engine keeps its database and index in ./data
    os.makedirs("data", exist_ok=True)
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.api.chat import language_of
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app

    name = f"intl_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Robin Ashdown", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    client = TestClient(app, base_url="http://localhost")
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    ids = []
    for f in sorted((kit / "en" / "docs").iterdir()):
        if f.suffix.lower() == ".wav":
            continue
        r = client.post(f"/api/v1/documents/{ws_id}/upload", headers=headers,
                        files={"file": (f.name, f.read_bytes())})
        assert r.status_code == 200, r.text
        ids.append((f.name, r.json().get("id") or r.json().get("document_id")))
    t0 = time.time()
    while True:
        states = {n: client.get(f"/api/v1/documents/{ws_id}/documents/{i}/status", headers=headers).json().get("status")
                  for n, i in ids}
        if all(s in ("indexed", "failed", "error") for s in states.values()) or time.time() - t0 > 1800:
            break
        time.sleep(3)
    print(f"indexed in {time.time() - t0:.0f} s: {states}", flush=True)

    data = json.loads((kit / "intl" / "expected-intl.json").read_text(encoding="utf-8"))
    rows = []
    for q in data["questions"]:
        t = time.time()
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "message": q["q"], "stream": False, "model": args.model, "language": "en",
            "today": args.today})
        answer = r.json().get("response", r.text) if r.status_code == 200 else f"HTTP {r.status_code}: {r.text}"
        lang = language_of(answer)
        wanted = {norm(a) for line in q["expected"] for a in AMOUNT.findall(line)}
        found = {norm(a) for a in AMOUNT.findall(answer)}
        bad = [m for m in q.get("must_not", []) if AMOUNT.fullmatch(m) and norm(m) in found]
        if q["id"] == "ja-03":
            facts_ok = not found
        else:
            facts_ok = wanted <= found and not bad
        rows.append({"id": q["id"], "q": q["q"], "answer": answer, "seconds": round(time.time() - t),
                     "language": lang, "language_ok": lang == NAMES[q["lang"]],
                     "amounts_wanted": sorted(wanted), "amounts_found": sorted(found), "facts_ok": facts_ok})
        print(json.dumps({k: rows[-1][k] for k in ("id", "language", "language_ok", "facts_ok", "seconds",
                                                    "amounts_found")}, ensure_ascii=False), flush=True)

    (out / f"{args.name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# Intl answers ({args.model}, {args.today})", "", "| id | language | amounts | seconds |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['language'] or '?'} {'ok' if r['language_ok'] else 'WRONG'} | "
                     f"{'ok' if r['facts_ok'] else 'check'} ({', '.join(r['amounts_found']) or '-'}) | {r['seconds']} |")
    lines += [""] + [f"## {r['id']}: {r['q']}\n\n{r['answer']}\n" for r in rows]
    (out / f"{args.name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:16]))


if __name__ == "__main__":
    main()
