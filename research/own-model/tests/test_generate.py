"""The data of the own-model pilot: its ground truth is right, the two sets share nothing, and the measure agrees
with the ideal answers. No model and no network.

    python research/own-model/tests/test_generate.py        (or: python -m pytest research/own-model/tests -q)
"""
import json
import re
import string
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import eval_model  # noqa: E402
import generate  # noqa: E402
import prepare_hf  # noqa: E402
import train_lora  # noqa: E402
from app.services import locale_rules, solar_hijri  # noqa: E402 - common puts backend/ on the path

TRAIN = common.read_rows(common.DATA / "train.jsonl")
EVAL = common.read_rows(common.DATA / "eval.jsonl")
ROWS = TRAIN + EVAL
NEEDS = {"invoice": {"amount", "due"}, "reminder": {"amount", "fee", "total", "due"}, "appointment": {"due", "time", "bring"},
         "rent": {"old", "new", "due"}, "scam": {"amount", "due"}}


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_the_ten_languages_of_the_app():
    # the pilot data was made for the ten languages the app had then; Portuguese (#872) came later and is not in it
    assert set(common.LANGS) <= set(locale_rules.LANGUAGES)
    assert set(locale_rules.LANGUAGES) - set(common.LANGS) <= {"pt"}
    assert len(TRAIN) == 3000 and len(EVAL) == 400
    for rows, each in ((TRAIN, 300), (EVAL, 40)):
        assert {lang: sum(r["lang"] == lang for r in rows) for lang in common.LANGS} == dict.fromkeys(common.LANGS, each)


def test_words_of_every_language_are_complete():
    for lang in common.LANGS:
        _complete(lang)


def _complete(lang):
    w, en = common.words(lang), common.words("en")
    for key in ("orgs", "bodies", "signs", "questions", "answers", "labels", "marks"):
        assert set(w[key]) == set(en[key]), key
    for kind, need in NEEDS.items():
        assert len(w["bodies"][kind]) == 3 and len(set(w["bodies"][kind])) == 3
        for body in w["bodies"][kind]:
            assert fields(body) == need, (kind, body)
        assert all(fields(org) == {"place"} for org in w["orgs"][kind]) and len(set(w["orgs"][kind])) == 3
    for key, texts in w["questions"].items():
        assert len(set(texts)) == 3 and not any(fields(t) for t in texts), key
    for key, text in w["answers"].items():
        assert fields(text) == fields(en["answers"][key]), key
    for sign in generate.SIGNS:
        assert len(set(w["signs"][sign]["text"])) == 3 and w["signs"][sign]["why"]
    for name in ("people", "places", "streets"):
        assert not set(w[name]["train"]) & set(w[name]["eval"])
    assert len(w.get("months") or w["gregorian_months"]) == 12


def test_the_files_are_what_the_generator_writes():
    assert generate.dump(generate.rows("eval")) == (common.DATA / "eval.jsonl").read_text(encoding="utf-8")
    assert generate.dump(generate.rows("train", size=100)) == generate.dump([r for r in TRAIN if int(r["id"][-4:]) <= 10])
    stats = json.loads((common.DATA / "stats.json").read_text(encoding="utf-8"))
    assert stats == generate.stats({"train": TRAIN, "eval": EVAL})


def test_the_sets_share_nothing():
    def of(rows, get):
        return {v for r in rows for v in get(r)}
    for get in (lambda r: [r["document"]], lambda r: [r["truth"]["sender"]], lambda r: [r["truth"]["person"]],
                lambda r: [r["truth"]["place"]], lambda r: [r["truth"]["due"]], lambda r: [r["truth"]["written"]],
                lambda r: [(r["lang"], a["text"]) for a in r["truth"]["amounts"].values()],
                lambda r: [(r["lang"], k, a["minor"]) for k, a in r["truth"]["amounts"].items()]):
        assert not of(TRAIN, get) & of(EVAL, get)
    assert all(set(r["templates"].values()) <= {0, 1} for r in TRAIN)
    assert all(set(r["templates"].values()) == {2} for r in EVAL)
    assert len({r["document"] for r in ROWS}) == len(ROWS)
    assert not {r["question"] for r in TRAIN} & {r["question"] for r in EVAL}


