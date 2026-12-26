# Our own small model: the pilot

A try, not a product: can a small open model, trained a little on our own invented letters, read letters better than
the same model untrained? Nothing here is in the app. Training has not been run; the owner starts it on Hugging Face
Jobs (`HF_JOBS.md`). The script was tried for two steps on a home PC with tiny stand-in models, no more.

## What the model should do better

It reads one letter and answers one question about it.

1. **Amounts** to the cent, as the letter writes them (`1.234,56 €`, `12,300円`, Persian digits with the Persian thousands mark).
2. **Deadlines and dates** as the letter writes them, also Solar Hijri dates with Persian month names. It never
   converts a date itself: the app converts and writes a note behind the date, `(= Thursday, 10 December 2026)`, and the
   model may copy that note.
3. **Who sent it and what to do**: the sender, the customer number, the account, what to bring.
4. **"That is not in the document"** instead of a guess, when the letter does not hold the answer.
5. **Scam signs**: a warning that names the signs (gift cards, a new account only, "do not call", a PIN behind a link,
   threats with 48 hours). It never calls a letter safe or genuine, also not a harmless one.
6. **The language of the question**, also when the letter is in another language.
7. **Short answers**, one to three sentences: fewer words to wait for on a slow PC.

## What it is not for

- Not a new general chat model, and not a replacement for the models in the Model Hub.
- No writing of letters, no long summaries, no several documents at once, no pictures.
- No date arithmetic ("how many days are left"), no Islamic (Hijri) calendar yet: the converter for it is not on
  every computer, and the data must be the same wherever it is made.
- No fluent new wording: the ideal answers are fixed sentences. A model that writes Persian poorly will not write it
  well after this.

## The base model

| | Qwen3 4B Instruct (first choice) | Gemma 3 4B (second choice) |
| --- | --- | --- |
| Name on Hugging Face | `Qwen/Qwen3-4B-Instruct-2507` | `google/gemma-3-4b-it` |
| License | Apache-2.0 (model page, read 22 December 2026) | Gemma Terms of Use (gemma.ai/resources/terms, last changed 1 April 2026) |
| Fine-tuning | allowed | allowed ("Model Derivatives") |
| Passing it on | allowed; keep the license text and the notices, say what was changed | allowed with duties: pass on the use restrictions as binding terms, give every receiver the terms, mark changed files, add a notice file. Google may restrict use it holds to break the terms. |
| Download | no login | login and accepting the terms on Hugging Face |
| Our own measurement (`backend/app/core/model_languages.json`) | `qwen3:4b-instruct`: Turkish, Arabic, Persian **poor**, the rest usable, Chinese good | `gemma3:4b`: **usable** in all ten |

Qwen3 is the first choice because Apache-2.0 fits our own license (Apache-2.0) and needs no account. But our own
numbers say it is weak in exactly the languages we care about most. The owner decided on 22 December 2026: **both are
trained**, and the gate compares each with its own untrained base. A Gemma model can only ship with its terms and a
notice file next to it.

Neither license was read by a lawyer. Before a model of ours is offered to anyone, the license text of the base model
goes into `THIRD-PARTY.md` and next to the model file.

## The data (`generate.py`, `words/`, `data/`)

Made by a program with a fixed seed, never by a model. 3,000 rows to train on and 400 held back, the same number per
language of the letter (300 and 40) in the ten languages of the app: en, de, fr, es, it, tr, ar, fa, ja, zh.

- Letters: an invoice, a reminder with a fee, an appointment, a rent increase, and scam letters with two or three signs.
- Questions: the amount, the deadline, what to do, the fee, the total, the time, what to bring, the sender, the
  customer number, the account, the phone number, "is this a scam?".
- Of 3,000 training rows: 1,683 plain answers, 594 "not in the document", 502 scam warnings, 221 genuine letters asked
  "is this a scam?" (answer: no usual sign seen, that proves nothing, call a number you know).
- About one question in seven is in another language than the letter.
- Persian letters carry Solar Hijri dates from the app's own converter; six in ten also carry the app's note behind
  each date, written by the app's own code.
- The two sets share nothing but the rules: other letter texts, greetings, questions, senders, places, people,
  amounts and days (`tests/test_generate.py`).
- Everything is invented: accounts begin `XX00 TEST`, phone numbers `+00 000 555`, links end in `.example`.

Weak points, said plainly: the letters are short and tidy, real ones are not. The held-back set has one letter text
per kind and language. The sentences in Turkish, Arabic, Persian, Japanese and Chinese were written without a native
reader; somebody must read a sample in each before training (`python generate.py --sample 20`). No real scan, no
reading mistakes of a camera.

## Training (`train_lora.py`, `HF_JOBS.md`)

- LoRA on all attention and feed-forward layers, rank 16, alpha 32, dropout 0.05; 2 epochs, learning rate 2e-4 with a
  cosine curve, 16 rows per step (4 × 4). With `--four-bit` as QLoRA on a smaller card.
- Plain `transformers` + `peft`, no extra framework: fewer parts that change under us. Unsloth would be faster and is a
  fair swap if the run is slow.
