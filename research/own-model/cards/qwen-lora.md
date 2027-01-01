---
license: apache-2.0
base_model: Qwen/Qwen3-4B-Instruct-2507
library_name: peft
pipeline_tag: text-generation
language: [en, de, fr, es, it, tr, ar, fa, ja, zh]
datasets: [StarkLLM/starkllm-letters-pilot]
tags: [lora, peft, letters, document-question-answering, pilot, private]
---

# StarkLLM letters pilot: Qwen3 4B Instruct + LoRA

**A private research pilot, not a product and not in the StarkLLM app.** A small LoRA adapter for
[Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) that should read one letter and
answer one question about it better than the same model untrained. The base model is not part of this repository.

## What it was trained for

It reads one letter (an invoice, a reminder, an appointment, a rent change, a scam) and answers in the language of the
question, in one to three short sentences:

- amounts to the cent and dates as the letter writes them, also Solar Hijri dates; it never converts a date itself;
- the sender, the customer number, what to bring, what to do;
- "that is not in the document" instead of a guess;
- a warning that names the signs when a letter looks like a scam; it never calls a letter safe or genuine.

Not for: writing letters, long summaries, several documents at once, pictures, date arithmetic.

## Training

| | |
| --- | --- |
| Data | `StarkLLM/starkllm-letters-pilot` (private): 3,000 invented letters with questions in ten languages; every name, firm, number and address is made up. Half of the rows in the instructions the app sends, half in a short form. |
| Method | LoRA, rank 16, alpha 32, dropout 0.05, on all attention and MLP layers; 2 epochs, learning rate 2e-4 (cosine), effective batch 16, bf16; only the answer is learned. |
| Hardware | one NVIDIA L40S on Hugging Face Jobs |
| Script | `research/own-model/train_lora.py` in the StarkLLM repository; settings and loss in `run.json` here |

## Evaluation

`research/own-model/eval_job.py` asks the base model and the tuned one the same 400 held-out questions (never
trained on) and 15 letter tasks in German, English, Persian, Arabic and Turkish; `report.py` scores every answer by
rules, without a judge model: format, language, facts kept, nothing invented, length. The answers are in `eval/`.

| | base | tuned |
| --- | --- | --- |
| Held-out questions right, short format | _to fill in_ | _to fill in_ |
| Held-out questions right, app format | _to fill in_ | _to fill in_ |
| Letter tasks passed (of 15) | _to fill in_ | _to fill in_ |
| Gate of PLAN.md | | _passed / not passed_ |

## Limits

- Trained on invented letters only; real letters are longer and messier.
- Small model: it can still be wrong about an amount or a date. Always check against the letter.
- Turkish, Arabic and Persian were weak in the base model; the adapter does not make it write those languages well.

## License

The adapter is under Apache-2.0, like its base model Qwen3-4B-Instruct-2507 (Apache-2.0, copyright Alibaba Cloud).
Whoever passes on the adapter or a model merged from it keeps the Apache-2.0 text and the notices of the base model
and says that it was changed (fine-tuned with LoRA on invented letters).

## Privacy

The repository is private. The training data holds no real person's data. Nothing of the users of StarkLLM was used.
