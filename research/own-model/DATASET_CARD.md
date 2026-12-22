---
pretty_name: StarkLLM letters pilot
license: apache-2.0
language: [en, de, fr, es, it, tr, ar, fa, ja, zh]
task_categories: [question-answering, text-generation]
size_categories: [1K<n<10K]
tags: [synthetic, letters, document-question-answering, scam-detection, solar-hijri]
configs:
  - config_name: default
    data_files:
      - split: train
        path: train.jsonl
      - split: test
        path: eval.jsonl
---

# StarkLLM letters pilot

Planned as the **private** dataset `StarkLLM/starkllm-letters-pilot`. This card is the text for it; nothing has been
uploaded. The license above is a proposal (the same as the StarkLLM code) and only matters if the dataset is ever made
public.

## What it is

Invented letters with one question each and the answer a careful reader gives: 3,000 rows to train on, 400 held back.
For a try at fine-tuning a small model (about 4 billion parameters) that reads letters on a private PC.

**Everything is synthetic.** No real letter, person, company, address, account or phone number is in it. Accounts
begin `XX00 TEST`, phone numbers `+00 000 555`, links end in `.example`. Names of people and places are made up.

## Languages

Ten: English, German, French, Spanish, Italian, Turkish, Arabic, Persian, Japanese, Chinese (simplified). 300
training rows and 40 held-back rows per language of the letter. About one question in seven is asked in another
language than its letter; the answer is in the language of the question.

## How it was made

By a program with a fixed seed (`research/own-model/generate.py` in the StarkLLM repository), **not by a language
model**. Each letter is put together from hand-written sentences per language and random values. The ideal answer is
built from what the program itself wrote into the letter, so it is right by construction.

- Letters: invoice, payment reminder with a fee, appointment, rent increase, scam letter with two or three signs.
- Answers: the value asked for as the letter writes it; "that is not in the document" when it is not there; a warning
  that names the scam signs; for a harmless letter "no usual sign seen, that proves nothing". No answer calls a letter
  safe.
- Persian letters use the Solar Hijri calendar; some carry a converted date in brackets, `(= Thursday, 10 December
  2026)`, as the StarkLLM app writes it.
- The two splits share no letter text, question, sender, place, person, amount or day.

## Fields

| Field | Meaning |
| --- | --- |
| `id`, `split`, `lang`, `qlang` | row name, `train` or `eval`, language of the letter, language of the question |
| `kind`, `qtype`, `expect` | kind of letter, kind of question, `answer` / `missing` / `scam` / `no_signs` |
| `document`, `question`, `answer` | the letter, the question, the ideal answer |
| `messages` | the same as a chat with short instructions: system, user, assistant |
| `messages_app` | the same as a chat with the full instructions the StarkLLM app sends (only in the uploaded files) |
| `truth` | what is true of the letter: sender, days (ISO and as written), amounts in the smallest unit, scam signs |
| `check` | what an answer is measured by (`eval_model.py`) |
| `templates` | which sentence of each kind was used (0 and 1: training, 2: held back) |

## Limits

- Short, tidy letters; real letters are longer, messier and come as scans.
- Fixed sentences: little variety of wording, one letter text per kind and language in the held-back split.
- The Turkish, Arabic, Persian, Japanese and Chinese sentences have not been read by a native reader yet.
- No Islamic (Hijri) calendar, no date arithmetic, no letters over several pages.
- A model that does well here has not been shown to do well on real letters.
