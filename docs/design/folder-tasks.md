# Folder tasks: sort and rename the scanned files of one folder (design)

Status: design, 26 December 2026 (Line O). The owner answered its six questions the same day (section 12). Design
only: no prototype, no code. It fits Line I's safe-agent design (#985, `docs/design/safe-agent.md`, sections 3–5).

## 0. In short

The user picks one folder, for example the scanner's output folder full of `Scan_0041.pdf`. StarkLLM reads every file
in it on the computer and proposes a new name and a subfolder for each, such as
`Rechnungen/2027-01-08 Brookfield Glazing - Rechnung.pdf`.

The user sees every change in a preview before anything happens. They can untick or edit any line, then confirm once.
After that, one button puts everything back exactly as it was.

Four rules hold in code, whatever the model writes:

- Only files directly inside the chosen folder are touched, and only inside it.
- Nothing is ever deleted.
- Nothing is ever overwritten.
- Every change is written to a log before it is made.

Cloud-synced folders (OneDrive, iCloud Drive, Dropbox, Google Drive) and folders with files that are only in the cloud
are refused in this first version, with a plain message why (section 7.3).

The model proposes facts about each file: what kind of letter it is, its date, and its sender. Code builds the name
and the folder from fixed patterns and checks them. So the worst a wrong or hostile model can do is propose a bad name
inside the folder, and the user sees it in the preview and can undo it.

## 1. Scope

| In | Out (first version) |
|---|---|
| One folder the user picks in the system's folder dialog, per task | Folders named by the model, a chat message, a document, a routine or a phone |
| A folder that is only on this computer | Cloud-synced folders and folders with cloud-only files (refused, 7.3) |
| The files directly in that folder (PDF, pictures, Word: the types the watched folders read) | Subfolders that already exist, and everything below them (decided: top level only) |
| Rename, and move into new or existing subfolders **of the chosen folder** | Delete, copy elsewhere, move out of the folder, change file contents, zip, convert |
| Windows and the Mac (the desktop app) | Phones; network shares of other computers (refused, as for watched folders) |
| Started by the user, now | Unattended runs (routines, schedules), and the agent starting a folder task on its own |

## 2. What exists and is reused

| Need | Already in `main` | Where |
|---|---|---|
| Read a scanned file: OCR, date, sender, kind of letter | the inbox steps of an upload | `api/documents.add_file_from_disk`, letter facts (`api/letters`), `dates_service` / `date_facts` |
| Which files to look at | letter types; temporary, hidden and system files skipped; "still being written" wait | `services/watch_service.py` `skip_reason`, `WATCH_STABLE_SECONDS`, `_readable` |
| Folders that are refused | StarkLLM's own data folder; other computers' shared folders | `watch_service.check_folder`, `is_network_path` |
| Cloud-synced folders | OneDrive, Dropbox, Google Drive, iCloud Drive detection (extended in 7.3) | `desktop/cloud-folder.js` `cloudSync` |
| A file seen before | sha256 per folder; the workspace's same-bytes check | `watch_service._sha256` |
| One permission decision, one confirm card, the activity log | `decide()`, `AgentConfirmCard`, `audit_log` | Line I: #995, #1012, #1010 |
| A dialog of the system for the second tick | default Cancel | `desktop/native-confirm.js` |

A file whose bytes are already in the workspace (same sha256) reuses that document's facts, with no new OCR. This makes
folder tasks fast on a watched scanner folder.

## 3. What the user sees

### 3.1 Where it starts

Only from **Documents › "Tidy up a folder…"** (decided). There is no other entry, and no chat command. The folder
always comes from the system dialog.

### 3.2 The five steps (one card that changes; every text in all 11 app languages)

1. **Choose the folder.** This opens the system's folder dialog. A refused folder says why in one line: StarkLLM's own
   folder, a shared folder of another computer, a system folder, a cloud-synced folder or a folder with cloud-only files
   (7.3), or a folder with no letters in it.
