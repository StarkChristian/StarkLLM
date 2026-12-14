# Building the chat page F in the app (plan for 2.8.2)

Owner's decision (14 Dec 2026): **F is the default chat page.** B (paper sheet) and C (focus) come later as choices
under Settings › Appearance. E (glass) may become a theme look. This plan says what changes where, in which pull
requests, and which tests prove it. It builds on `main` with #543 (the chat list gets the free room, a new chat opens
empty) and #545 (`.app-chat` draws the theme background behind the messages and the message box).

Reference: `f-recommended.html` (and `b-paper.html`, `c-focus.html`) in this folder. `shared/proto.js` names the parts
the same way as below: `sidebar()`, `composer()`, `sw()`, `plusMenu()`, `modeChips()`, `empty()`, `thread()`,
`sourceChip()`, `scamBox()`, `docPane()`.

## What F changes, in short

| Part | Today (main) | F |
|---|---|---|
| Knowledge Base, Web search | buttons in a toolbar above the box, text changes to "… ON" | two small switches (`role="switch"`, `aria-checked`) inside the box, in the row of "+"; the word never changes, the knob moves |
| KB folder filter | a second button next to the KB button | a small gear right of the KB switch, only while it is on |
| Web task, Terminal, Compare models | buttons and pickers in the toolbar | items under "Modes" in the "+" menu, each with one line of explanation |
| An active mode | different chips and pickers in the toolbar | one coloured chip per mode inside the box, above the text, with a 24 px × (web task blue, compare violet, terminal amber) |
| Terminal | shown whenever the desktop bridge has it | shown in "+" only when "Show the terminal" is on in Settings (off by default) |
| Theme background | whole chat page since #545 | unchanged; the box gets no solid strip behind it |
| Answers | Lucy avatar, text | Lucy avatar, text; action row quiet until hover or focus (always visible on touch) |
| Source chip | opens the passages | opens the **letter pane** beside the chat with the source lines marked; second click or × closes it |
| Start page | logo, tagline, AI notice, starters | the same, tidied: notice in a quiet box, four starters 2 × 2 (no greeting bubble since #543) |
| Chat titles in the sidebar | one line, cut | up to two lines, `dir="auto"` per title (a Persian title ending in Latin words is no longer cut in a word) |
| File names (RTL) | one isolate | name isolated in its own direction, extension isolated left-to-right ("name .pdf", not "pdf. name") |

## Pull requests, in order

Each is mergeable on its own and leaves the app working. Sizes: S < 150 changed lines, M < 400, L more.

### 1. Message box switches (S, 2.8.2)
- `InputBar.jsx`: the two toolbar buttons become `<button role="switch" aria-checked>` with a track and knob, moved
  into the row with "+", mic and send (`styles.inputWrapper` gets a bottom row `styles.boxRow`). KB filter button →
  small gear (`aria-label` = the existing "Configure Workspace Knowledge Base filters").
- `InputBar.module.css`: `.switch`, `.track`, `.knob` (logical properties: `inset-inline-start`, so RTL needs no extra
  rule); `.boxRow`.
- Texts: reuse "Knowledge Base", "Web Search"; drop the "… ON" labels from the box (keys stay while other places use
  them; `i18nGaps.test.mjs` reports unused keys).
- Disabled web switch when offline keeps today's reason (`webToggle()`), as `aria-description` and tooltip.

### 2. "+" menu with Modes (M, 2.8.2)
- `utils/addMenu.js`: `addMenuItems({ image, templates, webTask, compare, terminal })` returns
  `['file', 'image', 'template', '|', 'webtask', 'compare', 'terminal']` (the `'|'` = the "Modes" heading; terminal
  only when enabled, web task and terminal only with the desktop bridge, not on the Mac yet).
- `AddMenu.jsx`: renders the heading and two-line items (title + one line), a check mark on active modes,
  `role="menuitemcheckbox"` + `aria-checked` for the modes. Compare opens today's model picker (moved out of the
  toolbar into a small popover anchored to the chip, or directly into the chip as a `<select>`).
- `InputBar.jsx`: the Web task, Terminal and Compare buttons leave the toolbar. The toolbar row disappears when empty.
- `AddMenu.module.css`: wider panel (min 300 px), heading, description line.

