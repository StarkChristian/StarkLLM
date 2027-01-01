# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "torch>=2.4",
#   "transformers>=5.0",
#   "peft>=0.15",
#   "accelerate>=1.0",
#   "huggingface_hub>=0.34",
#   "sentencepiece",
#   "protobuf",
# ]
# ///
"""Ask the base model and the tuned one (base + adapter) the same questions, on one card, and keep every answer.
One file, nothing else of the repository needed, so it runs as a Hugging Face Job right after training (HF_JOBS.md).

    python eval_job.py --base qwen --adapter StarkLLM/starkllm-letters-qwen-lora --data-repo StarkLLM/starkllm-letters-pilot
    python eval_job.py --base qwen --adapter out/qwen/adapter --data data/eval.jsonl --tasks letter_tasks.json --app-prompt hf_upload/app_prompt.json

What is asked, with greedy decoding (the same answer every time):
  * eval.jsonl, the 400 held-out questions about invented letters (v2, --data-folder v2: and 150 letters to write,
    up to 700 tokens each), in the short format and, when the dataset holds app_prompt.json, also in the app's own format;
  * letter_tasks.json, a few fixed letter tasks in German, English, Persian, Arabic and Turkish.
Each of them once with the adapter switched off (the base model) and once with it on. The answers go to
eval/answers.jsonl in the adapter's private repository; report.py scores them on any computer, without a model, and
writes the side-by-side page for reading.
"""
import argparse
import json
import time
from pathlib import Path

BASES = {"qwen": "Qwen/Qwen3-4B-Instruct-2507", "gemma": "google/gemma-3-4b-it"}  # as in train_lora.py
FOLD = {"gemma"}  # chat formats that know no system turn after the first (train_lora.fold)


def fold(messages: list) -> list:
    """System messages after the first join the user message before them (the same as train_lora.fold)."""
    out = []
    for m in messages:
        if m["role"] == "system" and out and out[-1]["role"] == "user":
            out[-1] = {"role": "user", "content": out[-1]["content"] + "\n\n" + m["content"]}
        else:
            out.append(dict(m))
    return out


def compact(row: dict) -> list:
    """The short format of the training data: its own messages without the answer."""
    return [m for m in row["messages"] if m["role"] != "assistant"]


def in_app(row: dict, prompt: dict) -> list:
    """The app's own format (train_lora.app_messages without the answer)."""
    if row.get("kind") == "write":  # v2 (train_lora.app_messages)
        c = prompt.get(row["qlang"], {}).get("chat")
        if not c:
            return compact(row)
        ask = row["question"] + ("\n\n" + row["document"] if row["document"] else "")
        return [{"role": "system", "content": c["system"]}, {"role": "user", "content": ask + c["behind_question"]},
                {"role": "system", "content": c["last"]}]
    p = prompt[row["qlang"]]
    return [{"role": "system", "content": p["before"] + row["document"] + p["after"]},
            {"role": "user", "content": row["question"] + p["behind_question"]},
            {"role": "system", "content": p["last"]}]


def task_messages(task: dict, kit: dict) -> list:
    """A letter task: a letter to write from facts, or a question about a letter in the short format."""
    if task["kind"] == "write":
        return [{"role": "system", "content": kit["system_write"]}, {"role": "user", "content": task["request"]}]
    return [{"role": "system", "content": kit["system_ask"]},
            {"role": "user", "content": f"{task['request']}\n\n[Document: letter.txt]\n{task['document']}"}]


def questions(rows: list, prompt, kit: dict, limit=None) -> list:
    """Everything to ask: (set, id, mode, messages, longest answer in tokens)."""
    out = []
    for mode in ("compact", "app") if prompt else ("compact",):
        for row in rows[:limit]:
            out.append(("eval", row["id"], mode, compact(row) if mode == "compact" else in_app(row, prompt), 700 if row.get("kind") == "write" else 300))
    for task in kit["tasks"]:
        out.append(("tasks", task["id"], "compact", task_messages(task, kit), 700 if task["kind"] == "write" else 300))
    return out


