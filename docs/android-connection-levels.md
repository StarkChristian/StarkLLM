# Android: the connection level of the PC (design note)

1 December 2026. No code yet. The counterpart of `docs/ios-connection-levels.md` (#309); where nothing is said here, that note applies. The levels are those of the PC (`desktop/netlevel.js`, #305): **Connected**, **Home network only**, **Confidential**. The PC alone decides; the phone may ask it to become stricter, never to open.

Written from the code of #305 (`1f81e57`), #307 (`9600e37`) and the Android app with #238, #264 and #292; nothing here was run.

## What the phone can know

| PC | What the phone meets | What the app may say |
|---|---|---|
| Connected | home, direct or relay, as today | the level, from the PC's answer |
| Home network only | home, once a home network is confirmed on the PC; until then nothing, as in Confidential. Relay and direct are closed | at home the level; away "cannot be reached" |
| Confidential | nothing: the connection is closed before TLS | "cannot be reached" |

Confidential and a PC that is off look the same. The app never claims Confidential from silence. A level is shown only from an answer of the paired PC over the pinned connection, and after that as "last known", with the time.

## What it needs from the PC first

1. **`network_level`** in `GET /phone/v1/hello` and `/phone/v1/status`. Not `level`: that is what this phone may do (`ask`, `work`, `manage`). In both branches above `pcStatus()` (`desktop/main.js`) returns `level: guard.level()` and `phonelink.js` spreads it over the phone's own one. On Android `AppViewModel.refreshPc()` copies `pc.level` into `hello.level`: after opening "This PC", sending and the actions are hidden until the next hello. This has to be fixed on the PC before #305 reaches a release, because shipped apps have it too.
2. A missing or unknown value is an older (or newer) PC: the app shows no level and allows nothing because of it.
3. **`set-level`** (phone level "manage"), body `{"level": "home" | "confidential"}`; 409 `not-stricter` for anything that is not stricter. `go-offline` stays and means Confidential.
4. The answer comes before the PC switches: only "accepted" is known (as since #262).
5. **Refusals over a way that still answers: 503 `offline`, also at Home network only.** #309 allows `home-only` as well. An Android app of today does not know `home-only`: it reads it as "could not do this" and **ends a waiting question**. If the two must be told apart, then with a second field beside `offline` (`"level": "home"` is taken, so `"network_level": "home"`), which older apps ignore.
6. `offline` over the relay or the direct way is not "away off": the app must then try the next way, so that a phone that came home on a relay connection finds the home way again.

## What the app shows

- **This PC**, under the version: "Connection of the PC: Connected / Home network only / Confidential", one element for TalkBack, words and not only a colour.
- **The line under the PC's name** (Home, drawer): the level only when it is not Connected: "Connected · home network only". It stands behind "busy" (#292), which is about the last request. Not reached: "Not connected · last known: home network only, 14:05"; the time in the language's digits, a date in the calendar chosen (#264) when it is not from today.
- **Make stricter** (only "manage"): replaces "Switch fully offline" when the PC sends `network_level`; with an older PC the button stays as it is. A dialog with the levels stricter than now, no others. Home network only: "Away from home this phone cannot reach the PC any more." Confidential: "This phone cannot reach the PC any more, at home either. Only the PC can change it back." Then fingerprint, face or the phone's PIN (`confirmPerson`). `BiometricManager.canAuthenticate` says none is set up: not offered, with the reason.
- The buttons of the dialog wrap at the largest text (`heightIn`, #292) and fit the cover screen of a Galaxy Z Flip (352 dp high): the dialog scrolls.
- After that: "The PC is switching. Please check it on the PC."
- No word that promises more than the level does: not "private", "safe", "nothing leaves".
- **Widgets, Quick Settings tile, notifications:** no level. The widget and the cover screen can be read without unlocking, and a stale level there would mislead.

## Waiting questions

- They wait at every level as today: encrypted on the phone (Android Keystore), for this PC only, at most 20, sent while the app is open. A level deletes none and sends none twice.
- A refusal by the level keeps a question waiting (`Problem.staysWaiting`); `offline` does already.
- The waiting text gets a hint from the last known level: Home network only and away: "It is sent when this phone is at home." Confidential: "It is sent when the PC is opened again there." Only a hint: the app still tries every 30 seconds.
- The dialog says what is open before the PC becomes stricter: "2 questions are waiting; they are sent when the PC can be reached again." (plural forms; Arabic has its own for one and two). While an answer comes in: it ends, and with #235 the PC finishes and saves it, if the model is on the PC. An answer of a model that is not on the PC ends with the level (#307): the app shows what was saved (`stopped` or `error` of the answer contract, #238), never as complete.
- Uploads and shared files do not wait. They end with the reason; no copy stays.

## What runs in the background

- **Reminders** (`ReminderWorker`) use the link of the current PC; at Confidential they find nothing and say nothing. They make no request that shows the level.
- **`AnswerService`** (foreground while an answer comes in) ends with the answer; a closed level must not leave its notification behind.
- **The direct way** is renewed and tried in the background (`maybeGoDirect`, every two minutes at most) only after an answer through the relay, so it stops by itself when the relay is closed. A 503 to `/phone/v1/direct/offer` counts as "no direct way", not as an error to show.

## Storage

The last known level and its time, per PC, in the app's own preferences; removed with the pairing. Not in a backup (the app has none). With the app lock on it is not shown before unlocking, like everything else.

## Not in the first step

A stricter setting of the phone itself ("this phone: home network only"), as in #309.

## Decided by the owner (1 December 2026, through the coordinator)

1. A phone at "manage" may switch the PC to Confidential, after the warning above and the device lock (fingerprint, face or PIN).
2. The last known level is shown with its time when the PC cannot be reached.
3. Every paired phone sees the level.

## Open question for the owner

The button is called "Switch fully offline" today. Is it replaced (proposed), or does it stay beside the levels?

## Tests to write with the code

Each level and an unknown one; an older PC without the field; `level` and `network_level` side by side (sending stays possible after "This PC"); the dialog never offers an equal or more open level, and nothing without a screen lock; `not-stricter`; `offline` over relay and direct goes on to the next way; questions through Connected, Home, Confidential, Connected: none lost, none sent twice; hint texts; ten languages, right to left, largest text, cover screen, landscape; the announcement for TalkBack. Against the real `desktop/phonelink.js` as the iOS tests do: Android has no such harness yet (Node beside Gradle), that is a piece of work of its own.
