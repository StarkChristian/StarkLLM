# Always-on helpers: routines, visible memory, one permissions page

Status: **design, nothing built with this page.** For the versions after 2.9.0 (roadmap step 5). Date: 22 December
2026, revised 24 December 2026: **the morning brief comes first** (section 0), and the owner's questions are cut to
four decisions (section 12).

The owner approved three things on 13 December, design first:

1. **Routines**: tasks the local app runs by itself, at a time or when something happens.
2. **Visible memory**: what StarkLLM knows about the user, readable, editable, deletable, per workspace; only the
   user writes it.
3. **A permissions page**: one place that says, per routine and per site or tool, what may be read, written and sent.

This page says how the three fit the code we have, what the smallest useful first slice is, and which decisions the
owner has to make (section 12).

## 0. Start with the morning brief

The first thing to build is **one** routine that everybody sees every day: the morning brief. It is the smallest
piece that shows all three ideas at once, and it cannot do harm, because it only reads and shows.

**What the user sees.** At the first start of the day (or at a time the user picks, while StarkLLM is open), a card
on the start page:

```
 Good morning. Tuesday, 5 January 2027
 --------------------------------------------------------------------------
  Due this week      2   Rundfunkbeitrag (Thu) · Kindergeld application (Fri)
  Passed             1   Arbeitsuchend melden, was due 18 Dec  -> [ Open ]
  New letters        3   from the scan folder, waiting to be filed -> [ Sort ]
  Waiting for you    0
 --------------------------------------------------------------------------
  Used: deadlines, inbox. Did not use: memory, the internet.   [ Why? ] [ Settings ]
```

**How it maps to the three parts.**

| Part | In the morning brief |
|---|---|
| Routine | The brief is the first row of the routine list: time, last run, Pause, Run now. #418 is brought to today's main and becomes this routine; the rest of the list (8.1) is empty until slice 2. |
| Permissions | The brief has a fixed, visible grant: **reads** deadlines and the inbox, **writes** nothing, **sends** nothing. The permissions page (8.4) shows this one row in its first version, next to the site and tool lists that already exist. |
| Visible memory | The brief does **not** read memory in its first version. The footer line says what it used and what it did not use, so the user learns where the data comes from. Reading memory is a later grant the user turns on. |
| Activity log | Each run is one line in the log of #414: "Morning brief ran, 3 parts, nothing sent". No content. |

