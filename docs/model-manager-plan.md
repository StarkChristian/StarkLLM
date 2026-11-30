# Plan: the "Models" section

Status: **plan, three points open for the owner** (30 November 2026, after 2.7.0; see [Open and answered](#open-and-answered)):
abliterated models, administrator-only install and delete, GGUF only in the first version. Nothing of these three is built.
Only plain bug fixes go on.

The goal: a person who knows nothing about AI models opens Settings › Models, sees which models really run on this PC
and how fast, reads what each is good and bad at, presses Install, and can use it. Nothing about the PC is sent anywhere.

Decisions by the owner (30 November 2026):

1. Hardware first: video memory, memory, disk, NPU. Only models that really run are recommended, with a speed estimate.
2. A curated, signed catalog that is updated with releases: size, languages, strengths and weaknesses, license.
3. Sources: the Ollama library and Hugging Face. Only safe formats (GGUF, safetensors; never pickle), checksum verified.
4. Download with progress and resume, then automatic setup.
5. Abliterated models only in a separate "Advanced" part with a clear warning, never recommended automatically.
   **Open, owner decision:** his agreement rested on a wrong summary and is asked again.

The NPU (#195) is not used here for now. The section shows it when that work reports one, and does not count it in the
hardware rules.

## What exists

| Part | File | What it does |
|---|---|---|
| Hardware detection | `desktop/hardware.js` | at every start: memory, NVIDIA cards (nvidia-smi), other cards (registry), integrated graphics Ollama uses (`igpu.js`), free disk space of the Ollama models folder; writes `data/hardware.json` |
| Fit rules | `backend/app/services/model_fit.py` | reads that file (or detects itself), `assess()`: good / tight / no with a reason code |
| Tiers | `backend/app/core/model_tiers.json`, `desktop/model-tiers.js` | one chat and one image model per tier (processor, 6, 11, 20 GB video memory) |
| Catalog | `RECOMMENDED_MODELS` in `llm_service.py` | 12 models hard-coded in Python; the translations by name in `ModelHubModal.jsx` |
| API | `backend/app/api/models_router.py` | `/models`, `/models/detailed`, `/models/catalog`, `/models/hardware`, `POST /models/pull`, `DELETE /models/{name}` |
| UI | `ModelHubModal.jsx`, `ModelFitBadge.jsx`, `ModelIntro.jsx`, `utils/modelFit*.js`; Settings › Model Settings | recommended and installed models, fit badge, progress with time left, a field for any Ollama tag |
| First start | `desktop/models.js`, `desktop/engine.js` | chooses from installed models, downloads the missing ones; skips names such as "abliterated" |
| A verified download | `services/reranker.py` | pinned revision, size and SHA-256 per file, netguard, offline refusal: the pattern to reuse |

So the fit rules, the detection and a first dialog exist. This plan extends them and adds no second system.

### Found while reading (fixed first, PR 1)

From reading the code; each gets a test that fails before the fix.

- **A failed download looks like success.** `ModelHubModal.jsx` throws Ollama's error inside the `try` that catches bad
  JSON lines. The error ends in the console, then the "installed successfully" message appears and the model is selected.
- **"Installed" is wrong for other sizes.** `get_recommended_catalog()` compares only the part before the colon:
  with `qwen3:4b` installed, `qwen3:14b` counts as installed. The "Active" mark in the dialog has the same fault.
- **The network log can name the wrong host.** Ollama accepts names such as `hf.co/owner/repo:tag` or another
  registry's address. The field takes any name, and the pull is always recorded as `registry.ollama.ai`. The fix
  corrects the log; refusing other registries (below) changes what users can do, so it is a proposal for PR 5.
- **Any signed-in account can download and delete models** that all accounts share. (Open, owner decision: a limit changes
  what existing accounts can do.)
- **The free disk space is the one of the app start**, so after a few downloads the fit rules use a number that is too
  large.
- Success and delete messages in the dialog are English only.

Corrected after the first version of this plan: a 16 GB card gets the 8B model on purpose (`model_tiers.json` and its
test say "12 to 16 GB: 8 to 9B"), so that is a decision and no fault. It changes only together with the computed
recommendation and measurements (PR 3).

## What was checked on 30 November 2026

Tried on the Linux test server with a throwaway Ollama 0.40.15 container (processor only), removed afterwards:

| Question | Result |
|---|---|
| Does closing the connection stop a pull? | Yes. The folder stayed at 53 MB, six seconds later too. |
| Does a second pull resume? | Yes: it continued at 55.3 MB of 522.6 MB. |
| Does Ollama pull from Hugging Face? | Yes, `hf.co/Qwen/Qwen3-0.6B-GGUF:Q8_0`, also after an interruption (continued at 28.7 MB of 639.4 MB). It chatted at once; template and license came with it. |
| Can we tell which file is installed? | Yes. `/api/show` names the model file as `FROM .../blobs/sha256-<digest>`, for both sources the digest in the registry's manifest. The digest in `/api/tags` was the SHA-256 of the manifest. |
| Is the Hugging Face file digest the one Ollama installs? | Yes: the Hugging Face API's `lfs.oid` for that file equals the installed digest. |
| Can a GGUF file be imported? | Yes: `POST /api/blobs/sha256:<digest>`, then `/api/create` with `files`; it chatted. A wrong digest was refused (HTTP 400). |
| Are parts kept after an Ollama restart? | In this one try yes (7 parts before and after). The plan does not depend on it. |

Read from the services: Hugging Face files answer byte ranges (206); the download host is a CDN (`us.aws.cdn.hf.co` on
this day), not `huggingface.co`. Ollama's manifests give sizes and licenses without an account.

Not checked: an Ollama download on Windows with the engine in Docker, gated Hugging Face models (they are excluded), real
speed on any graphics card, and older Ollama versions. PR 5 tests on Windows and sets the minimum Ollama version.

## Catalog

One file, `backend/app/core/model_catalog.json`, replaces `RECOMMENDED_MODELS`. `model_tiers.json` goes away once the
recommendation is computed from the catalog (PR 3). The desktop app reads the same file for the first start.

```json
{
  "format": 1,
  "serial": 2026120101,
  "published": "2026-12-01",
  "models": [
    {
      "id": "qwen3-8b",
      "title": "Qwen 3 (8B)",
      "publisher": "Alibaba (Qwen)",
      "role": ["chat"],
      "source": { "type": "ollama", "name": "qwen3:8b" },
      "quantization": "Q4_K_M",
      "params_b": 8.2,
      "active_params_b": 8.2,
      "download_bytes": 5230000000,
      "model_digest": "sha256:<64 hex digits>",
      "context": { "max": 40960, "bytes_per_token": 147456 },
      "license": { "id": "Apache-2.0", "url": "https://www.apache.org/licenses/LICENSE-2.0", "commercial": "yes" },
      "languages": { "good": ["en", "de", "zh"], "usable": ["fa", "ar"] },
      "strengths": ["documents", "many_languages"],
      "weaknesses": ["no_images"],
      "capabilities": ["tools", "thinking"],
      "section": "standard",
      "quality": { "chat": 70, "evidence": "eval/<run>" },
      "min_ollama": "<version tested>"
    }
  ]
}
```

(The languages and the quality value above are placeholders, not a judgement.)

- **source**: `{ "type": "ollama", "name": "qwen3:8b" }` or
  `{ "type": "huggingface", "repo": "Qwen/Qwen3-8B-GGUF", "revision": "<commit>", "file": "Qwen3-8B-Q4_K_M.gguf", "tag": "Q4_K_M" }`.
- **model_digest**: SHA-256 of the model file, checked before and after the download. Further layers that change what
  the model does (image projector, template, parameters, adapter) are pinned in `layers` as `{ type: digest }`.
- **section**: `standard` or `advanced`. Only `standard` can be recommended; the code checks it and so does a test.
- **strengths, weaknesses**: codes from a fixed list (`documents`, `images`, `fast`, `careful`, `code`, `maths`,
  `many_languages`, `small_vocabulary`, `slow_without_gpu`, `no_images`, `weak_in_languages`, `no_tools`, `thinks_long` ...).
  Each code is one sentence in all languages, so a new model needs no new translation and nobody writes advertising text.
- **languages, quality**: only with a measurement. The evaluation is the existing scenario set (R4) and `eval/`; a model
  that was not measured says "not measured by StarkLLM yet" and is never the recommended one.
- **license.commercial**: `yes`, `conditions` or `no`, shown next to the license name. Wording taken from the license; no
  legal advice. A model whose license we could not read is not listed.

### First models

The curated list is decided in PR 3 after measuring. Candidates whose manifest exists today (size from the manifest):

| Model | Download | Role |
|---|---|---|
| qwen3:4b / 8b / 14b | 2.5 / 5.2 / 9.3 GB | chat (already in the app) |
| qwen3.5:4b / 9b / 27b | 3.3 / 6.6 / 17.5 GB | chat and images |
| gemma4:e4b / 12b | 6.6 / 8.0 GB | chat and images |
| qwen3-vl:8b | 6.2 GB | images |
| ministral-3:8b | 6.0 GB | chat |
| gpt-oss:20b | 13.8 GB | chat, reasoning |

The license layer in the registry says Apache 2.0 for qwen3:4b, qwen3:8b, qwen3.5 (all three), gemma4 (both), qwen3-vl:8b, ministral-3:8b and
gpt-oss:20b; qwen3:14b is still to be read. Existing entries with their own license terms (Gemma 3, Llama 3.2) keep their
entry only with that license shown.

### Signature and updates

- Signed with **Ed25519**: `model_catalog.json.sig` is the signature over the exact bytes of the file. The public key is
  in the code, twice (engine: `cryptography`, already a dependency; desktop: Node's `crypto`). Two keys are accepted, so a
  key can be replaced: the one in use and a reserve.
- The private key is kept like the release signing key: not on the server, not in the repository, not in CI. Signing is
  one script, `desktop/build/sign-catalog.js`, run on the owner's PC with the release. CI only verifies.
- The app ships the catalog of its release. An unsigned, changed or malformed file is refused with a clear message, and
  the section then shows the installed models only. There is no setting to skip the check.
- **Updates come with app releases.** As a later option (PR 9): a "Look for a newer list" button that fetches the two files
  of the newest release from `github.com`, only on click, off while fully offline. It accepts only a valid signature and a
  **higher serial** than both the shipped and the stored one, so an old list cannot be played back.
- A catalog holds data only. Names, digests and hosts are checked against strict patterns; no HTML, no URLs other than
  the license link (https, opened in the user's browser).

## Hardware rules

The rules in `model_fit.py` stay; three things change.

1. **Memory for the conversation is calculated per model.** Today it is 15 % of the file. StarkLLM asks for up to 16,384
   tokens of context, and Qwen 3 8B needs 36 layers × 8 heads × 128 × 2 (key, value) × 2 bytes = 147,456 bytes per
   token: about 2.4 GB at 16,384 and 1.2 GB at 8,192, against the 0.8 GB assumed. New rule:
   `file + bytes_per_token × context + 0.5 GB`, with the context StarkLLM would use for that model. Without
   `bytes_per_token` (models not in the catalog) the 15 % rule stays. PR 211 (context per model) touches the same numbers,
   so PR 2 comes after it or uses its function.
2. **The recommendation is computed**, not read from a tier table: among `standard`, measured models with fit "good" and
   room for the context, the highest quality for the role; a model with fit "tight" only when none is good, and it says so.
   For a 16 GB card this may give a larger model than today's tier; that needs the measurements first.
3. **Free memory** (video and main) is a warning ("close other programs"), not a reason to refuse: it changes all the time.

What the present rules say (`model_fit.assess`, run for this plan; 4-bit models; video memory / memory in GB):

| Download | no card, 8 | no card, 16 | no card, 32 | 6/16 | 8/16 | 12/32 | 16/32 | 24/64 |
|---|---|---|---|---|---|---|---|---|
| 2.5 GB (4B) | good | good | good | good | good | good | good | good |
| 5.2 GB (8B) | no | slow | slow | split | good | good | good | good |
| 6.6 GB (9B) | no | slow | slow | split | good | good | good | good |
| 8.0 GB (12B) | no | slow | slow | split | split | good | good | good |
| 9.3 GB (14B) | no | slow | slow | split | split | good | good | good |
| 13.8 GB (20B) | no | no | slow | split | split | split | split | good |
| 17.5 GB (27B) | no | no | slow | no | split | split | split | good |

The stricter context rule moves some borders down (8B on 8 GB, 14B on 12 GB); PR 2 puts the new table in its description.
Integrated graphics count with the memory share `igpu.js` allows. Multiple cards: the largest one counts, as today.

Quantizations: the catalog has one per model, normally **Q4_K_M** (what Ollama ships). Two further ones are possible where
the publisher offers them: Q8 for PCs with room, offered only when the fit is "good"; smaller than Q4 is never offered. The
user sees "smaller" and "larger, more exact", with the letters as a detail.

Disk: `download + 2 GB` must be free where Ollama stores models, checked before the start and again while downloading
(the part files of an interrupted download count as already there when Ollama reports them).
`desktop/hardware.js` refreshes the free space when the page opens, not only at start. When that folder cannot be seen
(an Ollama on another PC), the check is skipped and the page says so.

### Speed estimate

Two values, and the page always says which one it shows:

- **Estimate** before the model was used: `memory bandwidth ÷ bytes read per token × 0.6`, shown as a word and a range
  ("fast, about 20 to 40 tokens per second"). Bandwidth comes from a table of common cards by name in the app; for unknown cards and the processor only the
  word is shown (fast / usable / slow). Bytes per token use `active_params_b`, so mixture models are not judged too slow.
  The factor 0.6 is a starting value; PR 4 compares it with real runs before it is shown.
- **Measured**: Ollama returns `eval_count` and `eval_duration` with every answer. The median of the last answers per
  model is stored on this PC (model, tokens per second, nothing about the chat) and replaces the estimate. Measured values
  of one model also correct the estimates of the others on the same PC.

No benchmark runs by itself. "Measure now" (a short fixed prompt) is a click after the installation.

## Download

One path for both sources: the local Ollama downloads, StarkLLM checks. It is tested above, needs no second copy on the disk,
resumes, and works with the engine on Windows and in Docker. A download of our own (as in the reranker) would need the space
twice and its own resume code, so it is not built.

1. **Before**: administrator, not fully offline, Ollama reachable and new enough, disk space, fit (a model with fit "no" can
   be installed only from the "All models" view after a confirmation that says why).
2. **Check the source**: fetch the manifest (`registry.ollama.ai/v2/library/<name>/manifests/<tag>` or
   `huggingface.co/v2/<repo>/manifests/<tag>`) and compare the layer digests with the catalog. Different: "The publisher
   changed this model since our list was checked. Update StarkLLM." Nothing is downloaded.
3. **Pull** as a background job in the engine (not tied to the browser tab): `POST /models/jobs`, `GET /models/jobs`,
   `POST /models/jobs/{id}/pause|resume|cancel`. One download at a time, the others wait.
   - progress: bytes, percent, time left (the existing tracker);
   - pause and app close: the connection to Ollama is closed, the part files stay; resume pulls again. Jobs are stored in
     `data/model_jobs.json` and offered again at the next start ("Continue the download?"), never continued by themselves
     on a metered connection or after the user paused;
   - network errors: retries with growing pauses, as in `engine.js`;
   - cancel: closes the connection and forgets the job. Ollama has no request for deleting part files; if they stay, the
     page says so with the size, and the next install of that model uses them. StarkLLM does not delete in Ollama's folder.
4. **Verify**: read the installed digest from `/api/show`, compare with the catalog. Different: the model is deleted through
   Ollama and the job fails. Ollama itself checks each layer against the manifest; step 2 and 4 bind the manifest to our list.
5. **Set up**: the capabilities from `/api/show` (chat, images, tools, thinking) are stored; one short test answer with a
   time limit; then "Use for chat" or "Use for images". The chat model in use is changed only by that click.
   If the test answer fails for lack of memory, the page says so and offers the next smaller model.

Models outside the catalog stay possible in "All models" (the present field), as **unverified**:
`name[:tag]` of the Ollama library, or `hf.co/<owner>/<repo>[:<quantization>]`. Other registries and addresses are refused
(today they are accepted). The same limits apply: manifest first, only GGUF layers, license shown, disk and fit checked. The
digest is recorded after the download and shown, because there is no list to compare with.

**Search in Hugging Face is not part of this plan**: it would send what the user types, and its results are not curated.

## Safety rules

| Rule | How it is enforced |
|---|---|
| Only GGUF (and safetensors as a format without code); never pickle, `.bin`, `.pt`, archives | an allow-list on the manifest's layer types and, for Hugging Face, on the file name; the GGUF magic is Ollama's check on import |
| Safetensors | allowed by the rule, **proposal: not offered in the first version** (open, owner decision: narrower than his): Ollama's current safetensors import is tied to MLX quantization, and GGUF exists for the models considered. The message says so |
| No remote code | StarkLLM and Ollama run no Python of a model repository. Templates and parameters come with the model and are pinned for catalog models |
| Pinned files | the digest in the signed catalog; Hugging Face entries also pin the commit, and gated or private repositories are not listed (no tokens are stored) |
| License before download | name, link and "commercial use: yes / with conditions / no" on the card; a tick is needed where the license has conditions |
| Cloud models (`:cloud`) | never in the list; the existing offline and phone rules stay |
| Who may (open, owner decision) | install, delete, change the advanced switch: administrator (the first account). Choosing an installed model: everyone |
| A model file is still data read by a C++ program | GGUF parsers had security faults in the past. So: a minimum Ollama version, a hint when it is older, and no files from unknown addresses |
| Delete | a confirmation naming the model and size; the model in use and the search (embedding) model of an existing index cannot be deleted without choosing another first |

## Advanced: abliterated models

**Open, owner decision.** This part is a proposal and on hold: no catalog entries, no section, no warning text and no rule
about tools is built until the owner has decided again.

What they are: community copies in which the part of the model that refuses requests was weakened or removed. What users
gain: fewer refusals for legitimate subjects such as medicine, law or fiction. What they lose: the publisher's safety
training, and often some accuracy; nobody who published the original model checked the copy.

- A separate part, "Advanced: models without refusals", closed by default and reachable only after an administrator has
  switched it on once per installation, with the warning read and ticked. It is off for a new household member too: other
  accounts can choose such a model only if the administrator allows it ("also for other accounts", off by default).
- Never recommended, never in the first start, never chosen when another model is missing (`isModified` in `models.js`
  stays; the same list goes to the engine and the test covers both). Never sorted above a standard model.
- A lasting mark "Without refusals" on the card, in the model menu and in the chat header, in every language.
- **Tools, terminal, connections and web tasks are off with such a model.** Documents and web pages can hold
  instructions meant for the assistant. A model that refuses less is more likely to follow them, and those features act
  on the PC. Chat and questions about documents work. (Open, owner decision.)
- Detection for models the user installed elsewhere: the name pattern, or the base-model field of the GGUF when present. It is
  a hint and can miss renamed copies; the page does not claim otherwise.
- Same checks as for all models: GGUF, pinned digest, license, fit. At most three entries, each the abliterated copy
  of a model that is in the standard list, so the comparison is visible. Candidates to look at (by downloads on Hugging Face
  today; nothing about their quality was checked): `huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF`,
  `mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF`.
- Links, descriptions and examples stay neutral: no "uncensored" advertising, no example requests.

Warning text (English source; translated and reviewed like every text):

> **Models without refusals**
> These are changed copies of well-known models. Their publisher removed most of the safety training, so they answer
> requests that the original model refuses.
> - Answers can be wrong, harmful or illegal to follow, and sound just as sure as correct ones.
> - The company that made the original model did not check this copy.
> - You are responsible for what you ask for and how you use the answers. They are not suitable for children.
> - Tools, the terminal, connections and web tasks are switched off with these models.
>
> For letters and documents the recommended models are the better choice.
>
> ☐ I am an adult and have understood this.

## User interface

Settings › **Models**, a page of its own in place of "Model Settings" (its present options move to a part "Options"). The
model hub dialog becomes a shortcut to it (side bar, search, first start), so there is one place and one code path.

1. **This PC**: graphics card and video memory, memory, free disk, NPU ("not used for chat yet"), "Check again".
   "This information stays on this PC."
2. **Recommended**: one card for chat, one for images, each with a reason ("fits on your graphics card, leaves room for long
   documents") and the estimate. One button: Install, then Use.
3. **More models that run here**: the same cards, filter by use and by language; "slower" ones marked. Models that do not
   run are folded: "8 models need more memory", each with the reason.
4. **Installed**: size, in use for chat / images / search, measured speed, license, source, "checked" or "unverified",
   Use, Delete. Total disk use.
5. **Downloads**: progress, pause, continue, cancel; also a small line in the side bar while one runs.
6. **All models**: the field for a name, with the "unverified" note.
7. **Advanced**: as above.

The card: name, publisher, size, fit badge (existing), speed, "Good at" and "Weak at" (two or three sentences each from the
codes), languages, license, details (quantization, digest, source, context).

Keyboard and screen reader as in `docs/accessibility.md`: progress announced at most every 10 %, the fit never by colour
alone. A normal account sees the page without Install, Delete and Advanced and with "Ask the administrator".

## Languages

English source and the ten translation files in `frontend/src/i18n` (ar, de, es, fa, fr, it, ja, tr, zh; with English ten
interface languages), plus `desktop/locales` for new texts of the first start. Every code of strengths, weaknesses,
reasons and errors is one key; the translation check and a test (every code in the catalog has a text in every language)
run in CI. Model names, tags and digests are left-to-right runs inside Arabic and Persian text (`ltrRuns`); numbers and
sizes through `locales.js`. The catalog file holds codes only, so `check-languages.py` needs no exception.

## Privacy

No hardware data leaves the PC: the rules run in the engine, the catalog is a local file, and no request contains the
hardware, the user, the documents or a StarkLLM identifier. What a download reveals to its server is the same as for any
download: the IP address and which model. New rows in [privacy-network.md](privacy-network.md), the privacy page and the list of allowed hosts in the tests:

| What | Host | When | Feature | Offline |
|---|---|---|---|---|
| Check of the model's manifest (by the engine) | `registry.ollama.ai` or `huggingface.co` | Install pressed | `model_manifest` | refused |
| Model download by the local Ollama | `registry.ollama.ai` or, for Hugging Face models, `hf.co` / `huggingface.co`, and the file host each one redirects to | Install or Continue pressed | `model_download` (exists; host corrected) | refused, running jobs pause |
| Newer list (PR 9) | `github.com` and its file host | "Look for a newer list" pressed | `model_catalog` | refused |

Ollama downloads outside StarkLLM's network layer, as today: StarkLLM announces and records the host it asked for, and the
page says that the file host is chosen by the publisher's server. License links open in the user's browser.
The website's privacy page and `verify-privacy.md` get the same lines in PR 5.

## Tests

- **Catalog**: schema, patterns, unique ids, every code translated, only `standard` recommended, sizes and digests present;
  signature good / changed byte / wrong key / missing / older serial, in Python and Node with the same test vectors. CI
  fails when the catalog changed without a valid signature (a test key in pull requests, the real key on release).
- **Fit**: the table above as fixtures (no card 8/16/32, integrated, 6, 8, 12, 16, 24 GB; AMD; unknown card), new context
  rule, recommended model per profile, "never recommends fit no, unmeasured or advanced".
- **Download** against a fake Ollama and registry on this PC: progress, pause, resume, cancel, restart of the engine,
  network error, changed manifest (nothing pulled), wrong digest (deleted), disk full, offline, two jobs, not an
  administrator, names that point to other hosts, a layer type that is not GGUF.
- **UI**: failed pull is not success, installed by exact name, RTL runs, normal account, warning must be ticked.
- **Advanced**: not in the recommendation, the first start or a fallback; tools refused in the engine, not only hidden.
- **Network**: `test_network_layer.py` and `netguard.test.js` with the new hosts; the run with `--network none`.
- **Real runs before release**: a Windows PC without a graphics card and one with, engine native and in Docker, one
  Ollama and one Hugging Face model, interrupted once. Graphics-card runs are scheduled with the coordinator.

## Pull requests

In this order; each is small, tested and useful alone. Class as in `CHANGES.md`.

| PR | Content | Class |
|---|---|---|
| 0 | this plan | S |
| 1 | the faults found above, each on its own: failed pull and translated messages [2.7.1]; exact "installed"; host in the network log; free disk space of now. On hold: administrator for install and delete | F |
| 2 | fit rules: context per model, warning for free memory; new fixtures (after PR 211 or on its function, because both need the same context size) | F |
| 3 | catalog file, schema, Ed25519 check in engine and desktop, `sign-catalog.js`, codes and translations; the recommendation computed; `RECOMMENDED_MODELS` and tiers removed; first measured list | A |
| 4 | speed: measured values stored, bandwidth table, estimate compared with real runs | F |
| 5 | download jobs: manifest check, pause / resume / cancel, verification, setup; privacy rows; minimum Ollama version; Windows test | R |
| 6 | Settings › Models page; the model hub becomes a shortcut; downloads in the side bar | F |
| 7 | Hugging Face entries in the catalog (`hf.co/...` pulls with pinned digest) and unverified `hf.co` names | R |
| 8 | on hold (owner decision): Advanced part: warning, switch, marks, tools off, entries | R |
| 9 | not in the first version: "Look for a newer list" | R |

## Open and answered

Open, owner decision:

1. **Abliterated models**: everything about them (entries, section, warning, tools off).
2. **Install and delete for the administrator only.** To consider: on a PC that started without sign-up and got accounts
   later, nobody can sign in as the first ("local") account any more, so a plain rule would leave nobody who can install.
3. **GGUF only in the first version** (safetensors later).

Answered by the coordinator on 30 November 2026:

- **Catalog key**: on the owner's PC, used only with a release. The owner makes it; the pull request of the catalog brings
  the documented step and only a test key. No session creates the real key.
- **Measurements**: on the MSI laptop, only in a slot the coordinator gives.
- **Catalog updates**: only with app releases in the first version; PR 9 is not planned.
