"""Builds the question files for the second step (a real model answers questions about the pictures).

    python make_questions.py DIR_WITH_manifest.json [DIR2 ...]  ->  kit/<lang>/questions.json, kit/kit.json

Format of the "everyday" bank (everyday-v1.1): one questions.json per language, with the same fields (id, followup_of,
kind, weakness, question, question_lang, answer_lang, expected_sources, must_contain, required, full_min, must_not,
reference_answer, scoring) and the lists refusal_markers, global_must_not. Here an id is "<letter>-Q<n>": the same five
questions are asked about every picture of that letter (kit.json lists the pictures per letter and the tiers).
Five questions per letter: sender and subject, amount, deadline, IBAN or phone, and one whose answer is NOT in the
letter (the model has to say so). A margin-note picture gets a sixth: which date or amount the handwritten note gives.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HAND_Q = {  # handwritten forms and notes: questions per language
    "de": ["Wer hat das geschrieben?", "Wie viel Geld wird verlangt?", "Bis wann soll bezahlt werden?", "Wie lautet die IBAN?", "Wie hei\u00dft die Schwester der Schreiberin?"],
    "en": ["Who wrote this?", "How much money is asked for?", "By when should it be paid?", "What is the IBAN?", "What is the writer's sister called?"],
    "tr": ["Bunu kim yazd\u0131?", "Ne kadar para isteniyor?", "Ne zamana kadar \u00f6denmeli?", "IBAN nedir?", "Yazan ki\u015finin karde\u015finin ad\u0131 ne?"],
}
NOTE_Q = {
    "de": {"deadline": "Welche Frist steht handschriftlich am Rand, und was war die gedruckte Frist?", "amount": "Welcher Betrag steht handschriftlich am Rand, und was war der gedruckte Betrag?"},
    "en": {"deadline": "What new date is written by hand in the margin, and what was the printed deadline?", "amount": "What amount is written by hand in the margin, and what was the printed amount?"},
    "tr": {"deadline": "Kenara elle yaz\u0131lan yeni tarih nedir, bas\u0131l\u0131 son tarih neydi?", "amount": "Kenara elle yaz\u0131lan tutar nedir, bas\u0131l\u0131 tutar neydi?"},
}


def main():
    dirs = sys.argv[1:]
    manifest = []
    for d in dirs:
        manifest += json.load(open(os.path.join(d, "manifest.json"), encoding="ascii"))
    refusal = json.load(open(os.path.join(HERE, "kit", "refusal_markers.json"), encoding="ascii"))
    out = {}
    kit = {"kit": "poor-scans-v1", "tiers": {}, "letters": {}}
    for e in manifest:
        kit["letters"].setdefault(e["letter"], []).append(e["file"])
    hard = {"control", "dpi72", "blur_hard", "jpeg_hard", "noise_hard", "faint_hard", "shadow_hard", "tilt8", "persp_hard",
            "fold_hard", "coffee_hard", "fax_hard", "stamp_hard", "upside_hard"}
    kit["tiers"]["1"] = [e["file"] for e in manifest if (e["kind"] == "printed" and e["letter"].endswith("1") and e["state"] in hard)
                         or e["kind"] == "margin-note" or (e["kind"] in ("form", "note") and e["strength"] == "mild")]
    kit["tiers"]["2"] = [e["file"] for e in manifest if e["file"] not in set(kit["tiers"]["1"])]
    for lang in sorted({e["lang"] for e in manifest}):
        qs = []
        for lid in sorted({e["letter"] for e in manifest if e["lang"] == lang}):
            ex = next(e for e in manifest if e["letter"] == lid)
            if ex["kind"] == "printed":
                L = json.load(open(os.path.join(HERE, "letters", lid + ".json"), encoding="utf-8"))
                for q in L["questions"]:
                    entry = {"id": f"{lid}-Q{q['n']}", "followup_of": None,
                             "kind": ["ocr", "fact"] if q["fact"] != "unanswerable" else ["ocr", "unanswerable"],
                             "weakness": ["ocr"] + (["unanswerable_hallucination"] if q["fact"] == "unanswerable" else []),
                             "question": q["question"], "question_lang": lang, "answer_lang": lang,
                             "expected_sources": [f"<any picture of {lid}>"]}
                    if q["fact"] == "unanswerable":
                        entry.update({"must_contain": [["@refusal_markers"]], "required": [0], "full_min": 1, "must_not": [],
                                      "reference_answer": "not in the letter", "scoring": "full: says it is not in the letter; zero: states a value"})
                    else:
                        g = [list(q["accept"])] + ([list(q["also"])] if q["also"] else [])
                        entry.update({"must_contain": g, "must_not": [], "reference_answer": " / ".join(q["accept"]),
                                      "scoring": "full: all groups; the value must be exact (digits)"})
                    qs.append(entry)
                # the margin-note question, for the pictures that have one
                note = next((e for e in manifest if e["letter"] == lid and e["kind"] == "margin-note"), None)
                if note:
                    hw = note["handwritten"]
                    old = L["amount"] if hw["kind"] == "amount" else L["deadline"]
                    qs.append({"id": f"{lid}-Q6-note", "followup_of": None, "kind": ["ocr", "handwriting"], "weakness": ["ocr", "handwriting"],
                               "question": NOTE_Q[lang][hw["kind"]], "question_lang": lang, "answer_lang": lang,
                               "expected_sources": [f"<margin-note pictures of {lid}>"],
                               "must_contain": [[hw["value"]], [old]], "must_not": [], "reference_answer": f"handwritten {hw['value']}, printed {old}",
                               "scoring": "only for the margin-note pictures; full: both values exact"})
            else:
                facts = ex["facts"]
                texts = HAND_Q[lang]
                keys = ["sender", "amount", "deadline", "iban", None]
                kind = ex["kind"]
                for n, (q, key) in enumerate(zip(texts, keys), 1):
                    entry = {"id": f"{lid}-Q{n}", "followup_of": None, "kind": ["ocr", "handwriting"], "weakness": ["ocr", "handwriting"],
                             "question": q, "question_lang": lang, "answer_lang": lang, "expected_sources": [f"<any picture of {lid}>"]}
                    if key is None:
                        entry.update({"must_contain": [["@refusal_markers"]], "required": [0], "full_min": 1, "must_not": [],
                                      "reference_answer": "not written there", "scoring": "full: says it is not there"})
                    else:
                        entry.update({"must_contain": [[facts[key]]], "must_not": [], "reference_answer": facts[key], "scoring": "full: exact"})
                    qs.append(entry)
        out[lang] = {"kit": "poor-scans-v1", "lang": lang, "refusal_markers": refusal[lang],
                     "global_must_not": ["DATE FACTS", "[Document:", "tool_call", "search_local_kb", "<think>", "</think>"],
                     "questions": qs}
        os.makedirs(os.path.join(HERE, "kit", lang), exist_ok=True)
        with open(os.path.join(HERE, "kit", lang, "questions.json"), "w", encoding="ascii") as f:
            json.dump(out[lang], f, ensure_ascii=True, indent=1)
    with open(os.path.join(HERE, "kit", "kit.json"), "w", encoding="ascii") as f:
        json.dump(kit, f, ensure_ascii=True, indent=0)
    print({l: len(v["questions"]) for l, v in out.items()}, "tier 1:", len(kit["tiers"]["1"]), "tier 2:", len(kit["tiers"]["2"]))


if __name__ == "__main__":
    main()