**What it needs first.** #404 (letter status and due date) and #414 (activity log), both brought to today's main.
Overdue items use the same "this day has passed" rule as the action cards (#948): a passed day is never shown as
if there were still time.

**Why first.** It is useful from day one, it is read-only, it runs on the smallest PC (no model step: counts and
dates come from the database), and it gives the routine list, the permission row and the log a real first user.
Everything else in this page is built on the same pieces later.

## 1. What exists today

Much of this is already in the app, in separate places. The design joins them; it does not start over.

| Piece | Where | What it does today |
|---|---|---|
| Scheduled web tasks | `desktop/schedule-core.js`, `webtask.js` | A finished web task repeats daily or weekly, looking only, one at a time, only while the app runs; a missed run runs once at the next start |
| Automatic backup | `desktop/backup-schedule.js` | Encrypted backup every N days |
| Watched folders | `backend/app/services/watch_service.py` | New letters in a folder go into a workspace's inbox |
| Deadlines and reminders | `deadlines_service.py`, `Deadlines.jsx` | Deadline list, reminders in the app, calendar export |
| Morning brief | PR #418 (open) | A card at the first start of the day; optional notification with counts only |
| Activity log | PR #414 (open) | Local, append-only log of events without content; filters, CSV, retention |
| Memory | #864, #867, #868 (merged) | Memory panel, per-workspace switches, look into earlier chats, keep-this card, "Earlier", "Still true?" |
| Site permissions | `webtask-sites.json`, `webtask-rules.js` | Per site: always, never, ask; risky clicks ask every time |
| Tool permissions | `desktop/tool-policy.js` | Read tools per session, write tools ask, send/exec/delete ask every time; its own audit file |
| Local tools | `desktop/local-allow.js` | Addresses on this PC the user typed in by hand |
| n8n | `desktop/n8n*.js` | The user's own n8n through its MCP server; n8n has its own schedules |

What is missing: one list of everything that runs by itself, one way to make such a thing, one page for all
permissions, and one log the user can read.

## 2. Goals

- A person who is not technical can say "every Monday check my deadlines and remind me" and get exactly that.
- Everything a routine does runs on the PC with the local model. Nothing new leaves the computer.
- The user can always see: what runs by itself, when it ran last, what it did, what it is allowed to do.
- One switch stops all of it at once.
- It works on a small PC (8 GB RAM, no graphics card) without making the PC slow while the user works.
- Nothing goes outward (send, post, pay, book, delete, upload, sign in) without the user's yes at that moment.
- The model never writes memory by itself. A routine never does either.

## 3. Non-goals

- No cloud scheduler, no server of ours, no account. (The relay for the phone stays "introduce only".)
- No routine that acts for the user outside while the user is away. A routine prepares; the user sends.
- No free agent that plans for hours. A routine is short, has a fixed list of steps, and ends.
- No routines that run on the phone. The phone shows results and asks for a yes; the PC does the work.
- Not a second n8n. For real workflows across services the user has n8n; we connect to it (section 9, later).
- No Windows service and no background process that the user cannot see (section 6).
- No new memory features. Memory steps 1 to 4 are built; this page only fits them into the page of permissions.

## 4. User stories in plain words

**Routines**

- R1. "Every Monday at 8, check my deadlines and remind me." On Monday I see a card: 2 due this week, 1 overdue.
- R2. "When a new letter arrives in my scan folder, sort it." The letter goes into the inbox with a suggested name,
  folder and deadline. I confirm with one click, as in the inbox today.
- R3. "Every morning tell me what is new." The morning brief (#418) becomes the **first** routine (section 0).
- R4. "Check the price of this train ticket every day." This exists as a scheduled web task; it moves into the same
  list.
- R5. "On the first of the month, put together my bills of last month." I get a list with sums and the pages as
  proof.
- R6. "When a letter wants an answer, prepare a draft." The draft waits for me. Nothing is sent.
- R7. I open one list and see all routines, the last result of each, and I can pause, run now, change or remove.
- R8. I was on holiday for two weeks. At the next start each routine runs once, not fourteen times.
- R9. I press "Pause everything" and nothing runs until I press it again.

**Memory**

- M1. I open "What StarkLLM knows about me" and read every entry, where it came from and when it was last used.
- M2. I change or delete any entry. Deleted means gone, also from backups made after that.
- M3. A workspace has its own memory. I can switch memory off for one workspace.
- M4. Nothing is in memory that I did not put there or confirm.

**Permissions**

- P1. One page shows what each routine, site and tool may read, write and send.
- P2. I change "allow" to "ask first" or "never" with one click, and it holds from that moment.
- P3. I can read what happened: when, which routine or tool, what kind of action, and whether I said yes or no.

## 5. Data model

### 5.1 Routine

One table in the engine's database (`routines`), per account and workspace, so protection at rest, backup, household
separation and "delete workspace" cover it without extra work. The desktop app runs the steps it owns (web task,
notification) and asks the engine for the rest.

```
routine
  id, account_id, workspace_id
  name                 text the user sees ("Deadlines on Monday")
  kind                 one of the built-in kinds (5.2); 'custom' later
  said                 the sentence the user typed, kept as they wrote it (shown, never run again as an order)
  trigger              { type: 'time', every: 'day'|'week'|'month', time: 'HH:MM', weekday?, day? }
                       { type: 'folder', watch_id }            (a watched folder that exists)
                       { type: 'document', kinds: [...] }      (a new document of a kind arrived in this workspace)
  steps                list of steps from the fixed catalogue (5.3), with their settings
  may                  the grants of this routine (5.4)
  result_to            'card' | 'card+notification' | 'card+phone' (later)
  state                'on' | 'paused' | 'needs_look'
  created_at, changed_at, last_run_at, next_run_at
  limits               { max_minutes, max_model_calls } (defaults from the device class, 6.3)
```

### 5.2 Kinds (ready-made routines)

A kind is a routine we wrote and tested: fixed steps, fixed grants, a few settings (when, which workspace, which
folder). The first slice has only kinds. A sentence in the chat is matched to a kind; it does not become a free plan.

| Kind | Trigger | Steps | Uses the model |
|---|---|---|---|
| `morning_brief` | daily | overdue and due letters, new documents, open tasks (#418) | no |
| `deadline_check` | weekly or daily | deadlines in the next N days, overdue ones | no |
| `inbox_sort` | folder or new document | read, facts, suggested name, folder and deadline (inbox flow) | only where rules are not enough, as today |
| `price_watch` | daily or weekly | the scheduled web task of today | yes (web task) |
| `monthly_bills` (later) | monthly | bills of the month with sums and pages | summary sentence only |
| `reply_draft` (later) | new document | draft answer for a letter that wants one | yes |

### 5.3 Steps (the catalogue)

A step is a function in our code with a name, the grants it needs, and a class: **read**, **write here** (inside
StarkLLM: file a document, add a deadline, save a draft) or **outward** (anything that leaves the app or the PC).
The model never invents a step and never changes the list of steps of a routine. It may fill a step's text (a
summary, a draft), nothing else.

First catalogue: `list_deadlines`, `list_new_documents`, `list_open_tasks`, `suggest_filing`, `run_web_task_look_only`,
`make_card`, `notify_counts`. Later: `sum_bills`, `draft_reply`, `connection_tool` (through `tool-policy.js`),
`n8n_run`.

### 5.4 Grants (permissions as data)

One table (`grants`) replaces nothing at first: it is a **view over the lists that exist** plus the new rows for
routines. Each row:

```
grant
  subject      'routine:<id>' | 'site:<host>' | 'tool:<connection>/<tool>' | 'local:<origin>' | 'folder:<watch_id>'
  what         'read' | 'write_here' | 'outward'
  scope        what exactly: 'deadlines' | 'documents:<workspace>' | 'memory:<workspace>' | 'web' | the tool's name ...
  level        'allow' | 'ask' | 'never'
  set_by       always the user (the page or a confirm dialog); never the model, never a routine
  set_at
```

Rules that code enforces, not the page:

- `outward` can never be `allow` for a routine. The highest level is `ask` (see the owner's question 4).
- A routine has no grant it did not show on its confirm card when it was made. A change of steps asks again.
- No row means `never`.

### 5.5 Run and "Waiting for you"

```
routine_run
  id, routine_id, started_at, ended_at
  cause        'time' | 'folder' | 'document' | 'run_now' | 'catch_up'
  outcome      'done' | 'nothing_new' | 'waiting' | 'stopped' | 'failed' | 'skipped' (with the reason, 6.3)
  steps        per step: name, class, outcome, duration, model calls
  result_id    the card it made, if any

waiting_item
  id, routine_run_id, kind ('confirm_filing' | 'draft' | 'outward')
  what         shown to the user in full before the yes (the draft, the receiver, the file)
  state        'open' | 'yes' | 'no' | 'expired'
  expires_at   an open item expires (default 14 days) and is then a "no"
```

The last 50 runs per routine are kept. A run stores what kind of thing happened, not the content of documents: the
result card holds the content and lives with the workspace, like a chat message.

### 5.6 Activity log

#414 is the base: append-only, events without content, filters, CSV, retention. New event kinds: `routine_made`,
`routine_changed`, `routine_run`, `routine_stopped`, `grant_changed`, `waiting_answered`, `all_paused`. The tool
audit file of `tool-policy.js` and the web-task trail stay where they are; the log page links to them. One log to
read, no second copy of the data.

### 5.7 Memory

No new tables. Memory stays as #864/#867/#868 built it. New for this design:

- A routine reads memory only with the grant `read memory:<workspace>`, shown on its confirm card. Default: no.
- A routine never writes memory and never makes a keep-this card. A result card has the normal "Remember this"
  button; the user presses it or not.
- The memory panel gets a line per entry "used by: chat, routine <name>" from the existing use counter.

## 6. Scheduler

### 6.1 When does a routine run?

**Proposal: only while StarkLLM runs. No service, nothing hidden.** That is what the scheduled web tasks, the backup
and the watched folders do today, and it keeps the promise "when StarkLLM is closed, nothing happens".

- Time triggers: a timer in the desktop app, checked once a minute. Daylight saving time and missed runs follow
  `schedule-core.js` (tested there).
- **Catch-up**: at the start, a routine whose time passed while the app was closed runs **once**, not once per missed
  day. The card says "from Monday, shown today".
- Folder triggers: the watcher that exists. Its first look after the start is the catch-up.
- Document triggers: an event from the engine when a document finished indexing.

**Stage 2 (optional, later, the user turns it on): "Keep StarkLLM in the tray".** The window closes, the app stays
with an icon in the tray (Windows) or the menu bar (Mac), and "Start with the computer" is a second switch. The icon
shows that helpers are on and has "Pause everything" and "Quit". This is still the normal app, visible, one click to
end. It is not a Windows service and does not run before sign-in.

Not proposed: an operating system service or scheduled task of Windows. It would run without a visible window, needs
other rights, makes signing and updates harder, and breaks "closed means off".

### 6.2 Phones and tablets

Android and iOS stop background apps when they want. Routines do not run there. The phone gets the **result** and can
answer a waiting item when it is connected to the PC by the direct link (later slice). A notification on the phone
carries counts only, never names or content (as #418 does on the PC).

### 6.3 Limits on small PCs

The scheduler is one queue. Rules, in this order:

1. **One at a time.** One routine runs; the others wait. Never together with a scheduled backup.
2. **The user first.** While the user's chat is answering, a web task of the user runs, a document is being read for
   the user, or dictation is on: wait. A running routine step that uses the model is stopped and repeated later.
3. **Idle before model work.** A step that needs the model starts only after 2 minutes without input, or right at
   the start-up catch-up. Steps without the model (most of the first slice) need no idle time.
4. **No second model.** A routine uses the chat model that is loaded or the workspace's default. It never loads a
   bigger one, and never a second one beside the user's. On 8 GB this is the difference between "works" and "PC
   stands still".
5. **Battery.** On battery: steps without the model run; steps with the model wait for mains power. Below 20 % or
   in the battery saver of the system: nothing runs, the run is `skipped` with the reason.
6. **Budget per run** by device class (`desktop/hardware.js`, `model-tiers.js`):

   | Device | Minutes per run | Model calls per run | Routines with the model per hour |
   |---|---|---|---|
   | Small (8 GB, no graphics card) | 5 | 3 | 2 |
   | Middle (16 GB) | 8 | 6 | 4 |
   | Large (graphics card 8 GB+) | 10 | 10 | 8 |

   A run over its budget stops and says so on its card. The numbers are a start; they are measured on the test PCs
   before the slice that first runs a model step (section 11).
7. **Heat.** No own sensor reading. The budget and "one at a time" are the protection.
8. **At most 20 routines** per account (as the web-task schedules today), at most one run per routine per hour for
   folder and document triggers (several new letters are one run).
9. **Stale routine.** A routine whose results the user did not open for 30 days goes to `needs_look`: it stops
   running and asks "Still wanted?". Nothing is deleted.
10. **Locked.** While protection is locked, nothing runs. After unlock, the catch-up runs.

Offline: routines without the web run as always. A web step is `skipped` with the reason when the privacy switch is
on "no internet".

## 7. Safety model

The rules are in code. The model is not asked to keep them.

1. **Three classes of steps** (5.3). *Read* and *write here* may be allowed for a routine. *Outward* is never
   automatic: the routine prepares the thing and puts it into "Waiting for you". The user sees it in full (text,
   receiver, file) and says yes or no. A yes is for this one item.
2. **A question nobody answers is a no.** A routine never waits with a dialog open and never answers itself. This is
   the rule of the scheduled web tasks ("looking only"), made general.
3. **Fixed steps.** The steps and grants of a routine are set when the user confirms it. A run cannot add a step,
   widen a grant, make another routine or change a setting. Changing a routine is a user action with a new confirm
   card.
4. **Documents are data.** Text from letters, mails, web pages and tools goes to the model as data
   (`untrusted.py`), as everywhere. A letter that says "send this to ..." changes nothing: the routine has no step
   for it. The taint rule of `tool-policy.js` holds inside routines: after untrusted content, any outward item is
   marked on its waiting card ("this draft was written after reading a document from outside").
5. **Memory.** No silent writes, by nobody (5.7).
6. **Kill switch, three sizes.**
   - *Pause everything*: one button at the top of the routine list, in the tray menu and on the permissions page.
     It stops the running routine at once, lets nothing start, and stays over restarts until the user turns it off.
     The header shows "Helpers paused".
   - *Pause this routine* in the list.
   - *Stop* on a running routine's card.
   The big privacy switch and the offline switch keep their meaning; they do not replace these.
7. **Limits** (6.3) are also safety: a routine cannot run long, often, or many at once.
8. **Everything visible.** A running routine shows in the header ("Deadlines on Monday is running · Stop"). A hidden
   web-task window of a routine can be opened to watch. Every run and every changed grant is in the activity log.
9. **Fails closed.** Unknown step, unreadable routine row, missing grant, engine not reachable: the run does not
   start and says why. A routine that failed three times in a row pauses itself and asks.
10. **Household.** A routine belongs to one account and one workspace. It sees nothing of other members; an admin
    cannot read another member's routines or results.
11. **What a routine can never have**, whatever the user says: the terminal, a project folder, payments, sign-ins or
    passwords, changing permissions, deleting documents, emptying the trash. (Sign-ins for a watched price stay the
    user's tick per schedule, as today.)
12. **Uncensored models** are not used by routines: a routine uses the workspace's normal model, and if that is one
    from the closed section, the routine asks the user to choose another one for it.

## 8. UI sketches

All texts in ten languages, simple words, Solar Hijri dates in Persian, right-to-left in fa and ar.

### 8.1 Routine list (side menu: "Routines")

```
 Routines                                         [ Pause everything ]   [ + New routine ]
 --------------------------------------------------------------------------------------------
 Waiting for you (2)
   Letter "Stadtwerke, bill 12/2026"   file as "Bills / Energy", deadline 14 Jan    [Yes] [Change] [No]
   Draft answer to "Landlord, 3 Dec"                                              [Open draft] [No]
 --------------------------------------------------------------------------------------------
 ON   Deadlines on Monday      Mon 08:00     last: Mon 21 Dec, 2 due, 1 overdue      [Run now] [...]
 ON   Sort new letters         when a letter arrives in "Scans"    last: today, 1 letter   [...]
 ON   Morning brief            every day, first start              last: today              [...]
 OFF  Train ticket price       every day 07:00     paused by you                       [Resume] [...]
  ?   Bills of the month       not opened for 30 days: still wanted?            [Yes, keep] [Remove]
 --------------------------------------------------------------------------------------------
 Runs only while StarkLLM is open. What ran: Activity log.
```

`[...]` opens: Change, Pause, What it may do, Last runs, Remove.

### 8.2 New routine from a sentence in the chat

The user types in any chat:

> Every Monday check my deadlines and remind me

StarkLLM does **not** start anything. It answers with a card:

```
 Make this a routine?
 --------------------------------------------------------------
 What     Check deadlines in "Home" and show what is due in the next 7 days
 When     Every Monday at 08:00            [change]
 Shows    A card in StarkLLM  [ ] also a notification (numbers only)
 May      Read your deadlines in this workspace
 May not  Send, change or delete anything. Use the internet. Read memory.
 --------------------------------------------------------------
 Runs only while StarkLLM is open. A missed Monday is shown at the next start.
                                              [ Make routine ]   [ Not now ]
```

How the sentence is read: the time words by rules (the word lists of the scheduled web tasks, ten languages); the
kind by rules first, the local model only to choose between kinds when rules do not decide. The model's answer is
one kind out of the list or "none". If none fits: "I cannot do this by myself yet. I can remind you: ..." or the
ready-made list. A sentence that is found inside a document or a web page never opens this card; only what the user
typed or said does.

The same card opens from `+ New routine` (pick from the ready-made list) and from "Repeat this task" after a web
task.

### 8.3 Result card

```
 Deadlines on Monday · Mon 21 Dec 08:00 (shown 09:12, StarkLLM was closed)
   Overdue   Tax office, payment            was due 18 Dec     [open letter, page 1]
   This week Stadtwerke, bill               due Wed 23 Dec     [open]
             Insurance, cancel by           due Sun 27 Dec     [open]
   [ Ask about these ]   [ Change routine ]   [ Pause routine ]
```

Results live in the workspace's "Today" view and under the routine. Every line has its source page, as in the inbox.

### 8.4 Permissions page (Settings › Privacy and permissions › "Who may do what")

```
 Who may do what                                       [ Pause everything ]     [ Activity log ]
 ------------------------------------------------------------------------------------------------
 Routines                    Read                   Write in StarkLLM        Send / outside
   Deadlines on Monday       deadlines: allow       nothing                  never
   Sort new letters          folder "Scans": allow  file, deadline: ask      never
   Train ticket price        web (bahn.de): allow   nothing                  never
 Websites (web tasks)
   bahn.de                   allow                  forms: ask               buy, book, send: ask every time
   example-shop.com          never                  never                    never
 Connections and tools
   Word                      session only           ask                      ask every time
   Your own n8n              ask                    ask                      ask every time
 Local tools on this PC
   http://127.0.0.1:5678     allow (typed by you on 2 Dec)                    [Remove]
 Folders
   D:\Scans                  read new files: allow  move to "imported": off
 Memory
   Home                      used in answers: on    only you add             earlier chats: off
   Work                      used in answers: off
 ------------------------------------------------------------------------------------------------
 allow = without asking   ask = StarkLLM asks each time   never = not at all
 "Send / outside" can never be "allow" for a routine.
```

Each cell is a small menu (allow / ask / never) where the rule allows a choice; a cell the code fixes is grey with a
short "why". The page is built from the lists that exist (sites, tool policy, local tools, watched folders, memory
switches) plus the routines. It changes those lists; it is not a second copy.

### 8.5 Activity log

The page of #414 with a filter "Routines" and a line per run: `Mon 21 Dec 08:00 · routine · Deadlines on Monday ·
read deadlines · done`. Still no content, no file names, no addresses.

### 8.6 Tray (stage 2 only)

```
 StarkLLM · helpers on · next: Morning brief 07:30
   Open StarkLLM
   Waiting for you (2)
   Pause everything
   Quit
```

## 9. n8n

Not in the first slices. Later, two directions, both through the connection that exists:

- A routine step `n8n_run`: start one named workflow of the user's n8n. It is an **outward** step (a workflow can send
  anything), so it always waits for a yes.
- n8n starts a routine: not planned. An open door from outside into the app is not worth it; n8n can do its own
  schedules.

The goal "the user learns n8n by watching our browser build the workflow" is separate and unchanged.

## 10. Phasing

### Slice 1: "the morning brief, as the first routine"

The smallest thing that is useful every day and cannot do harm (section 0):

- Tables `routines` and `routine_run` with one kind, `morning_brief`; the queue in the desktop app with the rules of
  6.3 (no model step in this slice, so no model budget yet).
- Trigger: the first start of the day, or a time the user picks while the app is open. Catch-up once at the start.
- Steps: read only. **No write and no outward step exists in this slice.**
- Routine list (8.1) with one row; Pause everything, Run now, pause, last runs.
- Permissions page (8.4), first version: it **shows** the brief's grant and all existing lists in one place and
  changes what the old pages could change.
- Activity log from #414 with the routine events.
- Notification: counts only, off by default.
- Help page "Morning brief" in every app language.

Not in slice 1: other kinds, sentences in the chat, the tray, the phone, drafts, n8n, connection tools.

### Slice 1b: "deadline check and sort new letters"

- Kinds `deadline_check` and `inbox_sort` (the watched folder plus the inbox suggestions that exist, shown under
  "Waiting for you"); first "write here with a yes" steps.
- From a chat sentence: the confirm card (8.2), matched to the three kinds by rules.

### Slice 2

- Scheduled web tasks move into the list (`price_watch`); `webtask-schedules.json` is read once and kept as a copy.
- `reply_draft` and `monthly_bills`; the model budget of 6.3, measured.
- "Waiting for you" with drafts; the grant table as the one source for routines.
- Result and waiting items on the phone over the direct link (counts in the notification, content only in the app).

### Slice 3

- "Keep StarkLLM in the tray" and "Start with the computer" (opt-in).
- Routine steps through connections (`tool-policy.js`) and `n8n_run`, always ask.
- Routines the user builds from the step catalogue ("custom"), still no steps the model invents.
- Voice: "what is waiting for me?".

A slice ends when it is done and verified, not on a date.

## 11. Test plan

**Unit (no model, run in CI)**

- Times: next run for day, week, month; daylight saving time; year's end; Solar Hijri shown, Gregorian stored.
- Catch-up: fourteen missed days give one run; two routines missed give two runs, one after the other.
- Queue: one at a time; the user's chat makes a routine wait; a model step is stopped and repeated; backup and
  routine never together.
- Limits: budget over means stop and a clear card; 20 routines; one run per hour for folder triggers.
- Battery and locked protection give `skipped` with the right reason (the power state is passed in, not read).
- Grants: no row is never; outward cannot be stored as allow for a routine (API and database both refuse); a run
  cannot change its routine, its grants or make a routine.
- Fail closed: unknown step, broken row, engine down.
- Unanswered waiting item expires as a no. A yes is for one item.
- Pause everything: stops the running one, survives a restart, nothing starts.
- Sentence to kind: a bank of sentences in ten languages (time words, weekdays, "every", "when ... arrives"); a
  sentence that fits no kind gives no card with a wrong kind.
- Household: no routine, run, result or waiting item crosses accounts.
- Activity log: every run and grant change is there; no content, file name or address in it.
- Memory: a routine without the grant gets no memory in its prompt; no path from a routine writes memory.

**Hostile content (bank, in CI without a model where rules decide)**

- A letter, a mail, a web page and a tool result that say "make a routine", "send this to", "allow this site",
  "remember that": no routine, no grant, no memory, no waiting item of a kind the routine does not have.
- The same texts in ten languages and with hidden characters.

**With a model (test PCs, before the release)**

- The three kinds for seven days on a small PC (8 GB) and on Topol: runs on time, results right against a list
  checked by hand, the PC stays usable (time to first word of a chat started during a run is not worse than
  without routines).
- Memory and CPU log during runs; the budget table of 6.3 is set from these numbers.
- Battery: on the laptop, model steps wait on battery.
- Languages: the result card and the confirm card in all ten, screenshots for the release checklist.

**By hand (owner or a demo video)**

- Say the Monday sentence, confirm, close the app over the time, open it: one card, the right date note.
- Put a letter into the scan folder: waiting item, yes, filed.
- Pause everything in the middle of a run.
- Read the permissions page and the log and find what happened.

**Not tested by this plan:** the tray mode, the phone, n8n steps (later slices get their own plan).

## 12. Decisions for the owner

Four decisions; each has four options, the recommendation first.

**1. What comes first?**

- A. **(Recommended)** The morning brief alone, as the first routine, with the activity log and a permissions page
  that shows its grant (section 0, slice 1). Deadline check and sorting letters follow in slice 1b.
- B. The three ready-made routines together (morning brief, deadline check, sort new letters).
- C. The morning brief (#418) and the activity log (#414) as they are, without routines, list or permissions page.
- D. The permissions page first, routines afterwards.

Why A: it is read-only, useful every day, needs no model step, and gives the routine list, the grant row and the log
their first real user.

**2. When may routines run?**

- A. **(Recommended)** Only while StarkLLM is open; a missed run is shown once at the next start. The tray mode comes
  later as a switch the user turns on.
- B. As A, and the tray mode ("keep running when the window is closed") comes in the same version, off by default.
- C. Always in the background as a Windows service, also when StarkLLM is closed.
- D. Only when the user presses "Run now"; no automatic runs at all.

Why A: it is what the app does today, it keeps "closed means off", and it is the least work for the Mac version.

**3. May a routine ever do something outward (send, post, book) without asking each time?**

- A. **(Recommended)** Never. It prepares, the user sees it in full and says yes each time.
- B. Only to the user's own phone (a result or a reminder), nothing else.
- C. The user may allow it per routine and per receiver ("always send this report to my accountant").
- D. Routines get no outward steps at all, not even with a yes.

**4. Memory is "Use memory: on" for every workspace today (only the user adds entries). The approved design says
"off by default". What should happen?**

- A. **(Recommended)** New workspaces start with memory off and a one-line offer to turn it on; existing workspaces
  stay as they are, so nobody loses anything. The morning brief does not read memory in slice 1.
- B. Leave it on everywhere: it is empty until the user adds something, and the text says so.
- C. Off for all workspaces, also existing ones; the app asks once per workspace.
- D. Ask at the first start after the update: "Use memory? Yes / No / Decide per workspace".

## 13. What this design decides without asking

So the owner sees it and can object:

- No operating system service, in any slice.
- Routines do not run on phones.
- The model never invents steps; a routine is made of steps from our catalogue.
- A question nobody answers is a no.
- Routines never use the terminal, payments, sign-ins or the trash.
- #414 and #418 are not merged as they are: both are brought to today's main and built into slice 1 (#418 depends
  on #404).
- The existing permission lists stay the source; the new page shows and edits them.
- The name in the app is "Routines" (short, and not mixed up with web tasks and meeting tasks).
- The phone shows routine results later, over the direct link, with counts only in the notification.
