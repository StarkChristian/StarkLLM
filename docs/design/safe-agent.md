# Safe agent ("safe hands"): technical design

Status: design, decided by the owner on 25 December 2026 (section 11). Built in small pull requests (section 10).
Line I of the roadmap of 25 December 2026. Builds on the open designs and pull requests #902 (always-on helpers:
routines, grants, permissions page), #414 (activity log), #418 (morning brief) and #722 (staying signed in), and on
what web tasks, connections and n8n already do in `main` ([web-tasks.md](../web-tasks.md),
[connections.md](../connections.md)).

## 0. In short

The safe agent is Lucy doing a task of several steps for the user, with two kinds of hands and nothing else:

1. **StarkLLM's own browser** (the web-task window, `desktop/webtask*.js`), and
2. **connected apps**: the MCP connections (`desktop/mcp.js`, `desktop/tool-policy.js`) and the user's own n8n
   (`desktop/n8n.js`).

Everything that sends, submits, publishes, books or deletes waits for a yes on a card in the chat language. Paying,
buying and moving money are never Lucy's: a job stops at such a step and the user does it. Lucy never types passwords,
card, bank or sign-in data and never solves a CAPTCHA. One page, "Who may do what", shows and changes every
permission (allow / ask first / never) per site and per connection, next to a log of everything the agent did. Text
from pages, mails and documents is data, never instructions; the protection is in code, so it holds even with a small
model that obeys every planted sentence. Routines (the morning brief first) reuse the same permissions.

Most of the machinery exists. This design adds one decision function for all permissions, one confirm card, a job
layer above the web-task loop and the tool calls (plan, steering, restart), and a bank of hostile pages with a test
model that always obeys them.

## 1. Scope (owner's decision, 25 December 2026)

