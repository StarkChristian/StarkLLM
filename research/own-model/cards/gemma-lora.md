---
license: gemma
base_model: google/gemma-3-4b-it
library_name: peft
pipeline_tag: text-generation
language: [en, de, fr, es, it, tr, ar, fa, ja, zh]
datasets: [StarkLLM/starkllm-letters-pilot]
tags: [lora, peft, letters, document-question-answering, pilot, private]
---

# StarkLLM letters pilot: Gemma 3 4B + LoRA

**A private research pilot, not a product and not in the StarkLLM app.** A small LoRA adapter for
[google/gemma-3-4b-it](https://huggingface.co/google/gemma-3-4b-it) that should read one letter and answer one
question about it better than the same model untrained. The base model is not part of this repository.

> **Gemma is provided under and subject to the Gemma Terms of Use.** This adapter, and every model made by merging it
> into Gemma, is a Model Derivative of Gemma: its use and every passing-on are bound by the Gemma Terms of Use and the
> Gemma Prohibited Use Policy (linked from the model page of `google/gemma-3-4b-it`).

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
| Method | LoRA, rank 16, alpha 32, dropout 0.05, on the attention and MLP layers of the language model only (the picture part is untouched); 2 epochs, learning rate 2e-4 (cosine), effective batch 16, bf16; only the answer is learned. Gemma's chat format has no second system turn: a later system message joins the question. |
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

## License and terms

- **Gemma Terms of Use.** The adapter is a Model Derivative of Gemma 3. Using it, or a model merged from it, means
  accepting the Gemma Terms of Use and keeping to the Gemma Prohibited Use Policy.
- **Passing it on** (only after the owner decides so; today it is private): give every receiver a copy of the Gemma
  Terms of Use, pass on the use restrictions of the terms as binding terms, mark the changed files as changed, and add
  a `NOTICE` file with the line "Gemma is provided under and subject to the Gemma Terms of Use found at
  ai.google.dev/gemma/terms" (as the terms ask; check the current wording on the model page first).
- Google may restrict use it reasonably believes breaks the terms.

## Privacy

The repository is private. The training data holds no real person's data. Nothing of the users of StarkLLM was used.
