# Speed on slow PCs and model choice by language (2.10)

Status: **design**, 25 December 2026, with the state of each part on 29 December in section 10. Line K. Every fix below is its own small pull request
with tests, and every speed fix is measured on the test PC (RTX 3060, and its 8 GB sandbox without a graphics card)
before and after, before it is merged.

Owner decisions this design follows (24–25 December 2026):

1. All four speed fixes go into 2.10, each one measured first on the test PC.
2. The chat model is chosen by the language of the message, **only among models that are already installed**. The app
   never downloads a model by itself; when a better model for that language is not installed, it may only suggest it.
3. The embedding (search) model is tested: `embeddinggemma` against `qwen3-embedding`, retrieval quality in all app
   languages. The winner, if any, is for new installs first; existing users are re-indexed in the background later.
4. `backend/app/core/model_tiers.json` stays as it is. A measured result that speaks for another model per language goes
   to the owner as a decision first; it is not changed in a pull request of this line.

Rules that hold everywhere below: uncensored models (`model_list.is_uncensored`) are never chosen automatically; cloud
models are never chosen automatically; a model the user picked is never replaced behind their back; nothing new leaves
the PC (no new network connection: every request below goes to the local Ollama only).

## 1. What a chat turn costs today

On a PC without a graphics card and with 8 GB, one chat turn can make up to ten model requests. The ones that matter for
speed (paths relative to `backend/app/`):

| Request | Model | When | Where |
|---|---|---|---|
| Query bridge (translate the question) | chat model | question in another script than the documents | `services/rag_service.py`, `services/query_bridge.py` |
| Question embedding, documents | embedding model | every turn with documents | `services/rag_service.py` |
| Question embedding, memory | embedding model | every turn with unpinned memories ("Use memory" is on by default) | `services/memory_service.py` |
| Question embedding, earlier chats | embedding model | "Look into earlier chats" on | `services/chat_recall.py` |
| Summary before the answer (catch-up) | chat model | older turns would leave the prompt unsummarised | `services/chat_compaction.py` `in_time` |
| **The answer** | chat model | always | `services/llm_service.py`, `api/chat.py` |
| Summary after the answer | chat model | history at the trigger share of the window | `services/chat_compaction.py` `schedule` |
| Memory suggestions | chat model + embeddings | every 5th message | `api/chat.py`, `services/memory_service.py` |
| Recall index sync | embedding model | after every answer with recall on | `services/chat_recall.py` |

Three effects make a slow PC much slower than the token speed alone (13–15 tokens/s for both 4B models):

- **The chat model's prompt cache is lost.** Ollama keeps one cache slot per loaded model (`OLLAMA_NUM_PARALLEL` 1).
  Every request to the chat model with another prompt (summary, bridge, suggestions) replaces the cached chat prefix,
  so the next answer reads the whole prompt again. At about 20 tokens/s of prompt reading, a 6000-token prompt is
  about 300 s.
- **The chat model is unloaded.** When the embedding model and the chat model do not fit together, loading one pushes
  the other out; and after 5 idle minutes Ollama unloads the chat model anyway. On a PC without a graphics card Ollama
  loads without memory mapping, so a cold load is slow.
- **Persian and Arabic text is counted too large for some models.** The estimate uses 1.2 characters per token for
  Arabic script (`services/context_budget.py`), which matches Qwen's tokenizer but is about 2.5 times too large for
  Gemma's; the correction from Ollama's real count may not go below 0.9 and ignores counts below half the estimate.
  With `gemma3:4b` (the small-PC model for fa, tr, ar, pt, hi, id, ja) a Persian chat looks full at about a third of
  its real size, so summaries (more chat-model requests, see above) come about twice as often as needed.

The 2.9.0 test runs saw exactly this: a 40-turn Arabic chat on the 8 GB sandbox waited 212 s for one answer (window
8192, chat model and embedding model swapped), and qwen3:8b on the same sandbox took minutes per answer from turn 11.

## 2. Measuring first (pull request K1, before any fix)