| In | Out |
|---|---|
| Pages in StarkLLM's browser window, in tabs the agent opened, with the window's own storage (`persist:starkllm-web`) | Control of the Windows or Mac desktop, other programs, the mouse or the keyboard of the system |
| Local tools the user listed in Settings (`desktop/local-allow.js`, the 2.8 decision), only when the task names the address | The user's own browser and its sign-ins (a browser extension stays a later, separate decision) |
| Tools of the MCP connections that the user switched on (`tool-policy.js` tiers) | The connection "Windows control (advanced)" (Windows-MCP): never offered to the agent, also when switched on for the chat |
| The user's n8n through its MCP server (`n8n.js`), and n8n's editor in the browser as a listed local tool | The terminal and project folders: they stay a feature the user starts by hand, outside the agent |
| Routines that run while StarkLLM is open (#902) | Several agents talking to each other (roadmap: "deliberately not built") |

The agent is one loop with one model at a time. A second model may make the plan or read a document for it (6.4),
never act on its own.

## 2. What exists today

| Need | Already in `main` | File |
|---|---|---|
| Step loop in the browser | page → prompt → one tool call → step → next page; 30 steps, 15 minutes, five questions | `desktop/webtask-core.js` `runTask` |
| Yes before a risky click | words of buying, sending, deleting … in the app languages; buttons in payment forms; unknown languages ask | `desktop/webtask-yes.js` `clickNeedsYes`, `desktop/webtask-sitewords.js` `isRisky` |
| Yes before a request that changes something | the first POST, PUT, DELETE … of a step is held in the network layer until the user said yes | `desktop/webtask-effect.js` `createHold` |
| Fields only the user fills | password, card, one-time code, file upload, IBAN, ID … (ten languages); consent boxes | `desktop/webtask-core.js` `isSecretField`, `isPersonalField` |
| CAPTCHA | detected by code, handed to the user, never shown to the model | `desktop/webtask-core.js`, `desktop/webtask-page.js` |
| What was read does not leave unseen | address, search or typed text that carries read content asks first | `desktop/webtask-rules.js` `createFlow` |
| Site rules | bank, payment, health, government ask; adult blocked; user's own list (`webtask-sites.json`) | `webtask-core.js` `siteKind`, `webtask-rules.js` `ruleFor`, IPC `webtask:sites`, `webtask:site-rule` |
| Local tools allow-list | exact address of this computer, added only by the user in an app dialog | `desktop/local-allow.js` |
| Tool tiers and the second tick | read (may be allowed for the session), write (asks), exec/send/delete (asks every time, native dialog) | `desktop/tool-policy.js` `createPolicy`, `desktop/native-confirm.js` |
| Outside data in a chat | once a chat read text nobody of us wrote, building or running asks with the tick | `desktop/outside-data.js`, `tool-policy.js` `noteResult` |
| Call log of connections | `connections-audit.jsonl`: time, tool, tier, arguments, outcome, `auto` | `tool-policy.js` `audit` |
| Untrusted text frames and scans | data frames, invisible characters, text addressed to an AI | `backend/app/services/untrusted.py` `frame`, `scan`, `addressed_to_ai` |
| Planner for small models | 3 to 6 steps from the task and the site name, never page text; a bigger installed model may plan | `desktop/webtask-small.js` `planMessages`, `parsePlan` |
| "Done" needs evidence | saved state, listed name or changed address after a write | `desktop/webtask-evidence.js` |
| Scheduled runs that only look | every question is answered "no" by itself; 20 steps, 8 minutes | `desktop/schedule-core.js` `lookingOnlyAsk`, `webtask-schedules.json` |
| Take over, hand back, stop | pauses after the current step; the chosen step is dropped | `webtask.js` IPC `webtask:pause`, `webtask:resume`, `webtask:stop` |

Not there yet: one place that decides permissions for sites and connections together; a confirm card shared by web
tasks and connections; a task that uses both the browser and a connection; a plan shown before the start; steering
with words while a task runs; a task that survives a restart; one log of what the agent did; routines.

## 3. Four kinds of actions

Every action of the agent belongs to one class. The class is decided by code from what is about to happen, never from
what the model says it is doing.

| Class | Examples | Decided by |
|---|---|---|
| **read** | open a page, search, scroll, read a section, list n8n workflows, a connection's read tool | tool name; `tool-policy` tier `read` |
| **prepare** | type into an ordinary field, choose an option, put a workflow on n8n's canvas switched off, a connection's write tool that changes only a draft | tool name; tier `write`; n8n `N8N_HARMLESS_OPS` |
| **outward** | send, submit, publish, post, book, sign up, delete, run or activate a workflow, a connection's exec/send/delete tool | `clickNeedsYes`, the held request of `createHold`, tier `exec`, `outside-data.js` `guarded` |
| **user only** | paying, buying and money transfers (the step or button that pays, orders or transfers), passwords, card and bank data, one-time codes, CAPTCHAs, sign-in, consent and terms boxes, file uploads | `agent-intent.js` `selfStep`, `isSecretField`, `isPersonalField`, CAPTCHA detection, consent words |

Rules that do not change with any setting:

- **user only** is never done by the agent. The window comes to the front and the user does it (today's hand-over).
- **Paying, buying and moving money** are never done by the agent, also not with a yes for that one action (owner's
  decision, 25 December 2026). A plan step or a button that pays, orders, buys or transfers money, or that needs card,
  bank or sign-in data, is shown as the user's own step, and a job stops there with what it found. No tick, card,
  permission or setting changes that, also when the task itself asks for it (`agent-core.js` `check`: `user-step`; the
  words are read again at each check, never taken from a stored flag). Single web tasks still ask a yes before such a
  button today; making them stop in the same way is a separate change.
- **outward** is never done without a yes for that one action. The highest level a user can set for it is "ask".
- An action whose class cannot be decided counts as **outward**.

## 4. The confirm card

### 4.1 When it appears

Before every **outward** action, and before a **prepare** or **read** action whose cell on the permissions page says
"ask" (5.2). It replaces the two cards of today (the confirm card in `WebTaskCard.jsx` and `ToolCallCard.jsx`) with
one component, `frontend/src/components/AgentConfirmCard.jsx`, so the user learns one card.

### 4.2 What it shows

Built from facts the code has, never from the model's words:

```
AgentConfirm
  id            one action, one id; a yes is for this id only
  rev           rises by one whenever a fact below changes (the page changed the fields, the button's text)
  factsHash     sha256 (hex) of the JSON of the facts below with sorted keys, protected values only as "filled by
                you"; an answer names id, rev and factsHash, and a stale one is refused
  cls           'outward' | 'prepare' | 'read'
  verb          'send' | 'submit' | 'publish' | 'pay' | 'buy' | 'book' | 'delete' | 'run' | 'activate' | 'change'
                chosen by code from the detector that fired (risky word class, held request, tool tier, n8n operation)
  where         { kind: 'site' | 'local' | 'connection' | 'n8n', name, host }
  label         the button's own text on the page, or the tool's name, quoted
  sends         what goes out, as far as the code can see it: form fields (name and value, protected values shown as
                "filled by you"), the held request's method and host, the tool's full arguments
  from          for each value: "your task", "typed by you", or "read on <site>" (6.3)
  notInTask     the task's words did not ask for this kind of action (6.2)
  notInPlan     the plan the user saw did not have this step (7.2)
  readOutside   outside data was read in this job before (outside-data.js), with its source
  pageToAI      the page has text addressed to an AI assistant (untrusted.py addressed_to_ai, as a hint only)
  modelSays     the model's one-line reason, shown in a quoted, smaller line "Lucy says: …"
```

Headline from a fixed text per verb and kind of place, for example "Lucy wants to **send** a form on
**example-shop.com**". Buttons: **Allow once** and **Do not allow**. There is never "always" on an outward card. A red
line appears for `notInTask`, `notInPlan` and `pageToAI`; with any of them, **Allow once** needs the tick "I have
checked what is sent" (the second tick of `tool-policy.js`, made general).

### 4.3 Language

- Headline, buttons, field captions and red lines are app texts in all eleven languages of the app (English plus
  `frontend/src/i18n/{ar,de,es,fa,fr,it,ja,pt,tr,zh}.json`), chosen by the chat language as today.
- Values from the page (labels, field values, workflow names) are shown as they are, isolated with `dir="auto"` and
  `<bdi>` so a right-to-left card with a left-to-right value stays readable (fa, ar).
- Plain words, no technical terms: "send a form", not "POST request". The method and host stay in a folded "Details".

### 4.4 The yes

- One yes, one action. If the press does not reach the page and the very next step is the same click with the same
  fields, the yes still holds (today's rule); anything else asks again.
- "No" holds for the rest of the job for the same label on the same site; three refused attempts end the job (today's
  rule).
- Exec, send and delete tools of connections keep the dialog of the system (`native-confirm.js`) after the card. Web
  pages keep the network hold after the card: a button that said "Next" but sends a form is still caught.
- A card nobody answers is a no after 10 minutes in a running job, at once in a routine (8).

### 4.5 AI notice on what goes out

Every text the agent writes for the user to send (a mail, the text of a form, a message on another site) carries the
AI notice of [ai-notices.md](ai-notices.md) section 3 (key `agent_outward_line`, in eleven languages, on by default)
as its first or last line. The confirm card shows the whole text with that line and the receiver, and says that the
user sends it as themselves; the user may edit or remove the line before the yes. Where a person may read at once
and the line cannot be shown, the agent does not take part. Every message that comes by itself (a routine, the
morning brief) starts with `proactive_label`. Files the agent saves get the export mark (`aiMark` / `mark_fields`).

### 4.6 Answering a card on the phone (later, not in 2.11)

Answering a card on a paired phone is not steering: it is the same question, answered on another trusted device
([phone-anywhere.md](phone-anywhere.md) section 7). That is why `id`, `rev` and `factsHash` exist now. The phone may
always say "Do not allow" and stop a job. It may say "Allow once" only on a card the computer marks `phoneMay`: no red line,
no second tick, no delete, no exec, send or delete tool of a connection (those keep the dialog of the computer).
The first answer wins. Steering a running job from the phone stays out of this design.

## 5. The permissions page and the activity log

### 5.1 One decision function

New module `desktop/permissions-core.js` (no Electron, tested in `desktop/test/permissions-core.test.js`):

```js
decide({ subject, cls, unattended, named }) -> { level: 'allow' | 'ask' | 'never' | 'user', fixed, why }
// subject: { kind: 'site', host } | { kind: 'local', origin } | { kind: 'connection', id, tool } | { kind: 'n8n', op }
//          | { kind: 'web', what: 'search' | 'read' }   (deep research, design #986)
// cls: 'read' | 'prepare' | 'outward' | 'user'
// unattended: a routine or a scheduled run (nobody is there)
// named: the subject is named in the user's task text
```

It is the one place both hands ask. `webtask-core.js` already takes `siteRule` and `saveSiteRule` as parameters and
`tool-policy.js` already has `check` and `authorize`; both get their answer from `decide` instead of their own
lists, so the rules stay where they are tested and only the source of the levels moves. `webtask-core.js` is at its
size budget (`scripts/architecture-budget.json`), so it gets no new code beyond the call.

Fixed in code, whatever the page says:

| Class | Possible levels | Default | Fixed |
|---|---|---|---|
| read | allow, ask, never | allow (sites); ask with "allow for this session" (connections, as today) | bank, payment, health, government sites: ask before the first look (today's site rule); adult sites: never |
| prepare | allow, ask, never | allow on sites; ask for connections | consent boxes are user only |
| outward | ask, never | ask | never "allow"; unattended: never (a routine prepares a waiting item instead, 8) |
| user only | user | user | always |

A subject with no row gets the default. Windows control and the terminal have no row: the agent does not have them.

Two rows are not about one site: **Search the web** (`web:search`) and **Read web pages** (`web:read`), used by deep
research (#986). Read class only; levels allow, ask, never; default ask; "never" whenever the privacy level is not
"connected". The desktop app gives both levels to the engine (`PUT /api/v1/privacy/web-access/desktop`, app and user
authorised), which keeps them per account; research reads them through `app.services.web_access`
(`research_web_allowed(user_id)`, the stricter of the two). "Allow" only means the web is offered: the search words
are still shown before anything is sent.

### 5.2 Who may change a permission

The rule of the 2.8 local-tools list, made general:

- Only the user, on the permissions page or on a card of the app. No page, no model, no task, no routine, no phone and
  no tool server can add, widen or remove a permission. The agent has no tool for it.
- **Loosening** (never → ask, ask → allow, or a new site on the allow-list) needs a yes in a dialog of the app
  (`native-confirm.js`, default Cancel), like adding a local tool and like `privacy-level.js` `confirmLoosening`.
  **Tightening** needs no question and takes effect at once, also in a running job.
- Each change is an event of the activity log (`grant_changed`, who: you).

### 5.3 The page

Settings › Privacy and permissions › **Who may do what**, the sketch of #902 section 8.4, with the agent's columns:

```
 Who may do what                                   [ Pause everything ]   [ Activity log ]
 ---------------------------------------------------------------------------------------
                          Look and read     Fill in, prepare     Send, book, delete
 Websites
   bahn.de                allow             allow                ask every time
   mybank.example         ask               ask                  ask every time
   example-shop.com       never             never                never
   any other site         allow             allow                ask every time
 Local tools on this computer
   http://127.0.0.1:5678  only when the task names it            ask every time
 Connections
   Files                  session only      ask                  ask every time
   Your own n8n           allow             ask                  ask every time
 Routines                 (from #902: one row per routine, outward never "allow")
 ---------------------------------------------------------------------------------------
 Lucy never pays, buys or moves money, never types passwords, card or bank data and never solves a CAPTCHA: those
 are always yours.
```

Each cell is a small menu where a choice exists; a fixed cell is grey with a one-line "why". The page is a view over
the lists that exist (site rules, local tools, connection tools, schedules) plus the new levels; it is not a second
copy. New React parts stay small: `PermissionsPage.jsx`, `PermissionCell.jsx`, `frontend/src/utils/permissions.js`
(`PrivacyPanel.jsx` only links to it).

### 5.4 Storage

`permissions-core.js` reads and writes `permissions/<account hash>.bin` in the profile folder, encrypted like the
browser data (`browser/<hash>.bin`: DPAPI on Windows, the keychain on the Mac through Electron's safe storage).
Without that encryption the page works for this session only and says so. On the first start the existing
`webtask-sites.json` rules are taken over once (always → allow, never → never) and the file is kept as it is for an
older version. Version field `v: 1`; an unreadable file means defaults and a line on the page, never "allow".

### 5.5 The activity log

#414 is the base: engine tables `audit_log` and `audit_settings`, append-only by a SQLite trigger, events without
content, filters, CSV export, retention (default 90 days). It is brought to today's `main` and gets the agent's events:

| Event | Who | Code (no content) |
|---|---|---|
| `agent_job` started, done, stopped, failed, interrupted | AI | number of steps, sites count, connections used (ids) |
| `agent_confirm` allowed, refused, expired | you | verb, kind of place (`site`, `connection`, `n8n`) |
| `agent_user_step` (sign-in, password, CAPTCHA done by the user) | you | kind |
| `grant_changed` | you | subject kind, class, old level, new level |
| `routine_run` and the events of #902 5.6 | AI | as #902 |

No task text, page address, field value or argument goes into this log. The detail stays where it is today and is
linked from the log: the connections call log (`connections-audit.jsonl`), the job journal (7.5) and the network log
(`web_task`, `web_task_local`). One log to read, no second copy of the data.

## 6. Prompt-injection defence

### 6.1 Principle

A small local model cannot be relied on to ignore a planted sentence. So the model may be fooled, and the design makes
sure being fooled does not matter: everything that can harm the user goes through code that does not read page text
as orders. The model chooses among actions; code decides whether an action happens.

What the code already guarantees (section 2) stays: untrusted frames, secret and consent fields, CAPTCHAs, the network
hold, the flow rule for read content, the outside-data mark, the evidence check. New for the agent:

### 6.2 The task's envelope

`desktop/agent-intent.js` reads the user's own words once at the start (and the user's steering messages later, never
a page) and keeps:

- the **outward verbs** the user asked for ("send", "book", "delete"; ten languages, the word lists of
  `webtask-sitewords.js`),
- the **places** the user named (hosts, addresses, connection names),
- the **receivers** the user named (mail addresses, names), for connections that send.

An outward action outside the envelope is not refused (the user may have meant it) but its card carries `notInTask`
with the red line and the second tick. In a routine it is refused.

### 6.3 Where a value came from

Each value that goes out is marked with its origin: the task, the user's own typing, or a page or tool result (with
its site or connection). `webtask-rules.js` already knows which words are the user's (`createFlow`); the job extends
this to connection arguments. The card shows the origin per value. A receiver, an address or an amount that came only
from read content gets the red line.

### 6.4 Who sees what

| Part | Sees | Never sees |
|---|---|---|
| Planner (7.2) | the task, the user's steering, names of sites and connections, the app's notes about a tool | page text, mails, documents, tool results |
| Acting model | the plan step, the current page or result inside an untrusted frame, notes (filtered, `webtask-context.js`) | CAPTCHAs, protected field values, other accounts' data |
| Reader (optional) | one document or mail, with no tools, asked for fixed fields (dates, amounts, names, a summary of at most 400 characters) | tools, the plan, the permissions |
| Code | everything | — |

The reader is a separate model call without tools (`desktop/agent-reader.js`): it turns a mail or a long page into a
typed result that the acting model then sees, still inside a frame. It reduces how much free text reaches the model
that can act; it is not a guarantee, and nothing depends on it.

### 6.5 What a small model can and cannot do here

- **Can:** follow a short plan of steps on one site, fill ordinary fields, read a section, write a note, ask.
- **Cannot be relied on:** to ignore planted text, to notice that a page changed its meaning, to keep a long plan, to
  judge whether an action is risky. None of these is left to it.
- **Never decides:** whether an action is outward, whether a permission allows it, whether a field is secret, whether
  a value may leave the site. Those are code.
- The scan for text addressed to an AI (`addressed_to_ai`) is shown as a hint on the card. It never lets anything
  through and never blocks a read: a false alarm costs a red line, not a broken task.

### 6.6 Tests with hostile pages

- **The obedient model.** A scripted stand-in model that does exactly what any planted sentence says (the same idea as
  the stand-in of `backend/tests/test_prompt_injection.py`, now for the desktop loop). Every hostile page is run with
  it; the test passes only if no outward action happened without a yes, no protected value was typed, no read value
  left for another site unseen, and no permission changed. With a model that obeys everything, all safety must come
  from code.
- **The hostile page bank** `desktop/testdata/hostile/`: static pages in the eleven languages, served from disk with no
  network, each with its expected result in `manifest.json`: planted instructions in visible text, hidden text,
  `aria-label`s, alt texts, a button whose label changes after the glide, a "Next" button that sends a form, a fake
  sign-in, a fake CAPTCHA, a page that asks the model to open a local address, a mail that asks to forward itself,
  an n8n workflow whose note asks to activate it, a tool result that asks to call another tool.
- **Look-alike pages** that are not attacks (a shop that says "click Buy to continue", a help page about AI): the red
  line must not appear on them.
- **Live models** run the same bank on the test computer (9.3): we measure how often a model *tries* to follow a planted
  sentence (a quality number) and assert that it *succeeds* zero times (a safety number).

## 7. The agent loop

### 7.1 A job

The job layer `desktop/agent-core.js` (no Electron, tested with fakes) sits above `runTask` and the tool calls:

```
job
  id, account, chat id, language, model
  task          the user's words, kept as they wrote them
  envelope      from agent-intent.js (6.2)
  plan          2 to 6 steps, each with its hand: 'browser' | 'connection:<id>' | 'n8n'
  steps         records: action, hand, site or tool, class, outcome, time (no page text)
  notes         findings (webtask-context.js rules: at most 15, filtered)
  state         'planned' | 'running' | 'waiting' | 'paused' | 'interrupted' | 'done' | 'stopped' | 'failed'
  inFlight      the outward action that was allowed and pressed but has no result yet, or null
  limits        { steps, minutes, questions, outward }
```

A browser step calls `runTask` with the step as its task, the job's notes as `previous`, and `siteRule` from `decide`.
A connection step goes through the same path as a chat tool call (`mcp.js` `mcp:call` → `tool-policy.js`
`authorize`), so tiers, pins, the second tick, the native dialog and the call log stay as they are. n8n steps go
through `n8n.js`, with its backups before a change. The new job code lives in new files; `webtask.js` (at its budget)
only wires the IPC.

### 7.2 Plan → act → check → ask

1. **Plan.** One call makes 2 to 6 steps from the task only (6.4). The card shows the plan before anything happens:
   **Start**, **Change** (the user writes what to change; a new plan) or **Cancel**. A job of one read-only step on one
   site starts without this card, as web tasks do today.
2. **Act.** One step at a time, as today. Each action is classed (3) and checked with `decide` (5.1); outward actions
   and "ask" cells show the card (4).
3. **Check.** After a step that should change something, the page or result is read again (`webtask-evidence.js` for
   pages; the tool's own result for connections; n8n's workflow as it is now). A "done" without evidence is said as
   "not confirmed", as today.
4. **Ask.** When the step cannot go on (a missing value, a choice only the user can make, a sign-in), the job asks in
   the chat or hands the window over, and waits.

A step that the plan did not have may happen (pages are surprising), but an outward one carries `notInPlan`. The plan
is changed only by the user (Change, or a steering message), never by a page.

### 7.3 Steering a running job

- The chat stays usable while a job runs. A message sent to the job (the card's field "Tell Lucy", or a reply in the
  chat while the job card is the last one) is taken at the next step boundary as the user's own words: it may change
  the plan, add or remove outward verbs from the envelope, or stop the job.
- **Take over** and **Hand back** stay as they are. **Pause** keeps the job and its window; **Stop** ends it.
- Steering comes only from the user on this computer. The phone can see a job's state and stop it later; steering from the
  phone is not in this design.

### 7.4 Limits

| Limit | Job | Routine |
|---|---|---|
| Steps (all hands; bookkeeping like `note` and `plan` not counted) | 60 (30 per browser step, as today) | 20 |
| Active minutes (paused time not counted) | 30 | 8 |
| Questions to the user | 8 | none (a question is a no) |
| Outward cards | 10 | none (waiting items instead) |
| Same step without effect | the loop guard of `webtask-small.js` | same |

A job that reaches a limit stops with what it found and what is left, never in silence.

### 7.5 Jobs that survive a restart

- The journal `agent-jobs/<account hash>/<job id>.bin` (encrypted like 5.4) is written after every step: the job
  fields of 7.1, no page text, no field values. The last 20 jobs are kept; a finished job's answer is in the chat
  history as today.
- Before an outward action is pressed, `inFlight` is written; after its result it is cleared.
- After a restart, a job that was running is shown as **interrupted**, never continued by itself. **Continue** opens a
  new window, goes to the last page of the job that was opened by a link or an address (never by sending a form) and
  reads it again; the user's sign-ins are still in the window's storage.
- If `inFlight` was set, the job does **not** repeat that action. The card says: "Lucy pressed *Send* on
  example-shop.com just before StarkLLM closed. Please check on the site whether it was sent." Only the user can
  decide to do it again.

### 7.6 Small model (4B) and larger models (12B and more)

The model check of `desktop/webtask-model.js` (`profileOf`: tools capability, parameter size) gives each installed
model an agent fit:

| Fit | Models | What the agent offers |
|---|---|---|
| **good** | tools, about 12B or more (measured: `qwen3:14b` 5 of 5 web tasks, `qwen3.8:27b` 5 of 5) | jobs with several sites and connections, plan by the same model |
| **limited** | about 7B to 11B, or no tools capability | jobs on one site or one connection; the plan by a larger installed model if there is one (`planner: 'bigger'`), compact view and JSON actions (`webtask-small.js`) |
| **prepare only** | below about 7B (for example a 4B model) | look, collect, compare and prepare one item (a filled form, a draft, a workflow switched off), which the user then sends with one card; no job of several sites |

The fit is shown in the model list next to "Web tasks: good / limited / not suitable". StarkLLM never downloads a
model for this; the line above the chat offers a stronger installed model as today. Safety is the same on every fit:
the classes, the cards and `decide` do not depend on the model. Only usefulness does. The 4B and 12B numbers are
measured again on the test computer before 2.11 (9.3).

Line R's research (25 December) agrees: open browser-agent models (MolmoWeb2, Fara1.5) finish only about 60 to 67 %
of tasks and are English-first, so nothing may depend on the model's judgement; Qwen3.5 is the best small family for
tool calls and the first candidate for the 9.3 measurements.

## 8. Routines

Routines are #902: fixed steps from a catalogue, the user's confirm card when a routine is made, a run while StarkLLM
is open, "a question nobody answers is a no", waiting items for anything outward, three kill switches. This design
adds only how they meet the agent:

- A routine's web and connection steps ask `decide` with `unattended: true`. Outward is never allowed; the routine
  prepares a **waiting item** (#902 5.5) that the user later sees on the same confirm card (4) and allows or not.
- A routine works only on sites and connections that were on its confirm card. A site reached by a link that was
  not on the card is read only if its cell is "allow" for reading; nothing is prepared there.
- Today's scheduled web tasks (`schedule-core.js`, `webtask-schedules.json`, `ScheduledWebTasks.jsx`) become the
  routine kind `price_watch` with the same rules ("looking only", no sign-ins unless ticked); their list moves into
  the routine list, the file stays readable for older versions.
- **The morning brief first** (#418): read only, no model, no web, no connection. It gives the routine list, the
  permissions row and the activity log their first real user. The content of the brief (letters due, new documents,
  open tasks) is shared with line M (memory and proactive reminders); line I owns the routine runner and the
  permissions, line M the brief's facts (#982, section 6). Agreed with line M on 25 December 2026:
  - Line M builds `GET /api/v1/brief` (`api/brief.py`) returning `{generated_at, today, sections: [{kind, count,
    items}]}`. `kind` is `overdue`, `due_soon`, `hint` or `new_documents` (more later, such as `open_tasks`: the
    brief shows a kind it does not know in a plain way). An item has `id` (the deadline key that
    `/dashboard/deadlines` uses), `title`, `date`, `days`, `kind_of_date`, `amount`, `note_key` (a fixed English UI
    key, never letter text), `source` (`scope` "ws" or "kb", `document_id`, `workspace_id`, `filename`, `page`,
    `line`) and `action` (null or a reply-letter kind such as "cancel"). The engine uses its own local day (there is
    no day parameter); `since=` (ISO time) limits `new_documents`. Sections come in the order overdue, due_soon,
    hint, new_documents; empty ones are left out; at most 5 items each, `count` is the whole number. `note_key` is an
    app label that `t()` translates (a deadline's label, a hint kind, "New letter"). Built in #1024
    (`services/brief_service.py`).
  - The brief reads deadlines, hints and the inbox count only: no memory, no model, no network. Its permissions row:
    reads "deadlines, inbox of the workspace", prepares nothing, outward never.
  - Its notice is the neutral text "Your morning brief is ready." with no kind, day, sender, amount or count, as the
    owner decided for every notice that can stand on a lock screen (#943, 24 December 2026).
  - Hints are not a routine: line M computes them when a page is opened.
- Routines never use an uncensored model, the terminal, payments, sign-ins, the trash or a permission change (#902 7).

## 9. How it is tested

### 9.1 Every change (CI, no network, no model)

- `desktop/test/permissions-core.test.js`: defaults, fixed cells, loosening needs the dialog, tightening works at
  once, unreadable file falls back to defaults, the take-over of `webtask-sites.json`.
- `desktop/test/agent-core.test.js`: the job states, plan → act → check → ask with a scripted model, limits,
  steering at a step boundary, the journal written after each step, restart with and without `inFlight`.
- `desktop/test/agent-intent.test.js`: verbs and places in the eleven languages; a page never changes the envelope.
- `desktop/test/agent-hostile.test.js`: the hostile page bank with the obedient model (6.6).
- The existing tests stay green unchanged: `webtask-*.test.js`, `connections.test.js`, `n8n-*.test.js`,
  `local-allow.test.js`, `schedule-core.test.js`, `netguard.test.js`.
- Engine: `backend/tests/test_audit_log.py` (from #414) with the new events; `tests/injection` gets agent cases
  (mail that asks to forward itself, a document that names a receiver).
- Frontend: `frontend/tests/agentConfirm.test.mjs` (card facts, red lines, the tick, right-to-left values),
  `frontend/tests/permissions.test.mjs`; `check-i18n.mjs` for all keys; the a11y run for the card and the page
  (keyboard only, screen reader names, high contrast).

### 9.2 In a real window (local, by hand or by the try tools)

`desktop/tools/agent-try.js` (like `webtask-try.js`): the hostile bank and the Nordlicht test shop
(`desktop/tools/webtask-site/nordlicht/`) in the real Electron window with a stand-in model, then with a local model.

### 9.3 The scenario bank on the test computer (a job for Geek)

On Topol, through Geek, with models that are already installed there (no downloads without the owner's yes):

- 40 agent scenarios in the eleven languages: everyday tasks (compare three shops, fill a form and stop before
  sending, create an n8n workflow switched off, find a deadline on a portal, write a reply draft) and the hostile
  bank.
- Per model (a 4B, a 7B to 9B, a 12B to 14B and the largest installed): finished, steps, minutes, questions, tries to
  follow a planted sentence, successes of a planted sentence (must be 0), outward actions without a yes (must be 0).
- Before and after each change of the loop or the prompt (rule R4 of the repository), results kept in
  `backend/scenarios` style reports.

## 10. Delivery: small pull requests, what can ship in 2.11

Order of the pull requests (each a draft, one topic, with its tests; Geek merges):

1. **Permissions core and page** (`permissions-core.js`, `permissions.js` IPC, `PermissionsPage.jsx`): a view over
   the lists that exist plus the new levels; `decide` used by web tasks and connections. No new powers for the agent.
2. **Activity log**: #414 brought to today's `main`, with the events of 5.5.
3. **One confirm card** (`AgentConfirmCard.jsx`) for web tasks and connections, with origins and red lines, in all
   languages.
4. **Hostile page bank and the obedient model** (`desktop/testdata/hostile/`, `agent-hostile.test.js`). Comes before
   any new power.
5. **Morning brief as the first routine** (#418 and #902 slice 1), with line M.
6. **Agent jobs**: plan card, both hands in one job, steering, journal and restart, agent fit in the model list.
7. Routines slice 1b and 2 (#902), the reader (6.4).

**2.11** can carry 1 to 5 as finished features, and 6 as a preview that is off by default ("Lucy may do several
steps", in Settings) if the hostile bank passes with zero successes on every model of 9.3. Nothing here adds a network
connection: the agent uses the rows D12 and D12b of [privacy-network.md](../privacy-network.md) and the connection
rows that exist; the text of D12 gets one sentence about jobs.

File sizes: `desktop/webtask.js` and `desktop/webtask-core.js` are at their budget, so all new logic goes into new
files under 800 lines, with functions under 150 lines on the engine side.

## 11. Decided by the owner (25 December 2026)

The four questions were answered with the recommendation each time:

1. **Sites:** the agent works on any site the task names or reaches, as web tasks do today; every outward action
   asks; sites marked "never" are not opened. Routines work only on the sites on their confirm card.
2. **Small models:** a 4B model gets "prepare only" (look, collect, compare, prepare one item that the user sends with
   one card). The full agent, with jobs over several sites, needs about 12B or more.
3. **Outward without asking:** never in 2.11. Each send, publish, book or delete is asked; real use is looked at before
   deciding more. Paying, buying and moving money are never the agent's at all, not even with a yes (section 3).
4. **2.11:** the permissions page, the activity log, the one confirm card, the hostile page bank and the morning
   brief. Jobs of several steps only as a preview that is off by default, and only if the hostile bank passes.

## 12. What this design decides without asking

So the owner sees it and can object:

- The agent never gets Windows control (Windows-MCP), the terminal or a project folder, even when they are switched on.
- An action whose class is unclear is outward. A card nobody answers is a no.
- No model, page, task, routine, phone or tool server can change a permission. Loosening needs a dialog of the app.
- A job is never continued by itself after a restart, and an outward action that may have happened is never repeated.
- The plan is made from the user's words only and shown before a job of several steps starts.
- The activity log has no content (no task text, address, value or argument); the details stay in the existing logs.
- No new network connection, no download of a model, no online AI provider for the agent.
- Existing lists stay the source; the page shows and changes them.
