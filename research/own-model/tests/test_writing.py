"""The second data set (v2): letters to write next to v1's questions, nothing of the letter tasks or of the held-out set
in training, the loop measure, and both prompt formats. No model and no network.

    python research/own-model/tests/test_writing.py        (or: python -m pytest research/own-model/tests -q)
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import eval_job  # noqa: E402
import eval_model  # noqa: E402
import generate  # noqa: E402
import prepare_hf  # noqa: E402
import report  # noqa: E402
import train_lora  # noqa: E402
import writing  # noqa: E402

V2 = common.DATA / "v2"
TRAIN = common.read_rows(V2 / "train.jsonl")
EVAL = common.read_rows(V2 / "eval.jsonl")
WTRAIN = [r for r in TRAIN if r["kind"] == "write"]
WEVAL = [r for r in EVAL if r["kind"] == "write"]
KIT = writing.task_kit()


def test_every_language_file_is_sound():
    assert set(writing.LANGS) == set(common.LANGS) | {"pt"}
    for lang in writing.LANGS:
        assert writing.problems(lang) == [], lang


def test_the_v2_files_are_what_the_generator_writes():
    assert generate.dump(generate.rows_v2("eval")) == (V2 / "eval.jsonl").read_text(encoding="utf-8")
    stats = json.loads((V2 / "stats.json").read_text(encoding="utf-8"))
    assert stats == generate.stats_v2({"train": TRAIN, "eval": EVAL})


def test_about_half_of_training_is_writing_and_the_held_out_set_has_letters_too():
    share = len(WTRAIN) / len(TRAIN)
    assert 0.4 <= share <= 0.6, share
    for rows, each in ((WTRAIN, 100), (WEVAL, 10)):
        for lang in writing.LANGS:
            n = sum(r["lang"] == lang for r in rows)
            assert n == each * writing.WEIGHT.get(lang, 1), (lang, n)
        assert {r["scenario"] for r in rows} == set(writing.TYPES)
    assert sum(r["kind"] != "write" for r in EVAL) == 400  # v1's held-out questions, all of them: the gate compares
    assert all(r["split"] == "train" for r in TRAIN) and all(r["split"] == "eval" for r in EVAL)
    assert len({r["id"] for r in TRAIN + EVAL}) == len(TRAIN) + len(EVAL)


def _text(row):
    return "\n".join((row["question"], row["document"], row["answer"]))


def test_no_training_row_holds_anything_of_the_letter_tasks():
    forbidden = writing.banned()
    assert "Jana Felsner" in forbidden["strings"] and "448127" in forbidden["numbers"] and "2027" not in forbidden["numbers"]
    for row in TRAIN:
        assert not writing.clashes(_text(row), forbidden), (row["id"], writing.clashes(_text(row), forbidden))
    for task in KIT["tasks"]:  # nor is any task's request or ideal letter a training row
        assert not any(task["request"] in r["question"] or task.get("good", "\0") in r["answer"] for r in TRAIN)


def test_no_training_letter_holds_anything_of_the_held_out_set():
    def values(rows, keys=("name", "org", "street", "city", "contact", "ref", "amount", "part")):
        return {(r["lang"], k, r["truth"][k]) for r in rows for k in keys if r["truth"].get(k)}
    assert not values(WTRAIN) & values(WEVAL)
    assert not {(r["lang"], k, v) for r in WTRAIN for k, v in r["truth"]["days"].items()} & \
        {(r["lang"], k, v) for r in WEVAL for k, v in r["truth"]["days"].items()}
    assert not {r["answer"] for r in WTRAIN} & {r["answer"] for r in WEVAL}
    assert not {r["question"] for r in WTRAIN} & {r["question"] for r in WEVAL}
    assert all(r["templates"]["letter"] < 2 for r in WTRAIN) and all(r["templates"]["letter"] == 2 for r in WEVAL)
    # the held-out questions of v1 (their people, places, streets and firms) are in no training letter either
    held = set()
    for lang in common.LANGS:
        w = common.words(lang)
        held |= set(w["places"]["eval"])
        held |= {re.sub(r"^\S*\d\S*,? |,? \S*\d\S*$", "", v) for v in w["streets"]["eval"]}  # without the house number
        held |= {v for p in w["people"]["eval"] for v in (p, p.split(" ", 1)[-1])}  # with and without the title
    held |= {r["truth"]["sender"] for r in EVAL if r["kind"] != "write"}
    for row in WTRAIN:
        text = _text(row)
        assert not [h for h in held if len(h) >= 4 and h in text], row["id"]


def test_the_ideal_letters_pass_the_measure():
    for row in WEVAL + WTRAIN[::5]:
        s = eval_model.score(row, row["answer"])
        assert s["ok"] and not s["repeats"], (row["id"], s["why"])
        for fact in row["check"]["facts"]:
            assert fact in row["answer"], (row["id"], fact)  # exactly as given
        assert ("[" in row["answer"]) == (not row["truth"]["name_given"]) or row["lang"] in ("ja", "zh")
        low, high = row["range"]
        assert low <= row["words"] <= high, (row["id"], row["words"])
    gaps = [r for r in WTRAIN if not r["truth"]["name_given"]]
    assert gaps and all(writing.texts(r["lang"])["missing_name"] in r["answer"] for r in gaps)


def test_a_letter_with_a_wrong_or_invented_fact_fails():
    row = next(r for r in WEVAL if r["lang"] == "de" and r["truth"].get("amount") and r["scenario"] == "complaint_refund")
    assert not eval_model.score(row, row["answer"].replace(row["truth"]["ref"], "123456"))["ok"]
    assert not eval_model.score(row, row["answer"] + "\nIBAN: DE00 1234 5678")["ok"]  # a number the user never gave
    first = row["answer"].split("\n\n")[-2]
    assert not eval_model.score(row, row["answer"].replace(first, (first + " ") * 3))["ok"]


LOOPS = [
    "\u0627\u06cc\u0646 \u0645\u0637\u0644\u0628 \u0631\u0627 \u0627\u0632 \u0637\u0631\u06cc\u0642 \u06cc\u06a9 \u0646\u0627\u0645\u0647 "
    "\u0627\u0631\u0633\u0627\u0644 \u06a9\u0646\u06cc\u062f:\n" * 4,  # the v1 Persian loop
    "Sayın Yetkili, üyeliğimi iptal etmek istiyorum. Bunu zaten zaten zaten",  # the v1 Turkish loop
    "Dear Sir or Madam, please refund the money. Please refund the money now. I said please refund the money again.",
    "我要求退款。" + "请尽快处理我的退款申请谢谢" * 3,
]


def test_the_loop_measure():
    for text in LOOPS:
        assert eval_model.loops(text), text[:30]
    letter = "Dear Ms Lane,\n\nthe window is broken. Could you repair it soon? I can be at home on any weekday.\n\nKind regards,\nAnn"
    assert not eval_model.loops(letter) and not eval_model.loops("")
    tail = letter + " The window is broken and I can be at home"
    assert eval_model.loops(tail, cut=True) and not eval_model.loops(tail, cut=False)
    assert not eval_model.loops(letter, cut=True)
    for task in KIT["tasks"]:
        assert not eval_model.loops(task["good"]), task["id"]
    v1 = common.read_rows(common.DATA / "eval.jsonl")
    assert not [r["id"] for r in v1 if eval_model.loops(r["answer"])]


def test_a_loop_fails_a_task_and_a_letter_but_is_only_shown_for_a_question():
    task = next(t for t in KIT["tasks"] if t["id"] == "fa-write-cancel")
    good = report.score_task(task, task["good"])
    assert good["ok"] and good["repeats"] is False
    bad = report.score_task(task, task["good"] + "\n" + LOOPS[0])
    assert not bad["ok"] and bad["repeats"] and "repeats" in bad["why"]
    row = next(r for r in EVAL if r["kind"] != "write")
    s = report.score_eval(row, row["answer"] + " " + row["answer"] + " " + row["answer"])
    assert s["repeats"] and not s["format"]
    assert eval_model.score(row, row["answer"])["repeats"] is False
    assert "repeats" in report.CHECKS and "repeats" in eval_model.KEYS


def test_the_report_shows_the_letters_to_write_and_the_repeats_column():
    rows = {r["id"]: r for r in EVAL}
    tasks = {t["id"]: t for t in KIT["tasks"]}
    picked = [r for r in EVAL if r["kind"] == "write"][:6] + [r for r in EVAL if r["kind"] != "write"][:6]
    answers = []
    for who in ("base", "tuned"):
        for r in picked:
            text = r["answer"] if who == "tuned" else r["answer"] + "\n" + LOOPS[0]
            answers.append({"set": "eval", "id": r["id"], "mode": "compact", "model": who, "answer": text, "cut": False})
    groups = report.scored(answers, rows, tasks)
    assert report.shares(groups[("eval-write", "compact", "tuned")])["ok"] == 100.0
    assert report.shares(groups[("eval-write", "compact", "base")])["repeats"] == 100.0
    table = report.text_table(groups)
    assert "eval-write/compact" in table and "repeats" in table.splitlines()[0]
    html = report.page(groups, rows, tasks, {}, "t")
    assert "<th>repeats</th>" in html and "class='up'" in html  # fewer loops in the tuned model is shown as better


def test_both_prompt_formats_of_a_letter_to_write():
    prompt = json.loads(json.dumps(prepare_hf.app_prompt()))
    for row in WEVAL[::7] + WTRAIN[::97]:
        assert row["messages"] == common.compact_messages(row)
        assert row["messages"][0]["content"] == KIT["system_write"]  # the instructions the letter tasks are asked with
        assert train_lora.app_messages(row, prompt) == common.app_messages(row)
        assert eval_job.in_app(row, prompt) == common.app_messages(row, answer=False)
        assert eval_job.compact(row) == common.compact_messages(row, answer=False)
        app = train_lora.app_messages(row, prompt)
        if row["lang"] == "pt":  # no app prompt in eval/model-languages: the short format
            assert app == row["messages"]
            continue
        assert [m["role"] for m in app] == ["system", "user", "system", "assistant"] and app[-1]["content"] == row["answer"]
        assert app[1]["content"].startswith(row["question"]) and (row["document"] in app[1]["content"])
    doc = next(r for r in WEVAL if r["document"] and r["lang"] == "fa")
    assert "[Document: letter.txt]\n" + doc["document"] in doc["messages"][1]["content"]
    asked = eval_job.questions(EVAL, prompt, KIT)
    assert {i[4] for i in asked if i[1] in {r["id"] for r in WEVAL}} == {700}


def test_training_defaults_of_v2():
    source = (HERE / "train_lora.py").read_text(encoding="utf-8")
    assert re.search(r'"--epochs", type=float, default=1\.0', source)
    assert re.search(r'"--watch", choices=\("heldout", "train"\), default="heldout"', source)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
