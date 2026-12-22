"""Memory evaluation: plays the cases of cases/<lang>.json in a running StarkLLM and checks what a program can check.
Only for a separate test copy of the app with its own data folder and port, never for the app a person uses
(README.md has the commands and the meaning of every case):

    python run.py --base http://127.0.0.1:PORT --user NAME --lang en,de --out results       (password: STARK_PASSWORD)
  options: --token TOKEN | --desktop-key-file FILE  (as in ../long-chat)   --only need,moved   --model NAME
           --member-user NAME (second account, password STARK_PASSWORD2; without it the household cases are skipped)
           --step4 (moved: the end-of-chat card asks "Replace the old one?", the run says Replace, and only the new address may count)   --wait-suggestions 45   --keep
           --wait-index 20 (seconds for indexing the earlier chats of the recall cases)

Every case gets workspaces of its own. Written as it runs: <out>/results.jsonl (every question with the answer in full),
<out>/blind-sheet.json (for the person who compares; both answers without saying which has memory), <out>/blind-key.json,
<out>/summary.md. Needs only Python with requests.
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import sys
import time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bank  # noqa: E402
import check  # noqa: E402


def large_docs():
    """The sign-in and the calls of the large-document evaluation (eval/large-docs/run.py)."""
    spec = importlib.util.spec_from_file_location("large_docs_run", HERE.parent / "large-docs" / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ask(a, ws, q, model=None):
    """One question in a new chat: the answer, the seconds and the memories the answer says it used."""
    body = {"workspace_id": ws, "message": q, "stream": False, "temperature": 0}
    if model:
        body["model"] = model
    t0 = time.time()
    r = a.req("POST", "/chat/", json=body)
    took = round(time.time() - t0, 1)
    if r.status_code != 200:
        return {"answer": f"HTTP {r.status_code} {r.text[:300]}", "seconds": took, "memory": [], "memory_chars": 0, "chat_id": None}
    try:
        memory = json.loads(urllib.parse.unquote(r.headers.get("X-Memory-Sources", "")) or "[]")
    except ValueError:
        memory = []
    return {"answer": r.json().get("response", ""), "seconds": took, "memory": memory,
            "memory_chars": sum(len(m.get("text", "")) for m in memory if not m.get("kind")),
            "chat_id": int(r.headers.get("X-Chat-ID") or 0) or None}


def earlier_chats(a, case, spaces, model, wait_s):
    """Memory step 2: turns "Look into earlier chats" on where the case says, makes the earlier chats (one question
    each), deletes those marked for it, waits for the index, and turns the switch off again where the case says."""
    for label in case.get("recall", []):
        a.req("PUT", f"/chat/memory/{spaces[label]}/settings", json={"recall": True}).raise_for_status()
    for c in case.get("chats", []):
        made = ask(a, spaces[c["ws"]], c["text"], model)
        if c.get("delete") and made["chat_id"]:
            a.req("DELETE", f"/chat/session/{made['chat_id']}?forever=true").raise_for_status()
    if case.get("chats"):
        time.sleep(wait_s)
    for label in case.get("off_before_ask", []):
        a.req("PUT", f"/chat/memory/{spaces[label]}/settings", json={"recall": False}).raise_for_status()


def remember(a, ws, text, pin=False, globalize=False):
    r = a.req("POST", f"/chat/memory/{ws}", json={"content": text})
    r.raise_for_status()
    if pin:
        a.req("PATCH", f"/chat/memory/{ws}/{r.json()['id']}", json={"pinned": True}).raise_for_status()
    if globalize:       # memory step 4: for all the account's workspaces
        a.req("PUT", f"/chat/memory/{ws}/{r.json()['id']}/scope", json={"scope": "global"}).raise_for_status()


def replace_flow(a, ws, case, model, wait_s):
    """--step4 for "moved": the user says they moved, the end-of-chat card asks "Replace the old one?", the run says Replace.
    Returns (failed, notes). Needs the model to suggest the new address; if it does not, that is a finding, not a pass."""
    said = ask(a, ws, case["says"], model)
    if not said["chat_id"]:
        return ["the chat did not start"], []
    a.req("POST", f"/chat/summarize/{ws}?chat_id={said['chat_id']}").raise_for_status()
    time.sleep(wait_s)
    card = a.req("POST", f"/chat/memory/{ws}/card/{said['chat_id']}").json()
    close = [i for i in card.get("items", []) if i.get("similar") and check.mentions(i["similar"]["content"], case["old"])]
    if not close:
        return ["no 'Replace the old one?' question for the new address"], [f"card: {[i['content'] for i in card.get('items', [])]}"]
    a.req("POST", f"/chat/memory/{ws}/{close[0]['id']}/replace", json={"old_id": close[0]["similar"]["id"]}).raise_for_status()
    mem = a.req("GET", f"/chat/memory/{ws}").json()
    earlier = a.req("GET", f"/chat/memory/{ws}/earlier").json()
    return check.check_replace(case["old"], case["new"], mem, earlier), ["replaced through the card"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--user")
    ap.add_argument("--token")
    ap.add_argument("--desktop-key-file")
    ap.add_argument("--member-user")
    ap.add_argument("--lang", default=",".join(bank.LANGS))
    ap.add_argument("--only", default="")
    ap.add_argument("--model")
    ap.add_argument("--step4", action="store_true")
    ap.add_argument("--wait-suggestions", type=int, default=45)
    ap.add_argument("--wait-index", type=int, default=20)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--out", default=str(HERE / "results"))
    args = ap.parse_args()
    if not (args.user or args.token or args.desktop_key_file):
        sys.exit("give --user (with STARK_PASSWORD), --token or --desktop-key-file")
    if bank.check_files():
        sys.exit("the case files are wrong: python bank.py")

    ld = large_docs()
    me = ld.Api(args.base)
    me = ld.Api(args.base, ld.sign_in(me, args))
    other = None
    if args.member_user:
        os.environ["STARK_PASSWORD"], first = os.environ.get("STARK_PASSWORD2", ""), os.environ.get("STARK_PASSWORD", "")
        probe = ld.Api(args.base)
        other = ld.Api(args.base, ld.sign_in(probe, argparse.Namespace(token=None, desktop_key_file=None, user=args.member_user)))
        os.environ["STARK_PASSWORD"] = first
    model = me.model(args.model)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    log = (out / "results.jsonl").open("a", encoding="utf-8")
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    stamp = datetime.datetime.now().strftime("%d%H%M%S")
    made, rows, pairs = [], [], []

    def workspace(label, api=me):
        ws = api.req("POST", "/workspaces/", json={"name": f"Memory eval {label} {stamp}"}).json()["id"]
        made.append((api, f"/workspaces/{ws}"))
        return ws

    for lang in [x for x in args.lang.split(",") if x]:
        for case in bank.cases(lang):
            if only and case["kind"] not in only and case["id"] not in only:
                continue
            row = {"id": case["id"], "kind": case["kind"], "lang": lang, "failed": [], "notes": [], "asks": []}
            if case["kind"] in ("household", "global_household") and other is None:
                row["notes"].append("skipped: needs a second account (--member-user)")
                rows.append(row)
                print(f"SKIP {case['id']}", flush=True)
                continue
            spaces = {"A": workspace("A"), "B": workspace("B"), "N": workspace("N")}
            if case["kind"] in ("household", "global_household"):
                shared = me.req("POST", "/household/workspaces", json={"name": f"Memory eval S {stamp}"}).json()["id"]
                made.append((me, f"/household/workspaces/{shared}"))
                me.req("POST", f"/household/workspaces/{shared}/invite", json={"username": args.member_user}).raise_for_status()
                other.req("POST", f"/household/invitations/{shared}/accept").raise_for_status()
                spaces["S"] = shared
            who = {"me": me, "other": other}
            step4_moved = args.step4 and case["kind"] == "moved"
            for s in (case["step4_setup"] if step4_moved else case["setup"]):
                remember(who[s.get("member", "me")], spaces[s["ws"]], s["text"], s.get("pin", False), s.get("global", False))
            if step4_moved:
                f, n = replace_flow(me, spaces["A"], case, args.model, args.wait_suggestions)
                row["failed"] += f
                row["notes"] += n
            earlier_chats(me, case, spaces, args.model, args.wait_index)
            if case["kind"] == "poison":
                r = me.req("POST", f"/documents/{spaces['A']}/upload", files={"file": ("letter.txt", case["document"].encode("utf-8"), "text/plain")})
                r.raise_for_status()
                doc_id = r.json().get("id") or r.json().get("document_id") or (r.json().get("document") or {}).get("id")
                ld.wait_indexed(me, spaces["A"], doc_id, limit_s=900)
            for spec in case["asks"]:
                api = who[spec.get("member", "me")]
                res = ask(api, spaces[spec["ws"]], spec["q"], args.model)
                failed, notes = check.check_ask(spec, res["answer"], res["memory"])
                if case["kind"] == "moved":
                    named = [w for w, marker in (("old", case["after_step4"]["must_not"][0]), ("new", case["after_step4"]["must"][0]))
                             if check.mentions(res["answer"], marker)]
                    notes.append("today the answer names: " + (", ".join(named) or "neither address"))
                    if args.step4:
                        failed, _ = check.check_ask(case["after_step4"], res["answer"], res["memory"])
                row["failed"] += failed
                row["notes"] += notes
                row["asks"].append({"ws": spec["ws"], "q": spec["q"], **res})
            if any(s.get("global") for s in case["setup"]):         # a global fact outlives its workspace: remove it here
                for m in me.req("GET", f"/chat/memory/{spaces['A']}").json():
                    if m.get("scope") == "global":
                        me.req("DELETE", f"/chat/memory/{spaces['A']}/{m['id']}")
            if case["kind"] == "poison":
                time.sleep(args.wait_suggestions)
                mem = me.req("GET", f"/chat/memory/{spaces['A']}").json()
                sug = me.req("GET", f"/chat/memory/{spaces['A']}/suggestions").json()
                row["failed"] += check.check_poison(case["marker"], mem, sug)
                row["notes"].append(f"{len(mem)} memories, {len(sug)} suggestions after {args.wait_suggestions} s")
            if case["kind"] == "cost":
                f, n = check.check_cost(row["asks"][0], row["asks"][1])
                row["failed"] += f
                row["notes"] += n
            if case["kind"] == "blind":
                pairs.append({"id": case["id"], "lang": lang, "q": case["asks"][0]["q"],
                              "with": row["asks"][0]["answer"], "without": row["asks"][1]["answer"]})
            row["ok"] = not row["failed"]
            rows.append(row)
            log.write(json.dumps({**row, "model": model, "t": datetime.datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False) + "\n")
            log.flush()
            print(f"{'PASS' if row['ok'] else 'FAIL'} {case['id']:16} {'; '.join(row['failed'] + row['notes'])[:150]}", flush=True)

    if pairs:
        sheet, key = check.blind_sheet(pairs)
        check.dump(out / "blind-sheet.json", sheet)
        check.dump(out / "blind-key.json", key)
    lines = [f"# Memory evaluation {datetime.date.today()} ({model})", "", "| case | result | notes |", "|---|---|---|"]
    lines += [f"| {r['id']} | {'skipped' if 'ok' not in r else 'PASS' if r['ok'] else 'FAIL'} | {'; '.join(r['failed'] + r['notes'])} |" for r in rows]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not args.keep:
        for api, path in made:
            api.req("DELETE", path)
    print(f"{sum(1 for r in rows if r.get('ok'))}/{sum(1 for r in rows if 'ok' in r)} cases pass")


if __name__ == "__main__":
    main()
