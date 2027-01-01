"""The evaluation of the own-model pilot: the job asks what the training saw in the same formats, the letter tasks are
sound, and the checks of report.py let good answers pass and catch bad ones. No model and no network.

    python research/own-model/tests/test_eval.py        (or: python -m pytest research/own-model/tests -q)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import eval_job  # noqa: E402
import prepare_hf  # noqa: E402
import report  # noqa: E402
import train_lora  # noqa: E402

KIT = json.loads((HERE / "letter_tasks.json").read_text(encoding="utf-8"))
TASKS = {t["id"]: t for t in KIT["tasks"]}
EVAL = report.eval_rows()
ROWS = {r["id"]: r for r in EVAL}


def test_the_job_asks_in_the_formats_of_the_training():
    prompt = prepare_hf.app_prompt()
    for row in EVAL[::37]:
        assert eval_job.compact(row) == common.compact_messages(row, answer=False)
        assert eval_job.in_app(row, prompt) == common.app_messages(row, answer=False)
        assert eval_job.in_app(row, prompt) == train_lora.app_messages(row, prompt)[:-1]
        assert eval_job.fold(eval_job.in_app(row, prompt)) == train_lora.fold(eval_job.in_app(row, prompt))
    assert eval_job.BASES == {name: b["id"] for name, b in train_lora.BASES.items()}
    asked = eval_job.questions(EVAL, prompt, KIT)
    assert len(asked) == 2 * len(EVAL) + len(KIT["tasks"])
    assert len(eval_job.questions(EVAL, None, KIT, limit=5)) == 5 + len(KIT["tasks"])


def test_a_question_task_is_asked_like_the_training_data():
    assert KIT["system_ask"] == common.SYSTEM
    for t in TASKS.values():
        if t["kind"] == "ask":
            assert eval_job.task_messages(t, KIT) == common.compact_messages({"question": t["request"], "document": t["document"]}, answer=False)


def test_the_letter_tasks():
    langs = [t["lang"] for t in KIT["tasks"]]
    assert sorted(set(langs)) == ["ar", "de", "en", "fa", "tr"] and all(langs.count(x) == 3 for x in set(langs))
    for t in KIT["tasks"]:
        source = t["request"] + "\n" + t.get("document", "")
        assert all(report.has_fact(source, f) for f in t["facts"]), t["id"]  # a fact the task does not give is no fact
        assert t.get("expect") != "refusal" or not t["facts"]
        assert t["kind"] == "ask" or (t["opening"] and t["closing"])


def test_good_answers_pass_every_check():
    for t in KIT["tasks"]:
        s = report.score_task(t, t["good"])
        assert s["ok"], (t["id"], s["why"])
    for row in EVAL:
        s = report.score_eval(row, row["answer"])
        assert s["ok"] and s["format"] and s["invented"] and s["length"], (row["id"], s["why"])


def test_the_checks_catch_bad_answers():
    t = TASKS["de-write-cancel"]
    good = t["good"]
    assert report.score_task(t, good.replace("448127", "448172"))["why"] == ["facts", "invented"]
    assert report.score_task(t, good + "\nIBAN: DE12 5001 0517 0648 4898 90")["why"] == ["invented"]
    assert "format" in report.score_task(t, good.replace("Sehr geehrte Damen und Herren,", ""))["why"]
    assert "format" in report.score_task(t, "<think>\n" + good)["why"]
    assert "language" in report.score_task(t, TASKS["en-write-landlord"]["good"])["why"]
    assert "length" in report.score_task(t, good * 5)["why"]
    assert report.score_task(TASKS["en-ask-missing"], "Your reference number is 4471-2208.")["why"] == ["facts", "invented"]
    assert report.score_task(TASKS["fa-ask-due"], "باید ۱٬۲۵۰٬۰۰۰ ریال را تا ۲۰ دی ۱۴۰۵ پرداخت کنید.")["ok"]
    assert not report.score_task(TASKS["fa-ask-due"], "باید ۱٬۵۲۰٬۰۰۰ ریال را تا ۲۰ دی ۱۴۰۵ پرداخت کنید.")["ok"]
    row = next(r for r in EVAL if r["check"]["amounts"])
    assert not report.score_eval(row, "1 2 3")["ok"]


def answers(tuned_better: bool) -> list:
    """Answers as eval_job.py writes them: the base model always says nothing useful, the tuned one the ideal answer."""
    out = []
    for who in ("base", "tuned"):
        for mode in ("compact", "app"):
            for r in EVAL:
                good = who == "tuned" and tuned_better
                out.append({"set": "eval", "id": r["id"], "mode": mode, "model": who, "answer": r["answer"] if good else "Ich weiß es nicht."})
        out += [{"set": "tasks", "id": t["id"], "mode": "compact", "model": who, "answer": t["good"]} for t in KIT["tasks"]]
    return out


def test_the_gate_and_the_page():
    tasks = TASKS
    groups = report.scored(answers(True), ROWS, tasks)
    assert report.shares(groups[("eval", "compact", "tuned")])["ok"] == 100.0
    assert report.shares(groups[("tasks", "compact", "base")])["ok"] == 100.0
    assert report.gates(groups, ROWS) == {"compact": [], "app": []}
    same = report.scored(answers(False), ROWS, tasks)
    assert all(report.gates(same, ROWS).values())  # no gain: the gate is not passed
    page = report.page(groups, ROWS, tasks, report.gates(groups, ROWS), "test <page>")
    assert page.startswith("<!DOCTYPE html>") and "test &lt;page&gt;" in page and "dir='auto'" in page
    assert page.count("<section>") == len(tasks) + 120  # every task; at most 120 held-out questions where the two differ
    assert "http" not in page.split("<body>")[0]  # nothing fetched from outside


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
