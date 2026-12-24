"""StarkEval-1, public copy: the file readers of the kit's kitlib.py, nothing else (run_app.py needs only these).

The full kit (writer, validator, scorer, hidden split) stays on the test server; this folder holds only the public
documents and questions of de, fa and en, so the answer stages can be measured on CPU runners
(.github/workflows/eval-stages-cpu.yml). Same functions and the same results as the kit's kitlib.py."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(HERE)
PARTS = ("public",)


def build_dir(kit=None):
    return os.path.join(kit or KIT_ROOT, "build")


def docs_dir(kit, part, lang):
    return os.path.join(kit or KIT_ROOT, "docs", part, lang)


def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write_json(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def blueprints(kit, lang, parts=PARTS):
    out = {}
    for part in parts:
        d = os.path.join(build_dir(kit), part, lang, "blueprints")
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".json"):
                bp = load_json(os.path.join(d, fn))
                bp["_part"] = part
                out[bp["file"]] = bp
    return out


def questions(kit, lang, parts=PARTS, name="questions.json"):
    out, header = [], None
    for part in parts:
        p = os.path.join(build_dir(kit), part, lang, name)
        if os.path.exists(p):
            d = load_json(p)
            header = header or {k: v for k, v in d.items() if k != "questions"}
            for q in d["questions"]:
                q["_part"] = part
                out.append(q)
    return header, out


def doc_text(kit, part, lang, fn):
    p = os.path.join(docs_dir(kit, part, lang), fn)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return f.read()
