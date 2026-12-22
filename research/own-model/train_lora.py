"""Train the pilot adapter (LoRA) on a rented computer with one 24 GB graphics card. NOT run yet: PLAN.md.

    pip install "torch>=2.4" "transformers>=4.51" "peft>=0.13" "datasets>=3.0" "accelerate>=1.0" sentencepiece
    python research/own-model/train_lora.py --out out/pilot                     # trains, writes the adapter
    python research/own-model/train_lora.py --out out/pilot --merge             # adapter + base model -> out/pilot/merged

The base model is downloaded from Hugging Face by its name (--base); Qwen3 needs no login. Nothing is uploaded.
Half of the rows are trained in the short format (common.SYSTEM), half in the format the app really sends
(common.app_messages), chosen by the row's id, so the model learns both. Only the answer is learned: the instructions,
the letter and the question are masked out of the loss. One row in twenty is kept back to watch the loss.
"""
import argparse
import hashlib
import json
from pathlib import Path

from common import DATA, app_messages, compact_messages, read_rows

BASE = "Qwen/Qwen3-4B-Instruct-2507"  # Apache-2.0; the second choice is google/gemma-3-4b-it (Gemma Terms of Use, needs a login)
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def in_app_format(row: dict, share: float) -> bool:
    return int(hashlib.sha256(row["id"].encode()).hexdigest(), 16) % 1000 < share * 1000


def encode(tokenizer, messages: list, max_tokens: int) -> dict:
    """Token ids of the whole exchange; the labels hold only the answer."""
    prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
    full = prompt + messages[-1]["content"] + tokenizer.eos_token
    ids = tokenizer(full, add_special_tokens=False)["input_ids"]
    start = len(tokenizer(prompt, add_special_tokens=False)["input_ids"])
    if len(ids) > max_tokens:
        return {}
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": [-100] * start + ids[start:]}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--base", default=BASE)
    p.add_argument("--data", default=str(DATA / "train.jsonl"))
    p.add_argument("--out", required=True)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--dropout", type=float, default=0.05)
    p.add_argument("--epochs", type=float, default=2.0)
    p.add_argument("--rate", type=float, default=2e-4)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--accumulate", type=int, default=4)
    p.add_argument("--max-tokens", type=int, default=3072)
    p.add_argument("--app-share", type=float, default=0.5, help="the share of rows trained in the app's own prompt format")
    p.add_argument("--four-bit", action="store_true", help="QLoRA: load the base model in 4 bit (needs bitsandbytes); for cards under 16 GB")
    p.add_argument("--seed", type=int, default=20261222)
    p.add_argument("--merge", action="store_true", help="only merge the trained adapter into the base model (for the GGUF export)")
    args = p.parse_args()

    import torch
    from datasets import Dataset
    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq, Trainer, TrainingArguments

    out = Path(args.out)
    tokenizer = AutoTokenizer.from_pretrained(args.base)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    if args.merge:
        model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16, device_map="auto")
        merged = PeftModel.from_pretrained(model, out / "adapter").merge_and_unload()
        merged.save_pretrained(out / "merged", safe_serialization=True)
        tokenizer.save_pretrained(out / "merged")
        print(f"merged model: {out / 'merged'}")
        return

    rows = read_rows(args.data)
    assert all(r["split"] == "train" for r in rows), "the held-out set is never trained on"
    examples, long = [], 0
    for row in rows:
        made = encode(tokenizer, app_messages(row) if in_app_format(row, args.app_share) else compact_messages(row), args.max_tokens)
        long += not made
        if made:
            examples.append({**made, "watch": int(hashlib.sha256(row["id"].encode()).hexdigest(), 16) % 20 == 0})
    print(f"{len(examples)} rows, {long} left out as longer than {args.max_tokens} tokens")
    train = Dataset.from_list([{k: v for k, v in e.items() if k != "watch"} for e in examples if not e["watch"]])
    watch = Dataset.from_list([{k: v for k, v in e.items() if k != "watch"} for e in examples if e["watch"]])

    kwargs = {"torch_dtype": torch.bfloat16, "device_map": "auto"}
    if args.four_bit:
        from transformers import BitsAndBytesConfig
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                                                           bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(args.base, **kwargs)
    if args.four_bit:
        model = prepare_model_for_kbit_training(model)
    model.gradient_checkpointing_enable()
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=args.alpha, lora_dropout=args.dropout, target_modules=TARGETS,
                                             bias="none", task_type="CAUSAL_LM"))
    model.print_trainable_parameters()

    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(out / "checkpoints"), num_train_epochs=args.epochs, learning_rate=args.rate, lr_scheduler_type="cosine",
            warmup_ratio=0.03, per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
            gradient_accumulation_steps=args.accumulate, bf16=True, logging_steps=10, eval_strategy="steps", eval_steps=50,
            save_strategy="epoch", save_total_limit=2, group_by_length=True, seed=args.seed, report_to=[]),
        train_dataset=train, eval_dataset=watch,
        data_collator=DataCollatorForSeq2Seq(tokenizer, padding=True, label_pad_token_id=-100))
    result = trainer.train()
    model.save_pretrained(out / "adapter")
    tokenizer.save_pretrained(out / "adapter")
    (out / "run.json").write_text(json.dumps({"base": args.base, "args": vars(args), "rows": len(train), "watched": len(watch),
                                              "train_loss": result.training_loss, "watch": trainer.evaluate()}, indent=1), encoding="utf-8")
    print(f"adapter: {out / 'adapter'}")


if __name__ == "__main__":
    main()