Each fix is judged by the same numbers, so the first pull request only records them; it changes no behaviour.

- `services/model_window.note_call` records per request, besides the load time and prompt size it has today:
  `prompt_eval_duration`, Ollama's cached-token count where it reports one (`prompt_eval_cached_count`), `eval_count`,
  `eval_duration`, and the **kind** of request (`answer`, `summary`, `bridge`, `suggest`, `keep`). Only sizes and times,
  never text.
- Embedding requests are counted the same way (model, number of texts, load time), so a test sees how often the
  embedding model was loaded and how often the same question was embedded.
- `eval/long-chat/run.py` writes per turn: seconds to the first word, cold loads (load time ≥ 1 s), **full re-reads**
  (answer requests whose cached part is below half of the prompt), embedding requests, and side requests between two
  answers. `summary.md` gets one line per chat with median and worst first-word time, re-reads and loads per 30 turns.

Metrics for every fix (the same script, one change at a time, two runs each):

| Metric | Source |
|---|---|
| Seconds to the first word: median and worst, per chat | runner |
| Full re-reads per 30 turns | `model_calls` (cached share) |
| Cold loads of the chat model per 30 turns | `model_calls` (load time) |
| Embedding requests per turn | `model_calls` |
| Peak memory of Ollama's runner, free memory | `/api/ps`, Task Manager counters on the test PC |
| Quality gate: long-chat points and recall turns, everyday kit in fa, ar, de | `eval/long-chat`, StarkEval |

Target on the 8 GB sandbox: no turn above 180 s to the first word in a 30-turn Arabic chat, and at most one full
re-read per summary. A fix that makes any quality gate worse is not merged.

## 3. The four speed fixes

### F1. Side requests stop throwing away the chat's cache (pull request K2)

- **Summary shares the chat's prefix.** Today the summary is a fresh prompt (`chat_compaction._ask_model`). It is sent
  as the chat's own messages (system part, summary, history) with the instruction to summarise as the last message,
  so the model reads only that instruction and the chat's prefix stays cached for the next answer. Where the turns to
  fold are not all in the prompt (they were left out), the current fresh prompt stays.
- **On a small PC** (`small_cpu.active()`): the catch-up summary before the answer is made **after** the answer
  instead (the oldest turns are still reachable through `earlier_messages`); memory suggestions and the recall index
  sync wait until the chat has been idle for some minutes (a background timer that is cancelled by the next question),
  instead of running every 5th message and after every answer.
- Not on PCs with a graphics card or Macs: there the requests are fast and unchanged.
- Tests: a fake Ollama with one cache slot counts the prompt tokens read anew per answer; with the change a 30-turn
  chat on the small profile has at most one full re-read per summary. The idle timer is tested with a fake clock.
- Risk: summaries arrive a little later on small PCs. The meter already shows when a summary is pending.

### F2. One embedding per question (pull request K3)

- A question is embedded once per turn, not up to three times: `llm_service.generate_embeddings` keeps the last few
  `(model, text) → vector` results for a short time (seconds, in memory, never written). The three callers (documents,
  memory, earlier chats) then share one request.
- On a small PC, the memory search embeds the question only when the embedding model is loaded already or the turn
  embeds for documents anyway; otherwise it uses the pinned memories and the search by words.
- Builds on, and does not replace, open pull request #894 (when the chat model and the embedding model are seen to
  unload each other twice in a row, questions are searched by words while the chat model is loaded). K3 is written
  so that it merges cleanly before or after #894; the coordinator decides the order.
- Tests: three searches of one turn make one embedding request; a different question makes a new one; the cache
  expires; nothing is cached for a cloud or remote embedding endpoint.
- Measure: embedding requests per turn (target 1), chat-model cold loads per 30 turns.

### F3. The chat model stays loaded on small PCs (pull request K4)

- `model_stay.keep` refuses exactly on the PCs that need it (free memory below 2 GB or 12 %). On `small_cpu.active()`
  the answer request itself carries `keep_alive` (30 minutes), and the window's "chat is open" ping keeps it while
  the chat is open. When the chat window closes or the user is idle for `model_stay.IDLE_SECONDS`, nothing is asked
  for and Ollama's own timer applies again.
