# Versions of an answer, other wordings, chats that are not saved

Design for 2.9, nothing built. Issues #734 (versions), #735 (not saved), #736 (wordings). Based on main of 19 December
2026 and the trash (#729, branch `feat/trash`).

![The three functions](chat-versions/overview.png)

## 1. The decision

**What is shown stays in `messages`; everything else gets a place of its own**: a table `message_versions`, a table
`message_wordings`, and the engine's memory for chats that are not saved. About 45 places read `messages` (prompt, search,
export, summary, pins, memory, phone). None of them has to change, and none can pick up a hidden version by mistake.

Not chosen: a "hidden" mark in `messages`. After going back to an older version of the app, old answers would stand in the
chat twice and go to the model.

## 2. Versions (#734)

"Regenerate" and "Edit" keep what was there. Arrows stand under the answer (after "Regenerate") or under the question
(after "Edit"). A version takes everything after it along. If the new answer fails or stays empty, the old version comes
back by itself. "Delete the other versions" is in the menu: somebody may edit a question just to take a name out.

| `message_versions` | |
|---|---|
| `chat_id`, `chat_made`; `anchor_id`, `anchor_at` | the chat and the message with the arrows, each with its time: SQLite can give the number of a deleted row to a new one |
| `place` | 1, 2, 3 ... The missing number is the version that is shown |
| `content` | protected text, JSON: the messages with sources, status, feedback and time; their own versions and wordings; pins; the chat's summary if it covers them |

Changing the version is one transaction: shown messages go into a row, the other row becomes messages, with new numbers in
the same order and their old times. `question_id`, pins and summary follow. No change while an answer is being written. At
most 20 versions at one place; then the app asks which to delete.

| API | |
|---|---|
| `POST /chat/` with `again_of` or `edit_of` | moves the old version away and saves the question in one step; puts it back if no answer comes |
| `GET /chat/session/{id}` | plus `versions: {"<message id>": {"at": 2, "of": 3}}` |
| `POST /chat/session/{id}/version`, `DELETE .../versions/{message_id}` | change; delete the others |
| `POST /chat/session/{id}/copy` | "New chat from here": a normal chat with the shown messages up to there, sources, pins, and the summary if it fits. No new table, so it comes first |

"Keep this answer" of a comparison uses the same step instead of writing over the old answer.

## 3. Other wordings (#736)