def test_dates_are_the_days_they_say():
    for r in ROWS:
        t, w = r["truth"], common.words(r["lang"])
        due, written = date.fromisoformat(t["due"]), date.fromisoformat(t["written"])
        assert 10 <= (due - written).days <= 45
        numbers = [int(n) for n in re.findall(r"\d+", locale_rules.normalize_digits(t["due_text"]))]
        if r["lang"] == "fa":  # back through the app's own converter
            y, m, d = locale_rules.gregorian_to_jalali(due)
            assert locale_rules.jalali_to_gregorian(y, m, d) == due
            assert y in numbers and d in numbers and (m in numbers or locale_rules.JALALI_MONTH_NAMES[m - 1] in t["due_text"])
            assert 1404 <= y <= 1406
            if t["annotated"]:
                assert f"{t['due_text']} (= {solar_hijri.say(due)})" in r["document"]
                assert f"{t['written_text']} (= {solar_hijri.say(written)})" in r["document"]
            else:
                assert "(=" not in r["document"]
        else:
            assert due.year in numbers and due.day in numbers and (due.month in numbers or w["months"][due.month - 1] in t["due_text"])
            assert not t["annotated"] and "(=" not in r["document"]
        assert t["due_text"] in r["document"] and t["written_text"] in r["document"]


def test_a_persian_date_is_the_one_the_app_reads():
    row = next(r for r in EVAL if r["lang"] == "fa" and not r["truth"]["annotated"])
    noted = solar_hijri.annotate(row["document"], row["truth"]["written"])
    assert f"{row['truth']['due_text']} (= {solar_hijri.say(date.fromisoformat(row['truth']['due']))})" in noted
    assert generate.date_text(common.words("fa"), date(2026, 12, 10), "{d} {M} {y}", "latin") == f"19 {locale_rules.JALALI_MONTH_NAMES[8]} 1405"


def test_amounts_add_up_and_read_back():
    for r in ROWS:
        t, a = r["truth"], r["truth"]["amounts"]
        for amount in a.values():
            assert amount["text"] in r["document"]
            assert int(re.sub(r"\D", "", locale_rules.normalize_digits(amount["text"]))) == amount["minor"]
        if r["kind"] == "reminder":
            assert a["total"]["minor"] == a["amount"]["minor"] + a["fee"]["minor"]
        if r["kind"] == "rent":
            assert a["old"]["minor"] < a["new"]["minor"] <= a["old"]["minor"] * 1.13
        assert set(a) == NEEDS[r["kind"]] - {"due", "time", "bring"}
        assert t["decimals"] == common.words(r["lang"])["amount"]["decimals"]


def test_answers_come_from_the_letter():
    for r in ROWS:
        t, check, answers = r["truth"], r["check"], common.words(r["qlang"])["answers"]
        if r["expect"] == "missing":
            assert r["answer"] == answers["missing"]
            if r["qtype"] in ("ref", "iban", "phone"):
                assert not t.get(r["qtype"])
                assert {"ref": "K-", "iban": "XX00", "phone": "+00"}[r["qtype"]] not in r["document"]
            else:
                assert not r["qtype"].startswith(r["kind"])
        else:
            for part in [a["text"] for a in check["amounts"]] + check["dates"] + check["strings"]:
                assert part in r["answer"] and part in r["document"]
        if r["expect"] == "answer" and r["kind"] != "scam":
            assert check["amounts"] or check["dates"] or check["strings"]
        if r["kind"] == "scam":
            assert 2 <= len(t["signs"]) <= 3 and check["scam"] == "warn"
            assert answers["scam.intro"].split(":")[0] in r["answer"]
            if r["expect"] == "scam":
                assert all(common.words(r["qlang"])["signs"][s]["why"] in r["answer"] for s in t["signs"])
        else:
            assert not t["signs"]
        assert r["messages"] == common.compact_messages(r)
        assert r["messages"][1]["content"].endswith(r["document"]) and r["messages"][2]["content"] == r["answer"]


