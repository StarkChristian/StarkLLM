# Settings: clearer groups and a nicer page (design study, December 2026)

Design only: no app code is changed. Two drafts as static pages that load nothing from anywhere:

- **Draft A, "Calm" (recommended):** [a-calm.html](a-calm.html). While Settings is open, its list takes the place of the side bar.
  A start page shows what is used most; every page is plain rows; what only experts need is closed at the end of its page.
- **Draft B, "Window":** [b-window.html](b-window.html). Settings is a window over the chat with seven tabs; one tab holds everything for experts.

Open a page with `?view=start`, `look`, `answers`, `experts`, `documents`, `privacy` or `search` (B: `start`, `privacy`, `experts`),
and add `&theme=dark`. Persian: `?view=start&lang=fa` (A only). The controls are drawn, they do not work. The numbers, the date, the
model and the PC in the pictures are examples. Pictures: [shots/](shots/).

| Start, light | Privacy and permissions | Search | For experts, open |
|---|---|---|---|
| ![](shots/a-1-start-light.png) | ![](shots/a-4-privacy-light.png) | ![](shots/a-5-search-light.png) | ![](shots/a-6-answers-experts-open-light.png) |

## What is wrong today

Read from the code of `main` at d1fe10cf (`Settings.jsx`, `SettingsNav.jsx`, `settingsGroups.js` and the panels); the app itself was not started for this.

1. **Too many pages for what is in them.** 22 pages in 6 groups. The overview prints the name of each page and each group, so it is
   28 links at once. Some pages hold a single setting (Knowledge Base), others hold several topics one below the other
   (Privacy & network has six topics, Local Tools has five).
2. **Up to three lists side by side.** The side bar of the app, the list of the group and the page. To go from "Appearance" to "Chat", the way
   leads back over the overview.
3. **Expert words in front.** "Semantic Chunking", "Hybrid Search (Vector + TF-IDF)", "Top P", "list_workspace_files" stand open beside
   everyday settings; the choice of the AI model shares its page with Temperature and an API address.
4. **The search finds page names only.** "calendar", "dark", "password", "cookies", "font" or "n8n" find nothing, though all of these can be set.
5. **Two switches do nothing.** "Semantic Chunking" and "Auto-index on Upload" are saved in the window and read by no other part of the
   app; the engine always splits by meaning. See "Found on the way".
6. **Saving is different from page to page.** The colour theme applies at once, the font size on the same page only after "Apply Settings"; most
   pages have a save button of their own with a name of its own, others save at once.
7. **Names that hide the thing.** "Document search" and "Knowledge Base" (settings of the same topic on two pages), "Local Tools" (tool
   servers and n8n) beside "Local tools on this PC" (a web-task permission on another page), "Other apps" beside "Connections".
8. **Permissions are spread.** What StarkLLM may do stands on Privacy & network, Local Tools, Connections, Other apps and Phone.

Good today, and kept: the privacy switch in the top bar, one question before StarkLLM becomes less private, Esc and the back key, opening one
page directly from elsewhere, the help button of the page.

## Five competitors

Read on 19 December 2026 from public pages. None of the programs was installed or opened, so what a page does not say is marked "not verified".

