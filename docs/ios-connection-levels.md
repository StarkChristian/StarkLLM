# iOS: the connection level of the PC (design note)

1 December 2026. No code yet. The levels are those of the PC (`desktop/netlevel.js`): **Connected**, **Home network only**, **Confidential**. The PC alone decides; the phone may ask it to become stricter, never to open.

## What the phone can know

| PC | What a phone meets | What the app may say |
|---|---|---|
| Connected | home, direct or relay, as today | the level, from the PC's answer |
| Home network only | the home way answers once a home network is confirmed on the PC (until then nothing, as in Confidential); relay and direct way are closed | at home the level; away "cannot be reached" |
| Confidential | nothing: the phone link does not listen | "cannot be reached" |

A phone cannot tell Confidential from a PC that is off. So the app never claims it: the level is shown only with an answer of the paired PC over the pinned connection, and after that as "last known", with the time.

## What it needs from the PC (before any code)

1. A field of its own for the level of the PC in `GET /phone/v1/hello` and `/phone/v1/status`: `network_level`. **Not `level`**: that is what this phone may do (`ask`, `work`, `manage`). In #305 `pcStatus()` returns `level`, and `phonelink.js` spreads it over the phone's own one: tried with the branch, a phone that may manage gets `level: "connected"` from `/phone/v1/status`, and both apps then hide sending documents and the actions until the next hello.
2. An unknown or missing value: an older PC. The app shows no level and takes nothing from it.
3. The action `set-level` (level "manage", like `go-offline`): body `{"level": "home" | "confidential"}`. The PC refuses (409 `not-stricter`) anything that is not stricter than now, also when the app is wrong about the current level. `go-offline` stays for older apps and means Confidential.
4. The answer comes before the PC switches, as today: only "accepted" is known.
5. A refusal by the level over a way that still answers: 503 `offline` (known to the apps) or 503 `home-only`. Neither removes a pairing.

## What the app shows

- **This PC**, below the name: "Connection of the PC: Connected / Home network only / Confidential", read out by VoiceOver as one element. Words, no colour alone.
- **Home**: the line under the PC's name gets the level only when it is not Connected ("Connected · home network only"). A last known level: "Not connected · last known: home network only, 14:05", with the time of the device.
- **Make stricter** (only "manage"): a sheet with the levels stricter than now; the others are not shown, so nothing looks as if it could be opened from here. Each says what it ends: Home network only: "Away from home this device cannot reach the PC any more." Confidential: "This device cannot reach the PC any more, at home either. Only the PC can change it back." Then Face ID, Touch ID or the passcode, as for `go-offline` today. No passcode on the device: not offered.
- After that: "The PC is switching. Check it on the PC." Never "is now confidential".
- No word that promises more than the level does: not "private", "safe", "nothing leaves".

## Waiting questions

- They wait at every level as today: sealed on this device, for this PC only, at most 20, sent when the PC answers again, while the app is open. The level changes no question and deletes none.
- Asked away from home while the last known level is Home network only: the question waits at once when the PC is not reached; the text adds "It is sent when this device is at home." Only a hint: the app still tries, the PC may be open again meanwhile.
- Last known level Confidential: "It is sent when the PC is opened again there."
- A question that went out before the PC closed is never sent again (`sent`); "Send again" is by hand.
- `offline` and `home-only` keep a question waiting (`APIError.staysWaiting`, with the review's pull request); they never mark it as failed.
- Before the user makes the PC stricter while questions wait or an answer comes in, the sheet says so: "2 questions are waiting; they are sent when the PC can be reached again."
- Uploads and the share extension do not wait today. They end with the reason; no copy stays. Unchanged.
- Reminders ask at home only; at Confidential they find nothing and say nothing. The widget keeps its last dates.

## A stricter setting of the phone itself

Not in the first step. If wanted later: "this device: home network only" drops the relay and the direct way in the app (as the reminders do), stored on the device. It can only take ways away, so it needs no confirmation on the PC.

## Open questions for the owner

1. Does the phone offer Confidential, which cuts it off until someone is at the PC? Proposed: yes, with the text above, as "Switch fully offline" is there today.
2. Is the last known level shown while the PC is not reached? Proposed: yes, with the time.
3. May every paired device see the level, or only "manage"? Proposed: every one (it decides nothing).

## Tests to write with the code

Each level from the PC and an unknown one; a level of an older PC (none); `level` and `network_level` beside each other; the sheet never offers an equal or more open level; `not-stricter`; questions waiting through Connected → Home → Confidential → Connected with none lost or sent twice; the real `phonelink.js` in the Mac tests; ten languages, right-to-left, largest text, VoiceOver.