"Simpler words", "Shorter", "In another language" (the app's ten) open in the place of the answer, with tabs: Original,
Simpler, Türkçe. Copying one answer takes the open tab. **The original stays the truth**: the next prompt, search, memory,
export of the chat and the phone use it. So a small mistake in a translation cannot become a fact three questions later.

`message_wordings`: chat and message with their times, `how` (`simple`, `short`, `lang:tr`), `content` (protected). Calls:
`POST`, `GET`, `DELETE /chat/message/{id}/wording`. It uses the chat's model, without a new search.

**The check, in code, before the user sees anything:**

1. Warnings and notes are taken out first (the modules have `strip`) and put back by the code in the new language. The
   model never rewrites a warning.
2. Original and wording are compared: dates (all calendars and digits the app reads), amounts with currency, percentages,
   periods, codes (IBAN, reference, telephone), addresses, file names.
3. **New or changed**: asked for once more. Wrong again: the original stays, with "This could not be reworded without
   changing a date or an amount."
4. **Missing**: the same; only "Shorter" may leave things out, and the code adds them in one line ("Also in the long
   answer: 14 January 2027, 240.00 €").

Code cannot see a lost "not", or who has to pay whom. That is measured (section 6), and every wording says: "Reworded by
the AI. The original counts."

## 4. A chat that is not saved (#735)

It has another frame and one sentence: "This chat is not saved. When you close it, it is gone." A button turns it into a
normal chat. It lives in the engine's memory, with a number no saved chat can have. The answer path reads its lines
through one small module, from the database or from memory. Not "save and delete later": the rows would already be in the
file, and perhaps in a backup.

| Promise | Test |
|---|---|
| Not in the database, search index, memory, summaries | a made-up word is in no file of the data folder, also not in `-wal` and `-journal` |
| Not in the list, search, dashboard, trash, on the phone | one test each |
| Not in a backup made while the chat is open | unpack it and look |
| No text in logs; the trace for testers is off | the word is in no log, also after a forced error of the model and the database |
| Not in the window's storage or cache (`no-store`) | browser test |
| Pins, side questions, "Remember this", web tasks and tools that write are off, with a reason | one test each |

**Not covered, and the help says so in simple words:**

* **Online models and web search**: the other side may keep the question. Our list of connections shows server and time.
* **Files** added to the workspace are saved there as always.
* **The computer's memory**: Windows can write parts of it to the disk (page file, hibernation, crash reports). No app can
  exclude that. Disk encryption (BitLocker, FileVault) helps.
* **Ollama** keeps the last text in memory, by default for five minutes; on closing, the app can ask it to unload. Its
  [FAQ](https://docs.ollama.com/faq) also describes a cache **on disk** for MLX models (Macs). Until that is tested with our
  models, these chats are not offered on a Mac. Debug logs switched on in Ollama may contain text.
* **What the user takes out**: copies, screenshots, exported files.

So the words are "not saved by StarkLLM", never "leaves no trace".

## 5. What else is affected

| Area | Versions and wordings (a chat that is not saved has no row, so nothing to do) |
|---|---|
| **Update** | two empty tables at the start (`db/schema.py`); no data and no column is changed |
| **Back to an older version** | shows the chat as it was last shown. What it deletes leaves rows behind; the next update removes them (by `chat_made`, `anchor_at`) |
| **Phones, also old ones** | get the shown version from the PC. Android ignores the extra fields; for the iPhone a test comes first. New calls are refused until the phone's list has them |
| **Export, search, memory** | only what is shown; the help says it. A saved memory stays, its link opens the chat |
| **Deadlines** | no change: they come from documents, never from chats |
| **Summary of a long chat** | goes with its version. Not saved: none; the oldest messages drop out of the prompt, and the page says so |
| **Backup** | in the database, so in the backup |
| **Trash (#729)** | go and come back with their chat. "For good", deleting a workspace and leaving a household must clear both tables: one function |
| **Protection** | switching on or off and a new key include both tables. If an older version did that meanwhile: plain rows are protected at the next start, unreadable ones shown as "cannot be opened". Locking ends a chat that is not saved |

## 6. Measured before wordings ship

20 invented letters with answers and a hand-written list of facts, dates, amounts and every "not" × 10 languages × 3
(simpler, shorter, next language) = 600 runs per model, with the standard and the smallest model, at night on a test PC. The
check itself: 200 wordings with one planted mistake and 200 correct ones, in all ten languages.

| Must hold, for each language | Limit |
|---|---|
| Changed date, amount or code that reaches the user; lost or weaker warning | 0 |
| Planted mistakes the check misses | 0 |
| Right wording refused / no wording possible | at most 1 in 20 / 1 in 10 |
| Lost "not", wrong person pays (second model judges, a person reads every hit) | 0 |
| Simpler | shorter sentences; the owner reads German and Persian samples |

A language that fails gets no button until it passes.

## 7. Steps (S small, M medium; one pull request each)

| # | Step | Files | Tests |
|---|---|---|---|
| 1 | New chat from here, S | `chat_context.py`, `App.jsx`, `ChatArea.jsx` | copy up to the middle, summary, other account |
| 2 | Versions: engine, M | `models.py`, new `chat_versions.py` (service, API), `chat.py`, `answer_runs.py` | there and back is the same chat; versions in versions; failed answer; reused numbers; older app in between; protection; backup; trash |
| 3 | Versions: arrows, S | new `AnswerVersions.jsx` | keyboard, screen reader, right to left |
| 4 | Wordings: engine, M | new `rewording.py`, `fact_check.py`, `eval/rewording` | planted mistakes, then section 6 |
| 5 | Wordings: buttons, S | new `AnswerWordings.jsx` | warning in every tab |
| 6 | Not saved: engine, M | new `chat_lines.py`, `unsaved_chats.py`; reads of the answer path | table in section 4 |
| 7 | Not saved: window, S | `App.jsx`, `Sidebar.jsx`, help | closing, "Save after all" |

Order: 1, 2, 3, then 4 and 6 side by side. The trash comes before step 2. `chat.py`, `App.jsx` and `ChatArea.jsx` are near
their size limits, so new code goes into new files. Texts in ten languages with every step.

## 8. Questions for the owner

1. **How long do old versions stay?** A: as long as the chat (recommended). B: 30 days, like the trash. C: until the app closes.
2. **When does a chat that is not saved end?** A: when you open another chat or close the window; the app asks once
   (recommended). B: only with "End chat" or when the app closes. C: after 30 minutes without use.
3. **An online model in a chat that is not saved?** A: allowed, with a clear line above the text box (recommended). B: only
   models on this PC.
