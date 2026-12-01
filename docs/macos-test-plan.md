# StarkLLM for macOS: test plan

One row per feature of the Windows app. A row is **proven** only with a run that showed it on macOS; unit tests on Linux
do not count. This file is changed together with the tests.

Where: **CI** = GitHub's `macos-15` runner (Apple M1 virtual machine, 3 processors, 7.5 GB, no Metal), **Mac** = the owner's
own Mac, **ID** = only with a Developer ID signature (P2 of [macos-port-plan.md](macos-port-plan.md)).

State: **proven** (with the run), **partly** (what is missing is named), **failing**, **off** (switched off on macOS until
proven), **not tested**.

Runs: [R1](https://github.com/StarkChristian/StarkLLM/actions/runs/46516124657) the packed test app on macOS 15.8.2 (30 Nov 2026),
[R2](https://github.com/StarkChristian/StarkLLM/actions/runs/46515150525) all tests on macOS (30 Nov 2026), [R3](https://github.com/StarkChristian/StarkLLM/actions/runs/46521205774) all tests on macOS again (30 Nov 2026, PR 267),
[R4](https://github.com/StarkChristian/StarkLLM/actions/runs/46555374847) the scenarios daily, safety, privacy and endurance (1 Dec 2026, PR 276; privacy and endurance are red there),
[R5](https://github.com/StarkChristian/StarkLLM/actions/runs/46555380622) daily, safety and privacy (1 Dec 2026, PR 275; safety and privacy are red there, safety for a script error).

## Package and start

| Feature | What proves it | Where | State |
|---|---|---|---|
| Engine package without Homebrew, Docker or another Python | `smoke-engine.sh` with an empty environment | CI | proven R1 (370 MB, 764 MB unpacked, 9921 files) |
| Every program file: arm64, nothing from outside, built for macOS 14, signature intact | `check_macho.py` | CI | proven R1 (221 files of the engine, 237 of the app, 0 problems) |
| Nothing is written into the package or the app | file list before and after | CI | proven R1 |
| App out of the zip equals the signed app | `compare_trees.py`, `codesign --strict` | CI | proven R1 (14457 entries, 0 different; ad-hoc signature) |
| Hardened runtime | signature flags of app, helper, python, tesseract, node, uv | CI | partly R1: with library validation switched off for the ad-hoc test; library validation needs ID |
| First start from the packed app, short PATH | `mac-first-start.mjs` | CI | proven R1 (engine ready after 28 s) |
| Ollama is found and started (command line program) | the same | CI | proven R1 |
| Ollama is found and started (Ollama.app) | open the app without Ollama running | Mac | not tested |
| Ollama is missing: clear page, then start after the installation | mac-daily.mjs | CI | proven R4: link, no installation button, Retry starts it |
| No Docker looked for, no engine downloaded | app log | CI | proven R1 |
| Signed in as the local user | the same | CI | proven R1 |
| Quitting ends app and engine | the same | CI | proven R1 (1.9 s) |
| Open files limit | engine log | CI | proven R1 for the package (raised from 256 to 10240). In the app Electron itself raises it (1048575 seen) |
| Runs on macOS 14 (the minimum in Info.plist) | start on it | Mac | not tested: GitHub has no macOS 14 image any more. Raising the minimum to 15 is a question for the owner before a release |
| Runs on macOS 26 | `mac-suites.yml`, smoke test | CI | partly R3: the backend tests; the frontend and desktop job got no runner, the app was not started there |
| Intel Mac: says that Apple silicon is needed | unit test | CI | not tested on one (the build is arm64 only) |
| Gatekeeper, notarization, first start of a downloaded dmg | download with a browser, open | ID | not tested |
| Updates | none on macOS until there is a signed release; the app says so | CI | partly R1: unit tests on macOS; not clicked in the app |

## Daily use

| Feature | What proves it | Where | State |
|---|---|---|---|
| Scanned German letter (picture): OCR, index | `mac-first-start.mjs` | CI | proven R1 |
| Question about it, small model on the processor | the same | CI | proven R1 ("128,40 EUR", 45 s) |
| Cited answer in the chat, quote check | mac-daily.mjs | CI | proven R4 for one question ("128,40 EUR", source named as read by OCR); the quote check was not clicked |
| A question the letters do not answer | mac-daily.mjs | CI | partly R4: it says that it does not find it, no sources; the small test model adds general advice |
| Multi-page fax, tilted photo, common fonts | backend tests | CI | partly R3: the backend tests passed on macOS 15 and 26 (3 of the suite skipped) |
| Deadlines, inbox, warnings about a letter, payments | M2 and backend tests | CI | partly R4: four letters in the inbox, the date 3 Jan 2027 with its amount, the warning about hidden text; R3: the backend tests. The date in the plain text note is not found |
| Reply letters, tax pack, export to PDF and Word | M2 and backend tests | CI | partly R4: Word and PDF export (the save dialog is not part of it); R3: the backend tests |
| Voice: read-aloud and transcription | engine self-test (Piper to Whisper) | CI | proven R1 for the engine |
| Voice input and meeting recording with a microphone | speak | Mac | not tested |
| System sound of a meeting | off on macOS (Electron) | - | off |
| Search reranker, ChromaDB add and query | engine self-test | CI | proven R1 |
| Additional OCR language | engine self-test | CI | proven R1 (French) |
| Model choice for the shared memory of a Mac | unit tests; calibration | Mac | not tested: shares and tiers come from documentation, the runner counts as processor only |
| Metal speed | measure | Mac | not tested |
| Ten languages, right-to-left, no cut texts | mac-daily.mjs, screenshots | CI | partly R4: dashboard, inbox, chat and settings at 1080x700, no cut texts, direction right. Looking at the pictures found more than the check (PR 289) |
| Light and dark | M2 | CI | partly: seen in the pictures of run 46542716139 (de and fa light, the others dark) |
| Menu bar, copy and paste by keyboard, Dock, window again | by hand | Mac | not tested |
| `.mcpb` opened from the Finder | by hand | Mac | off (connections that start a program) |
| Notifications | by hand | Mac | not tested |

## Data safety

| Feature | What proves it | Where | State |
|---|---|---|---|
| Secrets sealed with the Keychain | mac-safety.mjs | CI | proven R4: the key survives a restart |
| Keychain prompt after a new build or an update | by hand | Mac, ID | not tested |
| Encryption at rest; wrong or missing key refuses and never overwrites | mac-safety.mjs | CI | proven R4: no readable word on the disk; with a damaged and with a missing key nothing is readable, nothing is taken, nothing is overwritten, and the recovery key opens it |
| Backup and restore | mac-safety.mjs | CI | proven R4: wrong passphrase refused, verified, restored |
| Deleted workspace, quit in an answer, quit in an indexing, kill -9, restart | mac-safety.mjs | CI | partly R4: database ok each time, interrupted documents are indexed after the start. The text of a deleted workspace is still in `chroma.sqlite3`. An interrupted document of 1500 paragraphs took 440 to 770 s (R4: 618 s) |
| Second start while running | mac-safety.mjs | CI | proven R4: ends by itself, one app, one engine |
| Port in use, disk full | mac-safety.mjs | CI | proven R4: a page says so, Retry works; on a full disk the upload is refused (HTTP 500), the database and earlier documents are whole, new ones are taken once there is space |
| Engine left over after a forced quit | mac-safety.mjs | CI | proven R4: replaced at the next start |
| Data kept when the app is replaced | mac-safety.mjs | CI | partly R4: the app copied to another folder finds data and key; not a newer build |
| File and folder names: spaces, umlauts, Persian, NFC/NFD, upper and lower case | mac-safety.mjs | CI | proven R4: five uploads, a folder in NFD, the same folder in upper case refused (400), a.txt and A.txt on a case-sensitive disk |
| Sleep and wake | by hand | Mac | not tested |

## Privacy

| Feature | What proves it | Where | State |
|---|---|---|---|
| Engine fully offline: no connection attempt | its own network log | CI | partly R1: the engine's own record, no check from outside |
| App and engine fully offline, checked from outside | mac-privacy.mjs: packets, sockets | CI | failing R4, R5: red for two named open items; system name lookups that cannot be assigned to a program are listed beside them. Attempts of the engine and the page to connect were refused |
| Nothing written outside Application Support, Caches and the Keychain | mac-privacy.mjs: fs_usage, find | CI | partly R4: no file outside the data folder holds words of the letter. Files opened for writing: red, the tool cuts long paths and a path cut at the bytecode folder looks like the bundle. A comparison of the bundle itself is added, not seen yet |
| Logs hold no letter contents | mac-privacy.mjs | CI | proven R4 (5 logs) |
| Phone link opens only after the user turns it on | mac-privacy.mjs | CI | proven R4: port 47615 only while it is on |

## Safety gate: off on macOS

Off in the main process, with tests that a direct call is refused and that Windows is unchanged (PR 266).

| Feature | Why it is off | What turns it on |
|---|---|---|
| Terminal | its danger rules know PowerShell and bash, not zsh and macOS commands | P4 of the port plan |
| Web tasks, the browser window, scheduled web tasks | never ran on a Mac | a run on a Mac without third-party sites |
| Connections that download or start a program, `.mcpb`, Local Tools with a program | installation, isolation, stop and removal never shown on a Mac | a run that shows all four |
| Code runner in the chat | macOS does not enforce the memory limit | a sandbox of its own |
| System sound of meetings | Electron's loopback is Windows only | P4 |
| Update check and self-update | no signed Mac release | P3 |

## Endurance

| Feature | What proves it | Where | State |
|---|---|---|---|
| 60 minutes of questions and indexing without growth | mac-endurance.mjs | CI | failing R4: 306 turns, 0 failed, 0 wrong. Index files of the vector store 4 to 124 for 30 deleted workspaces, all other files 153 to 151. Engine memory 344 to 395 MB (second to last third) |

### Proposal: closing and reopening the vector store (not built)

ChromaDB keeps the index of a deleted workspace in its pool: 2.5 MB of memory and four open files each (100 workspaces
made and deleted: 315 to 565 MB, 33 to 433 files). The pool ends at 1638 indexes, so this ends at about 4 GB by
calculation. It is the same on every system; the numbers here are from Linux, ChromaDB 1.5.9, 1 Dec 2026. Questions and
status polls add nothing to speak of. A letter that is added and deleted adds 0.01 to 0.03 MB once warm (600 letters).

Closing the store as a restore does (`close_vector_stores`) and opening it again, with one collection of 2500 vectors and
20 of 30 to 49:

| | Result |
|---|---|
| Idle, 5 rounds of 100 deletions | files 420 to 497 before, 16 after. Memory 396 to 455 MB before, 166 to 380 MB after; with glibc's `malloc_trim` 140 to 185 MB, rising by round |
| Time | close 0.08 to 0.10 s, open 0.01 s, first question 0.05 to 0.06 s |
| Contents | counts and probes as before; a write that was not yet in the index files is kept |
| A collection object held over the reopen | fails: `'RustBindingsAPI' object has no attribute 'bindings'` |
| 4 readers and 1 writer, 20 reopens, no lock | every request during a reopen fails; one request broke off in the middle; no acknowledged write lost, no crash |
| The same with a lock that waits for running requests and holds new ones | 2136 reads, 570 writes, 0 errors, 0 writes lost, longest pause 0.18 s |

So closing it is not safe by itself, also not "when idle": the background indexer, the folder watcher and the summaries
use the store without a request, and many places keep a collection object. It is safe with a lock around every use of the
store. Proposal: one place hands out collections, inside such a lock, and reopens after 50 deletions when nothing runs.
That touches every user of the store, so it is worth it only if someone deletes hundreds of workspaces in one sitting; a
restart of the app frees the same memory.

Not measured: Windows and macOS (another allocator: what comes back to the system can differ), a large store, the
encrypted store of protection at rest (it does not use these collections), other processes on the same store.

## Complete test suites on macOS

| Suite | State |
|---|---|
| Backend | proven R3 on macOS 15 and 26: 2103 passed, 0 failed, 3 skipped |
| Frontend | proven R2 and R3 on macos-15; macos-26 got no runner |
| Desktop | proven R1 (393 passed, 5 skipped), R2 and R3 on macos-15; macos-26 got no runner |

## Open reds (1 Dec 2026)

- Privacy: open items 1 and 2. The scenario stays red until they are closed.
- Endurance: the index files of deleted workspaces (the proposal above). Once, between turn 63 and 68 in R4 and
  75 and 79 in run 46542716139, the engine's memory rises by 95 MB without new files; the cause is not known.
- Deleted workspace: its text in `chroma.sqlite3`.

## Cannot be shown on a runner

Metal speed, microphone, Keychain prompts, Gatekeeper and notarization, sleep and wake, the menu bar by eye, macOS 14.