- `keep_alive` is a per-request value; it does not stop Ollama from unloading the model when another one needs the
  memory, so it cannot starve a picture model or the embedding model.
- Not in this fix: memory mapping (`use_mmap`) for CPU loads. It is a load option that must then be sent on every
  request to that model; it is measured on the test PC first (cold and warm load seconds, page-outs) and becomes its
  own pull request only if it clearly helps.
- Tests: the payload of an answer on the small profile has `keep_alive`; on other PCs it has none; `model_stay` still
  never loads a model.
- Measure: cold loads after a 6-minute pause (target 0), free memory while idle.

### F4. Persian and Arabic counted right per model family (pull request K5)

- `context_budget.estimate_tokens` takes the model into account where it is known: a table of characters per token per
  tokenizer family (`gemma`, `llama`, `qwen`, other) and script. Arabic script stays at 1.2 for Qwen and for unknown
  models (the safe side); Gemma and Llama get the value measured on the test PC (expected around 2.5–3).
- The correction from Ollama's real count may go lower (0.5 instead of 0.9) once at least three real counts of that
  model and script agree, and the "less than half the estimate means only the uncached part was counted" rule is
  checked against current Ollama, whose `prompt_eval_count` includes cached tokens.
- The numbers come from the test PC, not from papers: for the same Persian, Arabic, Turkish and Hindi texts, Ollama's
  `prompt_eval_count` with `gemma3:4b` and `qwen3:4b-instruct` (no download needed: both are installed there).
- Tests: the table per family; a Persian chat on a Gemma model is counted at the measured rate; Qwen unchanged; the
  floor of the correction; an unknown model keeps today's estimate.
- Risk: a prompt larger than the window. Ollama then cuts the oldest messages itself. The long-chat recall turns in fa
  and ar are the gate.

## 4. The slow-PC findings of the 2.9.0 tests (approved for 2.10)

These came out of the final 2.9.0 runs and were put into 2.10 by the owner.

- **S1. The page waits too long while the engine reports "the model is loading".** Every status note resets the
  page's 180-second watch (`frontend/src/App.jsx`), and the engine sends one every 20 s while a model loads, so the page
  may wait for many minutes. Change: status notes still keep the page waiting, but only up to the engine's own longest
  wait for a first word (600 s); then the answer is stopped with the usual slow-answer note, and what was written
  stays. The loading note shows how long it has been waiting. Pull request K6 (frontend only, texts in all languages).
- **S2. qwen3:8b on an 8 GB PC without a graphics card.** It is not the recommendation there, but the model manager
  still lets it look like a normal choice, and answers take minutes from about turn 11. Change: on such a PC its card
  says it will be slow here and names the model that fits (the existing "fit" assessment in `services/model_fit.py`
  gets a "slow" level for CPU-only PCs where the model and its window leave less than the needed memory). No model is
  removed or switched. Part of K6 or its own small pull request.
- **S3. Persian on small PCs.** gemma3:4b writes Persian more naturally but forgot more in the very long chats (recall
  4/2/3/3 against 5/5 for qwen3:4b-instruct). The Persian choice is measured again in 2.10 with both measures (letters
  and long-chat recall) on the final 2.10 build; the result goes to the owner together with the T2 decision (section 7).
- **S4. The search model is weak outside English** (`nomic-embed-text`): section 6.

## 5. Model choice by the language of the message (pull request K7)

Today the chat model is chosen once, at the first start, by the language of the app's menus (`desktop/models.js`,
`model_fit.recommendation` with `text_by_language`). Someone with German menus who writes Persian gets the model that
writes Persian worse.

### Rule

For each chat question, `api/chat.py` already knows the language of the message (`message_language`, `chat_language`).
A new `services/model_route.py` decides, after `_chat_model` and before the not-installed fallback:

1. Only when the chosen model is one **the app chose**: the account's default model is the tier's own text model or one
   of the tier's `text_by_language` models (`model_tiers.json`). A model the user picked themselves (any other name,
   or one chosen in the model picker for this chat) is never replaced.
