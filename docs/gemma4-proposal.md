# Proposal: gemma4 as the recommended model

Status: **proposal, nothing is decided** (20 December 2026). No recommendation is changed. It counts only if gemma4 also
passes the harder test with tools; the single tool calls passed (9 of 9 each, in English, German and Persian).

## Which model the app would offer

| This PC has | Today: chat + pictures | Proposal: one model for both | Download today -> then |
| --- | --- | --- | --- |
| no large graphics card, or one under 8 GB; a Mac with 8 GB | `qwen3:4b-instruct` + `gemma3:4b` | no change | 5.8 GB |
| a card with 8 to 11 GB | `qwen3:4b-instruct` + `gemma3:4b` | `gemma4:e4b` | 5.8 -> 6.6 GB |
| a card with 12 to 23 GB; a Mac with 16 to 31 GB | `qwen3:8b` + `qwen2.5vl:7b` (from 20 GB: `qwen3:14b` + `gemma3:12b`) | `gemma4:12b` | 11.2 (17.4) -> 8.0 GB |
| a card with 24 GB or more; a Mac with 32 GB or more | `qwen3:14b` + `gemma3:12b` | `gemma4:26b` | 17.4 -> 18.7 GB |

## What is known about the three

| | `gemma4:e4b` | `gemma4:12b` | `gemma4:26b` (measured: `26b-a4b-it-q4_K_M`) |
| --- | --- | --- | --- |
| Persian letters of 15: as it is / small correction / no | 5 / 5 / 5 | 7 / 5 / 3 | 8 / 7 / 0 |
| Persian, grade | usable | usable | usable |
| German, English, Turkish, read | not read | good, good, usable | good, good, good |
| Points (not read): ar, zh, ja, es, fr, it | 100, 100, 93, 97, 100, 100 | 100, 100, 97, 100, 100, 100 | 97, 97, 90, 97, 100, 100 |
| Tools | single calls passed | single calls passed | single calls passed |
| Pictures | yes, says Ollama; not measured by us | the same | the same |
| Video memory used, window 4096 / 8192 / 16384, alone on the card | 4.6 / 4.8 / 4.9 GB | 8.5 / 8.7 / 8.8 GB | 17.9 / 18.0 / 18.1 GB |
| Persian letters with the letter lines (`letters3`), read on the test laptop | 5 / 10 / 0 | 12 / 3 / 0 | 13 / 2 / 0 |
| Oldest Ollama | 0.30.9 | 0.30.9 | 0.30.9 (the measured file: 0.20.0) |

For comparison, the same 15 letters: `qwen3:14b` 2 / 4 / 9, `gemma3:12b` 3 / 8 / 4. `qwen3:8b` and the two small models of today
are not read with this measure. `qwen3:4b-instruct` is poor in Persian.

## When Ollama is too old

Built on this branch. The app asks Ollama for its version before the download. If it is too old, nothing is downloaded and
the Model Hub says, in the language of the user: "This model needs a newer Ollama: version 0.30.9 or later. This PC has
version 0.17.1. Please update Ollama (ollama.com/download), then install the model again." `min_ollama` stands in
`backend/app/core/model_languages.json`. If Ollama does not say its version, the download starts as before.

## Open before a change

1. The harder test with tools.
2. Pictures: photos and scans against `qwen2.5vl:7b` and `gemma3:12b`.
3. A really full window, and a picture, on a card with 8 GB. Measured on a larger card, `gemma4:e4b` takes 4.6 to 4.9 GB, far
   less than the 7.1 GB the app calculates from the file; a larger window costs little. `gemma4:12b` needs more than 8 GB.
4. `gemma4:26b` is another file than the measured one (it brings its own part for pictures). Read its letters once more.
5. `gemma4:26b` on a Mac with 32 GB. Alone on the card it takes about 18 GB, so a card with 24 GB has room for it.
6. The other six languages have points, but nobody read them.

Then the change itself: the tiers (new limits at 8 and 24 GB), three entries in the Model Hub with texts in ten languages,
the order in `model_ranking.json` (gemma4 stands below qwen3 today), and the same version check for the download at the
first start. With an old Ollama the first start keeps the model of today. Models that are already installed stay.

## The choice

- **A. Wait.** Nothing changes until the open tests are done.
- **B. Only as a choice.** gemma4 appears in the Model Hub, with a note for Persian. The recommendation stays.
- **C. Recommend it.** gemma4 becomes the recommended model for PCs with 8 GB of video memory or more, after the open tests.