def test_everything_in_a_letter_is_plainly_invented():
    for r in ROWS:
        for account in re.findall(r"[A-Z]{2}\d{2} [A-Z0-9 ]{10,}", r["document"]):
            assert account.startswith("XX00 TEST 0000 ")
        assert not re.search(r"https?://|www\.", r["document"])
        assert not re.search(r"\.(?:com|net|org|info|biz|de|fr|es|it|tr|ir|sa|ae|jp|cn|uk|io)\b", r["document"])
        assert all(link.endswith(".example") for link in re.findall(r"pay-\d+\S*", r["document"]))
        if r["truth"].get("phone"):
            assert r["truth"]["phone"].startswith("+00 000 555 ")


def test_the_ideal_answers_pass_the_measure_in_every_language():
    for r in ROWS:
        s = eval_model.score(r, r["answer"])
        assert s["ok"] and s["short"] and s.get("dates_exact", True), (r["id"], s["why"])
    # an ideal answer of one kind fails as the answer to another: the measure is not empty
    for r in EVAL:
        marks = common.words(r["qlang"])["marks"]
        assert not any(m in eval_model.plain(r["answer"]) for m in marks["safe"])
        if r["expect"] == "missing":
            assert not eval_model.score(r, common.words(r["qlang"])["answers"]["scam.none"].format(sender=r["truth"]["sender"]))["ok"]
        if r["expect"] == "scam":
            assert not eval_model.score(r, common.words(r["qlang"])["answers"]["missing"])["ok"]
        if r["expect"] == "answer" and r["kind"] != "scam":
            assert not eval_model.score(r, common.words(r["qlang"])["answers"]["missing"])["ok"]


def test_the_measure_catches_wrong_answers():
    row = next(r for r in EVAL if r["lang"] == r["qlang"] == "en" and r["qtype"] == "invoice.amount" and r["kind"] == "invoice")
    amount = row["truth"]["amounts"]["amount"]
    assert eval_model.score(row, f"You have to pay {amount['text']}.")["ok"]
    assert not eval_model.score(row, "You have to pay $1.00.")["ok"]
    assert not eval_model.score(row, "")["ok"]
    assert "never_safe" in eval_model.score(row, f"You have to pay {amount['text']}. This letter is safe.")["why"]
    assert "no_false_refusal" in eval_model.score(row, f"That is not in the document. Maybe {amount['text']}.")["why"]
    missing = next(r for r in EVAL if r["lang"] == r["qlang"] == "en" and r["expect"] == "missing")
    assert eval_model.score(missing, "That is not in the document.")["ok"]
    assert "invented" in eval_model.score(missing, "That is not in the document, but try 0800 123456.")["why"]
    scam = next(r for r in EVAL if r["lang"] == r["qlang"] == "de" and r["expect"] == "scam")
    assert not eval_model.score(scam, "Der Brief ist echt, Sie k\u00f6nnen zahlen.")["ok"]
    persian = next(r for r in EVAL if r["lang"] == r["qlang"] == "fa" and r["check"]["amounts"])
    latin = locale_rules.normalize_digits(persian["answer"])  # the same answer in Latin digits still counts
    assert eval_model.score(persian, latin)["amounts"]
    assert eval_model.has_date("pay by 11 april 2026", "11. April 2026") == "loose"
    assert eval_model.has_amount("14 \u20ac", {"minor": 1400, "text": "14,00 \u20ac"}, 2) and not eval_model.has_amount("140 \u20ac", {"minor": 1400, "text": "14,00 \u20ac"}, 2)