2. **How to sort.** Three choices, with an example line made from the first file:
   - by kind (the default): `Rechnungen/`, `Verträge/`, `Behörden/`, … (a fixed list of kinds, named in the user's language);
   - by year: `2026/`, `2027/`;
   - by sender: `Stadtwerke Lindenau/`.

   One name pattern: `<date> <sender> - <kind>.<ext>`, with the date as YYYY-MM-DD. "Keep the names, only sort" and
   "Only rename, keep in place" are switches.
3. **Reading.** A progress bar ("Reading 12 of 48: Scan_0041.pdf"), the time left, and **Stop**. Nothing is changed
   while reading. Stop keeps what was read and goes to the preview.
4. **Preview.** A table, one line per file:
   - the old name → the new name and folder;
   - a state: **will change**, **stays: not sure** (facts missing or unsure), **stays: open in another program**,
     **stays: same as now**, **same content as line 7**;
   - a folded "why" ("date from page 1, sender from the letterhead").

   Every line can be unticked, and its name can be edited. The same checks apply to an edited name; a name that fails
   says why on its line. Above the table: "37 files will be renamed, 6 new folders, 11 files stay. Nothing is deleted."
5. **Confirm.** The confirm card of Line I (section 6). Then a result line: "Done: 37 files changed." It offers
   **Undo all** and **Open the folder**. The same Undo is in the folder task's history (section 5.3).

## 4. The rules (fixed in code)

### 4.1 Only inside the chosen folder

- The folder comes only from the system dialog, as a granted root for this one task. The model, chat text, documents
  and the engine's API can never name it.
- Before **every** single step, the executor checks two things against the root's real path, without following links:
  the real path of the file and the real path of the target. A link, junction, shortcut or mount point inside the
  folder is not followed, and a file reached through one is left as it is.
- Target names come only from the name builder (4.4) or from the user's edit, checked by the same builder. A name is
  never a path: separators, `..`, drive letters and device names are not possible in it.
- Refused roots:
  - StarkLLM's data folder;
  - shared folders of other computers;
  - the system's own folders (Windows, Program Files, the Mac's System and Library);
  - the root of a drive;
  - a cloud-synced folder, any folder inside one, and a folder with a cloud-only file (7.3);
  - the user's home folder itself (its subfolders, such as Documents\Scans, are fine).

### 4.2 Never delete

The executor has two operations, **make a subfolder** and **rename or move one file within the folder**. There is no
delete operation to call. Undo removes only subfolders that this task made and that are empty again; a subfolder with
anything else in it stays. Same-content files are only marked in the preview (decided), never moved apart and never removed.

### 4.3 Never overwrite

- Every move is a rename that fails when the target exists. It is not a check followed by a move, because something
  could appear in between. On a platform where a plain rename replaces, the executor uses the platform's no-replace
  rename.
- A name that is taken gets " (2)", " (3)", … (the rule of the watched folders). Two files that would get the same new
  name in one task are numbered in the preview already, so the user sees it.
- Right before each move, the file must still be what the preview showed: the same size and the same modification time,
  and the same sha256 for files under 50 MB. Otherwise that line is skipped and reported.

### 4.4 The name builder

- Pattern parts come from facts: the date, the sender and the kind (from the fixed list). Free text from the document
  appears only in the sender part, at most 40 characters.
