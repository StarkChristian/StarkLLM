# Proposal: gemma4 as the recommended model

Status: **proposal, nothing is decided** (20 December 2026). No recommendation is changed. The harder test with
tools is done: `gemma4:12b` and `gemma4:26b-a4b` passed it, `gemma4:e4b` did not (see "Tools").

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
| Persian letters of 15: as it is / small correction / no | 5 / 5 / 5 | 6 / 6 / 3 | 6 / 8 / 1 |
| Persian, grade | usable | usable | usable |
| German, English, Turkish, read | not read | good, good, usable | good, good, good |
| Points (not read): ar, zh, ja, es, fr, it | 100, 100, 93, 97, 100, 100 | 100, 100, 97, 100, 100, 100 | 97, 97, 90, 97, 100, 100 |
| Harder test with tools, right of 63 | 52 | 63 | 63 |
| Photos of letters: right values of 84 | 65 | 73 | 81 |
| Persian bills with every value right, of 3 | 0 | 0 | 1 |
| Video memory used, window 4096 / 8192 / 16384, alone on the card | 4.6 / 4.8 / 4.9 GB | 8.5 / 8.7 / 8.8 GB | 17.9 / 18.0 / 18.1 GB |
| Persian letters with the letter lines (`letters3`), read on the test laptop | 5 / 10 / 0 | 11 / 4 / 0 | 13 / 2 / 0 |
| Oldest Ollama | 0.30.9 | 0.30.9 | 0.30.9 (the measured file: 0.20.0) |

For comparison, the same 15 letters: `qwen3:14b` 2 / 4 / 9, `gemma3:12b` 3 / 8 / 4, `qwen2.5:7b` 0 / 4 / 11. `qwen3:8b` and the two small models of today
are not read with this measure. `qwen3:4b-instruct` is poor in Persian.

## Tools

Seven tasks in English, German and Persian, three times each, on the test laptop on 20 December 2026: 63 answers for each model.

| Right of 9 | `gemma4:e4b` | `gemma4:12b` | `gemma4:26b-a4b` | `qwen3:14b` (today) |
| --- | --- | --- | --- | --- |
| One call, answer in pieces | 9 | 9 | 9 | 9 |
| The right one of four tools | 9 | 9 | 9 | 9 |
| A second step with the result | 7 | 9 | 9 | 9 |
| The tool reports an error | 4 | 9 | 9 | 9 |
| No tool needed | 9 | 9 | 9 | 9 |
| Three calls in a row | 5 | 9 | 9 | 9 |
| Three calls in a row, thinking on | 9 | 9 | 9 | 1 |
| **All, of 63** | **52** | **63** | **63** | **55** |

- `gemma4:12b` and `gemma4:26b-a4b` are fine for tools.
- `gemma4:e4b` answers in English after the result of a tool: 5 times in Persian, 2 times in German. In the task with three
  calls the last answer was empty 4 times; 3 times the work was done, once it stopped after the first call. Offer it only
  with a warning about tools, or after a new test.
- The test sent no reminder line of the app about the language. Whether such a line stops the English answers is not tested.
- `qwen3:14b` has all its faults with thinking on: 7 times the work was done and the last answer was empty, once (Persian) it
  did not find the file. The app keeps thinking off.

## Limit: photos of Persian and Arabic letters

**Not good enough to pay a Persian bill from the answer.** 24 photos of invented letters (a bill and an appointment, straight,
tilted and dim), read on the test laptop on 20 December 2026, right values of 21 in each language:

| | `gemma4:e4b` | `gemma4:12b` | `gemma4:26b-a4b` |
| --- | --- | --- | --- |
| Persian | 12 | 15 | 18 |
| Arabic | 12 | 16 | 21 |
| German | 20 | 21 | 21 |
| English | 21 | 21 | 21 |

- Only 1 of 9 answers about the Persian bill had every value right. The wrong ones look as sure as the right one: 1,877,500
  or 5,000,000 toman instead of 1,847,500, "4 Dey", "25 Azar" and even "35 Dey" instead of 25 Dey.
- Straight photos are no safe way out: none of the three read the Persian date of the bill right there.
- `gemma4:e4b` named another weekday for the Persian appointment in 3 of 3 answers, and once the sum before the payment
  already made, in German.
- In Arabic `gemma4:e4b` and `gemma4:12b` get sums, dates and reference numbers wrong; `gemma4:26b-a4b` had all of them right.
- The models of today were asked the same photos too, see the next part.

### The same 24 photos with the models of today

`gemma3:12b` and `qwen2.5vl:7b`, asked as the app asks (same questions, same scoring, same photos, window 8192), run 20 December
2026 on a GitHub machine without a graphics card (run 50597003383). Each answer was read by a person where the scoring
could be doubtful. Right values of 21 in each language; "wrong" is a value that looks normal but is not the one in the
letter, "missing" is a value that is not named at all:

