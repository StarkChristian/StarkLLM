# Chat page design samples (for 2.8.2)

Static, clickable prototypes of the chat page, made so the owner can choose a direction before anything is built in
the app. No backend, no network, no app code: open any file in a browser.

| File | Sample |
|---|---|
| `index.html` | Comparison page: live preview of every sample, notes on other chat apps, recommendation |
| `a-clear.html` | A · Clear: today's page, tidied |
| `b-paper.html` | B · Letter desk: answers on paper sheets, footnote sources, sidebar tabs |
| `c-focus.html` | C · Focus: icon rail, plain-text answers, message box in the middle of the start page |
| `d-side-by-side.html` | D · Letter beside the chat: the letter always open with the source lines marked |
| `e-glass.html` | E · Lucy's room: frosted glass over a full-window theme picture |
| `f-recommended.html` | F · Recommended: A, plus D's letter pane opened by a click on a source chip |

All samples share `shared/proto.js` (the page parts and the clicks), `shared/data.js` (made-up sample content in
English and Persian; the Persian strings are stored as `\u` escapes) and `shared/base.css`. Each sample file holds
only its own layout options and colours.

Address parameters, useful for screenshots: `theme=dark|light`, `lang=en|fa`, `view=chat|empty`, `menu=1` (the "+"
menu open), `modes=webtask,compare,terminal` (active mode chips), `term=1` (Terminal enabled in Settings), `pane=1`
(letter pane open in F), `shot=1` (hide the demo bar).

`tools/shots.sh <folder> <sample> ...` takes the screenshots with headless Chrome (1440 × 900). The screenshots, the
Persian comparison page and its PDF are not kept in git.

Decided for every sample: Knowledge Base and Web search stay as two small on/off switches; Web task, Compare models
and Terminal sit in the "+" menu with a one-line explanation; an active mode is a coloured chip with × inside the
message box; Terminal shows only when enabled in Settings; the theme background covers the whole page; the AI notice
stays on the start page and under the message box.
