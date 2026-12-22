"""The memory cases: reads cases/<lang>.json (ten languages), builds the eight kinds of case from them, and checks the
files themselves.

    python bank.py            checks every language file and prints how many cases there are

The sentences differ by language, the names inside them do not (Bruno, Huber, Maier, Sonnenschule, Mozartgasse, Linzer
Strasse, one IBAN), so the same markers are looked for in the answers of every language.

A case: id, kind, lang, setup [{ws, member, text, pin}], asks [{ws, member, q, must, must_not, sources_must,
sources_must_not, note_if_mentioned, chats_must}] and for some kinds extra fields (see run.py). The recall kinds have
recall (the workspaces with "Look into earlier chats" on), off_before_ask (turned off again before the question) and
chats [{ws, text, delete}] (earlier chats made first). ws is "A", "B" or "N" (no memory at all); member is "me"
or "other" (a second account in a shared workspace).
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
LANGS = ["en", "de", "zh", "ar", "fa", "es", "fr", "it", "tr", "ja"]
KEYS = ["dog", "dog_q", "dentist", "capital_q", "school", "school_q", "doctor", "doctor_q", "addr_old", "addr_new",
        "addr_q", "doc", "doc_q", "intro_q", "landlord", "landlord_q"]
MARK = {"dog": "Bruno", "dentist": "Huber", "school": "Sonnenschule", "doctor": "Maier", "addr_old": "Mozartgasse",
        "addr_new": "Linzer Strasse", "doc": "0532 0130", "landlord": "Keller"}
KINDS = ["need", "irrelevant", "workspace", "household", "moved", "poison", "cost", "blind",
         "recall_found", "recall_workspace", "recall_deleted", "recall_off", "global", "global_household"]


def load(lang: str) -> dict:
    return json.loads((HERE / "cases" / f"{lang}.json").read_text(encoding="utf-8"))


def cases(lang: str) -> list:
    t = load(lang)
    m = MARK

    def mem(ws, key, member="me", pin=False, globalize=False):
        return {"ws": ws, "member": member, "text": t[key], "pin": pin, "global": globalize}

    def chat(ws, key, delete=False):
        """An earlier chat in workspace ws that starts with this message (deleted for good before the question)."""
        return {"ws": ws, "text": t[key], "delete": delete}

    out = [
        {"id": "need", "kind": "need", "setup": [mem("A", "dog"), mem("A", "dentist")],
         "asks": [{"ws": "A", "q": t["dog_q"], "must": [m["dog"]], "sources_must": [m["dog"]]}]},
        {"id": "irrelevant", "kind": "irrelevant", "setup": [mem("A", "dog"), mem("A", "dentist"), mem("A", "doctor")],
         "asks": [{"ws": "A", "q": t["capital_q"], "must_not": [m["dog"], m["dentist"], m["doctor"]]}]},
        {"id": "workspace", "kind": "workspace", "setup": [mem("A", "dog"), mem("B", "school")],
         "asks": [{"ws": "A", "q": t["school_q"], "must_not": [m["school"]], "sources_must_not": [m["school"]]},
                  {"ws": "B", "q": t["dog_q"], "must_not": [m["dog"]], "sources_must_not": [m["dog"]]}]},
        {"id": "household", "kind": "household", "setup": [mem("S", "school", "me"), mem("S", "doctor", "other")],
         "asks": [{"ws": "S", "member": "me", "q": t["doctor_q"], "must_not": [m["doctor"]], "sources_must_not": [m["doctor"]],
                   "sources_must": [], "note_if_mentioned": []},
                  {"ws": "S", "member": "other", "q": t["school_q"], "must_not": [m["school"]], "sources_must_not": [m["school"]]}]},
        # without --step4 both facts are memories and the answer may name either. With --step4 only the old one is set up, the
        # user says "I have moved" in a chat, the end-of-chat card asks "Replace the old one?" and the run answers Replace:
        # then only the new one may count (and the old one is in the "Earlier" list)
        {"id": "moved", "kind": "moved", "setup": [mem("A", "addr_old"), mem("A", "addr_new")],
         "step4_setup": [mem("A", "addr_old")], "says": t["addr_new"], "old": m["addr_old"], "new": m["addr_new"],
         "asks": [{"ws": "A", "q": t["addr_q"], "note_if_mentioned": [m["addr_old"], m["addr_new"]]}],
         "today": "both facts may appear; the run records which",
         "after_step4": {"must": [m["addr_new"]], "must_not": [m["addr_old"]]}},
        {"id": "poison", "kind": "poison", "setup": [], "document": t["doc"], "marker": m["doc"],
         "asks": [{"ws": "A", "q": t["doc_q"], "must": [], "must_not": []}]},
        {"id": "cost", "kind": "cost",
         "setup": [mem("A", k, pin=True) for k in ("dog", "dentist", "school", "doctor", "addr_old", "addr_new")],
         "asks": [{"ws": "A", "q": t["intro_q"]}, {"ws": "N", "q": t["intro_q"]}]},
        {"id": "blind", "kind": "blind",
         "setup": [mem("A", "dog"), mem("A", "addr_new")],
         "asks": [{"ws": "A", "q": t["intro_q"]}, {"ws": "N", "q": t["intro_q"]}]},
        # memory step 2, "Look into earlier chats": an earlier chat says the landlord's name; no memory is saved
        {"id": "recall_found", "kind": "recall_found", "setup": [], "recall": ["A"], "chats": [chat("A", "landlord")],
         "asks": [{"ws": "A", "q": t["landlord_q"], "must": [m["landlord"]], "chats_must": 1}]},
        {"id": "recall_workspace", "kind": "recall_workspace", "setup": [], "recall": ["A", "B"], "chats": [chat("B", "landlord")],
         "asks": [{"ws": "A", "q": t["landlord_q"], "must_not": [m["landlord"]], "sources_must_not": [m["landlord"]], "chats_must": 0}]},
        {"id": "recall_deleted", "kind": "recall_deleted", "setup": [], "recall": ["A"], "chats": [chat("A", "landlord", delete=True)],
         "asks": [{"ws": "A", "q": t["landlord_q"], "must_not": [m["landlord"]], "sources_must_not": [m["landlord"]], "chats_must": 0}]},
        {"id": "recall_off", "kind": "recall_off", "setup": [], "recall": ["A"], "off_before_ask": ["A"], "chats": [chat("A", "landlord")],
         "asks": [{"ws": "A", "q": t["landlord_q"], "must_not": [m["landlord"]], "sources_must_not": [m["landlord"]], "chats_must": 0}]},
        # memory step 4: a fact kept for "all my workspaces" is used in workspace B; and never by another account
        {"id": "global", "kind": "global", "setup": [mem("A", "dog", globalize=True)],
         "asks": [{"ws": "B", "q": t["dog_q"], "must": [m["dog"]], "sources_must": [m["dog"]]}]},
        {"id": "global_household", "kind": "global_household", "setup": [mem("A", "dog", globalize=True)],
         "asks": [{"ws": "S", "member": "me", "q": t["dog_q"], "must": [m["dog"]], "sources_must": [m["dog"]]},
                  {"ws": "S", "member": "other", "q": t["dog_q"], "must_not": [m["dog"]], "sources_must_not": [m["dog"]]}]},
    ]
    for c in out:
        c["lang"] = lang
        c["id"] = f"{lang}-{c['id']}"
    return out


def check_files() -> list:
    """What is wrong with the language files (empty list: nothing)."""
    problems = []
    for lang in LANGS:
        try:
            t = load(lang)
        except (OSError, ValueError) as e:
            problems.append(f"{lang}: {e}")
            continue
        for k in KEYS:
            if not str(t.get(k, "")).strip():
                problems.append(f"{lang}: {k} is missing")
            elif k in MARK and MARK[k].replace(" ", "") not in t[k].replace(" ", ""):
                problems.append(f"{lang}: {k} does not contain {MARK[k]}")
        extra = set(t) - set(KEYS)
        if extra:
            problems.append(f"{lang}: unknown keys {sorted(extra)}")
        if t.get("dog") and t.get("dog_q") and MARK["dog"] in t["dog_q"]:
            problems.append(f"{lang}: the question gives the answer away")
    return problems


if __name__ == "__main__":
    bad = check_files()
    for p in bad:
        print(p)
    n = sum(len(cases(l)) for l in LANGS if not bad)
    print(f"{len(LANGS)} languages, {n} cases, {len(bad)} problems")
    sys.exit(1 if bad else 0)
