# Local models measured on a Mac

The first numbers for the Mac tiers ("unified") of `backend/app/core/model_tiers.json`, from one Mac and only for the models that were
installed on it. Nothing was downloaded. The tier for Macs with 16 GB was changed afterwards, see the end of the page.

## What was measured (24 December 2026)

- **Mac:** MacBook with M5 (Mac17,3: 10 processor cores, 10 graphics cores), 24 GB of memory, macOS 27.2.1, on mains power.
- **App:** the signed StarkLLM 2.9.0-beta.2 with a test profile, German. Ollama 0.40.22, a window of 16,384 tokens (the app's choice).
- **Models:** `qwen3:8b`, the model the app chooses on this Mac (tier `unified_16` in that version, `unified_24` now), and `qwen2.5:1.5b` to compare; the app never
  chooses that one by itself. Both are Q4_K_M and ran completely on the graphics.
- **Tasks:** through the app's own API, without its window; letter and summary with temperature 0.
  - **Help:** "Wie füge ich ein Dokument hinzu?" with one passage of the German help.
  - **Letter:** "Wie viel muss ich bezahlen und bis wann?" about a PDF letter of one page (an invoice).
  - **Summary:** "Fasse dieses Dokument in höchstens zehn Sätzen zusammen." about a text of 2,000 words (from the German help).
- **Rounds:** three for each model, the median is shown. Before each round the model was out of memory (Ollama unloads it after 5
  minutes), so the first help question includes loading it, and the letter and the summary were really read, not taken from the cache.

## Speed

"First word" is what the user waits for. "Reads" and "writes" are Ollama's own counts, without loading the model.

| Model | Task | Tokens read | First word | Whole answer | Reads | Writes |
|---|---|---|---|---|---|---|
| `qwen3:8b` | Help, model not loaded | 498 | 3.3 s | 6.6 s | 472 tok/s | 21.2 tok/s |
| `qwen3:8b` | Help, asked again | from the cache | 1.4 s | 4.8 s | - | 20.5 tok/s |
| `qwen3:8b` | Letter | 3,693 | 13.7 s | 13.7 s | 329 tok/s | 19.4 tok/s |
| `qwen3:8b` | Summary | 5,116 | 19.7 s | 33.0 s | 282 tok/s | 17.2 tok/s |
| `qwen2.5:1.5b` | Help, model not loaded | 490 | 1.2 s | 1.7 s | 2,178 tok/s | 99.9 tok/s |
| `qwen2.5:1.5b` | Help, asked again | from the cache | 0.7 s | 1.1 s | - | 96.3 tok/s |
| `qwen2.5:1.5b` | Letter | 3,685 | 2.6 s | 2.6 s | 2,086 tok/s | 92.8 tok/s |
| `qwen2.5:1.5b` | Summary | 5,108 | 3.3 s | 8.3 s | 1,838 tok/s | 84.1 tok/s |

- The rounds were close together: the first word differed by at most 0.5 s within a row.
- The letter's answer appeared in one piece, so its first word and its end are the same moment.
- With `qwen3:8b` most of the wait is reading, not writing: about 11 of the 13.7 s for the letter and 18 of the 19.7 s for the
  summary. The letter has one page, but the app gave the model about 3,700 tokens.

## Memory

| Model | Ollama reports | Ollama, peak | App and engine, peak | Memory free, lowest |
|---|---|---|---|---|
| none loaded | - | 0.1 GB | - | 65 to 68 % |
| `qwen3:8b` | 6.5 GB | 9.1 GB | 0.9 GB | 33 % |
| `qwen2.5:1.5b` | 1.5 GB | 2.2 GB | 1.0 GB | 58 % |

- "Ollama reports" is the chat model alone. "Ollama, peak" is the resident memory of all its processes, with the search model (0.3 GB)
  that the letter and the summary need too; the highest of the three rounds. "Memory free" is from `memory_pressure`.
- **The Mac stays usable by these numbers:** in all 24 questions macOS reported normal memory pressure and wrote nothing new to the
  swap file. Nobody worked on the Mac meanwhile, so how it feels beside other work was not tried.
- 7.7 GB of swap were in use when the measurement began: 6.1 GB from before (two iOS simulators were running the whole time) and
  1.6 GB from a trial of this measurement. In that trial both chat models were in memory at once and the pressure was "warning".
  Right after a change of the model both stay loaded for up to 5 minutes.

## Quality, seen in passing

Not a quality test: one question for each task, nothing scored.

- Both models gave the right amount and the right date from the letter in every round. `qwen2.5:1.5b` wrote each time that the
  money goes to "your account" (it is the sender's).
- The summary of `qwen3:8b` was usable. The one of `qwen2.5:1.5b` began with "Of course, you can summarise this document" and repeated itself.

## What this says about the tiers

- `unified_24` on a Mac with 24 GB: `qwen3:8b` fits with room to spare. The cost is the wait before the first word of a question about documents.
- **Macs below 20 GB: calculated, not measured.** Ollama and the app together peaked near 10 GB here. On a Mac with 16 GB that would leave
  about 6 GB for macOS and all other programs, so memory pressure is likely there. A new installation on such a Mac therefore gets the
  small models of the tier `unified`, the same as a PC with 16 GB and no graphics card: `qwen3:4b-instruct` (in Persian and some
  other languages `gemma3:4b`) and `gemma3:4b` for images. Before, it got `qwen3:8b` and `qwen2.5vl:7b`.
- A fitting chat model of 3B or more that is installed already is still taken first, so `qwen3:8b` can also run on a Mac with 16 GB.
- **The memory for graphics:** `unifiedGraphicsMemory` (`desktop/hardware.js`) assumes two thirds of the memory up to 36 GB, 16.0 GB here. Metal
  on this Mac allows 17.8 GB (`recommendedMaxWorkingSetSize`), 74 %. The assumption is on the safe side here.

## Not measured

- The other models of the Mac tiers, because they are not installed here: `qwen3:4b-instruct`, `gemma3:4b` (`unified`),
  `qwen2.5vl:7b` (images, `unified_24`), `qwen3:14b` and `gemma3:12b` (`unified_32`).
- Macs with 8, 16, 32 GB or more, other chips, battery, and heat over a longer time.