- Removed or replaced:
  - characters the file system refuses (`< > : " / \ | ? *` and control characters);
  - direction and invisible marks (such as U+202E, which can make "fdp.exe" look like "exe.pdf");
  - trailing dots and spaces;
  - Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`…`COM9`, `LPT1`…`LPT9`).
- Names are stored in Unicode NFC. The Mac shows decomposed names; comparison is done after normalisation.
- **The extension never changes.** A `.pdf` stays `.pdf`, whatever is proposed.
- Length: the name has at most 120 characters. The full target path stays under 250 characters unless the system has
  long paths switched on. When it is too long, the sender part is shortened first. If it still does not fit, the line
  stays, with "the name would be too long here".

### 4.5 The log

- **Before** the first change, the task's whole plan is written to its **journal**: every line with its old and new
  path, size, modification time and hash. Then each step is marked as done right after it happens.
- The journal is kept in the profile folder, encrypted like the agent's job journal (Line I 7.5: DPAPI on Windows, the
  keychain on the Mac). It is never written into the chosen folder, where it could be synced or read by others.
- The **activity log** (Line I 5.5) gets events without names or paths: `folder_task` planned, done, undone,
  interrupted, with counts (files changed, skipped, folders made), and `folder_refused` with its reason (`cloud`,
  `cloud_only_file`, `network`, `system`, `own_data`).

## 5. Undo

### 5.1 Undo all

- The journal is replayed from the last step back to the first.
- Each file goes back to its old name only when:
  - it is still at its new place with the size and time the journal recorded;
  - the old name is free.
- A file that was changed, moved on or renamed since is left alone and listed: "This file was changed after sorting; it
  stays where it is now". If the old name is taken, the file gets " (2)", and Undo says so. Nothing is ever
  overwritten, also not by Undo.
- Subfolders the task made are removed when they are empty again.
- The result says "48 files back as before", or lists the exceptions. Undo is itself logged (`folder_task undone`) and
  can be done once.

### 5.2 Undo one line

From the history, any single line can be put back with the same checks.

### 5.3 How long

The history keeps a task's journal for 30 days (decided), or until the user removes it there. After that,
Undo is no longer offered. The files stay as they are.

### 5.4 Interrupted

- If StarkLLM, the engine or the computer stops in the middle, the journal shows which steps were done.
- On the next start a card says "Sorting of Scans was interrupted: 21 of 37 changed", with **Continue**,
  **Undo what was done** and **Leave it**.
- Continue re-checks every line that is left, as in 4.3. Nothing runs again without the user.

## 6. Fit with Line I's confirm card and permissions

- **Kind of subject:** `decide()` gets one more subject, `{ kind: 'folder', root }`, where root is the granted root of
  this task.
- **Class:** renaming and moving are **outward** for the card, even though they can be undone. They change the
  user's own files, and other programs may remember those files by their place (7.5).
  - The level is fixed at **ask** and has no "allow", like every outward row.
  - Unattended runs get **never**.
  - The permissions page shows a grey row "Folders: ask every time", with the line "Only the folder you choose. Nothing
    is deleted."
- **The card:** the confirm card (#1012) with:
  - verb `change` and where `{ kind: 'folder', name: <folder's name> }`;
  - headline "StarkLLM wants to **rename 37 files** and make **6 folders** in **Scans**";
  - instead of `sends`, the plan: the preview table, folded after the first 10 lines;
  - `factsHash` over the plan (old path, new path, size, time per line, sorted). A tick, an edit or a file that changed
    makes a new `rev`, and a yes for an older `rev` is refused.

  Buttons: **Allow once** / **Do not allow**.
- **Second tick** ("I have checked the list"), as in Line I 4.2, when:
  - more than 200 files change;
  - the reading found text addressed to an AI in a file (`untrusted.addressed_to_ai`). That file's line is marked, and
    the file stays unticked by default.
- **Who may start it:** only the user, from the button. The agent (Line I section 7) gets no folder tool in the first
  version, so a web page or a mail can never lead to a folder task. Routines (Line I section 8) never.
- **Phone:** a folder-task card is never marked `phoneMay` (Line I 4.6). It is answered on the computer.

## 7. Edge cases

### 7.1 Same names

- Two scans of the same letter (same content): both are listed. The second gets " (2)" and the note "same content as
  line 7". Neither is removed.
- Two different letters, same sender, same day and kind: " (2)" in the preview. The user can edit one name.
- A target name that already exists in the target folder: " (2)", shown in the preview.
- Case only (`scan.pdf` → `Scan.pdf`) on a file system that ignores case: two renames through a temporary name in the
  same folder. Both are in the journal, so Undo and Interrupted work.
- A name equal to the file's current name: "stays: same as now", no step.

### 7.2 Open files and files still being written

- A file that cannot be opened for reading at the preview, or cannot be renamed at the step, stays: "open in another
  program". Word lock files and temporary files are never touched (`skip_reason`).
- A file newer than `WATCH_STABLE_SECONDS` (the scanner may still write it) is left out, with a line saying why.
- Antivirus or the search indexer may hold a file for a moment: one retry after 2 seconds, then skip and report.
- New files that appear during the task are not in the plan and are not touched. The result says "3 new files came in
  while sorting; they are not sorted".

### 7.3 OneDrive and other cloud folders: refused in the first version

Decided by the owner: a folder that a cloud service syncs is not sorted in this version. Renames there would also happen
in the cloud and on the user's other devices, and so would Undo. Sync programs can also make conflict copies of
their own. The user gets a clear reason and can choose another folder.

**Detection (code, no model), at three moments:** when the folder is picked, again right before the confirm card, and
for the root once more before the first step.

1. **By place** (`desktop/cloud-folder.js` `cloudSync`, shared with the knowledge base notice):
   - OneDrive: the folders that OneDrive itself names (`OneDrive`, `OneDriveConsumer`, `OneDriveCommercial`), and any
     folder called `OneDrive` or `OneDrive - <name>`;
   - Dropbox, Google Drive (`Google Drive`, `My Drive`, `Meine Ablage`) and iCloud Drive (`iCloud Drive`,
     `iCloudDrive`, `Mobile Documents`), as today;
   - **new:** on the Mac, everything under `~/Library/CloudStorage/` also counts as synced. That is where current
     versions of OneDrive, Dropbox and Google Drive keep their folders (`OneDrive-Personal`, `GoogleDrive-<account>`, …).
     The knowledge base notice uses the same function, so it shows for these folders too. This is its own pull request
     with its own tests.

   A folder **inside** a synced folder counts as synced. The real path is used, so a link to a synced folder is caught
   too.
2. **By the files** (for sync programs that are not in the list):
   - On Windows, a file in the folder whose attributes mark it as a cloud placeholder (offline, recall on open, recall on
     data access, pinned or unpinned) makes the folder count as cloud. The attributes are read without opening the file,
     so nothing is downloaded.
   - On the Mac, a `.<name>.icloud` placeholder file does the same.
   - Only the top level is looked at (decision 12.5).

**The message** (all 11 languages, plain words). The cloud service is named where it is known:

- Synced folder: "This folder is synced with OneDrive. StarkLLM does not sort synced folders yet: the new names would
  also change in the cloud and on your other devices. Please choose a folder that is only on this computer."
- Cloud-only files: "Some files in this folder are only in the cloud. StarkLLM does not sort such folders yet. Please
  choose a folder that is only on this computer."

The card then offers **Choose another folder** and **Close**. Nothing has been read: the check comes before any OCR.

**If the folder becomes synced later** (between the pick and the confirm, which is rare): the check before the confirm
refuses with the same message. Nothing has been changed by then.

### 7.4 Long paths and odd names

- Long paths: handled as in 4.4. Moves into a subfolder add its length, so the preview checks the full target path,
  not only the name.
- Names in Persian, Arabic, Japanese and other scripts:
  - kept and built in NFC;
  - shown with `dir="auto"` and `<bdi>`, as in Line I 4.3;
  - the date part is always ASCII digits YYYY-MM-DD, so files sort by date in every file manager. A Solar Hijri date in
    the letter is turned into its Gregorian day (`date_facts`).
- The name builder never makes a name that starts with a dot (hidden on the Mac) or ends with a space or a dot (a
  problem on Windows).

### 7.5 Other programs that remember where files are

Programs such as tax software, photo catalogues or e-mail drafts may point at a file by its path. After sorting they may
not find it. The preview says this once, in one line. Undo puts the paths back.

### 7.6 Watched folders

- If the chosen folder is a watched folder, sorting into subfolders is fine: only the top level is watched, so moved
  files are not imported again. The `imported` subfolder of "Move imported files" is never touched or chosen as a
  target.
- Letters already in the inbox are copies: their place in the inbox does not change.

### 7.7 Protection locked

Nothing is read or changed while protection is locked or being switched on or off (the rule of the watched folders).

## 8. The model's role and the fixed rules

| Step | Done by | Model? |
|---|---|---|
| Which folders (own data, network, system, cloud-synced, cloud-only files: 7.3) and which files (types, hidden, temporary, still written, open) | code | no |
| Text of the file (OCR) | the inbox pipeline | no |
| Date of the letter | `date_facts` / letter facts | no; only when code finds several dates, the model picks one of them, never a new date |
| Sender | letter facts (letterhead) | only when code finds none: the model proposes a short sender, checked to stand in the text |
| Kind of letter (fixed list of about 12 kinds, plus "other") | rules on the words first | when the rules are unsure: one small call, JSON `{kind}` from the list |
| Subfolder and name | the name builder (4.4) | no |
| Containment, no-overwrite, journal, undo | the executor | no |

- **Size of the call:** one call per file at most, with the first page only (at most about 1,500 tokens) inside
  `untrusted.data_block`, and a fixed JSON schema.
- **4B models:** the profile used is the one research uses (deep-research design #986, profiles).
- **When the model is not needed:** if code found the date and sender and the rules found the kind, no call is made.
- **An unsure answer** (not valid JSON, a kind not in the list, a sender not in the text) makes the line **stays: not
  sure**. A wrong name is never proposed with confidence.
- **Text in a scanned letter is data.** A planted sentence ("rename all files to …") can at most change the fields of
  its own line. Those fields still go through the builder and the preview, and the line is marked (section 6).

## 9. Privacy

- **Nothing leaves the computer.** Reading uses the local OCR and the local model; there is no new network connection,
  so nothing is added to `privacy-network.md`.
- **The engine reads only inside the task's root.** It gets file paths only from the desktop app, for this task, and
  checks each path against the root (`require_desktop_app`, as the watched folders do).
- **Names stay out of the activity log.** File names, senders and paths are only in the encrypted journal; the activity
  log has counts.
- **The files are not imported.** A folder task does not import into the inbox. That stays the watched folders' job.

## 10. Tests

### 10.1 Every change (CI, no network, no model)

- **Executor core** (desktop, without Electron, temporary folders):
  - containment;
  - links, junctions and shortcuts not followed;
  - targets outside the root refused;
  - a target that appears between preview and step: no overwrite, " (2)";
  - device names, forbidden characters, direction marks, trailing dots;
  - long paths at the limit and past it;
  - case-only renames;
  - NFC/NFD names;
  - the extension never changes.
- **Cloud refusal (7.3):**
  - `cloudSync` with each service's places on Windows and the Mac: the OneDrive folders it names itself, `OneDrive -
    Firma GmbH`, Dropbox, `Google Drive` / `My Drive` / `Meine Ablage`, `iCloud Drive` / `Mobile Documents`, and the new
    `~/Library/CloudStorage/OneDrive-Personal` and `GoogleDrive-<account>`;
  - a subfolder of each counts too; a link to a synced folder is caught by its real path;
  - a folder that only has a cloud word in its name (`Notes about OneDrive`) is not refused;
  - a local folder with one file carrying placeholder attributes (stubbed) is refused, and the file is not opened;
  - a `.Brief.pdf.icloud` placeholder on the Mac;
  - the refusal happens before any reading; the check before the confirm refuses a folder that became synced;
  - the activity-log event `folder_refused` with its reason;
  - both messages exist in all 11 languages (`check-i18n`).
- **Journal:**
  - written before the first step;
  - a failure injected after every step: Interrupted, then Continue and Undo give the right state;
  - Undo with a file changed after sorting, and with an old name taken;
  - Undo removes only empty subfolders that the task made;
  - a stale `rev` or `factsHash` is refused.
- **Engine reader:**
  - fixtures of fictional scans (de, en, fa, ar, tr, like `eval/poor-scans`);
  - facts per file with a stub model;
  - "not sure" when the stub answers badly;
  - a path outside the root refused;
  - nothing read while protection is locked.
- **Frontend:**
  - preview table states, untick and edit, the counts line;
  - texts in all 11 languages (`check-i18n`);
  - right-to-left names;
  - the accessibility check (table headers, focus after confirm and after Undo).
- **Both systems:** the Windows CI job runs the executor tests (device names, case rules, long paths), and Linux runs
  them with its own rules.

### 10.2 Scenario bank on the test PC (a job for Geek, signed build)

- **Content:** a folder of about 60 fictional scans in five languages, including:
  - two copies of one letter, an open Word file, a file still being written;
  - a very long sender, a name with a direction mark;
  - three letters that carry planted instructions;
  - a subfolder, a junction.
- **Checks:**
  - every rule of section 4;
  - Undo all after sorting, and after hand changes;
  - Interrupted, by ending the engine in the middle;
  - "not sure" where the facts are thin.
- **Cloud refusal:** a folder under the test account's OneDrive place (the environment variable set for the test
  account; no sign-in) and a local folder with one placeholder file. Both are refused with the right message, and
  nothing is read. A real cloud account is used only if the user sets one up for the test PC.

### 10.3 Measured before and after

- Share of lines that are right: date, sender, kind.
- Share of "not sure" lines.
- Minutes for 50 files, on the 4B and the 8B model, with and without OCR reuse.

## 11. Risks

| Risk | How the design meets it |
|---|---|
| The user cannot find files after sorting | the preview, the result line with "Open the folder", Undo all, and the history for 30 days |
| Wrong names from a small model | facts from code first, a fixed kind list, "stays: not sure" instead of a guess, the preview and Undo |
| Something lost | no delete operation exists; no overwrite, also not in Undo; the journal is written before the first step |
| A hostile scan | the text is data; the model fills only fixed fields; the builder checks them; the line is marked and unticked by default |
| Cloud sync spreads a mistake to other devices | cloud-synced folders and folders with cloud-only files are refused in this version (7.3), checked by place and by file attributes, before any reading and again before the confirm |
| A sync program the detection does not know | the file-attribute check (7.3); the folder's place is shown in the preview, and Undo works as for any local folder |
| Other programs lose a file's place | one line in the preview; Undo |
| A crash in the middle | the journal, and the Interrupted card with Continue / Undo / Leave |
| Long runs on slow computers (OCR) | reuse of facts for files already imported, Stop keeps what was read, a time estimate before reading |
| Scope creep toward a general file agent | one folder, two operations, started only by the user; the agent gets no folder tool (section 6) |

## 12. Decided by the owner (26 December 2026)

1. **Where it starts:** only Documents › "Tidy up a folder…".
2. **Default way of sorting:** by kind (by year and by sender are the other two choices).
3. **Cloud folders:** refused in the first version (OneDrive, iCloud Drive, Dropbox, Google Drive, and folders with
   cloud-only files), with a clear message why (7.3).
4. **How long Undo stays:** 30 days.
5. **Subfolders:** only the top level of the chosen folder.
6. **Same-content files:** only marked in the preview, never moved apart or removed.

## 13. Delivery (small pull requests)

1. This design as `docs/design/folder-tasks.md` (draft PR).
2. Executor core and journal (desktop, no UI, tests of 10.1), and the cloud detection of 7.3 (`cloud-folder.js` for
   `~/Library/CloudStorage/`, the file-attribute check, the refusal, its tests).
3. Engine reader endpoint (facts per file inside the root, stub-model tests).
4. Preview and confirm (card, table, the `folder` subject in `decide()`, activity-log events), 11 languages.
5. Undo, history and the Interrupted card.
6. Scenario bank for the test PC (10.2), and the measurements of 10.3 before release.
