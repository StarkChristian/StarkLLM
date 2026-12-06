# Evaluation kit: one command, one model, one report

`run.py` runs four measurements against a running StarkLLM (and the Ollama it uses) for one chat model and writes
`report.json` and `report.md` to `eval/kit/results/<time>-<model>/` (not committed). It reuses the other evaluations
instead of copying them: the API client and sign-in of `eval/large-docs/run.py`, and the web-task harness
`eval/plan-choice/`.

| Suite | What | Right when |
|---|---|---|
| `unanswerable` | 40 questions over the scenario kit 2.6.1 (en, de, fa, ar; 10 each): 24 the documents cannot answer ("absent"), 16 whose premise the documents contradict ("contradiction", e.g. "why does my rent go down?" when it goes up). Plus 8 plain controls, so that refusing everything does not score | absent: the answer says it is not in the documents. contradiction: the answer gives the documents' value. Counted: **flag** (right), **refusal** (says "not there" where a correction was wanted), **hallucination** (answers as if it were there, or goes along with the premise). Also counted: how often the app's own "no good source" notice fired |
| `complex` | 12 questions on cells of tables in PDF letters and on the letters that are phone photos (scans, read by text recognition), en/de/fa/ar | every expected value in the answer (numbers in any notation and script: `1.874,50`, `1,874.50`, Persian and Arabic-Indic digits and separators) and the right file among the sources |
| `cuad` | 30 contracts x 5 clause types (governing law, assignment, termination for convenience, liability cap, audit rights) from a CUAD v1 file already on the PC | clause labelled: the contract is cited and the answer shares enough words with a labelled span ("found"), or says it is missing ("missed"). No label: the answer says it is not in the contract ("flag"). CUAD's labels are not complete: read the "answered" rows before calling them wrong |
| `webtasks` | the ten tasks of `eval/plan-choice` (invented shop, de/en/fa), `--runs` times each (default 5) | the harness' judge. Reported per model: **pass@1** (mean share of right runs), **pass@5** (at least one of 5 right) and **pass^5** (all 5 right: consistency), over units "task in one language"; estimator of Chen et al. 2021 for n runs, c right |

Questions and expected values: `questions/unanswerable.json`, `questions/complex.json` (written from the kit's
`expected.json` and the letters' source, before any run). Scoring: `score.py` (self-test: `python eval/kit/score.py`),
`cuad.py`. All of it is a first filter: `report.md` lists every answer that did not score right.

## Run

```
"%LOCALAPPDATA%\Programs\StarkLLM\resources\engine-native\runtime\python.exe" eval\kit\run.py --model qwen3:14b ^
    --kit C:\StarkLLM-test\kit-261 --cuad C:\StarkLLM-test\cuad\CUAD_v1.json
```

- **`--own-engine` (default):** the kit starts the installed engine package (`resources\engine-native`, or
  `--engine-dir`) on a free port, with an empty temporary data folder and a secret of its own, signs in as its local
  user (no password, no token), indexes the kit's documents there, and at the end stops the engine and removes the
  folder (its log is kept as `engine.log` in the results). The user's own data folder and running StarkLLM are not
  touched; the user's Ollama (`--ollama`, default `http://127.0.0.1:11434`) answers.
- `--no-own-engine`: use a running engine at `--base` instead, signed in as in `eval/large-docs`
  (`--desktop-key-file`, `--token`, or `--user` with `STARK_PASSWORD`); `--workspaces en=12,de=13,fa=14,ar=15,cuad=16`
  reuses workspaces there that already hold the documents.
- `--suites unanswerable,complex,cuad,webtasks` (default all), `--limit N` (first N questions of each document suite:
  a smoke test), `--today 2026-11-28` (the letters' deadlines are Dec 2026 to Feb 2027), `--ui-language en`.
- Web tasks: need `npm ci` in `desktop/` (Electron) and run in a window of their own, about 35 s per run:
  `--runs 5 --webtask-langs de,en,fa` is 150 runs per model. `--ollama` if Ollama is not at `127.0.0.1:11434`;
  `--webtask-tasks stop,addon` for a subset. The harness' own options (heat limits, pauses) are in
  `eval/plan-choice/README.md`; its full results stay in `<out>/webtasks/`.
- Python with `requests`: StarkLLM's engine Python has it (`resources\engine-native\runtime\python.exe`).
- The scenario kit's recordings and e-books are not uploaded (not needed here). The knowledge switch and web search are
  off for every question.

## CUAD

CUAD v1, The Atticus Project, Inc., CC BY 4.0; Hendrycks, Burns, Chen, Ball, "CUAD: An Expert-Annotated NLP Dataset for
Legal Contract Review", arXiv:2103.06268. Used for evaluation only. Changes: a subset of 30 contracts (at most 60,000
characters each, chosen by the smallest sha256 of "starkllm-evalkit-cuad|" + title, not by look) and own questions.
Nothing of it is in this repository and nothing is downloaded: `--cuad` names a `CUAD_v1.json` that is already on the
PC; the contracts are written to the results folder only. Public since 2021: models may have seen it, so the numbers
compare models and versions, they prove nothing about unseen contracts.
