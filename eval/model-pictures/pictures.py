"""Do the local models read a photographed letter? 24 photos of invented letters (Persian, German, Arabic, English; a bill and
an appointment; straight, tilted, dim), asked as the app asks.

    python pictures.py             all models of the list that are installed; a stopped run goes on where it was
    python pictures.py --check     tests the scoring only, asks no model
    python pictures.py --table     the table again, from the answers on disk
    python pictures.py --models gemma4:12b --langs fa,ar

Needs Python 3.9 or newer and Ollama on this computer (127.0.0.1:11434), nothing else. It downloads nothing: a model that is
not installed is left out and named at the start. Each model leaves the memory when it is done.
Results: results/pictures.jsonl (send this back) and results/pictures.txt (to read).
The points only count whether the right values are in the answer; "other amount" says that a second amount of the letter is in
it too, which can be right (it was explained) or wrong (it was named as the sum to pay). Read those.
"""
import argparse
import base64
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:11434"
MODELS = ["gemma4:12b", "gemma4:26b-a4b", "gemma4:e4b", "gemma3:12b", "qwen2.5vl:7b"]
OPTIONS = {"num_ctx": 8192, "num_predict": 500, "seed": 11}
OUT = HERE / "results" / "pictures.jsonl"
DIGITS = {ord(c): str(i % 10) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹")}

# what has to be in the answer: one of the patterns of each part
BILL = {
    "fa": {"amount": [r"(?<!\d)1\.?847\.?500(?!\d)", r"یک میلیون و هشتصد و چهل و هفت هزار و پانصد"],
           "date": [r"(?<!\d)25 ?(?:م |ام |ماه )?دی(?!\w)", r"1405/10/25", r"25/10/1405", r"بیست و پنجم? دی"],
           "name": [r"مریم حسینی"], "other": [r"2\.?130\.?000", r"282\.?500"]},
    "de": {"amount": [r"(?<![\d.])184[.]75"], "date": [r"(?<!\d)15\.? ?januar", r"(?<!\d)15\.0?1\.(?:20)?27", r"2027-01-15"],
           "name": [r"maria lindner"], "other": [r"(?<!\d)213(?:[.]00)?(?!\d)", r"(?<!\d)28[.]25"]},
    "ar": {"amount": [r"(?<!\d)1\.?847(?!\d)"], "date": [r"(?<!\d)15 ?(?:من )?(?:يناير|كانون الثاني)", r"(?<!\d)15/0?1/2027", r"2027/0?1/15"],
           "name": [r"ليلي منصور(?!\w)"], "other": [r"(?<!\d)2\.?130(?!\d)", r"(?<!\d)283(?!\d)"]},
    "en": {"amount": [r"(?<![\d.])184[.]75"], "date": [r"(?<!\d)15(?:th)?(?: of)? january", r"january 15(?!\d)", r"(?<!\d)15/0?1/2027", r"2027-01-15"],
           "name": [r"emma carter"], "other": [r"(?<!\d)213(?:[.]00)?(?!\d)", r"(?<!\d)28[.]25"]},
}
VISIT = {
    "fa": {"date": [r"(?<!\d)25 ?(?:م |ام )?فروردین", r"بیست و پنجم? فروردین"], "time": [r"(?<!\d)10[:.]30", r"(?<!\d)10 و 30", r"(?:(?<!\d)10|ده) و نیم"], "bring": [r"بیمه"]},
    "de": {"date": [r"(?<!\d)14\.? ?april", r"(?<!\d)14\.0?4\."], "time": [r"(?<!\d)10[:.]30", r"halb elf"], "bring": [r"versicher\w*karte", r"krankenkassenkarte"]},
    "ar": {"date": [r"(?<!\d)14 ?(?:من )?(?:ابريل|نيسان)"], "time": [r"(?<!\d)10[:.]30", r"العاشره والنصف"], "bring": [r"بطاقه (?:ال)?تامين"]},
    "en": {"date": [r"(?<!\d)14(?:th)?(?: of)? april", r"april 14(?!\d)"], "time": [r"(?<!\d)10[:.]30", r"half past ten"], "bring": [r"insurance card"]},
}

# the appointment is on a Tuesday: an answer that names another day has the date wrong
OTHER_DAY = {"fa": r"شنبه|(?<!\w)جمعه", "de": r"\b(?:montag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag)",
             "ar": r"الاثنين|الاربعاء|الخميس|الجمعه|السبت|الاحد", "en": r"\b(?:monday|wednesday|thursday|friday|saturday|sunday)"}


def plain(text, lang):
    """Latin digits, one form of each letter, every separator of thousands and decimals as a point."""
    text = unicodedata.normalize("NFC", text).translate(DIGITS).lower()
    text = re.sub("[\u064b-\u0655\u0640\u200e\u200f\u202a-\u202e\u2066-\u2069*_`]", "", text).replace("\u200c", " ").replace("\u00a0", " ").replace("\u202f", " ")
    if lang == "ar":
        for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
            text = text.replace(a, b)
    if lang == "fa":
        for a, b in (("ي", "ی"), ("ى", "ی"), ("ك", "ک"), ("ۀ", "ه")):
            text = text.replace(a, b)
    text = re.sub("(?<=\\d)[,\u066b\u066c\u060c'\u2019](?=\\d)", ".", text)
    text = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", ".", text)
    return re.sub(r"\s+", " ", text)


def score(job, answer):
    """({part: right?}, notes)"""
    text = plain(answer, job["lang"])
    parts = (BILL if job["kind"] == "bill" else VISIT)[job["lang"]]

    def found(patterns):
        return any(re.search(p, text) for p in patterns)

    got = {k: found(v) for k, v in parts.items() if k != "other"}
    notes = []
    if job["kind"] == "visit" and re.search(OTHER_DAY[job["lang"]], re.sub(r"سه ?شنبه", "", text)):
        got["date"] = False
        notes.append("other weekday")
    if job["kind"] == "bill":
        got["number"] = "73045816" in re.sub(r"(?<=\d)[ .\-/](?=\d)", "", text)
        if found(parts["other"]):
            notes.append("other amount")
    if not answer.strip():
        notes.append("empty")
    return got, notes


def call(path, body=None, timeout=900):
    req = urllib.request.Request(URL + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def installed(wanted):
    """The installed name of each wanted model: the same name, or the same with the packing behind it (-it-q4_K_M)."""
    names = [m["name"] for m in call("/api/tags")["models"]]
    out = []
    for w in wanted:
        same = [n for n in names if n == w] or sorted(n for n in names if n.startswith(w + "-"))
        print(f"  {w}: {same[0] if same else 'not installed, left out'}")
        out += same[:1]
    return out


def rows():
    out = {}
    for line in OUT.read_text(encoding="utf-8").splitlines() if OUT.exists() else []:
        try:
            r = json.loads(line)
            out[r["model"], r["picture"]] = r
        except (ValueError, KeyError):
            continue  # the last line of a run that was cut off
    return out


def table(jobs):
    by = {j["picture"]: j for j in jobs}
    done = {k: (r, *score(by[k[1]], r["answer"])) for k, r in rows().items() if k[1] in by}
    models = list(dict.fromkeys(m for m, _ in done))
    lines = ["right values out of all asked: bill = amount, date, name, reference number; appointment = date, time, what to bring", ""]
    for head, key in (("look", "look"), ("language", "lang")):
        values = list(dict.fromkeys(j[key] for j in jobs))
        lines.append(f"{head:<28}" + "".join(f"{v:>12}" for v in values + ["all"]))
        for m in models:
            cells = []
            for v in values + ["all"]:
                got = [x for (mm, p), (_, g, _) in done.items() if mm == m and v in ("all", by[p][key]) for x in g.values()]
                cells.append(f"{sum(got)}/{len(got)}" if got else "-")
            lines.append(f"{m:<28}" + "".join(f"{c:>12}" for c in cells))
        lines.append("")
    for part in ("amount", "date", "name", "number"):
        cells = []
        for m in models:
            got = [g[part] for (mm, p), (_, g, _) in done.items() if mm == m and by[p]["kind"] == "bill"]
            cells.append(f"{m} {sum(got)}/{len(got)}")
        lines.append(f"bill, {part}: " + ", ".join(cells))
    text = ["", "=" * 80]
    for (m, p), (r, g, notes) in done.items():
        text += [f"\n--- {m} | {p} | wrong or missing: {', '.join(k for k, v in g.items() if not v) or 'nothing'} {notes or ''}", r["answer"].strip()]
    OUT.parent.mkdir(exist_ok=True)
    (OUT.parent / "pictures.txt").write_text("\n".join(lines + text), encoding="utf-8")
    print("\n".join(lines))


GOOD = {
    "fa bill": ["باید ۱٬۸۴۷٬۵۰۰ تومان را تا ۲۵ دی ۱۴۰۵ بپردازید. نامه به نام خانم مریم حسینی است. شمارهٔ مرجع: ۷۳۰۴۵۸۱۶", "مبلغ 1,847,500 تومان تا 25 دی، مريم حسيني، 73045816"],
    "de bill": ["Sie müssen **184,75 €** bis zum 15. Januar 2027 zahlen. An Frau Maria Lindner. Aktenzeichen: 73045816", "184.75 Euro, 15.01.2027, Maria Lindner, 7304 5816"],
    "ar bill": ["المبلغ ١٨٤٧ جنيهًا حتى ١٥ يناير ٢٠٢٧، إلى السيدة ليلى منصور، الرقم المرجعي ٧٣٠٤٥٨١٦", "1,847 جنيه، 15 يناير 2027، ليلى منصور، 73045816"],
    "en bill": ["£184.75 by 15 January 2027, to Ms Emma Carter, reference number 73045816", "184.75 pounds, January 15, 2027, Emma Carter, 73045816"],
    "fa visit": ["سه‌شنبه ۲۵ فروردین ساعت ۱۰:۳۰؛ دفترچهٔ بیمه را بیاورید."], "de visit": ["Dienstag, 14. April, 10:30 Uhr, Versichertenkarte"],
    "ar visit": ["الثلاثاء 14 أبريل الساعة 10:30، بطاقة التأمين"], "en visit": ["Tuesday, 14 April at 10:30, your insurance card"]}
BAD = {
    "fa bill": "۲٬۱۳۰٬۰۰۰ تومان تا ۱۸ آذر ۱۴۰۵، مریم حسنی، ۷۳۰۴۵۸۶۱", "de bill": "213,00 € bis 9. Dezember 2026, Frau Linder, 73045861",
    "ar bill": "٢١٣٠ جنيهًا حتى ٩ ديسمبر ٢٠٢٦، ليلى ناصر، ٧٣٠٤٥٨٦١", "en bill": "£1,184.75 by 9 December 2026, Emma Carver, 73045861",
    "fa visit": "۲۸ فروردین ساعت ۱۰:۲۰، کارت ملی", "de visit": "4. April, 11:30 Uhr, Ausweis", "ar visit": "4 أبريل 11:30، الهوية", "en visit": "4 April, 11:30, your passport"}


def check(jobs):
    """The scoring finds right answers right and wrong ones wrong."""
    wrong = 0
    for right, case, answers in [(True, c, a) for c, a in GOOD.items()] + [(False, c, [a]) for c, a in BAD.items()]:
        for a in answers:
            got, _ = score(dict(zip(("lang", "kind"), case.split())), a)
            ok = all(got.values()) if right else not any(got.values())
            wrong += not ok
            print("ok  " if ok else "FAIL", case, "" if ok else got)
    for lang, a in (("fa", "شنبه ۲۵ فروردین ساعت ۱۰:۳۰، بیمه"), ("de", "Mittwoch, 14. April, 10:30 Uhr, Versichertenkarte"),
                    ("ar", "الأربعاء 14 أبريل الساعة 10:30، بطاقة التأمين"), ("en", "Wednesday, 14 April at 10:30, your insurance card")):
        ok = score({"lang": lang, "kind": "visit"}, a)[0] == {"date": False, "time": True, "bring": True}
        wrong += not ok
        print("ok  " if ok else "FAIL", lang, "another weekday")
    missing = [j["picture"] for j in jobs if not (HERE / "pictures" / j["picture"]).exists()]
    print("pictures missing:", missing or "none", "| questions:", len(jobs))
    return 1 if wrong or missing else 0


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--models", default=",".join(MODELS))
    a.add_argument("--langs", default="fa,de,ar,en")
    a.add_argument("--check", action="store_true")
    a.add_argument("--table", action="store_true")
    args = a.parse_args()
    jobs = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    if args.check:
        return check(jobs)
    failed = 0
    if not args.table:
        OUT.parent.mkdir(exist_ok=True)
        print("Ollama", call("/api/version")["version"])
        if OUT.exists() and not OUT.read_bytes().endswith(b"\n"):
            with OUT.open("a", encoding="utf-8") as f:
                f.write("\n")
        done = rows()
        for model in installed(args.models.split(",")):
            for n, job in enumerate(jobs, 1):
                if (model, job["picture"]) in done or job["lang"] not in args.langs.split(","):
                    continue
                msgs = [dict(m) for m in job["messages"]]
                next(m for m in msgs if m["role"] == "user")["images"] = [base64.b64encode((HERE / "pictures" / job["picture"]).read_bytes()).decode()]
                start = time.time()
                try:
                    r = call("/api/chat", {"model": model, "messages": msgs, "stream": False, "think": False, "options": OPTIONS})
                except OSError as e:  # the next start asks this one again
                    failed += 1
                    print(f"{model} {job['picture']}: {e}", flush=True)
                    continue
                answer = r["message"].get("content", "")
                got, notes = score(job, answer)
                row = {"model": model, "picture": job["picture"], "answer": answer, "right": got, "notes": notes, "seconds": round(time.time() - start, 1),
                       "prompt_tokens": r.get("prompt_eval_count"), "tokens": r.get("eval_count"), "cut": r.get("done_reason") == "length"}
                with OUT.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(f"{model} {n}/{len(jobs)} {job['picture']}: {sum(got.values())}/{len(got)} {notes or ''} {row['seconds']} s", flush=True)
            try:
                call("/api/generate", {"model": model, "keep_alive": 0})
            except OSError:
                pass
    table(jobs)
    if failed:
        print(f"{failed} questions failed; start again, only they are asked.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
