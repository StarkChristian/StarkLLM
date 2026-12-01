# Help with this phone (phone helper)

Owner's decision, 1 Dec 2026: stage 1 and stage 2 are built. Stage 3 (the PC operates the phone) is **not** built and is
not planned in this design: StarkLLM never taps, types or changes a setting on the phone for the user.

| Stage | What | State |
| --- | --- | --- |
| 1 | "Help with this phone": the problem in the user's words, step cards, one button that opens the right settings page | in the app |
| 2 | "Look with me": single pictures of the screen, one short instruction and a marker, shown inside StarkLLM | experimental, off by default (see [Stage 2](#stage-2-look-with-me-experimental)) |
| 3 | The PC controls the phone | not built |

Code: `mobile/android/app/src/main/java/com/starkllm/app/data/Helper.kt`, `ui/HelperScreen.kt`,
`mobile/android/app/src/main/assets/helper/`, `desktop/phone-helper.js`, `desktop/phone-helper-tasks.json`,
`desktop/phone-helper-words.json`. Tests: `desktop/test/phone-helper.test.js`,
`mobile/android/app/src/test/java/com/starkllm/app/data/HelperTest.kt`, `screens/HelperScreenTest.kt`.

## Stage 1: what it does

1. In the app's menu: **Help with this phone**. The user writes the problem ("the writing is too small", "no
   internet") or says it (the microphone button uses the PC's speech model, as in a chat, and only with a PC).
2. An entry of a **fixed list** of 42 topics is chosen:
   - With the paired PC reachable: the sentence goes to the PC over the phone link (`POST /phone/v1/helper/pick`), and a
     model of the **local** Ollama picks. The PC answers with the id of one entry, `none` or `scam`, and nothing else.
   - Without a PC, without a local model on it, or without an answer: a keyword search on the phone, in the app's ten
     languages at once. Nothing is sent. The screen says which of the two happened.
3. The screen shows numbered step cards and **one button** that opens exactly that page of the Android settings. The
   user does every tap there. For five topics (screen lock/PIN, restart, screenshot, torch, TalkBack) there is no
   button, only words.

### The rules, and where they are enforced

- **The model only chooses an id.** The request to Ollama allows only the ids of the list (JSON schema with an
  `enum`); the answer is checked again on the PC (`pickedId`) and again on the phone (`helperResult`: only an id of
  the app's own list is taken). Titles, steps and the settings pages come from the app, never from the model or the PC.
  The model never produces an intent, an address or a package name.
- **Never a cloud model.** A cloud model named by the phone is refused (`403 cloud-model-not-on-phone`); Ollama's
  cloud models are never chosen; a PC without a local chat model answers `409 no-local-model`. The phone then says so
  in clear words and uses its keywords. (`STARKLLM_OLLAMA_URL` decides where "the local Ollama" is, as for the rest of
  the desktop app.)
- **Plain intents with fallbacks.** A page is opened with an action only: no data, no extras, no package or
  component. Per topic there is an ordered list (newer Android first, one Samsung page, then the page every phone
  has); the first one the phone has opens. If none does, the button goes and the words stay.
- **Pages that are never opened**, whatever the list says (`HelperCatalog.mayOpen`, checked right before opening):
  installing unknown apps, developer options, device administrators, accessibility grants, overlay grants and other
  special access of apps, accounts and sync, passwords, PIN and screen lock, biometric enrolment, payment and autofill,
  VPN, an app's own details page. The list has no such topic; a test fails if one is added.
- **Scam warning.** Words for remote-support apps, "the bank called", codes, gift cards and the like (ten languages,
  `phone-helper-words.json`) give a warning card instead of steps: "Nobody real asks you on the phone to do this."
  The words are checked on the phone first (works without a PC), again on the PC, and the model may answer `scam` too.
  Nothing is opened then.
- **What is read from the phone:** the maker, the model name and the Android version (`Build.MANUFACTURER`,
  `Build.MODEL`, `Build.VERSION`). They are shown on the screen, used to choose the right settings page, and are not
  sent anywhere. Nothing else: no app list, no settings values, no screen content.
- **The user's sentence** is cut to 500 characters, is not logged, not stored and not put into a chat on the PC.

### What leaves the phone, and to where

| What | Where to | When |
| --- | --- | --- |
| The sentence about the problem, the app's language, the name of the chat model chosen in the app | The user's own paired PC, over the phone link (TLS, the PC's certificate pinned at pairing). Away from home, if the user allowed that for this phone: directly or through the relay, end to end encrypted as every other request ([phone-away.md](phone-away.md)) | When the user taps "Find help" and the PC is connected |
| A dictated sentence (sound) | The same PC, for its speech model (as in a chat) | When the user uses the microphone button |
| Nothing | — | Without a PC: keyword search on the phone |

Nothing goes to StarkLLM's makers, to Google or to a model provider.

### Honest limits

- The list is fixed and short. A problem outside it gets "nothing in the list fits".
- The settings pages differ between makers and Android versions. The fallbacks are chosen from Android's documented
  actions and one known Samsung action; they are tested on the JVM (Robolectric), **not yet on real phones of several
  makers**. A page that opens may be one level above the exact switch; the words on the card say what to look for.
- The words on the cards use the names of stock Android. Samsung, Xiaomi and others name some switches differently.
- How often the local model picks the right entry is **not measured yet**. The keyword search is tested with a few
  sentences per language, not with real users' words.
- The scam words are a list: they miss new wordings and sometimes warn without need ("refund"). The warning then only
  asks the user to describe the problem in other words.
- The nine translations are drafts by the model that wrote them and need a native review, as every new text.
- The help is in the menu of a paired app. Before the first pairing the app shows only the pairing screen.

## Google Play rules read for this (1 Dec 2026)

Read on 1 Dec 2026. Google's help pages show no "last updated" date; the dates below are the ones the pages name.

| Topic | Source | What it says (short) | Use here |
| --- | --- | --- | --- |
| Foreground services | [Device and Network Abuse policy](https://support.google.com/googleplay/android-developer/answer/16559646), [Understanding foreground service and full-screen intent requirements](https://support.google.com/googleplay/android-developer/answer/13392821) | For apps targeting Android 14+: a valid type in the manifest with its permission; the use must be started by the user or be perceptible, the user must be able to stop it, it runs only as long as needed and shows a notification. Each type is declared in Play Console (App content): description, what happens if it is interrupted, a **video link** showing the steps, a use case. The declaration exists since Nov 2023. For `mediaProjection` the listed use case is "projecting, streaming or recording with the MediaProjection API"; the list is not exhaustive and every type is reviewed. | Stage 2 only. Needs the Play Console declaration and a demo video before a build with stage 2 goes to any Play track. Stage 1 adds no service. |
| MediaProjection | [Media projection (Android developers)](https://developer.android.com/media/grow/media-projection) | Consent before **each** session; a token is used once and `createVirtualDisplay` is called once per token (Android 14+: `SecurityException` otherwise). Android 14+: the user may share one app instead of the whole screen. The app must register `MediaProjection.Callback.onStop`. Android 15 QPR1+: a status-bar chip to stop, and the projection stops when the screen is locked. Manifest: `FOREGROUND_SERVICE_MEDIA_PROJECTION` and `foregroundServiceType="mediaProjection"`. | Stage 2 follows this and adds its own limits (3 minutes, own stop on lock for older Android). |
| AccessibilityService | [Use of the AccessibilityService API](https://support.google.com/googleplay/android-developer/answer/10964491) | Only for helping people with disabilities (`isAccessibilityTool`) or with a prominent in-app disclosure, consent and a Play Console declaration (since 3 Nov 2021 for API 31+). Autonomously planning and executing actions through it is prohibited for apps that are not accessibility tools. | **Not used at all**, in no stage. Also no ADB. |
| SYSTEM_ALERT_WINDOW (overlay) | [Permissions and APIs that access sensitive information](https://support.google.com/googleplay/android-developer/answer/16558241) | Special permissions such as `SYSTEM_ALERT_WINDOW` are granted by the user on a system settings page, and are only for features the user expects. (No separate overlay article was found on 1 Dec 2026.) | **Not requested.** Stage 2 shows its marker inside StarkLLM, not over other apps, and the helper never opens the overlay grant page of any app. |

## Effect on the Play "Data safety" form

- Stage 1: **no change.** The form stays "no data collected, none shared": Google's form asks about data that leaves
  the device to the developer or to third parties; the sentence goes only to the user's own PC, end to end encrypted,
  and the phone's model name does not leave the phone. Suggested addition to the store text's privacy part: "Help with
  this phone sends your sentence only to your own PC."
- Stage 2: see [below](#effect-of-stage-2-on-the-play-forms). A build with stage 2 turned on changes the app's
  declarations (foreground service type, demo video), and the owner should decide the Data safety answer before it.

## Stage 2: Look with me (experimental)

Stage 2 is in a separate pull request stacked on this one; this section is filled in there.

### Effect of stage 2 on the Play forms

See that pull request.