| | Groups | Way through | Search in settings | Simple / expert | Worth taking | Not for us |
|---|---|---|---|---|---|---|
| **LM Studio** [1][2][3] | One tab for each part; the sources name Chat, Hardware, Server and Developer. Full list not verified | A settings window, Ctrl+, | Not verified | Yes: a Developer Mode, off or on for the whole app. It replaced three levels | Two levels are enough; three were given up | One switch for the whole app: whoever needs one expert value gets all of them |
| **Jan** [4] | Model management, settings of each model, hardware, preferences | Icon bottom left; model values behind a gear beside the model | None described | Not named; per-model values are kept out of the general pages | Values of a model stand with the model | The docs name two different places for the same token; factory reset beside everyday settings |
| **Open WebUI** [5][6] | Personal pages and an Admin part; since 0.11 one surface instead of two | One surface, a list | Yes: one box on top for personal and admin settings | By role (administrator), not by knowledge | One search over everything, old links still lead to the right page | Pages for many users and roles, too much for one PC |
| **ChatGPT desktop** [7][8] | A flat row of about a dozen pages (General, Appearance, Notifications, Browser, Personalization, ...); in the general help Data controls is one page | Menu or Ctrl+, | Only for shortcuts | None described | One page for data; permissions with exceptions for single sites | A long flat list; a toy page (pets) beside permissions |
| **Claude desktop** [9][10] | Two parts in one list: the account, and this desktop app. Pages were regrouped and renamed in December 2026 | A list at the side, the page beside it | None described | A Developer page; a page for capabilities (memory, tools) | One list, one page; memory and tools on one page; a short list with a clear second part | The same name ("General") twice in one list |

Sources: [1] <https://lmstudio.ai/docs/app/user-interface/modes>, [2] <https://lmstudio.ai/changelog/lmstudio-v0.4.0>,
[3] <https://www.lmstudio.ai/blog/lmstudio-v0.3.16>, [4] <https://docs.jan.ai/desktop/settings>,
[5] <https://docs.openwebui.com/getting-started/quick-start/settings.md>, [6] <https://openwebui.com/blog/v0-11-0-the-interface-reorganized>,
[7] <https://learn.chatgpt.com/docs/reference/settings.md>, [8] <https://help.openai.com/en/articles/7730893->,
[9] <https://claude.com/docs/cowork/claude-desktop-changelog.md> (the first part of a long page; most of the entries about Settings there are
marked as the version for other providers), [10] <https://camp-claude.github.io/learn/settings-tour> (a guide by others, not official; it may
show the order before the change).

What the five have in common: one list and one page beside it, plain names, and a place apart for experts. None of the pages read describes a
start page with the state of privacy, protection and backup. That can be our own.

## The new structure (draft A)

Nine pages and a start page in one list. The list is always there; nothing is deeper than one step below a page.

| Page | Simple view | For experts (closed, the search finds it too) |
|---|---|---|
| **Overview** | State of privacy mode, protection and backup; AI model, about you, language, colour theme, font size, reading languages | |
| **Look and language** | Colour theme, font size, Lucy, language, calendar, keyboard shortcuts | |
| **Answers and AI model** | AI model, about you, custom instructions, instructions for this workspace, long chats | Provider, Temperature, Top P, Max Tokens, memory values, context sizes |
| **Documents and letters** | Reading photos and scans, file types, letters from a folder and from e-mail, your details for letters, better search | Hybrid search, query rewriting, context compression |
| **Privacy and permissions** | Privacy mode, what each mode blocks, what StarkLLM may do, what happened | None: nothing about privacy is closed away |
| **Protection and backup** | Protection, start-up passphrase, recovery key, automatic backup, make / test / restore a backup | Locked search index, older backup (.zip) |
| **Apps and tools** | Connections, your own n8n, other apps, Stop all connections | Tool servers (MCP), built-in tools, .mcpb files, call log, addresses and set-up texts |
| **Phone** (desktop app) | Allow phones, pair, paired phones and their rights, away from home | Direct connection, port on the router |
| **Account** (only with an account) | User name, password | |
| **Updates and about** | Version, update check, contact, licence | |

"Used most" is a judgement from everyday use, not a measurement: StarkLLM collects no usage data.

Rules of the page: one row is one setting with one line of explanation and its control at the end. Switches and choices apply at once with a short
"Saved"; only texts, passwords and accounts keep a button. Big topics (e-mail account, protection, connections, n8n ...) open today's
panel unchanged, one step deeper, with a way back.

### Privacy and permissions are never weakened

- The privacy switch stays in the top bar on every page, also in a narrow window, and again on its own page and (as state) on the start page.
- A less private mode still asks first. Every default stays as it is. All rights that are asked for each time stay that way.
- The online AI provider is set under "For experts", and its state is also a row in Privacy and permissions, so it cannot be overlooked.
- If a value under "For experts" sends something off this PC or differs from the default, the closed line says so (to be built; not drawn).

