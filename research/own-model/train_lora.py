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
"""Train the pilot adapter (LoRA) for one of the two base models. One file, nothing else of the repository needed.

    # on Hugging Face Jobs (HF_JOBS.md has the exact commands), or anywhere with one 24 GB card or more:
    python train_lora.py --base qwen  --data-repo StarkLLM/starkllm-letters-pilot --push-to StarkLLM/starkllm-letters-qwen-lora
    python train_lora.py --base gemma --data-repo StarkLLM/starkllm-letters-pilot --push-to StarkLLM/starkllm-letters-gemma-lora
    # at home, from the folder prepare_hf.py writes:
    python train_lora.py --base qwen --data data/train.jsonl --app-prompt hf_upload/app_prompt.json --out out/qwen
    python train_lora.py --base qwen --out out/qwen --merge        # adapter + base model -> out/qwen/merged (export_gguf.md)

The data is train.jsonl as generate.py writes it: every row carries the exchange with the short instructions
("messages"). When the dataset also holds app_prompt.json (prepare_hf.py), half of the rows, chosen by the row's id,
are trained with the instructions the app really sends instead, so the model works inside the app and alone; without
that file only the short form is trained, and the log says so. Only the answer is learned:
the instructions, the letter and the question are masked out of the loss. The loss is watched
on held-out rows (eval.jsonl of the same folder, --watch heldout: never trained on, so the number means something);
with --watch train, or without that file, one training row in twenty is kept back instead. Since v2 the data may
sit in a folder of the dataset (--data-folder v2); its rows include letters to write (writing.py), which get the
app's chat prompt in the app's format. One epoch by default (v1: two epochs learned the rows by heart).

Repositories this script creates on Hugging Face are private. It needs a token in HF_TOKEN for the private dataset,
for the push, and for Gemma (whose terms must be accepted on its model page first).
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

LAYERS = "q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj"
BASES = {
    # Apache-2.0. ChatML; a system message may stand anywhere.
    "qwen": {"id": "Qwen/Qwen3-4B-Instruct-2507", "fold": False, "targets": LAYERS.split("|"), "load": {}},
    # Gemma Terms of Use: a model made from it ships only with those terms and a notice file (PLAN.md). Its chat
    # format knows no system turn after the first, so later ones join the question; it also has a picture part,
    # which is left untouched: only the layers of the language model are trained.
    "gemma": {"id": "google/gemma-3-4b-it", "fold": True, "targets": rf".*language_model.*\.(?:{LAYERS})",
              "load": {"attn_implementation": "eager"}},
}


def in_app_format(row_id: str, share: float) -> bool:
    return int(hashlib.sha256(row_id.encode()).hexdigest(), 16) % 1000 < share * 1000


def watched(row_id: str) -> bool:
    return int(hashlib.sha256(("watch-" + row_id).encode()).hexdigest(), 16) % 20 == 0


def fold(messages: list) -> list:
    """System messages after the first join the user message before them (for chat formats with strict turns)."""
    out = []
    for m in messages:
        if m["role"] == "system" and out and out[-1]["role"] == "user":
            out[-1] = {"role": "user", "content": out[-1]["content"] + "\n\n" + m["content"]}
        else:
            out.append(dict(m))
    return out


def encode(tokenizer, messages: list, max_tokens: int) -> dict:
    """Token ids of the whole exchange in the chat format of the base model; the labels hold only the answer."""
    prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
    full = tokenizer.apply_chat_template(messages, tokenize=False)
    if not full.startswith(prompt):  # a format that writes something between the turns we do not know: end plainly
        full = prompt + messages[-1]["content"] + (tokenizer.eos_token or "")
    ids = tokenizer(full, add_special_tokens=False)["input_ids"]
    start = len(tokenizer(prompt, add_special_tokens=False)["input_ids"])
    if len(ids) > max_tokens or start >= len(ids):
        return {}
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": [-100] * start + ids[start:]}


def app_messages(row: dict, prompt: dict) -> list:
    """The exchange as the app sends it: its instructions around the letter, the question, the reminder of the language."""
    if row.get("kind") == "chat":  # v3: a general exchange from outside data (mix_v3.py) keeps its own turns, short format
        return row["messages"]
    if row.get("kind") == "write":  # v2: a letter to write gets the app's chat prompt; a pasted letter goes under the request
        c = prompt.get(row["qlang"], {}).get("chat")
        if not c:  # a language without the app's prompt here (Portuguese): the short format
            return row["messages"]
        ask = row["question"] + ("\n\n" + row["document"] if row["document"] else "")
        return [{"role": "system", "content": c["system"]}, {"role": "user", "content": ask + c["behind_question"]},
                {"role": "system", "content": c["last"]}, {"role": "assistant", "content": row["answer"]}]
    p = prompt[row["qlang"]]
    return [{"role": "system", "content": p["before"] + row["document"] + p["after"]},
            {"role": "user", "content": row["question"] + p["behind_question"]},
            {"role": "system", "content": p["last"]},
            {"role": "assistant", "content": row["answer"]}]


def in_folder(args, name: str) -> str:
    return f"{args.data_folder.strip('/')}/{name}" if args.data_folder else name


def read_jsonl(path) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_data(args) -> tuple:
    """(rows, the app's instructions or None, the held-out rows to watch the loss on or None)."""
    path, prompt, heldout = args.data, args.app_prompt, args.watch_data
    if not path:
        from huggingface_hub import hf_hub_download
        get = lambda name: hf_hub_download(args.data_repo, in_folder(args, name), repo_type="dataset")  # noqa: E731
        path = get("train.jsonl")
        try:
            prompt = prompt or get("app_prompt.json")
        except Exception as e:  # not uploaded: train the short format only
            print(f"no app_prompt.json in {args.data_repo} ({type(e).__name__})")
        if args.watch == "heldout" and not heldout:
            try:
                heldout = get("eval.jsonl")
            except Exception as e:
                print(f"no eval.jsonl in {args.data_repo} ({type(e).__name__}): the loss is watched on held-back training rows")
    rows = read_jsonl(path)
    assert rows and all(r["split"] == "train" for r in rows), "only the training file is trained on"
    watch = None
    if args.watch == "heldout" and heldout:
        watch = read_jsonl(heldout)
        assert all(r["split"] == "eval" for r in watch), "the loss is watched on the held-out file only"
        watch = sorted(watch, key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest())[:args.watch_rows]
    return rows, json.loads(Path(prompt).read_text(encoding="utf-8")) if prompt else None, watch


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--base", default="qwen", help="qwen, gemma, or the name of another model on Hugging Face (trained like qwen)")
    p.add_argument("--model-id", help="another model of the same family as --base (a trial run with a tiny stand-in)")
    p.add_argument("--data", help="train.jsonl on this computer (research/own-model/data)")
    p.add_argument("--app-prompt", help="app_prompt.json of prepare_hf.py on this computer")
    p.add_argument("--need-app-format", action="store_true", help="stop when the app's instructions are missing instead of training the short format only")
    p.add_argument("--data-repo", help="or the private dataset on Hugging Face that holds it")
    p.add_argument("--data-folder", default="", help="the folder of the dataset that holds the files, e.g. v2 (v1: the top)")
    p.add_argument("--watch", choices=("heldout", "train"), default="heldout",
                   help="watch the loss on the held-out file (eval.jsonl, never trained on) or on one training row in twenty")
    p.add_argument("--watch-data", help="eval.jsonl on this computer, for --watch heldout")
    p.add_argument("--watch-rows", type=int, default=300, help="held-out rows to watch the loss on (a fixed choice)")
    p.add_argument("--out", default="out/pilot")
    p.add_argument("--push-to", help="private model repository on Hugging Face for the adapter, e.g. StarkLLM/starkllm-letters-qwen-lora")
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--dropout", type=float, default=0.05)
    p.add_argument("--epochs", type=float, default=1.0, help="v1 used 2 and memorised the rows (loss ~0.001)")
    p.add_argument("--max-steps", type=int, default=-1, help="stop after this many steps (a trial run)")
    p.add_argument("--rate", type=float, default=2e-4)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--accumulate", type=int, default=4)
    p.add_argument("--max-tokens", type=int, default=3072)
    p.add_argument("--limit", type=int, help="only the first N rows (a trial run)")
    p.add_argument("--app-share", type=float, default=0.5, help="the share of rows trained in the app's own prompt format")
    p.add_argument("--four-bit", action="store_true", help="QLoRA: load the base model in 4 bit (needs bitsandbytes); for cards under 16 GB")
    p.add_argument("--seed", type=int, default=20261222)
    p.add_argument("--merge", action="store_true", help="only merge the trained adapter into the base model (for the GGUF export)")
    args = p.parse_args()
    if not args.merge and not args.data and not args.data_repo:
        p.error("--data or --data-repo is needed")

    import torch
    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq, Trainer, TrainingArguments

    base = BASES.get(args.base) or {**BASES["qwen"], "id": args.base}
    base = {**base, "id": args.model_id or base["id"]}
    gpu = torch.cuda.is_available()
    load = {"dtype": torch.bfloat16 if gpu else torch.float32, **base["load"], **({"device_map": "auto"} if gpu else {})}
    out = Path(args.out)
    tokenizer = AutoTokenizer.from_pretrained(base["id"])
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    if args.merge:
        merged = PeftModel.from_pretrained(AutoModelForCausalLM.from_pretrained(base["id"], **load), out / "adapter").merge_and_unload()
        merged.save_pretrained(out / "merged", safe_serialization=True)
        tokenizer.save_pretrained(out / "merged")
        print(f"merged model: {out / 'merged'}")
        return

    rows, prompt, heldout = read_data(args)
    rows = rows[:args.limit]
    if not prompt:
        assert not args.need_app_format, "app_prompt.json is missing"
        print("WARNING: the app's instructions are missing: every row is trained in the short format only")
    train, watch, long, app = [], [], 0, 0
    for row in rows:
        in_app = bool(prompt) and in_app_format(row["id"], args.app_share)
        messages = app_messages(row, prompt) if in_app else row["messages"]
        made = encode(tokenizer, fold(messages) if base["fold"] else messages, args.max_tokens)
        long += not made
        app += bool(made) and in_app
        if made:
            (watch if watched(row["id"]) else train).append(made)
    if heldout:  # the training rows are all trained on; the loss is watched on held-out rows, in both formats as trained
        watch, train = [], train + watch
        for row in heldout:
            in_app = bool(prompt) and in_app_format(row["id"], args.app_share)
            messages = app_messages(row, prompt) if in_app else row["messages"]
            made = encode(tokenizer, fold(messages) if base["fold"] else messages, args.max_tokens)
            watch += [made] if made else []
    print(f"{len(train)} rows to train on ({app} of all in the app's format), {len(watch)} to watch, {long} left out as longer than {args.max_tokens} tokens")
    assert train, "nothing to train on"

    if args.four_bit:
        from transformers import BitsAndBytesConfig
        load["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                                                         bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(base["id"], **load)
    if args.four_bit:
        model = prepare_model_for_kbit_training(model)
    if gpu:
        model.gradient_checkpointing_enable()
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=args.alpha, lora_dropout=args.dropout, target_modules=base["targets"],
                                             bias="none", task_type="CAUSAL_LM"))
    model.print_trainable_parameters()

    steps = args.max_steps if args.max_steps > 0 else math.ceil(len(train) / (args.batch * args.accumulate) * args.epochs)
    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(out / "checkpoints"), num_train_epochs=args.epochs, max_steps=args.max_steps, learning_rate=args.rate,
            lr_scheduler_type="cosine", warmup_steps=int(0.03 * steps), per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
            gradient_accumulation_steps=args.accumulate, bf16=gpu, logging_steps=10, eval_strategy="steps" if watch else "no",
            eval_steps=50, save_strategy="no", seed=args.seed, report_to=[],
            # rows of about the same length in one batch: less padding, a shorter (cheaper) run, where the version has it
            **({"group_by_length": True} if "group_by_length" in TrainingArguments.__dataclass_fields__ else {})),
        train_dataset=train, eval_dataset=watch or None,
        data_collator=DataCollatorForSeq2Seq(tokenizer, padding=True, label_pad_token_id=-100))
    result = trainer.train()
    model.save_pretrained(out / "adapter")
    tokenizer.save_pretrained(out / "adapter")
    settings = {k: v for k, v in vars(args).items() if k not in ("merge",)}
    run = {"base": base["id"], "settings": settings, "rows": len(train), "watched": len(watch), "in_app_format": app,
           "train_loss": result.training_loss, "watch": trainer.evaluate() if watch else None}
    (out / "run.json").write_text(json.dumps(run, indent=1), encoding="utf-8")
    print(f"adapter: {out / 'adapter'}")
    if args.push_to:
        from huggingface_hub import HfApi
        api = HfApi()
        api.create_repo(args.push_to, private=True, exist_ok=True)
        api.upload_folder(repo_id=args.push_to, folder_path=str(out / "adapter"), commit_message="Pilot adapter",
                          ignore_patterns=["README.md"])  # the model card (cards/) is uploaded by hand, never replaced
        api.upload_file(repo_id=args.push_to, path_or_fileobj=str(out / "run.json"), path_in_repo="run.json", commit_message="Run settings and loss")
        print(f"pushed to the private repository {args.push_to}")


if __name__ == "__main__":
    main()
