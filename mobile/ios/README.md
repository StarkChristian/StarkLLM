# StarkLLM for iPhone

The iPhone companion app of StarkLLM. What it does, the protocol it speaks and the plan of the work are in
[docs/ios-companion-plan.md](../../docs/ios-companion-plan.md).

## Build and test

Needs Xcode (iOS 17 SDK or later) and [XcodeGen](https://github.com/yonaskolb/XcodeGen) 2.49.0. The Xcode project is
generated from `project.yml` and is not in git.

```
cd mobile/ios
xcodegen generate
xcodebuild test -project StarkLLM.xcodeproj -scheme StarkLLM \
  -destination 'platform=iOS Simulator,name=iPhone 17'
```

Or open `StarkLLM.xcodeproj` in Xcode after `xcodegen generate` and run the `StarkLLM` scheme in a Simulator. A real
iPhone or iPad is signed with the owner's team `BNZAX6P33N` (project.yml); on the command line add
`-allowProvisioningUpdates` so that Xcode registers the device and the App IDs.

To look at the home and chat screens without a PC, start a debug build with the launch argument `-StarkDemo YES`
(demo data, no connection); with `-StarkDemoOffline YES` too, questions wait as if the PC could not be reached,
and with `-StarkDemoLevel manage` the device may start the actions of "This PC".

CI: `.github/workflows/ios.yml` runs the same on every pull request that changes `mobile/ios/`.

## Widget

`StarkLLMWidget` shows what the app last wrote into the App Group `group.com.starkllm.app` (`Shared/WidgetData.swift`).
On a real device the group belongs to the owner's team (project.yml).

## Looking at the screens

The scheme `StarkLLMAudit` (not in CI) starts the app with demo data, keeps a picture of every screen in the result bundle
and, with `AUDIT=1`, runs Apple's accessibility audit and prints what it finds (it also lists iOS's own grey texts):

    TEST_RUNNER_AUDIT_LANG=fa TEST_RUNNER_AUDIT_SIZE=UICTContentSizeCategoryAccessibilityXXXL TEST_RUNNER_AUDIT_DARK=1 \
      xcodebuild test -project StarkLLM.xcodeproj -scheme StarkLLMAudit -destination "id=<simulator>"

`ControlsTests` (same scheme) is the part of this that every run of `scripts/mac-check.sh` does: it opens every screen
of the demo and fails when a control says nothing, is read out by the name of its symbol, or is smaller than 44 x 44
points. It does not judge contrast, text size or the wording, and it is no replacement for listening with VoiceOver.

`AUDIT_ARGS` adds launch arguments, e.g. `TEST_RUNNER_AUDIT_ARGS="-StarkDemoTable YES"` for an answer that ends with a
table. If the app comes up in the simulator's own language and text size, leave `AUDIT_SIZE` out and set the size on the
simulator instead: `xcrun simctl ui <simulator> content_size accessibility-extra-extra-extra-large` (back with `large`).

A "Contrast failed" on text that the audit scrolled partly behind the navigation bar, or off the screen,
is marked "(behind a bar)": the glass fades it there, its colours are not the cause.

## On a real iPhone

`DeviceSmokeTests` (scheme `StarkLLMAudit`, not in CI) runs on a real, unlocked iPhone with a real PC, with nobody
at either one: it pairs, asks the PC, adds the widget and shares a PDF. Auto-Lock "Never" keeps the phone open; iOS
asks for the passcode once to allow UI automation. The settings come with `TEST_RUNNER_`:

    TEST_RUNNER_SMOKE_PAIR_URL='starkllm://pair?v=1&…' TEST_RUNNER_SMOKE_PDF_URL=http://<mac>:8731/letter.pdf \
      xcodebuild test -project StarkLLM.xcodeproj -scheme StarkLLMAudit -destination "id=<iPhone>" \
      -allowProvisioningUpdates -only-testing:StarkLLMUITests/DeviceSmokeTests

- `testPair`: pairs with the PC's pairing link (the text of its QR code) instead of a camera scan. The link reaches the
  pairing screen through `-StarkPairURL`, which only Debug builds read.
- `testAskThePC`: one question on the home screen; it waits for the answer (`SMOKE_QUESTION`, `SMOKE_WAIT`).
- `testWidget`: adds the deadlines widget through Springboard's edit mode (it stays on the home screen).
- `testShareAPDF`: Safari saves the PDF at `SMOKE_PDF_URL` to Files; Files shares it to StarkLLM, which sends it.
  `python3 -m http.server 8731 --bind <mac's LAN address>` in a folder with a PDF serves one. Give each run a new file name: Files
  asks before it replaces an earlier copy, from a place the test cannot reach.

