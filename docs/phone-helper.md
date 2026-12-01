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

**Experimental and off by default, three times over:**

1. **Build flag (phone):** the code is active and the service is in the manifest only in a build made with
   `-PSTARKLLM_LOOK_WITH_ME=1`. A usual build (CI, the Play test) has `BuildConfig.LOOK_WITH_ME = false`, shows nothing
   of it, and declares neither the foreground service type `mediaProjection` nor its permission
   (`src/look/AndroidManifest.xml` is merged only with the flag).
2. **Setting (phone):** Settings › "Look with me (experimental)", off until the user turns it on.
3. **PC:** the desktop app answers `/phone/v1/helper/look` only when it was started with `STARKLLM_PHONE_LOOK=1`
   (there is no switch in Settings › Phone yet; see "Open decisions"). Its `hello` tells the phone (`look`).

Code: `mobile/android/app/src/main/java/com/starkllm/app/look/` (`Look.kt`: the rules without Android in them;
`LookService.kt`), `ui/LookWithMe.kt`, the second half of `desktop/phone-helper.js`. Tests: `look/LookTest.kt`,
`screens/LookScreenTest.kt`, the `look:` tests in `desktop/test/phone-helper.test.js`. Evaluation: `eval/phone-helper/`.

### What the user does and sees

1. Under "Help with this phone" a card says what will happen, including: **"Names or messages of other people may be
   on your screen. Close chats and e-mails first."**
2. "Start Look with me" opens **Android's own consent dialog**, every time (on Android 14+ the user may share one app
   instead of the whole screen). A token is used for one session.
3. While the session runs there is a **notification** with "Next step" and "Stop", and Android's own sign of screen
   sharing (on Android 15 QPR1+ a status-bar chip that also stops it).
4. A picture is taken **only when the user taps "Next step"** (in the app or in the notification), five seconds later,
   one per tap. Between taps the virtual display has no surface: nothing is drawn for the app. No video, no stream.
5. The PC answers with **one short instruction and the box of one element**. The phone shows the picture back **inside
   StarkLLM** with a frame around that element and the sentence. The user goes to the other app and taps himself.
6. The session **ends by itself** after 3 minutes, when the screen is locked (Android 15 does that itself; for older
   versions the app listens for the screen turning off), when Android ends the sharing, and on "Stop". Then the
   picture, the words and a request on its way are dropped.

### The rules, and where they are enforced

| Rule | Phone | PC |
| --- | --- | --- |
| Consent each time | Android's dialog; the service needs its result (`LookService.start`) | — |
| Visible, with Stop | foreground service of the type `mediaProjection`, ongoing notification with "Stop" | — |
| 3 minutes, lock | `LookSession` (time), `ACTION_SCREEN_OFF`, `MediaProjection.Callback.onStop` | — |
| Stills on a tap only | `LookSession.tapNext` / `capture`: one picture per tap, none without; no surface between taps | one picture per request |
| Black or protected pictures are not sent | `ScreenPicture.looksBlank`: Android draws protected windows (`FLAG_SECURE`) black; the middle of the picture decides | — |
| Scaled down | at most 1280 px on the longer side, JPEG | refuses more than 1536 px, more than 2 MB, anything that is not a JPEG |
| Only to the own PC, only at home | `helperLook` uses the home addresses only (`homeWays`), never the relay or the direct way; the card cannot be started away from home | a connection through the relay or the direct way gets `403 look-at-home` before anything is read |
| Local vision model, never cloud | sends the model chosen in the app as a wish only | cloud models refused (`403`) and never chosen; the model must list "vision" in Ollama's `/api/show`; choice as for image questions (`image_question.py`: the wish if it can see, else the largest of up to about 32B); none: `409 no-vision-model` |
| The picture is in memory only | never written to a file; gone at the end of the session | not written to a file, a log or a chat; the buffer is overwritten after the answer or when the phone goes away; the module has no file access at all (a test checks) |
| Text on the screen is data | the answer is checked again (`LookRules.check`) | the prompt says so; the answer must fit a fixed shape; only `kind`, `text`, `box` are passed on |
| No links, commands, numbers | `LookRules.safeText` | `safeInstruction`: no link or address, no command, no number of four or more digits (a code, a phone number), at most 200 characters |
| Passwords, codes, banking, payment: a fixed refusal | the app's own fixed text; nothing of the picture is kept | by words (the goal, the labels the model read on the screen, its instruction; ten languages) plus the model's own `sensitive` flag; missing or odd answers count as unsure, and unsure is refused |
| A wrong box | dropped, the words stay (`LookRules.safeBox`) | dropped (`safeBox`): not four numbers, outside the picture, no size, more than half the screen |
| No overlay, no tapping | the marker is drawn in the app's own screen; a test fails if the code or a manifest ever names an overlay permission, an accessibility service or a gesture API | — |

### What leaves the phone, and to where

