# How well do the local models speak the ten languages of the app?

The numbers behind `backend/app/core/model_languages.json`: which model the app recommends and chooses for a language.

## Run it

Needs Python 3.9 or newer and Ollama on the same computer. No packages. From this folder:

    python run.py --models qwen3:14b,qwen3.5:27b --mode app,bare,docs

- A model that is not installed is skipped. `--pull` downloads it.
- A stopped run goes on where it was. `--minutes 120` stops it after two hours.
- Image models: add `--parts chat,picture`. Search models: `--parts search`.
- The same letters several times, to compare two models: `--langs fa --only cancel,school --repeat 3`.
- The answers are in `results/answers.jsonl`. Send that file back. It holds only the invented texts of `texts/` and the answers.
- `python run.py --summary` shows the table, `python run.py --read --models qwen3:14b --langs fa` the answers.

On GitHub: the workflow "Model languages (measurement)", started by hand, for models that fit 16 GB of memory:

    gh workflow run model-languages.yml --ref <branch> -f models='[{"model":"qwen3:8b","args":"--mode app"}]'

### Letters next to documents

`letters-documents/kit.json` holds six letters each in Persian and Turkish and three invented documents: three letters
need none of them, three need the facts of one. `letters-documents/prompts.json` holds the finished prompts of the app, without
(`docs-none`) and with the letter lines (`docs-lines`). After a change of the app's instructions make them again with
`letters-documents/make_prompts.py`. Two tries each are 48 answers per model:

    python run.py --models qwen3:14b --langs fa,tr --prompts letters-documents/prompts.json --repeat 2

Then read every letter with one measure: can be sent as it is, after a small correction, or not. A fact from a document
that does not belong to the letter is an invention too.

## What is measured

Fifteen short everyday prompts per language: a greeting, capitals, an explanation, six letters to write, pasted letters to
understand. An answer gets 1, 0.5 or 0 points: right language and script, no other language mixed in, no endless
repeats, long enough, the facts it must hold. `app` sends the instructions of the app, `bare` only the question, `docs`
the letters as documents. Options as in the app: no thinking, a window of 4096, a fixed seed.

Two prompts are there to catch words that look right and are not: the capitals of six countries, and letters to a named
person (one that opens with "Dear employee" gets 0). A number nobody gave, another age in a birthday wish and a religious
opening nobody asked for cost half a point. Nothing costs: the right year, the date of today, a date worked out correctly
(tomorrow, Thursday 24 December), an example in a gap, several versions to choose from, an English version offered as one.

The rules are tested with the answers in `score_cases.json`. After a change: `python run.py --rescore`.

A program still does not see clumsy or invented words. So no model is "good" from its number alone: somebody reads its
answers in that language (`reading.json`: how many, what was found, the grade). A grade can be lower than its number,
never higher. High numbers that nobody read count as "usable".

## From numbers to grades

| Grade | Points (`app`) | What the app does |
| --- | --- | --- |
| good | 85 % or more, and read: understands, explains, and its letters can be sent as they are | nothing to say |
| usable | 65 % or more: understands and explains, but its letters need checking | may be chosen by itself; the Model Hub says so |
| poor | less, or the reader found it hard to understand | not recommended, not chosen by itself while something better fits |
| unknown | not measured | treated as before: no warning, no praise |

## Where it stands (20 Dec 2026)

`reading.json` holds the numbers and what the reader found. Read so far: ten models in Persian; `qwen3:14b`,
`qwen3.8:27b`, `qwen3:8b`, `gemma3:12b` and the two small ones (`qwen3:4b-instruct`, `gemma3:4b`) in all ten languages;
`gemma4:12b` and `gemma4:26b-a4b` also in German, English and Turkish. Other languages of a model were read once (16 answers,
4 of them letters), so their grades are less sure than the Persian ones.
Everything else is "unknown", and the app treats it as before.

- PC without a large graphics card: `qwen3:4b-instruct` is poor in Persian, Turkish and Arabic, and `gemma3:4b` is usable
  there but has no tools. Since 20 Dec 2026 the first start takes `gemma3:4b` in these three languages; the others keep
  `qwen3:4b-instruct`. Whoever has a model keeps it. For a web task, a project folder or a connection (n8n) the app names
  the model with tools and offers it; it is not downloaded by itself.
- `qwen2.5:7b` is poor in Persian. It is not in the Model Hub and not recommended, but an older version of the app downloaded
  it, and it is the default without the desktop app (`DEFAULT_TEXT_MODEL`). Whoever has it keeps it; the app shows the hint.
- `dolphin3:8b` is not in the Model Hub and has no grade. An installed one can still be chosen by itself, as before.
- `gemma4:12b` and `gemma4:26b-a4b` are read in four languages, `gemma4:e4b` in Persian. They are not in
  the Model Hub and not recommended. Single tool calls passed (English, German, Persian); longer tasks are not tested yet.
- The same 15 Persian letters (five requests, three times each), read side by side with one measure. If a model offers
  several versions, the first one counts:

  | Model | As it is | After one small correction | No |
  | --- | --- | --- | --- |
  | `gemma4:26b-a4b` | 6 | 8 | 1 |
  | `gemma4:12b` | 6 | 6 | 3 |
  | `gemma4:e4b` | 5 | 5 | 5 |
  | `qwen3.8:27b` | 3 | 9 | 3 |
  | `gemma3:12b` | 3 | 8 | 4 |
  | `qwen3:14b` | 2 | 4 | 9 |
  | `qwen2.5:7b` | 0 | 4 | 11 |

  An invented reason, such as cold weather nobody mentioned, counts as one correction for every model; with a second
  fault the letter is a "no". The reader is an AI assistant, not a native speaker. Differences of one or two letters mean nothing.

Search models are not part of this choice. Stored vectors only match the model that made them, so another search model
means reading all documents again. Earlier test of the app: `nomic-embed-text` found 74 of 93 passages (Persian 9 of 10),
`bge-m3` 77, `qwen3-embedding:0.6b` 79. If it is changed, then only for a new workspace, or after a question.