2. Only for the local Ollama: not with another provider, a custom address, compare mode or a question from the phone
   whose model runs elsewhere.
3. The language must be sure: the message is long enough for `language_detect` to be confident, or the chat's
   language is known from earlier turns. Short messages ("ok", "and the second one?") keep the chat's model.
4. The candidate is the tier's `text_by_language` entry for that language, or the tier's own text model when the
   language has no entry (so a Persian chat on a German PC goes to gemma3:4b, and an English chat on a Persian PC goes
   back to qwen3:4b-instruct). Nothing outside the tier's list is ever a candidate.
5. The candidate must be **installed** (Ollama's `/api/tags`), fit this PC (`model_fit.assess`), not be uncensored, not
   be a cloud model, and not be graded "poor" in that language (`model_languages.json`).
6. Turns that need tools keep a model with tools: web tasks, n8n, the user's MCP tools, and any turn where the chat
   model would get tool definitions (`model_languages.tools`). gemma3:4b has none.
7. **Once per chat.** The route is decided on the first turn where the language is sure and stored with the chat; later
   turns keep it unless the user writes several turns in a row in another language. This keeps the model loaded on
   slow PCs, where a switch costs a cold load (tens of seconds) and, with 8 GB, unloads the other model.

When the better model is not installed, nothing is downloaded. The chat may show a one-time hint ("A model that writes
Persian better can be installed in the model manager"), at most once per language per user, dismissible. The hint
links to the model manager; the download starts only from the user's click there.

### What the user sees

- A short line in front of the first routed answer of a chat, like the existing notice for a missing model
  (`model_choice.notice`): "Answered by gemma3:4b, which writes Persian better on this PC." Texts in all app languages.
- A switch in Settings > Chat: "Choose the model by the language of my message" (on by default). Off: today's behaviour.
- The model shown for the answer (and on the health page) is the one that answered.

### Tests

Table tests in `backend/tests/test_model_route.py`: German default + Persian message + gemma installed → gemma; same
without gemma installed → default, hint once; user-picked model → never routed; uncensored or cloud candidate → never;
tool turn → tool model; short message → chat's route; language switch for one turn → no switch; tier without
`text_by_language` (12 GB, 24 GB cards) → unchanged; the setting off → unchanged. A test reads `model_tiers.json` so a
later change to the tiers changes the routes without code.

## 6. Embedding model test (pull request K8, a measurement)

The harness exists: `eval/retrieval/same_lang.py` measures, for the model-compare pack in ten app languages, whether
every piece an answer needs reaches the prompt, through the real retrieval path, and already takes several embedding
models (`--models`). It compared `nomic-embed-text`, `bge-m3` and `qwen3-embedding:0.6b` in 2.8.1 (74, 77 and 79 of 93
questions with every needed piece).

K8 adds:

- `embeddinggemma` as a model, with its task prefixes (query and document), and `qwen3-embedding` with its query
  instruction; each model also once without prefixes, so we know what the prefixes are worth. The engine today sends
  no prefixes; if the winner needs them, the switch includes them (`llm_service`, one table per model family).
- A Portuguese pack (the eleventh app language), built from the existing packs like the others.
- Per language: questions with every needed piece, hit@3 of the first needed piece, and the time to embed the pack
  and one question on the CPU, plus the loaded size of the model (`/api/ps`).

Decision rule (proposed): a model replaces `nomic-embed-text` for new installs only if it is better in total, worse in no
language by more than one question, and fits next to the 4B chat model in 8 GB (measured). The switch itself (new
default, background re-index for existing users, a search that keeps working while it re-indexes) is a later pull
request, after the owner has seen the numbers.

Models needed on the test PC: `embeddinggemma` (about 0.3 GB) and `qwen3-embedding:0.6b` (about 0.6 GB). A download on
the test PC needs the owner's yes first.

## 7. The T2 finding and the owner's decision

The everyday-kit run T2 on the 8 GB sandbox found qwen3:4b-instruct writing better letters than gemma3:4b in Arabic,
Japanese and German (+14 to +20 points). German already got qwen3:4b-instruct; Arabic and Japanese were mapped to
gemma3:4b in `text_by_language`.

**Decision (owner, 25 Dec 2026): option 1.** On small PCs (tiers cpu, gpu_8, unified) new installs in Arabic and
Japanese get qwen3:4b-instruct: `ar` and `ja` leave `text_by_language`, and qwen3:4b-instruct's Arabic grade becomes
usable, with the T2 result in its reading (`eval/model-languages/reading.json`). Whoever has gemma3:4b keeps it (a model
the user has is never changed). Persian, Turkish, Portuguese, Hindi and Indonesian stay on gemma3:4b.

Release check before 2.10 (job K-R1): one long Arabic and one long Japanese chat on the final 2.10 build with
qwen3:4b-instruct, long-chat recall included. If either clearly forgets more than gemma3:4b did, the owner decides
again before the release.

The routing of section 5 follows the tiers file: with `ar` and `ja` gone from `text_by_language`, their candidate is the
tier's own model. For a user who has both models and whose chats use gemma3:4b, an Arabic message would then move to
qwen3:4b-instruct; to keep "whoever has gemma3:4b keeps it" also there, routing acts only for the languages named in
`text_by_language`, and only away from the tier's own model (change in K7).

## 8. Order of the pull requests

| PR | Content | Measured on the test PC | Depends on |
|---|---|---|---|
| K0 | this design | - | main |
| K1 | numbers per request and per turn, runner columns | baseline run | main |
| K2 | F1 side requests | before/after, 30-turn ar, de, fa chats | K1 |
| K3 | F2 one embedding per question | before/after, with documents and memory | K1; #894 either order |
| K4 | F3 keep the model loaded | pause test | K1 |
| K5 | F4 token count per family | token counts first, then before/after | K1 |
| K6 | S1 page wait, S2 slow model card | screenshot, loading test | main |
| K7 | model choice by message language | everyday kit with a German-menu account writing fa | main |
| K8 | embedding test | the test itself | main |

Each speed pull request stays a draft until its before/after numbers are in its description. The measurement jobs for
the test PC are written separately with exact commands, data and what to record.

## 9. Open points

- Why Ollama evicted the chat model in the sandbox (memory, or a limit of one loaded model): read from the sandbox's
  Ollama log in the baseline run. If it is a limit, starting Ollama with a higher limit is a separate, small change for
  the Ollama that StarkLLM starts itself.
- An 8-bit key/value cache (`OLLAMA_KV_CACHE_TYPE=q8_0`) would halve the cache memory and let both models fit; it is a
  global Ollama setting and is measured (speed on the CPU, quality) before it is proposed.
- `num_thread` for hybrid Intel processors: unknown gain; measured only if the test PC has such a processor.

## 10. State on 29 December 2026

| Part | Pull request | State |
|---|---|---|
| K1 numbers per request and per turn | #997 | main merged; ready |
| F1 side requests (K2) | #1028 | main merged; recall before/after on the test server (long chat L01, same machine and image) |
| F2 one embedding per question (K3) | #1022 | main merged; ready (every search gets the same vector as before: answers unchanged) |
| F3 keep the model loaded (K4) | #1023 | main merged; ready (only how long Ollama keeps the model) |
| F4 token count per family (K5) | not opened yet | local branch, waits for the test PC's after-run |
| S1 page wait (K6) | #1001 | main merged, with the minutes of loading in the note; ready |
| K7 model choice by message language | #1025, #1032 | merged |
| K8 embedding test | #1029 | main merged; ready |
| Prompt read anew per turn (K11, K12) | #1121 | merged |
| Summary before the answer on small PCs | #1134 | merged |

The after-runs on the test PC (K-T3) have not been made yet. F2 and F3 change no answer, and each has a test that fails
without it; their speed on the test PC is measured when it is free, as in section 8. F1 changes the summary request,
so it was measured for recall before and after on the test server instead.
