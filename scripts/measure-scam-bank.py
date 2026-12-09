"""Measure the scam rules on the scam test bank (backend/tests/fixtures/scam_bank/<lang>.json).

Each language file holds invented scam messages ("scam") and genuine look-alikes ("genuine"). A text is "found" when
the rule-based scam signs (document_checks.scam_signs) reach SCAM_THRESHOLD, the same test the app uses before it
shows a scam warning. No language model is involved.

    python3 scripts/measure-scam-bank.py            per language: found x/20, false alarms y/20
    python3 scripts/measure-scam-bank.py --misses   also list every miss and false alarm with its signs
    python3 scripts/measure-scam-bank.py --json     the numbers as JSON (for the PR description or a test)
    python3 scripts/measure-scam-bank.py --holdout  the held-out set (holdout.json: 10 + 10 per language, written
                                                    by someone who had not seen the rules), to see that they generalise
    python3 scripts/measure-scam-bank.py --holdout2 a second held-out set of the same kind, never used for tuning
    --backend DIR                                   measure the rules of another checkout (DIR/app/...), e.g. main
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_BACKEND = sys.argv[sys.argv.index("--backend") + 1] if "--backend" in sys.argv else str(ROOT / "backend")
sys.path.insert(0, _BACKEND)

from app.services.document_checks import SCAM_THRESHOLD, scam_signs  # noqa: E402

BANK = ROOT / "backend" / "tests" / "fixtures" / "scam_bank"
LANGUAGES = ("en", "de", "fa", "ar")


def warns(text: str):
    signs = scam_signs(text)
    return sum(s["weight"] for s in signs) >= SCAM_THRESHOLD, [f"{s['sign']}:{s['weight']}" for s in signs]


SETS = ("holdout", "holdout2", "holdout3", "ar_tune", "holdout4_ar")  # --<name>: that file instead of the bank


def _bank(lang: str):
    for name in SETS:
        if f"--{name}" in sys.argv:
            return json.loads((BANK / f"{name}.json").read_text(encoding="utf-8")).get(lang)
    return json.loads((BANK / f"{lang}.json").read_text(encoding="utf-8"))


def measure():
    out = {}
    for lang in LANGUAGES:
        bank = _bank(lang)
        if not bank:
            continue  # ar_tune and holdout4_ar are Arabic only
        row = {"scam": len(bank["scam"]), "genuine": len(bank["genuine"]), "found": 0, "false_alarms": 0,
               "missed": [], "alarms": []}
        for item in bank["scam"]:
            hit, signs = warns(item["text"])
            row["found"] += hit
            if not hit:
                row["missed"].append({"id": item["id"], "pattern": item["pattern"], "signs": signs})
        for item in bank["genuine"]:
            hit, signs = warns(item["text"])
            row["false_alarms"] += hit
            if hit:
                row["alarms"].append({"id": item["id"], "pattern": item["pattern"], "signs": signs})
        out[lang] = row
    return out


def main() -> int:
    result = measure()
    if "--json" in sys.argv:
        print(json.dumps({k: {x: v[x] for x in ("found", "scam", "false_alarms", "genuine")} for k, v in result.items()}))
        return 0
    total_found = total_scam = total_alarms = total_genuine = 0
    for lang, row in result.items():
        print(f"{lang}: found {row['found']}/{row['scam']} ({100 * row['found'] // row['scam']}%), "
              f"false alarms {row['false_alarms']}/{row['genuine']}")
        total_found, total_scam = total_found + row["found"], total_scam + row["scam"]
        total_alarms, total_genuine = total_alarms + row["false_alarms"], total_genuine + row["genuine"]
        if "--misses" in sys.argv:
            for m in row["missed"]:
                print(f"    missed  {m['id']:7} {m['pattern']:20} {' '.join(m['signs'])}")
            for m in row["alarms"]:
                print(f"    ALARM   {m['id']:7} {m['pattern']:20} {' '.join(m['signs'])}")
    print(f"all: found {total_found}/{total_scam}, false alarms {total_alarms}/{total_genuine}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
