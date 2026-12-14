# Phone and tablet chat page: samples (December 2026)

Static HTML prototypes for the Android and iOS apps, following the PC choice of 14 December 2026 (F is the default
chat page, Paper and Focus are choices under Settings > Appearance). Nothing in the apps is changed.

Open `index.html` in a browser: a live viewer (sample, device, theme, language, screen), the samples with their good
and weak points, what other chat apps do on phones and tablets, the recommendation and the questions for the owner.

| File | What |
|---|---|
| `f-drawer.html` | F · Standard, the owner's choice: opens on the today dashboard with one big New chat button; chat list, workspace and places in a drawer; pencil for a new chat inside a chat |
| `f-tabs.html` | F with today's floating tab bar (Chat, Documents, Deadlines, More); a rail on tablets |
| `b-paper.html` | B · Paper: answers on a sheet, footnote sources, drawer with tabs |
| `c-focus.html` | C · Focus: plain answers, the box in the middle of the start page |
| `frame.html` | one sample in a device frame (used by the viewer and the screenshots) |
| `shared/m.js`, `shared/m.css` | the shared renderer and structure; each sample sets `window.M_OPTS` and its colours |
| `shared/data.js` | the conversation, chats and letter (copied from `design/chat-page`) |
| `shared/m-data.js` | the phone texts in English and Persian (escaped, so the language check passes) |
| `tools/shots.sh` | all screenshots into `shots/` (needs Chrome) |

The layout follows the window size like the Android window size classes: `cover` (Z Flip outer screen, about
340 x 354), `compact` (phones, the Flip opened), `medium` (600-839) and `expanded` (840 and wider: list and chat side by
side, the letter as a third column). URL parameters: `theme`, `lang=en|fa`, `view=home|chat|empty` (home: the today dashboard, the default of f-drawer),
`sheet=plus|source|drawer|ws`, `modes=webtask,compare,terminal`, `term=1`, `posture=flex`, `at=last`, `size=`.

`shots/`, the Persian PDF and its source `compare-fa.html` are not in git.

The build plan for Android and iOS is in [IMPLEMENTATION.md](IMPLEMENTATION.md).