### 3. Mode chips inside the box (M, 2.8.2)
- New `components/ModeChips.jsx` (keeps `InputBar.jsx` small) and pure helper `utils/modeChips.js`:
  `activeModeChips({ useWebTask, compareModel, useTerminal, terminalFolder, offline })` → `[{ id, label, tone }]`.
- Each chip: icon, label (`<bdi>` for model and folder names), × with `aria-label` ("Turn off web task", "Stop
  comparing", "Stop using this folder"). The × is 24 px.
- The terminal folder note (today `styles.onlineNote`) moves under the box as one muted line while the terminal chip
  is on.

### 4. Terminal only when enabled (S, 2.8.2)
- New setting `starkllm_terminal_enabled` (localStorage, default off), helper `utils/terminalSetting.js`
  (`terminalEnabled(storage)`, `setTerminalEnabled(storage, on)`).
- Settings › Privacy & network › "Local tools on this PC" (`PrivacyPanel.jsx`, next to the existing section): a switch
  "Show the terminal in the + menu" with one line of explanation.
- `App.jsx`: `useTerminal` is forced off when the setting is off (one line where `useTerminal` is passed to InputBar).

### 5. Page look F (M, 2.8.2)
- `ChatArea.module.css`: answer column (max 780 px), user bubble, quiet action row, source chip as a button with an
  open state, scam box with a 4 px start edge (red stays `--danger*` from `a11y.css`), date note.
- `InputBar.module.css`: the box as one card (`--c-radius` 20 px), transparent wrapper so #545's background shows
  beside and below it; AI notice line kept (EU AI Act Art. 50, `aiNote`).
- Start page: move the welcome block out of `ChatArea.jsx` into `components/StartPage.jsx` (it frees lines in
  `ChatArea.jsx`, which is at 1112 of its 1117 budget). Notice in a quiet box, starters 2 × 2.
- Sidebar chat titles: two-line clamp and `dir="auto"` (`Sidebar.module.css` is at its budget of 1312: replace the
  `white-space: nowrap` rules, do not add lines; `Sidebar.jsx` 810 of 812: only the `dir` attribute).
- `a11y.css`: focus ring for the switches and chips if the theme rule does not reach them.

### 6. File names right-to-left (S, 2.8.2)
- New `utils/fileName.js`: `fileNameParts(name)` → `{ base, ext, dir }` (dir from the first strong letter of `base`).
  Rendered as `<bdi dir={dir}>{base}<bdi dir="ltr">{ext}</bdi></bdi>`.
- Use in the source chip label, the attachment card, the letter pane header, the document list.
- Test with Persian, Arabic, Latin, mixed (a Persian name with a Latin company name and Persian digits, as in the sample data of F), no extension, two dots.

### 7. Letter pane on a source click (L, 2.8.2 if the two weeks allow, else 2.9)
- New `components/LetterPane.jsx` + `.module.css`. Opens from the source chip of an answer; shows the page text of
  the source document with the cited lines marked and scrolled into view; "Open document" opens today's
  `DocumentViewerModal`. × and Esc close it; focus returns to the chip.
- Data: the citation already carries document, page and line range (`utils/sourceLine.js`, `utils/citedSources.js`).
  The page text comes from the same endpoint `DocumentViewerModal` uses; no new network connection, nothing leaves
  the PC.
- Layout: beside the chat from 1180 px window width; below that it lies over the chat (drawer at the inline end).
  Line numbers in the UI language's digits (`digits.test.mjs` rules).
- `App.jsx` / `ChatArea.jsx`: only the open state and one prop (`onShowSource`), to stay inside the budgets.

### 8. Layout setting (S, with 7 or right after)
- `starkllm_chat_layout` in localStorage: `'standard'` (F, default) | `'paper'` | `'focus'`; helper
  `utils/chatLayout.js` (`savedChatLayout(storage)` returns `'standard'` for anything unknown).
- `main.jsx`: set `data-chat-layout` on `<html>` before the first render, like `data-theme` (no flash).
- Settings › Appearance: a picker with three small previews (new `components/ChatLayoutPicker.jsx`, so
  `Settings.jsx` stays under its budget of 1553). Until 9 and 10 exist, only "Standard" is offered.

### 9. Paper sheet layout B (M, after 2.8.2)
- CSS only, in a new `chatLayouts.css` (imported by `main.jsx`; `index.css` is at its budget):
  `[data-chat-layout="paper"]` answer sheets with a coloured start edge, serif reading font for Latin scripts
  (Persian, Arabic, CJK keep the UI font), footnote-style source chips with the number in the answer text.
- Sidebar tabs (Chats / Folders / Documents) from sample B are left out at first: they change `Sidebar.jsx`, which has
  no room. Possible later with a split of the sidebar into smaller components.

### 10. Focus layout C (M/L, after 2.8.2)
- `[data-chat-layout="focus"]`: answers without the avatar column (name line instead), start page with the box in
  the middle (StartPage.jsx renders the box slot), icon rail for the sidebar on wide windows.

## Texts (English key → all of ar, de, es, fa, fr, it, ja, tr, zh)

New keys (plain words, `check-i18n.mjs` fails on a missing one; Persian "computer" in its plain form):

| Key | Where |
|---|---|
| `Modes` | "+" menu heading |
| `Lucy does the task on websites in her own browser and asks before buying or sending.` | web task item |
| `Ask a second model on this PC and see both answers.` | compare item |
| `Works in one folder you choose and asks before every change.` | terminal item |
| `Turn off web task` | × of the web task chip |
| `Show in the letter` / `Close the letter` | source chip, pane × |
| `Source in the letter` | pane heading |
| `Show the terminal in the + menu` + `Off: the terminal does not appear in the message box.` | Settings |
| `Chat page layout`, `Standard`, `Paper sheet`, `Focus` + one line each | Settings › Appearance (PR 8–10) |

Reused: "Knowledge Base", "Web Search", "Web task", "Terminal", "Compare models", "Compare with {model}", "Stop
comparing", "Stop using this folder", "Add a file", "Add an image", "Add a prompt template", the AI notice.

## Tests

Existing tests that read the changed files and must stay green (adjust only where they pin old markup):
`inputBarNames`, `addMenu`, `privacyToggles`, `webTaskOff`, `webTaskMode`, `chatModes54`, `sendButton`,
`rtlSmallItems28`, `lucyAvatar28`, `sourceLine`, `sources`, `zoom400`, `themeRules`, `regenerate` (#543),
`i18nGaps`, `locales`, `bidi`, `digits`, and `npm run a11y` (axe, all themes).

New tests:
- `inputSwitches.test.mjs`: both switches have `role="switch"`, `aria-checked`, a label that does not change with the
  state; the web switch is disabled offline with a reason.
- `addMenu.test.mjs` (extend): order of items, heading only when a mode exists, terminal only when enabled, no web
  task or terminal without the bridge or on the Mac.
- `modeChips.test.mjs`: one chip per active mode, labels isolated, × labels present in all languages.
- `terminalSetting.test.mjs`: default off; off forces `useTerminal` off.
- `fileName.test.mjs`: the cases of PR 6.
- `letterPane.test.mjs` (PR 7): line range → marked lines, digits per language, Esc/× return focus to the chip.
- `chatLayout.test.mjs` (PR 8): unknown values fall back to `standard`; `data-chat-layout` set before render.

## Line budgets (`scripts/architecture-budget.json`)

| File | Now | Budget | Plan |
|---|---|---|---|
| `ChatArea.jsx` | 1112 | 1117 | shrinks: StartPage.jsx moves out (PR 5) before LetterPane wiring (PR 7) |
| `App.jsx` | 2274 | 2274 | no growth: pass `terminalEnabled` and pane state through existing props objects |
| `Settings.jsx` | 1540 | 1553 | picker in `ChatLayoutPicker.jsx` |
| `Sidebar.jsx` | 810 | 812 | only an attribute |
| `Sidebar.module.css` | 1312 | 1312 | replace rules, add none |
| `index.css` | 1094 | 1094 | new CSS goes to `chatLayouts.css` |
| `InputBar.jsx` | 584 | 800 (limit) | gets smaller: buttons leave, ModeChips.jsx takes the chips |

## Checks before each merge

`cd frontend && npm test && node scripts/check-i18n.mjs && npm run build && npm run a11y`, `python3
scripts/check-languages.py && python3 scripts/check-architecture.py`; screenshots in a dark, a light and a pattern
theme, in English and Persian, at 1440 × 900 and 1100 × 800 (the pane as a drawer), and at 400 % zoom.
