# The pilot on Hugging Face Jobs: the owner's steps

One command per step. Type them in PowerShell, in the folder of the repository, on the branch
`research/own-model-pilot`. Qwen first; Gemma only when Qwen has worked. Everything created stays **private**.
Each step says what you should see; if you see something else, stop and send the last lines to the coordinator.

## What it costs

One L40S card (48 GB) at 1.80 US dollars an hour, billed by the minute (price list read on 22 December 2026). The
time limit (`--timeout`) is the most a step can cost.

| Step | Expected | At most |
| --- | --- | --- |
| Train Qwen | about 1 to 1.5 hours: 1.80 to 2.70 $ | 3 h: 5.40 $ |
| Answers Qwen (base and tuned) | about 30 minutes: 0.90 $ | 1 h: 1.80 $ |
| Train Gemma | about 1 to 1.5 hours: 1.80 to 2.70 $ | 3 h: 5.40 $ |
| Answers Gemma | about 30 minutes: 0.90 $ | 1 h: 1.80 $ |
| **All four** | **about 5.50 to 7.50 $** | **14.40 $** |

Steps 3 and 4 of a model run on your PC and cost nothing; nothing is downloaded there but a small answer file.

## Before: once (you, in the browser)

- [ ] Credit loaded: https://huggingface.co/settings/billing (Jobs need a positive balance).
- [ ] For Gemma: on https://huggingface.co/google/gemma-3-4b-it, signed in, accept Google's terms. The page then says
      you have access.

## Step 0: sign in on this PC (once)

    pip install -U huggingface_hub

You see `Successfully installed huggingface_hub-...` (or "already satisfied").

    hf auth login

It asks for a token: make one on https://huggingface.co/settings/tokens ("Write", or fine-grained with write access to
the organization StarkLLM) and paste it. You see `Login successful`. The token is not shown again; never send it to
anyone.

    hf auth whoami

You see `ChristianStark` and, under orgs, `StarkLLM`.

## Step 1: the letter tasks into the private dataset (once)

    hf upload StarkLLM/starkllm-letters-pilot research/own-model/letter_tasks.json letter_tasks.json --repo-type dataset

You see a link ending in `.../datasets/StarkLLM/starkllm-letters-pilot/...`. The dataset page now lists
`letter_tasks.json` next to `train.jsonl`, `eval.jsonl` and `app_prompt.json`, and still says **Private**.

## Qwen

### Q1: train (about 1 to 1.5 hours)

    hf jobs uv run --detach --flavor l40sx1 --timeout 3h --namespace StarkLLM --secrets HF_TOKEN research/own-model/train_lora.py -- --base qwen --data-repo StarkLLM/starkllm-letters-pilot --need-app-format --push-to StarkLLM/starkllm-letters-qwen-lora

You see a job id (a long number and letter code). Watch it, with that id:

    hf jobs logs <job id>

First the packages are installed (a few minutes), then a line `... rows to train on (... in the app's format)`, then a
loss every 10 steps that goes down. **Done** when the last line is
`pushed to the private repository StarkLLM/starkllm-letters-qwen-lora`. `hf jobs ps -a` shows it as COMPLETED.

### Q2: the answers of base and tuned (about 30 minutes)

    hf jobs uv run --detach --flavor l40sx1 --timeout 1h --namespace StarkLLM --secrets HF_TOKEN research/own-model/eval_job.py -- --base qwen --adapter StarkLLM/starkllm-letters-qwen-lora --data-repo StarkLLM/starkllm-letters-pilot

`hf jobs logs <job id>` shows `base: 24/815 answered`, counting up, then the same for `tuned`. **Done** with
`pushed to the private repository StarkLLM/starkllm-letters-qwen-lora, folder eval/`.

### Q3: the scores and the page (on this PC, a minute, free)

    python research/own-model/report.py --repo StarkLLM/starkllm-letters-qwen-lora

You see a table, base and tuned, one line per set (held-out questions in the short and the app format, the letter
tasks), and `GATE (compact): passed` or `NOT passed` with the reasons. Last line: where the page is
(`report-starkllm-letters-qwen-lora.html`). Open it: the scores, then every letter task and every held-out question
where the two models differ, both answers side by side. Green: tuned better; red: worse.

### Q4: the model card (once, a few seconds)

    hf upload StarkLLM/starkllm-letters-qwen-lora research/own-model/cards/qwen-lora.md README.md

The model page shows the card and still says **Private**.

## Gemma (the same, with gemma)

### G1: train

    hf jobs uv run --detach --flavor l40sx1 --timeout 3h --namespace StarkLLM --secrets HF_TOKEN research/own-model/train_lora.py -- --base gemma --data-repo StarkLLM/starkllm-letters-pilot --need-app-format --push-to StarkLLM/starkllm-letters-gemma-lora

### G2: the answers

    hf jobs uv run --detach --flavor l40sx1 --timeout 1h --namespace StarkLLM --secrets HF_TOKEN research/own-model/eval_job.py -- --base gemma --adapter StarkLLM/starkllm-letters-gemma-lora --data-repo StarkLLM/starkllm-letters-pilot

### G3: the scores and the page

    python research/own-model/report.py --repo StarkLLM/starkllm-letters-gemma-lora

### G4: the model card

    hf upload StarkLLM/starkllm-letters-gemma-lora research/own-model/cards/gemma-lora.md README.md

## Handy

    hf jobs ps -a                     # every job and its state
    hf jobs cancel <job id>           # stop a job, and the billing with it

The money spent: https://huggingface.co/settings/billing (or the billing page of the organization StarkLLM).

## What can go wrong

| What you see | What to do |
| --- | --- |
| `gated repo` or 403 for `google/gemma-3-4b-it` | accept the terms on the model page (Before), start G1 again |
| 401 or 404 for the dataset or the model | the token may not read or write in StarkLLM: `hf auth login` again with a token that may |
| `app_prompt.json is missing` | the job stopped at once, nearly free: tell the coordinator |
| `out of memory` | start the same command again with `--batch 2 --accumulate 8` (training) or `--batch 8` (answers) added at the end |
| stops at the time limit without `pushed` | nothing is saved; tell the coordinator, do not just raise the time |
| the Gemma model does not load as a text model | a known open point (the scripts were tried only on tiny stand-in models): send the log |

## What is measured, in short

- **400 held-out questions** about invented letters (never trained on), in the short format and in the app's own
  format. The gate of `PLAN.md`: the tuned model must be right at least 5 points more often overall, lose no more than
  3 points in any language, never call a letter safe, and say "not in the document" and warn of scams at least as
  often as the base model.
- **15 letter tasks** in German, English, Persian, Arabic and Turkish (`letter_tasks.json`): 10 letters to write
  from given facts and 5 questions about a letter. Writing letters was not trained; these show that it did not get
  worse.
- Every answer is checked by rules, without a judge model: **format** (greeting and closing, no leftover markup, no
  loops), **language**, **facts kept**, **nothing invented** (no number that was not given) and **length**.