`testAwayOnMobileData` (#482) turns Wi-Fi off in Control Center, waits for "Connected · away", asks a question and
turns Wi-Fi back on, also when it fails. Run it only while the iPhone is connected to the Mac with a cable: over
Wi-Fi the Mac loses the phone. The PC needs "Phones away from home" switched on.

## App Store pictures

`scripts/store-screenshots.sh <out-dir> "<iPhone 6.9\" simulator> <iPad 13\" simulator>" [languages…]` takes the store
pictures from the demo (`StarkLLMUITests/StoreScreenshots.swift`, scheme `StarkLLMAudit`): home, a chat with its
sources, deadlines, this PC and the pairing screen, in all ten languages unless some are named. The simulator is
switched to each language (the iPad's status bar shows the date), the status bar reads 9:41, and the 6.5" pictures
(1284 x 2778) are made from the 6.9" ones. The demo's answer has no unverified quotation unless
`-StarkDemoUnverified YES` is set (the audit sets it, to look at the warning).

## Share extension

`StarkLLMShare` sends one file or photo from another app to the paired PC (`StarkLLM/Share`). It finds the PCs in the App
Group and the token in the Keychain group `com.starkllm.app.shared` (`Shared/AppGroup.swift`, plan 3.2); on a real device
both belong to the owner's team. A photo in a format the PC does not read is made at most 4096 pixels wide or high,
because an extension has little memory. To look at it without a PC: start the app once with `-StarkDemo YES` (Debug).

`*.entitlements`, the share extension's and the widget's `Info.plist` and the app's `Info.plist` are written by XcodeGen from `project.yml`.

## Texts

`StarkLLM/Resources/Localizable.xcstrings` holds the ten UI languages (en, de, es, fr, it, tr, ar, fa, zh-Hans, ja).
The keys are the Android app's `strings.xml` names; `scripts/import-android-strings.py` copies the texts of the keys it
lists from Android, with a right-to-left mark in front of Arabic and Persian texts. Texts that say "phone" on
Android have a key of their own (`..._ios`) that says "device", for iPhone and iPad; `Settings > Phone` stays, it is the
name of the place on the PC. A text the app needs that Android
does not have yet is added in the catalog in all ten languages (or marked "new", which shows English until it is
translated). Arabic and Persian script is allowed only in this catalog (`scripts/check-languages.py`, rule R2).

Portuguese (`pt`, Brazilian, with the desktop's terms from `docs/glossary/pt.md`) is in both catalogs too, but not
shipped yet: `XCSTRINGS_LANGUAGES_TO_COMPILE` in `project.yml` lists the shipped languages, so the build makes no
`pt.lproj` and iOS neither offers Portuguese nor uses it (an iPhone set to Portuguese gets the next language of its
list, else English, as before). Adding `pt` to that list ships it. A new key needs a Portuguese text all the same:
`scripts/check-catalogs.py` checks that every key is there in every language of the catalogs. Android has no
Portuguese yet, so `scripts/import-android-strings.py` keeps the catalog's Portuguese texts as they are.

Russian (`ru`, with the terms of the desktop's `frontend/src/i18n/ru.json` and the polite "вы"; the iPhone's own
settings are «Настройки», as in iOS) is prepared the same way: in both catalogs, checked by `scripts/check-catalogs.py`,
kept by `scripts/import-android-strings.py`, and not shipped until `ru` is added to `XCSTRINGS_LANGUAGES_TO_COMPILE`.

Hindi (`hi`) and Indonesian (`id`) are prepared the same way, with the terms of the desktop's
`frontend/src/i18n/hi.json` and `id.json` and of the Android texts, the polite form, and the word for "computer" of the
desktop app. Neither is shipped until it is added to `XCSTRINGS_LANGUAGES_TO_COMPILE`.

Ukrainian (`uk`, with the terms of `docs/glossary/uk.md` and the polite "ви"; the iPhone's own settings are
"Параметри", as in iOS) is prepared the same way. To ship it: add `uk` to `XCSTRINGS_LANGUAGES_TO_COMPILE` and to the
languages in `LocalizationTests.swift`, move `store-extra/uk` to `store/uk` (App Store Connect has Ukrainian), and name
Ukrainian in the "Languages" line of the other App Store descriptions.

## Brand

Violet `#8c14fc` (`#b78cff` in dark mode) and navy `#0a0d14` are colours in the asset catalog (`Brand` in
`Theme.swift`). The app's look is a theme of the PC (`AppTheme.swift`, as the Android app's
`ui/Themes.kt`): Doodle Night by default on every device (dark, teal, the doodle drawing behind the content), kept
under `theme` in the app's settings. Its text colours are checked for 4.5:1 on the background, under the accent's glow
and on the cards (`ThemeTests`). The mark in the app is the desktop's: gold (`frontend/public/logo-gold.svg`) in dark mode, violet with a
dark edge (`frontend/public/logo-f-on-light.svg`) in light mode (`Logo` in the asset catalog). The app icon (1024 px, no
alpha channel; Xcode makes every other size from it) is made with the Android icons by `scripts/gold_mobile_icons.sh`
in the repository root, from `frontend/public/logo-gold.svg`, the source of the Windows and Mac icons.

Lucy, the robot of the desktop app and the Android app, stands for the PC and its assistant (the This PC tab, the PC
on Home and in the share sheet, the AI model row). `Lucy` in the asset catalog is the still picture of
`frontend/src/assets/lucy/lucy-markup.html`, made with `scripts/make-lucy.py`.

## Scenario kit (docs/mobile-scenarios.md)

`ScenarioTests` (scheme `StarkLLMAudit`) runs the scenarios that need no hands: M04 ask with sources (and a follow-up
against a real PC), M08 a waiting question (demo), M10 Stop within 2 s, M11 delete a chat; `NewChatTests` is M03.
In the demo on a simulator they need nothing; on a paired iPhone set `TEST_RUNNER_SCEN_REAL=1` and the workspace's
name in `TEST_RUNNER_SCEN_WORKSPACE`. M12 to M14 and M16 are `AuditTests` with `AUDIT_LANG`, `AUDIT_SIZE`,
`AUDIT_DARK`, and `testRotation` on an iPad simulator.

## The iOS check on our own Mac

GitHub's macOS runners are not used (owner's decision, 15 Dec): the `ios` workflow's `test` job is skipped with a
note unless the repository variable `IOS_HOSTED_RUNNER` is `true` or the workflow is started by hand. For every pull
request that touches `mobile/ios`, run its steps on the Mac and post the result as a comment:

```
mobile/ios/scripts/mac-check.sh <pull request number>
```

It tests the commit that is checked out (unit tests on an iPhone and an iPad Simulator, right to left, the StarkCore
and StarkLink packages with the relay) and comments with the commit, Xcode, the test counts and PASS or FAIL.