## Every entry of today, old place to new place

"Desktop" = only in the desktop app.

| Today: group > page | Entry | New page |
|---|---|---|
| General > Appearance | Font Size; Color Theme & Palette (23); Show Lucy, the helper robot | Look and language |
| General > Language & Locale | Language; Calendar; note about the language of answers | Look and language |
| General > Keyboard Shortcuts | List of shortcuts | Look and language > Keyboard Shortcuts |
| General > Account (not for the local user) | Username; Change Password; warning about the example key | Account (the warning also on Overview) |
| AI and answers > Custom Instructions | Profile Context; Custom Instructions | Answers and AI model |
| AI and answers > Instructions for this workspace | Workspace System Prompt; Clear | Answers and AI model |
| AI and answers > Model Settings | Local Ollama Model, fit and recommendation | Answers and AI model ("AI model"), also on Overview |
| | AI Inference Provider; Quick Presets; Base URL; API Key; Model ID; Privacy Note | Answers and AI model > For experts; state also in Privacy and permissions |
| | Temperature; Top P; Max Tokens; Reset to Defaults | Answers and AI model > For experts |
| AI and answers > Chat | Summarize long chats automatically | Answers and AI model |
| | Summarize when the memory is ... % full; Newest turns always kept; Context size; Context sizes of other models | Answers and AI model > For experts |
| Documents and letters > Document search | Hybrid Search; Query Rewriting; Context Compression | Documents and letters > For experts |
| | Semantic Chunking | Has no effect today: decide first (question 3) |
| | Better search with a reranker (download, remove, state) | Documents and letters |
| Documents and letters > Knowledge Base | Auto-index on Upload | Has no effect today: decide first (question 3) |
| | Supported File Types | Documents and letters |
| Documents and letters > Reading photos and scans | Languages: download, turn on, remove | Documents and letters |
| Documents and letters > Letters from a folder | Add a folder; Watched folders; Import history | Documents and letters |
| Documents and letters > Letters from e-mail | Accounts (desktop); Check now; Import older messages; Import history | Documents and letters |
| Documents and letters > Your details for letters | Name and address | Documents and letters |
| Privacy and safety > Privacy & network | Privacy mode; What each mode blocks | Privacy and permissions, top |
| | Cookie banners; site rules; Terminal; Local tools on this PC (desktop) | Privacy and permissions > What StarkLLM may do |
| | Connections (list, filter, Live, Clear list); Delete its cookies and sign-ins | Privacy and permissions > What happened |
| Privacy and safety > Protection | Turn on / off; Unlock; What this means for you; Your recovery key; Safety copy; Start-up passphrase; Windows drive encryption | Protection and backup |
| | Locked search index | Protection and backup > For experts |
| Privacy and safety > Backup & Restore (administrator) | Encrypted backup: make, test, restore, old data; Automatic backup (desktop) | Protection and backup |
| | Older backup (.zip) | Protection and backup > For experts |
| Apps and connections > Connections (desktop) | Catalog; Your connections; Stop all connections | Apps and tools |
| | Install from a .mcpb file; call log | Apps and tools > For experts (the call log also from What happened) |
| Apps and connections > Phone (desktop) | Allow a phone; Pair a phone; Paired phones and rights; Phones away from home | Phone |
| | Try a direct connection first; Open a port on the router | Phone > For experts |
| Apps and connections > Local Tools | Your own n8n: sign in, token, other hosts, backups (desktop) | Apps and tools |
| | Enable Local MCP Host; three read-only tools; Configured Servers; Tool servers (MCP) on this PC (desktop) | Apps and tools > For experts |
| Apps and connections > Other apps | Allow other apps; Keys | Apps and tools |
| | Addresses; Set up a program | Apps and tools > For experts |
| About > About StarkLLM | Version; Check for updates (desktop); licence, contact, legal text | Updates and about |

