# Training on Hugging Face Jobs: the commands for the owner

Two runs, one per base model, each on one L40S card (48 GB, 1.80 US dollars an hour, billed by the minute; price
list read on 22 December 2026). With `--timeout 2h` a run can cost at most 3.60 dollars; expected is about one hour
each, so **about 4 dollars for both, at most 7.20**. Jobs need a positive credit balance on the account or the
organization that pays (here: the organization StarkLLM).

Nothing below has been run. Everything created is **private**. Type the commands in the folder of the repository.

## 0. Once

    pip install -U huggingface_hub        # gives the "hf" command
    hf auth login                          # opens the browser; the token must be allowed to write in StarkLLM
    hf jobs hardware                       # the list of cards: check that "l40sx1" is in it
    hf jobs uv run --help                  # check that --namespace, --secrets, --timeout and --dry-run are listed

For the Gemma run only: open https://huggingface.co/google/gemma-3-4b-it in the browser, signed in with the same
account, and accept Google's terms there. Without that the download fails with "gated repo".

## 1. The dataset (private)

    python research/own-model/prepare_hf.py
    hf repos create StarkLLM/starkllm-letters-pilot --repo-type dataset --private
    hf upload StarkLLM/starkllm-letters-pilot research/own-model/hf_upload . --repo-type dataset

`prepare_hf.py` writes `research/own-model/hf_upload/`: `train.jsonl` (30 MB), `eval.jsonl` (4 MB) and `README.md`
(the dataset card). Create the repository first, as above: `hf upload` alone would also create it, but the page does
not say that it would be private. Afterwards look at https://huggingface.co/datasets/StarkLLM/starkllm-letters-pilot :
it must show "Private".

## 2. A trial that costs nothing

    hf jobs uv run --dry-run --flavor l40sx1 --timeout 2h --namespace StarkLLM --secrets HF_TOKEN research/own-model/train_lora.py -- --base qwen --data-repo StarkLLM/starkllm-letters-pilot --push-to StarkLLM/starkllm-4b-pilot-qwen

`--dry-run` only shows what would be started. Everything after the lone `--` goes to our script.

## 3. Run one: Qwen3 4B Instruct

    hf jobs uv run --detach --flavor l40sx1 --timeout 2h --namespace StarkLLM --secrets HF_TOKEN research/own-model/train_lora.py -- --base qwen --data-repo StarkLLM/starkllm-letters-pilot --push-to StarkLLM/starkllm-4b-pilot-qwen

## 4. Run two: Gemma 3 4B

    hf jobs uv run --detach --flavor l40sx1 --timeout 2h --namespace StarkLLM --secrets HF_TOKEN research/own-model/train_lora.py -- --base gemma --data-repo StarkLLM/starkllm-letters-pilot --push-to StarkLLM/starkllm-4b-pilot-gemma

Each command prints the number of its job. `--secrets HF_TOKEN` hands the job the token of `hf auth login`; it is
not written into the command and not into the logs. The script creates the model repository as private, and puts
the adapter (about 130 MB) and `run.json` (settings, loss) into it. The base model is not copied.

## 5. Watch, stop, check

    hf jobs ps -a                          # all jobs and their state
    hf jobs logs <job number>              # what the script prints: rows, loss every 10 steps, "pushed to ..."
    hf jobs cancel <job number>            # stop it, and the billing with it

A run is good when the log ends with `pushed to the private repository StarkLLM/starkllm-4b-pilot-...` and the watched
loss in `run.json` is clearly lower than at the first step. Then both model pages must show "Private".
The money spent: https://huggingface.co/settings/billing (or the organization's billing page).

## What can go wrong

| What the log says | What to do |
| --- | --- |
| `gated repo` / 403 for `google/gemma-3-4b-it` | accept the terms on the model page (step 0), start run two again |
| 401 or 404 for the dataset | the token cannot read the organization's private dataset: `hf auth login` again with a token that may |
| stops after 2 hours without "pushed" | nothing is saved (the adapter is pushed only at the end): tell the coordinator, do not just raise the time |
| `out of memory` | add `--batch 2 --accumulate 8` after the lone `--` |
| the Gemma model does not load as a text model | a known open point (the script was tried only on tiny stand-in models): send the log |

## After the two runs (not on Jobs)

The measurement needs Ollama, so it runs on one of our own computers: download the adapter, merge, convert, measure
(`export_gguf.md`). A Gemma model that is ever given to anyone ships only with the Gemma Terms of Use and a notice
file next to it (`PLAN.md`).