def fetch(args) -> tuple:
    """(eval rows, the app's instructions or None, the letter tasks) from this computer or the private dataset."""
    data, prompt, tasks = args.data, args.app_prompt, args.tasks
    if args.data_repo:
        from huggingface_hub import hf_hub_download
        folder = args.data_folder.strip("/") + "/" if args.data_folder else ""
        get = lambda name: hf_hub_download(args.data_repo, folder + name, repo_type="dataset")  # noqa: E731
        data = data or get("eval.jsonl")
        tasks = tasks or hf_hub_download(args.data_repo, "letter_tasks.json", repo_type="dataset")  # one copy, at the top
        try:
            prompt = prompt or get("app_prompt.json")
        except Exception as e:  # not uploaded: the short format only
            print(f"no app_prompt.json in {args.data_repo} ({type(e).__name__}): the short format only")
    with open(data, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    assert rows and all(r["split"] == "eval" for r in rows), "only the held-out file is asked"
    read = lambda path: json.loads(Path(path).read_text(encoding="utf-8"))  # noqa: E731
    return rows, read(prompt) if prompt else None, read(tasks)


def answer_all(model, tokenizer, items: list, folded: bool, batch: int, who: str) -> list:
    """Greedy answers to every item, a batch at a time, the longest prompts first (fewer gaps)."""
    import torch
    texts = [tokenizer.apply_chat_template(fold(m) if folded else m, tokenize=False, add_generation_prompt=True) for _, _, _, m, _ in items]
    order = sorted(range(len(items)), key=lambda i: (items[i][4], -len(texts[i])))
    out, start = [None] * len(items), time.time()
    for n in range(0, len(order), batch):
        part = order[n:n + batch]
        enc = tokenizer([texts[i] for i in part], return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
        with torch.no_grad():
            made = model.generate(**enc, max_new_tokens=max(items[i][4] for i in part), do_sample=False, pad_token_id=tokenizer.pad_token_id)
        for i, ids in zip(part, made[:, enc["input_ids"].shape[1]:]):
            text = tokenizer.decode(ids, skip_special_tokens=True)
            out[i] = {"set": items[i][0], "id": items[i][1], "mode": items[i][2], "model": who,
                      "answer": text.split("</think>")[-1].strip(), "tokens": int((ids != tokenizer.pad_token_id).sum()),
                      "limit": items[i][4]}
            out[i]["cut"] = out[i]["tokens"] >= items[i][4]  # stopped at the limit, not at its end (report.py: a loop?)
        print(f"{who}: {min(n + batch, len(order))}/{len(order)} answered, {time.time() - start:.0f} s")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--base", default="qwen", help="qwen or gemma (the base the adapter was trained on)")
    p.add_argument("--model-id", help="another model of the same family (a trial run with a tiny stand-in)")
    p.add_argument("--adapter", required=True, help="the adapter: its private repository on Hugging Face or a folder")
    p.add_argument("--data-repo", help="the private dataset with eval.jsonl, letter_tasks.json and app_prompt.json")
    p.add_argument("--data-folder", default="", help="the folder of the dataset with eval.jsonl and app_prompt.json, e.g. v2")
    p.add_argument("--data", help="eval.jsonl on this computer")
    p.add_argument("--tasks", help="letter_tasks.json on this computer")
    p.add_argument("--app-prompt", help="app_prompt.json on this computer")
    p.add_argument("--limit", type=int, help="only the first N held-out questions (a trial run)")
    p.add_argument("--batch", type=int, default=24)
    p.add_argument("--out", default="out/eval")
    p.add_argument("--push-to", help="the private repository for eval/answers.jsonl (default: the adapter's, when it is one)")
    args = p.parse_args()
    if not args.data_repo and not (args.data and args.tasks):
        p.error("--data-repo, or --data and --tasks, is needed")

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    rows, prompt, kit = fetch(args)
    items = questions(rows, prompt, kit, args.limit)
    model_id = args.model_id or BASES.get(args.base, args.base)
    gpu = torch.cuda.is_available()
    load = {"dtype": torch.bfloat16 if gpu else torch.float32, **({"device_map": "auto"} if gpu else {}),
            **({"attn_implementation": "eager"} if args.base == "gemma" else {})}
    tokenizer = AutoTokenizer.from_pretrained(model_id, padding_side="left")
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    model = PeftModel.from_pretrained(AutoModelForCausalLM.from_pretrained(model_id, **load), args.adapter).eval()
    start = time.time()
    with model.disable_adapter():
        answers = answer_all(model, tokenizer, items, args.base in FOLD, args.batch, "base")
    answers += answer_all(model, tokenizer, items, args.base in FOLD, args.batch, "tuned")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "answers.jsonl").write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in answers), encoding="utf-8")
    run = {"base": model_id, "adapter": args.adapter, "questions": len(items), "app_format": bool(prompt),
           "minutes": round((time.time() - start) / 60, 1), "settings": {k: v for k, v in vars(args).items()}}
    (out / "eval_run.json").write_text(json.dumps(run, indent=1), encoding="utf-8")
    print(f"{len(answers)} answers in {run['minutes']} minutes: {out / 'answers.jsonl'}")
    target = args.push_to or (args.adapter if not Path(args.adapter).exists() else None)
    if target:
        from huggingface_hub import HfApi
        api = HfApi()
        api.create_repo(target, private=True, exist_ok=True)
        api.upload_folder(repo_id=target, folder_path=str(out), path_in_repo="eval", commit_message="Answers of the base and the tuned model")
        print(f"pushed to the private repository {target}, folder eval/")


if __name__ == "__main__":
    main()
