# Phone and tablet chat: build plan (Android and iOS)

Status: plan only, no app code yet. The build starts after version 2.8.1 is published.
Samples: `f-drawer.html` (the chosen design), `b-paper.html` and `c-focus.html` (the two layout options), see
[README.md](README.md). Code references are to `main` at 2.8.1 (f6e5410c).

## Owner decisions (14 Dec 2026)

| # | Question | Decision |
|---|---|---|
| 1 | Navigation on the phone | **Sample F with the drawer.** The floating pill (Android) and the tab bar (iOS) go away. |
| 2 | What the app shows when it opens | **The today dashboard with one clear "New chat" button.** Not a new chat. |
| 3 | Layout choice (F, Paper, Focus) | **A setting on each device, F by default.** Not synced with the PC. |
| 4 | Flip cover screen | **On hold.** No cover-screen work in this plan. The Flip folded or opened is a normal phone. What exists today (`isCompactHeight()`, the cover deadlines widget) stays as it is. |
| 5 | Colours (owner request) | **Light: the Paper colours** (warm off-white) by default, with F's violet. **Dark: D1, almost neutral warm brown** (background `#1c1814`, cards `#26211b`) instead of black. Values and contrast ratios: [COLORS.md](COLORS.md). |

## The screens

### 1. Today (start screen)

What the app opens on, and where Back from a chat returns. One column on the phone; the cards side by side on a
tablet.

- **Top bar:** menu button (opens the drawer), the title "Today" with the PC name and its status dot. There is no pencil
  here, so the big button stays the one way to start a chat.
- **Greeting:** the date as a small coloured line, then "Good evening, <name>", with Lucy in the connection ring beside
  it. This is today's `HomeScreen` header.
- **Photograph a letter:** the big button, as today. In tabletop posture it moves below the fold, as today.
- **Waiting questions:** today's `QueueCard`, shown only when something waits.
- **Deadlines:** the next two or three rows (date, sender, amount, a "Possible scam" tag when the PC flags the letter),
  with "All · n" opening Deadlines.
- **New documents:** the newest two, with "All · n" opening Documents.
- **Recent chats:** the last two, a tap opens the chat.
- **Bottom bar, fixed:** one big **New chat** button (at least 56 dp/pt high, full width, the accent colour, with the
  hint line "Ask about a letter or anything else"). Under it: "Asks in [workspace ▾]", which switches the workspace for
  the new chat. A tap opens an empty chat in that workspace with the keyboard up (scenario M03).
- **Removed from this screen:** the question field (`InputBar`), the suggestions (they move into the empty chat, which
  already shows them: `EmptyChat.kt`, iOS `Suggestions`) and the workspace list (iOS `HomeView` section; it is in the
  drawer now).
- **Pull to refresh** stays.
- Text shared from another app, the quick-settings tile and the home-screen shortcut open a **new chat**, with the text
  in its field, not the dashboard (today `state.draft` and `focusAsk` go to the Home field).

### 2. Drawer (all navigation)

Slides in from the start side (from the right in Arabic and Persian). From top to bottom:

1. the StarkLLM mark; the PC line with its status, which opens the list of PCs as today (`Drawer` in `Screens.kt`)
2. **New chat**, the big button
3. "Search chats" and the workspace chip; the chip opens the workspace sheet (switch, plus "Manage workspaces", which
   opens today's `WorkspacesScreen`)
4. the chats of the chosen workspace by day: Pinned, Today, Yesterday, Earlier. Dates use the user's calendar setting
   (`Dates.kt`).
5. the places with counts: Today, Documents (n), Deadlines (n), This PC, Privacy, Settings, Help

A long press on a chat offers Rename, Pin and Delete. Delete asks first, as `ChatsScreen` does today (M11).

### 3. Chat

- **Top bar:** the menu button, the chat title with the workspace chip under it, and the pencil (a new chat in the same
  workspace). The Android Back gesture and the iOS back swipe return to Today.
- **Answers:** in F, Lucy's small avatar above each answer. The scam box comes first, then the text, the date note and
  the sources.
- **Sources:** in F, a chip under the answer, "n sources". A tap opens a bottom sheet with the marked lines of the
  letter and "Open the whole letter". On a tablet, the sheet is a third column instead.
- **Box (composer):** + on the start side, the field, then the microphone, which becomes Send once there is text (hold
  to talk stays). Above the field are two small switches: **Documents** (knowledge base) and **Web**. Under about
  335 dp of width they show short labels.
  - The Documents switch replaces the switch in the attach sheet. It is still saved as today (`AppPrefs.useKnowledgeBase`).
  - The Web switch sends `use_web_search`. The engine supports it already (`backend/app/api/chat.py`). It is shown only
    when the PC reports web search as allowed (online mode), and the hint says that the PC searches.
- **+ sheet:** Camera, Photos, Files (today's `AttachSheet` tiles), "Modes" (Web task, Compare, and Terminal only when it
  is turned on on the PC), and the AI model row. A chosen mode shows as a removable chip above the field. These three
  modes are a later step (PR A7/I6). The first build shows only the attach tiles and the model.

### 4. Sizes and postures

| Window | Layout |
|---|---|
| compact (under 600 dp/pt wide): every phone, the Flip folded or opened | Today or chat full screen; the drawer is modal |
| medium (600–839) | Like compact, with wider margins; the Today cards in two columns |
| expanded (840 and wider): tablet, big phone sideways | List-detail: the drawer content is a fixed pane (about 330 dp) and Today or the chat is on the right. A source opens as a third pane (about 360 dp). On Today, the bottom New chat bar is hidden there, because the pane has the button. |
| Flip half folded (tabletop) | Today: the cards above the fold, New chat and Photograph a letter below. Chat: the answer above, the box below. Uses the existing `FoldAware`/`rememberPosture`. |

Use the window size, not the device model. Android: `currentWindowAdaptiveInfo()` / window size class. iOS:
`horizontalSizeClass`.

### 5. Layout setting (per device)

Colours and layout are two separate settings. Colours: light (the Paper colours) or dark (D1), or as the system; the values are in [COLORS.md](COLORS.md) and every text pair passes WCAG AA.
Settings → Appearance → **Layout**: Standard (F, default), Paper, Focus. It is stored on the device (Android
`AppPrefs.layout`, iOS `@AppStorage("layout")`) and not sent to the PC. It is separate from the existing theme choice
(`Themes.kt`), which stays.

| | Standard (F) | Paper (B) | Focus (C) |
|---|---|---|---|
| Answer | Lucy avatar, plain text | in a white card | plain text, no avatar |
| Sources | chip, bottom sheet | numbered footnotes under the answer | chip |
| Switches by the box | small switches with labels | pills | icons only, with names for the screen reader |
| Empty chat | box at the bottom | box at the bottom | box in the middle with the suggestions |

The Today dashboard and the drawer are the same in all three layouts.

## What changes in today's code

### Android (`mobile/android/app/src/main/java/com/starkllm/app/`)

| File | Today | Change |
|---|---|---|
| `ui/ChatUi.kt` (1085 lines, budget 1090) | `HomeScreen`, cards, `WorkspacesScreen`, `ChatsScreen`, `ChatScreen`, `InputBar`, `AttachSheet` | **Split first** (no visible change): `ui/Today.kt` (HomeScreen and its cards), `ui/Composer.kt` (InputBar, AttachSheet, ModelRow), `ui/Answer.kt` (Question, Answer, TypingDots, readableSource), `ui/Workspaces.kt`. `ChatUi.kt` keeps `ChatScreen` only and its budget entry is lowered. |
| `ui/Today.kt` (new, from `HomeScreen`) | dashboard plus question field | Remove the `InputBar`, the suggestions and the top-bar pencil; add `NewChatBar` (the big button and "Asks in"); limit the deadlines and documents cards to 2–3 rows with "All"; add `RecentChatsCard` from `state.recent`. |
| `ui/Screens.kt` → `Drawer` | PC switch, New chat item, the places, recent chats of all workspaces | New order (section 2): big New chat button, search, workspace chip, chats of the workspace by day, the places with counts. Move the drawer to `ui/Drawer.kt` (Screens.kt is 523 lines). Gestures are enabled on Today and Chat too. In expanded width the same content is a `PermanentNavigationDrawer`/pane. |
| `ui/Glass.kt` → `NavTab`, `FloatingNav` | glass pill on 4 screens | Remove. `StarkScaffold(nav = …)` loses the parameter; the 4 screens get the menu button. |
| `ui/ChatUi.kt` → `ChatsScreen` | per-workspace chat list with FAB | Remove; the list is in the drawer. `Screen.Chats` goes from `AppViewModel`. |
| `ui/Composer.kt` | + sheet with tiles, model, KB switch | Switches row above the field (Documents, Web), short labels in narrow width; + sheet without the KB switch. |
| `ui/Answer.kt` | sources as text lines | Source chip and `SourceSheet` (ModalBottomSheet); expanded: third pane. |
| `AppViewModel.kt` (947, budget 947) | `Screen.*`, `go`, `back`, `newChat`, `startNewChat`, `askNew` | No growth: put chat grouping by day and the drawer search in `ui/ChatList.kt`. `back()` from Chat → Today. `askNew` is no longer used by Home (tile and share go to `startNewChat` with a draft). |
| `data/Models.kt` → `ChatRequest` | `use_knowledge_base` | Add `use_web_search` (default false). |
| `data/AppPrefs.kt` | theme, kb, … | Add `layout` (`standard`, `paper`, `focus`) and `web`. |
| `ui/Posture.kt`, `FoldAware` | tabletop split | Reused for Today and Chat; no change expected. |
| `res/values*/strings.xml` | | New texts in all 10 languages in the same PR that uses them. |

### iOS (`mobile/ios/StarkLLM/`)

| File | Today | Change |
|---|---|---|
| `RootView.swift` | `TabView` with home, deadlines, pc, settings | Replace with `AppShell`: on iPhone, a `NavigationStack` with Today at the root and a side menu (a custom overlay from the leading edge with a drag gesture, `Drawer.swift`). On iPad in regular width, a `NavigationSplitView` with the same menu as the sidebar. The widget and reminder deep links (`openDeadlines`, `ReminderTaps`) push Deadlines instead of switching tabs. |
| `Chat/HomeView.swift` | `List` with recent chats, workspaces, ask bar with workspace menu and `InputBar` | Becomes `TodayView`: the cards of section 1, a `safeAreaInset(edge: .bottom)` with the New chat button and "Asks in". Remove `askBar`, the workspaces section and the toolbar pencil. `ChatsView` goes (the list is in the menu). |
| `Chat/ChatView.swift` | toolbar pencil, `InputBar`, sources as a list | Keep the pencil; add the menu button; the switches row in `InputBar`; a source chip opens `.sheet` with `presentationDetents([.medium, .large])`, or `.inspector` on iPad. Stop hiding the tab bar (`.toolbar(.hidden, for: .tabBar)`): there is none any more. |
| `Upload/AttachMenu.swift` | Menu: camera, photos, files | Unchanged for the first build; the modes are added later. |
| `Chat/ChatService.swift`, `PCModel.swift` | `use_knowledge_base` | Add `use_web_search`. |
| `Settings/SettingsView.swift` | calendar, about | Add an Appearance section with Layout. |
| `Resources/Localizable.xcstrings` | | New keys in all 10 languages. |

Both apps keep the same names for the same things (Today, New chat, Asks in, Documents, Web), taken from the PC texts
where they exist (`frontend/src/i18n`).

## Order of pull requests

Small PRs with one topic each (AGENTS.md rule 7). Android and iOS can run in parallel; each line is one PR.

| PR | App | Topic | Visible change |
|---|---|---|---|
| A1 | Android | Split `ChatUi.kt` into Today, Composer, Answer and Workspaces files; lower the budget entry | none |
| A2 | Android | Drawer as the one navigation: new drawer content, remove `FloatingNav`/`NavTab`, remove `ChatsScreen` and `Screen.Chats`, Back from a chat → Today | yes |
| A3 | Android | Today dashboard: no field, the big New chat button with "Asks in", short cards, recent chats; share/tile/shortcut open a new chat | yes |
| A4 | Android | Chat: menu button, Documents/Web switches, `use_web_search`, source chip and sheet | yes |
| A5 | Android | Tablet and wide windows: fixed list pane, source as third pane; tabletop layout of Today | yes |
| A6 | Android | Warm default colours in `ui/Themes.kt` (light = Paper colours, dark = D1, picture themes stay); Settings → Appearance → Layout: Paper and Focus | yes |
| I1 | iOS | `AppShell` with the side menu (iPhone) and split view (iPad) instead of `TabView`; deep links | yes |
| I2 | iOS | `TodayView` from `HomeView`, the New chat button, `ChatsView` removed | yes |
| I3 | iOS | Chat: menu button, switches, `use_web_search`, source sheet/inspector | yes |
| I4 | iOS | Warm default colours in `AppTheme.swift` (light = Paper colours, dark = D1); Settings → Appearance → Layout: Paper and Focus | yes |
| A7/I6 | both | Modes in the + sheet (Web task, Compare, Terminal when turned on), once the PC offers them to the phone | yes |
| D1 | docs | Update `docs/mobile-scenarios.md` (see below) and the guide screenshots | none |

A2 and A3 (and I1 and I2) should ship in the same release, so that nobody gets a version without a visible New chat
button. Every PR with a visible change adds screenshots in light and dark, English and Persian, phone and tablet.

## Tests

Automatic, in the same PR as the change:

- **Android** (`app/src/test/.../screens/`, Robolectric):
  - `HomeScreenTest` becomes `TodayScreenTest`: the New chat button exists, has a name for TalkBack, opens
    `Screen.Chat` with `chatId == null` in the chosen workspace and asks for the keyboard.
  - There is no question field on Today.
  - `TabletTest`: in expanded width the list pane and the chat are side by side, and Today shows only one New chat
    button.
  - `LanguagesScreenTest` and `CutTextCheckTest` run over Today, the drawer and the chat, in all 10 languages, with the
    largest font.
  - A drawer test: New chat is the first button, the chats are grouped by day, and Back closes the drawer before
    leaving.
- **iOS** (`StarkLLMUITests/`):
  - `NewChatTests` (from #548): new chat from Today, from a chat (pencil) and from the menu, each one tap.
  - `HomeAskTests` is replaced by a Today test, because Today has no field.
  - `DeviceSmokeTests` for iPhone and iPad.
- **Repository:** `scripts/check-architecture.py` (no file over its budget; `ChatUi.kt` shrinks), and
  `scripts/check-languages.py`.

By hand, with the scenario kit [docs/mobile-scenarios.md](../../docs/mobile-scenarios.md), after A3/I2 and again before
the release:

| Scenario | What to look at in this redesign |
|---|---|
| M03 New chat in one tap | From Today (big button), from an open chat (pencil) and from the drawer (first button); each is one tap, keyboard up, the right workspace |
| M04 Ask and follow up | Source chip and sheet; the follow-up keeps the subject |
| M05 Photo of a letter, M06 File upload | Photograph a letter on Today; + sheet → Files in the chat |
| M07 Deadlines | The Today card shows the same next deadlines as the Deadlines screen; Solar Hijri dates in fa |
| M08 Offline queue | The waiting-questions card on Today |
| M11 Delete a chat | From the drawer (long press), after confirmation |
| M12 10 languages and RTL | The drawer comes from the right in ar/fa; the switches and the New chat bar mirror; no cut text |
| M13 Large text | The New chat button and the switches stay reachable; the drawer scrolls |
| M14 Themes | Today's cards and the New chat button are readable in all themes and in all three layouts |
| M16 Fold, rotate, split | Flip folded and opened = phone; tabletop: Today and chat split at the fold; tablet: list-detail and the source pane, split screen with another app |
| M17 Scam warning | The tag on the Today deadline row and the scam box first in the answer |

Proposed changes to the kit (a proposal for now; they are merged together with the build PRs after 2.8.1, PR D1):

- M03 starts "From Today".
- M16 says "Z Flip: folded, opened, tabletop" for as long as the cover screen is on hold.
- Add M18, "Layout setting": switch Standard → Paper → Focus. PASS when the chat keeps its content, the setting stays
  after a restart, and the PC's own layout does not change.

## Not in this plan

- Any work for the Flip cover screen (on hold until the owner confirms; see decision 4).
- Syncing the layout choice with the PC (decision 3).
- Web task, Compare and Terminal on the phone before the PC offers them to the phone (PR A7/I6 waits for that).
