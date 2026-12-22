# Retrieval results, StarkLLM 2.8.1 (branch fix/fa-retrieval)

How the numbers were made: README.md, section "Same language, ten languages" (`same_lang.py`) and `digits.py`.

## Same language, ten languages: questions with every needed piece in the prompt (k=24)

"before": main at #512; "after": this branch. Chunks by nomic-embed-text for every row (as the app); the default
embedding model is not changed.

| embedding model | | en | zh | es | ar | fr | de | ja | tr | fa | it | all | cross |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nomic-embed-text (default) | before | 8/10 | 9/9 | 5/9 | 3/9 | 5/9 | 4/10 | 9/9 | 3/9 | 8/10 | 6/9 | 60/93 | 4/10 |
| | after | 10/10 | 9/9 | 6/9 | 6/9 | 5/9 | 7/10 | 9/9 | 6/9 | 9/10 | 7/9 | 74/93 | 10/10 |
| bge-m3 | before | 8/10 | 9/9 | 6/9 | 5/9 | 7/9 | 5/10 | 9/9 | 5/9 | 8/10 | 7/9 | 69/93 | 8/10 |
| | after | 9/10 | 9/9 | 6/9 | 7/9 | 7/9 | 7/10 | 9/9 | 6/9 | 9/10 | 8/9 | 77/93 | 10/10 |
| qwen3-embedding:0.6b | before | 7/10 | 9/9 | 5/9 | 6/9 | 7/9 | 6/10 | 9/9 | 5/9 | 8/10 | 6/9 | 68/93 | 8/10 |
| | after | 9/10 | 9/9 | 6/9 | 8/9 | 8/9 | 8/10 | 9/9 | 5/9 | 9/10 | 8/9 | 79/93 | 9/10 |

No language and no cross-language case is lower after, with any of the three models.

## Digits: the model names the number after a cue in a piece (`digits.py`, qwen2.5:3b)

Every case of the ar and fa packs (numbers of two or more digits whose cue is unique in the piece). "raw": the piece
as written; "notes": the Latin form next to each Arabic-Indic / Persian number, what the app sends now
(`services/digit_notes.py`); "latin": Latin digits only.

| lang | raw | notes | latin |
|---|---|---|---|
| ar | 29/70 | 31/70 | 31/70 |
| fa | 29/61 | 31/61 | 29/61 |

A first run with 40 cases per language: ar 13 / 18 / 16, fa 17 / 17 / 16. The notes are never below the text as
written, and not below Latin digits only, so they are kept; the text the user sees in the sources is unchanged.
A larger model (qwen2.5:7b) does not fit the server's 3 GB test container; the case that started this
(qwen3:14b, rent 1200 read as 1300, Topol 12 Dec 2026) is to be checked on a test PC. Chinese and Japanese
documents get no notes: full-width digits were read right there, and their facts already use `normalize_digits`.