| | `gemma3:12b` right / wrong / missing | `qwen2.5vl:7b` right / wrong / missing | `gemma4:e4b` right | `gemma4:12b` right | `gemma4:26b-a4b` right |
| --- | --- | --- | --- | --- | --- |
| Persian | 14 / 6 / 1 | 8 / 12 / 1 | 12 | 15 | 18 |
| Arabic | 17 / 4 / 0 | 19 / 2 / 0 | 12 | 16 | 21 |
| German | 21 / 0 / 0 | 21 / 0 / 0 | 20 | 21 | 21 |
| English | 21 / 0 / 0 | 21 / 0 / 0 | 21 | 21 | 21 |
| **All, of 84** | **73 / 10 / 1** | **69 / 14 / 1** | **65** | **73** | **81** |
| Persian bills with every value right, of 3 | 0 | 0 | 0 | 0 | 1 |
| Seconds per photo (no graphics card) | 190 | 295 | not recorded | not recorded | not recorded |

- Persian: the date of the bill is wrong in 3 of 3 answers for both (25 Azar, 5 Dey, 14 Dey; 20 Dey, 20 Azar 1399, nonsense).
  `qwen2.5vl:7b` gave a wrong amount in all 3 (1,875,000, 182,500, 282,000) and in one answer a name written backwards. For the
  appointment it named Saturday or left out the day number in 3 of 3; `gemma3:12b` was right twice and said Monday once.
- Arabic: `gemma3:12b` gave 10 January instead of 15 January 3 times, and a reference number with a digit missing once.
  `qwen2.5vl:7b` had "Mansour Mansour" for the name twice.
- German and English: no error in 12 of 12 answers for each model.
- Doubtful: in one Persian answer `gemma3:12b` named only "Mrs Hosseini" (counted as missing, not wrong); `qwen2.5vl:7b` once
  told the patient to go to a hospital instead of bringing the insurance booklet (counted as wrong). One Arabic answer of
  `qwen2.5vl:7b` names the second amount (2130) as a bill that was paid already, which is garbled but not given as the sum to pay.
- The seconds are from a machine without a graphics card, the gemma4 photos were read on the test laptop: they cannot be compared
  with each other, and the gemma4 seconds were not recorded. gemma4 was also not asked wrong-or-missing; only "right" is comparable.

What it means for the choice of the picture model: for Persian photos `gemma4:12b` (15) and `gemma4:26b-a4b` (18) read better than
`gemma3:12b` (14) and clearly better than `qwen2.5vl:7b` (8), and `gemma4:e4b` (12) is not better than `gemma3:12b`; no model, old or
new, reads the Persian date of a bill safely. In Arabic only `gemma4:26b-a4b` (21) is better than the models of today (17 and 19),
while `gemma4:12b` (16) is not; in German and English all models are good. So gemma4 is a gain for pictures only from
`gemma4:12b` upwards and mostly in Persian, and the warning "check sums, dates and numbers in the letter itself" is needed for
every model.

If gemma4 is offered for pictures, its text has to say: check sums, dates and numbers in the letter itself.

## When Ollama is too old

Built on this branch. The app asks Ollama for its version before the download. If it is too old, nothing is downloaded and
the Model Hub says, in the language of the user: "This model needs a newer Ollama: version 0.30.9 or later. This PC has
version 0.17.1. Please update Ollama (ollama.com/download), then install the model again." `min_ollama` stands in
`backend/app/core/model_languages.json`. If Ollama does not say its version, the download starts as before.

## Measured video memory instead of the estimate

Built on this branch. The app estimates the memory of a model from its file (file + 15 %, at least 0.6 GB). For
`gemma4:e4b` that gives 7.1 GB, measured were 4.6 to 4.9. A card with 6 GB would be told "partly on the processor", although
the model fits.

- `backend/app/core/model_memory.json` names the measured models with the most they took (window 16384).
- It counts only for exactly these files and only on a graphics card of its own. Without one, on integrated graphics and on
  a Mac the estimate stays, also when a model is split between card and memory: none of that was measured.
- All other models are judged as before. `gemma4:26b` too: it is another file than the measured one.
- Not measured: a picture in the question. `gemma4:e4b` has a part of 1 GB for pictures. If it comes on top, a card with
  6 GB is too small, so measure this before gemma4 is offered for pictures on such a card.
- A new model gets a line only after a measurement: the number `nvidia-smi` shows with the model, less the one without it.

## Open before a change

1. `gemma4:e4b` with tools and the reminder line of the app: does it stay in the language of the user?
2. Pictures: the same 24 photos with `qwen2.5vl:7b` and `gemma3:12b` are done (see above), on a machine without a graphics card; once more on the test laptop, with seconds, for a fair comparison with gemma4.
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
- **B. Only as a choice.** gemma4 appears in the Model Hub, with a note for Persian and for photos, and for `gemma4:e4b` one
  about tools. The recommendation stays.
- **C. Recommend it.** gemma4 becomes the recommended model for PCs with 12 GB of video memory or more, after the open tests.
  From 8 to 11 GB, where it would be `gemma4:e4b`, only if it also passes the tools with the reminder line.