| What | Where to | When |
| --- | --- | --- |
| One picture of the screen (JPEG, at most 1280 px), the user's goal in his words, the app's language, the name of the model chosen in the app | The user's own paired PC, **over the home network only** (TLS, the PC's certificate pinned at pairing). On the PC it goes to the local Ollama on the same machine | Five seconds after each tap on "Next step", if the picture is not black |
| Nothing | — | A black or protected picture; after the end of the session |

**Away from home and the relay, stated as it is:** the existing link away from home is TLS between the phone and the PC
inside a WebSocket through `relay.starkllm.com` (or a direct connection); the relay passes encrypted bytes and sees
no content, but it does see that a connection exists, the addresses of both ends, and the time and size of what
passes ([phone-away.md](phone-away.md)). A screen picture would show there as a burst of some hundred kilobytes.
Therefore "Look with me" is **not sent away from home at all** in this version: the phone does not try those ways and
the PC refuses them. Stage 1 ("Help with this phone") sends one sentence the same way as a chat question, so away from
home it may pass the relay, encrypted end to end, if the user allowed this phone to be used away from home.

On the PC, Ollama holds the picture in its own memory while it answers and may keep the model's state for its usual
keep-alive time; StarkLLM cannot wipe another program's memory. Nothing is written to disk by StarkLLM.

### Honest limits

- **Not tested on a real phone.** The service (consent, notification, capture on a tap, lock, Android 14/15
  behaviour) is written against Android's documentation and compiled; its rules are tested on the JVM, the capture
  itself is not. It needs a test on the Samsung phone and at least one other maker before anyone uses it.
- **Quality is not established.** See the measurement below: it is small and from invented screens. Real settings
  pages (Samsung One UI, long lists, dialogs) are harder. The marker can be on the wrong element; the card says the
  words too, and the user decides.
- The detection of password/bank screens by words depends on what the vision model reads on the screen (there is no
  separate text recognition), plus the black-picture rule for protected apps. A sensitive screen that is not
  protected, in a language or wording outside the lists, and not noticed by the model, would be answered. That is why
  the card tells the user to close such things first and why nothing is kept.
- A dark page with almost no writing can be taken for a black picture and is then not sent.
- Five seconds between tap and picture is a fixed guess; there is no way without an overlay to tap "now" on top of
  another app.
- One PC-side switch is missing (see below), and the nine translations are drafts.

### Measurement

`eval/phone-helper/make_screens.py` draws 30 invented settings pages (10 pages in English, German and Persian, light
and dark; no real data) with the right row for a goal; `look_eval.js` sends them through the PC's own code to a local
vision model and counts a hit when the middle of the returned box is on that row.

Measured once, on 1 Dec 2026, on the test server (CPU only, 3 cores; `qwen2.5vl:7b` in Ollama), with **6 of the 30 screens** (2 per language; that server allows only a few questions): **4 hits, 1 miss** (German sound page: the box was on another row), **1 "done" instead of a step** (English network page: the model said airplane mode was already off). No refusal, no missing box. About 110 seconds per picture on that CPU. Six screens are too few for a rate; the full 30 have not been run and should be run on a PC with a GPU (`node look_eval.js DIR`), also with other vision models.

No claim about quality is made beyond these numbers.

### Effect of stage 2 on the Play forms

Only for a build with `STARKLLM_LOOK_WITH_ME=1`; a usual build is unchanged.

- **Foreground service declaration** (Play Console › App content): type `mediaProjection`; description ("the user
  starts a session in which single pictures of the screen are taken when he taps 'Next step', to show him the next
  step on his own PC's answer"); what happens when it is interrupted (the session ends, nothing is lost); a **demo
  video** of the steps. Google's listed use case for this type is projecting, streaming or recording the screen; a
  helper that takes stills for the user's own PC is not literally in the list, so the review may ask questions or
  refuse. This is the main Play risk of stage 2.
- **Data safety:** today "no data collected, none shared". A screen picture goes to the user's own PC only, end to end
  encrypted, never to the developer or a third party, and is not stored. By the form's own definitions (data sent off
  the device to the developer or a third party) the answer could stay as it is; but a reviewer who sees
  `mediaProjection` may expect "Photos and videos" or "App activity › other user-generated content" to be declared as
  collected, processed ephemerally, not shared, optional. Owner's decision; the cautious choice is to declare it that
  way and say so in the store text.
- **Store text / privacy policy:** add what the card says: single pictures, on a tap, only to the own PC at home,
  nothing stored, off by default.
- No `AccessibilityService`, no `SYSTEM_ALERT_WINDOW`: no declaration for those.

### Open decisions for the owner

1. Whether stage 2 goes into any Play track at all, given the foreground-service review (or stays in builds from
   GitHub / for the owner's own phone).
2. The Data safety answer for a build with stage 2 (see above).
3. A switch in the desktop app's Settings › Phone instead of `STARKLLM_PHONE_LOOK=1` (texts in ten languages).
4. Whether "only at home" stays for good. Technically the relay would only see encrypted bytes; the default here is
   the stricter one.
5. A native review of the nine translations, and a test on real phones (Samsung first).