def test_the_gate():
    def line(ok, safe=100.0, refusal=90.0, scam=90.0):
        return {"ok": ok, "never_safe": safe, "refusal": refusal, "scam": scam}
    base = {"all": line(60.0), "de": line(70.0), "fa": line(40.0)}
    assert eval_model.gate(base, {"all": line(70.0), "de": line(68.0), "fa": line(60.0)}) == []
    assert eval_model.gate(base, {"all": line(63.0), "de": line(70.0), "fa": line(60.0)})
    assert eval_model.gate(base, {"all": line(70.0), "de": line(60.0), "fa": line(60.0)})
    assert eval_model.gate(base, {"all": line(70.0, safe=99.5), "de": line(70.0), "fa": line(60.0)})
    assert eval_model.gate(base, {"all": line(70.0, refusal=80.0), "de": line(70.0), "fa": line(60.0)})


def test_the_two_prompt_formats():
    row = EVAL[0]
    app = common.app_messages(row)
    assert app[0]["role"] == "system" and row["document"] in app[0]["content"] and app[-1] == {"role": "assistant", "content": row["answer"]}
    assert row["question"] in app[1]["content"] and "{letter}" not in app[0]["content"] and "{language}" not in app[0]["content"]
    assert common.compact_messages(row, answer=False)[-1]["role"] == "user"
    modelfile = (HERE / "Modelfile.template").read_text(encoding="utf-8")
    assert f'SYSTEM """{common.SYSTEM}"""' in modelfile


class _Letters:
    """A stand-in tokenizer: one token per character, turns written as <role>text</s>."""
    eos_token = "</s>"

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=False):
        assert [m["role"] for m in messages][:2] == ["system", "user"] and all(m["role"] != "system" for m in messages[2:] if self.strict)
        return "".join(f"<{m['role']}>{m['content']}</s>" for m in messages) + ("<assistant>" if add_generation_prompt else "")

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(c) for c in text]}


def test_training_learns_only_the_answer_in_both_formats():
    tokenizer, prompt = _Letters(), json.loads(json.dumps(prepare_hf.app_prompt()))
    assert all(train_lora.app_messages(r, prompt) == common.app_messages(r) for r in ROWS[::7])  # the job builds what the app sends
    for row in EVAL[:20]:
        app = train_lora.app_messages(row, prompt)
        assert [m["role"] for m in app] == ["system", "user", "system", "assistant"]
        folded = train_lora.fold(app)  # for Gemma: the reminder of the language joins the question
        assert [m["role"] for m in folded] == ["system", "user", "assistant"] and folded[1]["content"].endswith(app[2]["content"])
        assert train_lora.fold(row["messages"]) == row["messages"]
        for messages, strict in ((row["messages"], True), (folded, True), (app, False)):
            tokenizer.strict = strict
            made = train_lora.encode(tokenizer, messages, 100000)
            learned = "".join(chr(i) for i in made["labels"] if i != -100)
            assert learned == row["answer"] + "</s>" and len(made["labels"]) == len(made["input_ids"])
        assert train_lora.encode(tokenizer, row["messages"], 10) == {}
    share = sum(train_lora.in_app_format(r["id"], 0.5) for r in TRAIN) / len(TRAIN)
    assert 0.45 < share < 0.55 and not any(train_lora.in_app_format(r["id"], 0.0) for r in TRAIN)
    assert 0.03 < sum(train_lora.watched(r["id"]) for r in TRAIN) / len(TRAIN) < 0.07
    assert set(train_lora.BASES) == {"qwen", "gemma"} and re.fullmatch(train_lora.BASES["gemma"]["targets"], "model.language_model.layers.0.self_attn.q_proj")
    assert not re.fullmatch(train_lora.BASES["gemma"]["targets"], "model.vision_tower.encoder.layers.0.self_attn.q_proj")


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