Not in the app's Settings page and not changed: the tray menu of the desktop app, the theme button of the side bar, the memory manager opened from the chat.

### Room for 2.9

| Coming | Where it goes |
|---|---|
| One permissions page with the activity log | Privacy and permissions is already built for it: "What StarkLLM may do" takes the rights of tools, phones, other apps and routines; "What happened" grows from the list of connections to the activity log |
| Visible memory | A row "What StarkLLM remembers" in Answers and AI model, with off / on for each workspace, as planned |
| Routines | A page of its own between Apps and tools and Phone; their rights stand in Privacy and permissions |

## Draft B in short

Good: the chat stays where it is, the window feels light, experts have one clear place. Less good: the window covers the privacy switch of the top
bar; seven tabs are the limit, so routines (2.9) find no room; long names break in German, French or Turkish; the settings of one topic
are torn apart (the model on one tab, its context size on another); long panels (protection, n8n) are cramped. In the picture of Privacy the
list of connections follows below by scrolling.

**Recommendation: draft A.** It removes a whole level, has room for 2.9, works with today's panels, and the state of privacy, protection and backup is
the first thing one sees.

## Cost of building A

Eight small pull requests, each one usable on its own. Sizes: S = up to about 200 lines, M = up to about 500, without translations.

| # | Step | Size |
|---|---|---|
| 1 | Two switches without effect (question 3), the Clear button, the hint to a page that does not exist | S |
| 2 | Settings in a register: each entry with page, name, search words, expert or not; a test that every entry of the table above has a place | M |
| 3 | Search over that register, with a jump to the row (works in today's page already) | M |
| 4 | The list in place of the side bar, the new groups, narrow window, Esc / back key; old page ids keep working for links from chat, inbox, help and tour | M |
| 5 | Shared row, switch and "For experts" parts; Look and language, Answers and AI model; values apply at once | M |
| 6 | Documents and letters, Apps and tools, Phone, Protection and backup: rows that open today's panels | M |
| 7 | Privacy and permissions: sorted into the three parts; no change of what is asked or blocked | M |
| 8 | Overview; help articles and tour in ten languages (about 30 places name a path in Settings in the English articles alone); screenshots | M |

About 60 new short texts in ten languages. `Settings.jsx` (1540 lines) gets smaller with every step.

## Found on the way (by reading the code, not yet tried in the app)

- "Semantic Chunking" (`rag_semantic_chunking`) and "Auto-index on Upload" (`kb_auto_index`) are only written and read in `Settings.jsx`.
- "Clear" in the instructions of a workspace seems to save the old text again: `saveWsSystemPrompt()` runs before the empty text has arrived.
- The n8n panel points to "Settings > Tools", a page that does not exist (it is "Local Tools").

## Questions for the owner

1. A or B? (Recommended: A.)
2. Is the side bar with the chats allowed to step aside while Settings is open? (Recommended: yes, one click brings it back.)
3. The two switches without effect: take them away, or make them work? (Recommended: take "Semantic Chunking" away, the engine always does it;
   for "Auto-index on Upload" first look at what an upload does today.)
4. Plainer names where today's are technical, for example "AI provider" for "AI Inference Provider", "Longest answer" for "Max Tokens"? The drafts
   still show today's names. (Recommended: yes, with step 5.)
5. Before the routines and the memory of 2.9, or together with them? (Recommended: before, so that they find their place.)

## Checks

`node design/settings-2026/tools/build.mjs` builds the pages from `src/`; `node design/settings-2026/tools/shots.mjs` makes the pictures with headless
Chrome and checks each view: contrast (WCAG AA, 4.5:1; large text 3:1), cut text, text outside the window, missing Persian texts. All 19 views pass. The
contrast check covers text, not icons and borders. Not checked: screen readers, the other eight languages, the other 21 colour themes.
The new Persian texts are a first version and need a reading. Icons: Lucide (ISC), as in the app.
