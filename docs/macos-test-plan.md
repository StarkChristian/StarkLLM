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
[R5](https://github.com/StarkChristian/StarkLLM/actions/runs/46555380622) daily, safety and privacy (1 Dec 2026, PR 275; safety and privacy are red there, safety for a script error),
[R6](https://github.com/StarkChristian/StarkLLM/actions/runs/50417308119) daily, safety and privacy (19 Dec 2026, version 2.8.1 with a change to a connection): all three passed.

Signed builds: [S1](https://github.com/StarkChristian/StarkLLM/actions/runs/51199403788) 2.9.0-beta.1 (22 Dec 2026; signed and notarized,
its first-start job on the runner was cancelled), [S2](https://github.com/StarkChristian/StarkLLM/actions/runs/51419759621) 2.9.0-beta.2
(23 Dec 2026; all jobs passed). Both were then tried on the owner's M5 MacBook, see
[Signed builds on the owner's Mac](#signed-builds-on-the-owners-mac).

## State on 24 Dec 2026

- **What runs:** the packed test app (ad-hoc signature, Apple silicon, macOS 15 or newer) with its own engine, no Docker:
  letters with OCR, questions with sources, inbox and deadlines, Word and PDF export, backup, protection at rest, fully
  offline (R4, R6), an hour of use on the owner's M5 MacBook (8 Dec).
- **Switched off on macOS:** terminal, web tasks, connections that start a program (`desktop/platform-features.js`).
- **Signed build:** `desktop-release-mac.yml` signs, notarizes and makes the dmg; S1 and S2 came from it. The secrets are
  described in [mac-release-secrets.md](mac-release-secrets.md).
- **Only testable with that signature, and still open:** the download from the public release page, the
  Keychain on a Mac that never had StarkLLM, updates themselves.
- **Still to try on a real Mac by hand:** microphone, menu bar and Dock, notifications, sleep and wake, Ollama.app, and
  the model tiers other than the one for 24 GB.

## Package and start

| Feature | What proves it | Where | State |
|---|---|---|---|
| Engine package without Homebrew, Docker or another Python | `smoke-engine.sh` with an empty environment | CI | proven R1 (370 MB, 764 MB unpacked, 9921 files) |
| Every program file: arm64, nothing from outside, built for macOS 15 or older, signature intact | `check_macho.py` | CI | proven R1, with macOS 14 as the limit (221 files of the engine, 237 of the app, 0 problems) |
| Nothing is written into the package or the app | file list before and after | CI | proven R1 |
| App out of the zip equals the signed app | `compare_trees.py`, `codesign --strict` | CI | proven R1 (14457 entries, 0 different; ad-hoc signature) |
| Hardened runtime | signature flags of app, helper, python, tesseract, node, uv | CI | partly R1: with library validation switched off for the ad-hoc test; library validation needs ID. 24 Dec, S2: app and engine Python signed with the hardened runtime and without an exception for library validation, both ran on the owner's Mac |
| First start from the packed app, short PATH | `mac-first-start.mjs` | CI | proven R1 (engine ready after 28 s) |
| Ollama is found and started (command line program) | the same | CI | proven R1 |
| Ollama is found and started (Ollama.app) | open the app without Ollama running | Mac | not tested |
| Ollama is missing: clear page, then start after the installation | mac-daily.mjs | CI | proven R4: link, no installation button, Retry starts it |
| No Docker looked for, no engine downloaded | app log | CI | proven R1 |
| Signed in as the local user | the same | CI | proven R1 |
| Quitting ends app and engine | the same | CI | proven R1 (1.9 s) |
| Open files limit | engine log | CI | proven R1 for the package (raised from 256 to 10240). In the app Electron itself raises it (1048575 seen) |
| Runs on macOS 15 (the minimum in Info.plist) | `mac-first-start.mjs` | CI | proven R1 (15.8.2) |
| macOS 14 | it is not supported; what the Finder says there | Mac | not tested |
| Runs on macOS 26 | `mac-suites.yml`, smoke test | CI | partly R3: the backend tests; the frontend and desktop job got no runner, the app was not started there |
| Intel Mac: says that Apple silicon is needed | unit test | CI | not tested on one (the build is arm64 only) |
| Gatekeeper, notarization, first start of a downloaded dmg | download with a browser, open | ID | partly, 19 Dec, signed 2.8.1 on macOS 27.2.1: app and dmg accepted with the download mark set by hand, opened by the owner, engine ready after 8 s. 24 Dec, signed 2.9.0-beta.2 (S2), the same way: macOS showed its normal question for an app from the internet ("Apple checked it for malicious software and none was detected", in German), the owner clicked Open, engine ready 8 s later. Then the same dmg downloaded with Chrome (from an address on this Mac), dragged to /Applications and opened: macOS asked once, engine ready 8 s after the click. Not yet from the public release page |
| Updates | a newer version with a file for the Mac is named, with a link to the download page; nothing is loaded or installed; nothing is asked when offline | CI, hand | unit tests only; not clicked in the app |

### Signed builds on the owner's Mac

M5 MacBook, 24 GB, macOS 27.2.1, separate test profiles. "Test letter" is an invoice as PDF; the question was "Wie viel muss ich
bezahlen und bis wann?" or the same in two parts, the right answer 49,18 EUR until 15.01.2027.

| Check | 2.9.0-beta.1 (S1), 23 Dec | 2.9.0-beta.2 (S2), 23 and 24 Dec |
|---|---|---|
| SHA-256 of the download | dmg equals the release job | dmg and zip equal the release job |
| `spctl`, `codesign --strict`, `stapler` for dmg and app | accepted, Notarized Developer ID, ticket attached | the same |
| First open with the download mark | not tried | the owner clicked Open, engine ready 8 s later; macOS then marks the app as approved |
| First start without the mark, new profile | ready after 12 s | ready after 12 s (app from the zip) |
| Second start | ready after 5 s | ready after 5 s |
| Keychain | no question, key store open | no question, key store open |
| Test letter | both values right (qwen2.5:1.5b) | both values right (qwen2.5:1.5b; qwen3:8b in the copy opened with the mark) |
| Days left until that date | not noted for the signed build; a beta.1 test answered 10 instead of 23, in 3 of 3 | right: 23 in 6 of 6 |
| Quit | 0.9 s, nothing left running | 1.0 and 0.8 s, nothing left running |

S2 as a user installs it, 24 Dec: the dmg downloaded with Chrome (same SHA-256), the app dragged to /Applications by the owner, a new
test profile.

- The browser's download mark was on the dmg and on the installed app; `spctl` accepted the app, `codesign --strict` had no complaint.
- First open: macOS waited for the owner's click, engine ready 8 s after it. Second start: ready after 6 s, no click needed.
- The app ran from /Applications itself. The copy in the test folder, never moved with the Finder, had been run by macOS from a
  temporary read-only place (app translocation); both worked.
- The app chose the installed qwen3:8b by itself and downloaded no model. Both values of the test letter were right, and the overview
  showed the date with "in 22 Tagen" and 49,18 EUR.
- Key store open, no Keychain question seen. Quit through the menu, nothing left running, signature intact afterwards.

Limits: for the table the download mark was set by hand; the dmg for Chrome came from this Mac, not from the internet; the letter and most questions went through the engine's API, not by clicks; in the table the app
ran from a test folder; the first start from /Applications was made with a command that names the test profile, not with a double
click; this Mac already had the Keychain entry of StarkLLM.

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
| Model choice for the shared memory of a Mac | unit tests; calibration | Mac | partly, 24 Dec: with a fresh profile, 2.9.0-beta.2 took the installed qwen3:8b on a Mac with 24 GB ([measurements](mac-model-measurements.md)). Other memory sizes: from documentation only |
| Metal speed | measure | Mac | proven for one Mac, 24 Dec: M5 with 24 GB, qwen3:8b and qwen2.5:1.5b ([measurements](mac-model-measurements.md)) |
| Ten languages, right-to-left, no cut texts | mac-daily.mjs, screenshots | CI | partly R4: dashboard, inbox, chat and settings at 1080x700, no cut texts, direction right. Looking at the pictures found more than the check (PR 289) |
| Light and dark | M2 | CI | partly: seen in the pictures of run 46542716139 (de and fa light, the others dark) |
| Menu bar, copy and paste by keyboard, Dock, window again | by hand | Mac | not tested |
| `.mcpb` opened from the Finder | by hand | Mac | off (connections that start a program) |
| Notifications | by hand | Mac | not tested |

## Data safety

| Feature | What proves it | Where | State |
|---|---|---|---|
| Secrets sealed with the Keychain | mac-safety.mjs | CI | proven R4: the key survives a restart |
| Keychain prompt after a new build or an update | by hand | Mac, ID | partly, 19 Dec: macOS asked once, because an ad-hoc signed build had made the entry. 23 and 24 Dec: signed 2.9.0-beta.1 and then signed 2.9.0-beta.2 opened the same entry without a question. Not tested: a Mac without the entry |
| Encryption at rest; wrong or missing key refuses and never overwrites | mac-safety.mjs | CI | proven R4: no readable word on the disk; with a damaged and with a missing key nothing is readable, nothing is taken, nothing is overwritten, and the recovery key opens it |
| Backup and restore | mac-safety.mjs | CI | proven R4: wrong passphrase refused, verified, restored |
| Deleted workspace, quit in an answer, quit in an indexing, kill -9, restart | mac-safety.mjs | CI | partly R4: database ok each time, interrupted documents are indexed after the start; one open item tracked separately. An interrupted document of 1500 paragraphs took 440 to 770 s (R4: 618 s) |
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
| App and engine fully offline, checked from outside | mac-privacy.mjs: packets, sockets | CI | proven R6: 563 packets captured while fully offline, none of our programs, no socket to another machine; online control: 1497 packets for one OCR language |
| Nothing written outside Application Support, Caches and the Keychain | mac-privacy.mjs: fs_usage, find | CI | proven R6: none opened for writing outside the known places (173604 file accesses recorded), none with words of the letter, the bundle unchanged (14229 entries) |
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
| Self-update; the notice of a new version, clicked in the app | no published Mac release to find | P3 |

## Endurance

| Feature | What proves it | Where | State |
|---|---|---|---|
| 60 minutes of questions and indexing without growth | mac-endurance.mjs | CI and the owner's Mac | proven on an M5 MacBook, 8 Dec 2026, main c352a447 (#449): 1787 turns, 0 failed, 0 wrong. Index files of the vector store 12 to 12 for 178 deleted workspaces, all other files 132 to 132. Engine memory 309.7 to 294.3 MB, data 11.8 to 12.5 MB (second to last third). Before #449 (R4 and the M5 run of 7 Dec) it failed: index files 8 to 860, engine memory 392 to 737 MB |

### Deleted workspaces in the vector store (fixed by #449)

ChromaDB kept the index of a deleted workspace in its pool (2.5 MB of memory and four open files each), left its folder on
the disk, and never gave the places of deleted passages to new ones (data_level0.bin 0.3 to 17.7 MB in an hour with one
passage left). #449 releases the store briefly after deletions (a gate holds calls meanwhile), removes the folders of
deleted collections (also at start), and rebuilds an index that holds mostly deleted passages without embedding again.

On the owner's M5 MacBook, with the data folder of the failed run (215 index folders, 213 of them of deleted collections,
110.4 MB): at the start of the app 3 folders were left; after the hour 3 folders, none orphaned, 6.0 MB, the largest
data_level0.bin 1.6 MB (19.3 MB before); data folder 116.6 to 13.2 MB.

Open: the line "removed N folders" is not in the engine log (the native engine does not set up Python logging for INFO;
a fix is tracked). Not measured: a large store, the encrypted store of protection at rest.

## Complete test suites on macOS

| Suite | State |
|---|---|
| Backend | proven R3 on macOS 15 and 26: 2103 passed, 0 failed, 3 skipped |
| Frontend | proven R2 and R3 on macos-15; macos-26 got no runner |
| Desktop | proven R1 (393 passed, 5 skipped), R2 and R3 on macos-15; macos-26 got no runner |

## Open reds (1 Dec 2026, privacy on 19 Dec)

- Privacy: passing in R6 (19 Dec 2026).
- Endurance: passing since #449 (8 Dec). Before it, once between turn 63 and 68 in R4 and 75 and 79 in run
  46542716139, the engine's memory rose by 95 MB without new files; not seen in the M5 run of 8 Dec.
- Deleted workspace: one open item, tracked separately.

## Cannot be shown on a runner

Metal speed, microphone, Keychain prompts, Gatekeeper and notarization, sleep and wake, the menu bar by eye, macOS 14.