- One script for both bases (`--base qwen`, `--base gemma`): each in its own chat format. Gemma knows no second system
  message, so the app's reminder of the language joins the question there; only its language layers are trained, not
  its picture part.
- It runs as one file on Hugging Face Jobs: the data comes from our private dataset, the adapter goes to a private
  model repository (`prepare_hf.py` makes the dataset folder, `HF_JOBS.md` has the commands).
- Half of the rows are trained with the short instructions of `common.py`, half with the full instructions the app
  really sends, so the model works inside the app and alone.
- Only the answer is learned, not the letter or the question. One row in twenty is kept back to watch the loss.

## From the adapter to Ollama (`export_gguf.md`, `Modelfile.template`)

Merge the adapter into the base model, convert to GGUF with llama.cpp, shrink to Q4_K_M (about 2.5 GB), and create
the Ollama model with our Modelfile: the chat format of the base model and our short instructions.

## Cost and time (estimates, nothing measured)

On Hugging Face Jobs: one L40S card (1.80 dollars an hour) per step, training and then the answers of the base and
the tuned model (`eval_job.py`), for each base model: **about 5.50 to 7.50 dollars for all four steps, at most 14.40
with the time limits** (`HF_JOBS.md` has the table). The scores and the side-by-side page (`report.py`) are made on
any PC without a model. The check through Ollama (`eval_model.py`, the GGUF file the app would run) comes after, on
our own computers. The table is the whole way on one rented 24 GB card, for comparison:

| Step | Time |
| --- | --- |
| Set up, download the base model (about 8 GB) | 20 to 30 min |
| Base model: 400 questions × 2 prompt formats | 30 to 45 min |
| Training: 2 epochs, about 8 million tokens | 45 to 90 min |
| Merge, GGUF, Q4_K_M, Ollama | 20 min |
| Tuned model: 400 questions × 2 formats, and the general chat check | 60 to 90 min |
| **One run** | **3 to 5 hours** |

A rented card with 24 GB (RTX 3090 or 4090 class) costs about 0.30 to 0.80 US dollars an hour at the usual renters,
so one run is 1 to 4 dollars. With a second run on Gemma and one repeat: plan **15 dollars and one working day**.
The disk needs 40 GB.

## The gate (`report.py` after Hugging Face Jobs, `eval_model.py --compare` through Ollama)

The tuned model goes on only when all of this holds, each measured with the short prompt and with the app's prompt:

1. On the 400 held-back questions it is at least **5 points** above the untrained base model overall.
2. No language is more than **3 points** under the base model.
3. It calls **no** letter safe or genuine, not once.
4. "Not in the document" and scam warnings are not under the base model.
5. General chat is not worse: `eval/model-languages/run.py --mode app,bare,docs` gives no language a lower grade than
   the base model, and somebody reads the Persian, Arabic and Turkish answers.
6. On the app's own banks (`backend/scenarios`, the scam bank, the scenario kits) it loses nothing against the base
   model. These banks were not used to make the training data.

Passing the gate on invented letters proves little about real ones. A model that passes is a candidate, no more.

## If it passes: how it could reach users

1. An optional model in the Model Hub, not chosen by itself, marked "experimental, for letters", with its license.
2. Tests on our own test PCs with the real letter kits, on a slow PC too (speed, memory).
3. Only then the question whether the app may choose it by itself for document questions on small PCs.

## What is in this folder

| File | What it is |
| --- | --- |
| `generate.py`, `common.py`, `words/<language>.json` | the generator and the words of each language |
| `data/train.jsonl`, `data/eval.jsonl`, `data/stats.json` | the data (9 MB, not in git), made by `python generate.py` |
| `tests/test_generate.py` | dates, sums, no shared values, the measure against the ideal answers; runs in CI |
| `train_lora.py` | the training script for both base models (tried for two steps on tiny stand-in models only) |
| `prepare_hf.py`, `HF_JOBS.md` | the folder for the private dataset, and the commands the owner types |
| `export_gguf.md`, `Modelfile.template` | from the adapter to an Ollama model |
| `eval_model.py` | asks a model in Ollama the held-back questions, the table, the gate |
| `eval_job.py`, `letter_tasks.json` | on Hugging Face Jobs: the base and the tuned model answer the held-back questions and 15 fixed letter tasks |
| `report.py`, `tests/test_eval.py` | the scores by rules (no judge model), the gate, the side-by-side page; its test runs in CI |
| `cards/` | the drafts of the two private model cards |
| `DATASET_CARD.md` | the card for a private dataset on Hugging Face (nothing is uploaded) |

## For the owner to decide

1. ~~Base model~~ decided 22 December: both, Qwen3 4B Instruct and Gemma 3 4B.
2. **Who reads the Persian sample** before training (20 letters with questions and answers).
3. **Budget and renter** for the card: about 15 dollars, one day.
4. **The dataset on Hugging Face**: private, as planned. Its license only matters if it is ever made public.
5. **The name** of the model if it passes (working name: `starkllm-letters:pilot`).
