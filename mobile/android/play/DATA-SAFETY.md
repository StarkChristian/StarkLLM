# Google Play Data safety: draft answers (not submitted)

Draft for the closed test. Nothing here is entered in the Play Console until the owner says so. Owner decision
(26 Dec 2026, "A"): the IP address is declared as **shared**, and the privacy policy names the relay and Cloudflare's
STUN server. Each answer is checked
against the code of `mobile/android` and `relay/` on the day of the draft (26 Dec 2026); check again before you submit if
the app changed. Play Console: Policy and programs > **App content** > **Data safety**.

## What leaves the phone, and to whom

| What | Goes to | Counts as "collected" for Play? |
| --- | --- | --- |
| Questions, answers, photos, files, dictation, workspaces, deadlines | only the user's own paired computer (home network, or away from home end-to-end encrypted through the relay or directly) | no: the developer cannot read it and runs no server that receives it |
| The phone's IP address, seen by the StarkLLM relay (`relay.starkllm.com`; the phone uses the relay that the pairing code names, or for a phone paired without one the relay its computer names; `wss://` to a public name only) | the relay, run by the developer behind Cloudflare's network (Cloudflare passes the connection on and sees the address too), only while the phone is used away from home and the user allowed that for this phone | yes, processed ephemerally: the relay keeps it in memory for the connection and the abuse limits and does not write it to its log; Cloudflare sees it as part of carrying the connection |
| The phone's IP address, seen by Cloudflare's public STUN server (`stun.cloudflare.com`, UDP 3478; the only STUN server the phone asks) | Cloudflare, one request, only away from home with "Try a direct connection first" on at the computer | yes (a third party sees it as part of the request) |
| An answer report ("Report this answer": a reason and an optional note) | only the user's own computer, where it is kept with the answer; "Also send to StarkLLM" is not offered in this version | no |
| A mail to `info@starkllm.com` | only if the user taps the contact sentence: the phone's own mail app opens with the address filled in, and the user writes and sends the mail there; the app itself sends nothing | no (the app does not send it) |

No account, no analytics, no crash reporting service, no advertising ID, no push service, no Firebase or Play services
libraries. Backups are off (`allowBackup="false"`), so nothing goes to Google's backup either.

## The form

**Data collection and security**
- Does your app collect or share any of the required user data types? **Yes** (the IP address, below).
- Is all of the user data collected by your app encrypted in transit? **Yes** (TLS to the relay; the STUN request carries
  no user data besides the address the server sees).
- Do you provide a way for users to request that their data is deleted? Choose **No** / not applicable if the form allows
  it (nothing is stored). If it insists, use this text:

```text
StarkLLM stores no user data on a server. The relay, reached through Cloudflare's network, sees the phone's IP address
only while a connection is open and keeps no record of it. Neither the relay nor Cloudflare can read the content: they see only the IP addresses, when a connection is open and how much data passes. Everything the app keeps is on the phone and on the user's own computer: removing the computer in
the app, or uninstalling the app, deletes it from the phone.
```

**Data types**: tick only
- **Device or other IDs** (IP address). If the form's help puts IP addresses under **Location > Approximate location**,
  tick that one instead; the answers stay the same.
  - Collected: **Yes**. Shared: **Yes** (owner decision A: Cloudflare sees the address, both for every relay connection,
    because the relay is reached through Cloudflare's network, and for the STUN request with "Try a direct connection
    first"; the careful answer is "shared"). Purpose of the sharing: **App functionality**.
  - Processed ephemerally: **Yes**.
  - Required or optional: **Optional** (only when the user turns on use away from home).
  - Purpose: **App functionality**.

Nothing else: no personal info, financial info, health, messages, photos and videos, audio, files and docs, calendar,
contacts, app activity, web browsing, app info and performance.

## Before submitting

1. The privacy policy at `https://www.starkllm.com/privacy-policy` names the relay and the STUN request (draft
   paragraph for Line G: `PRIVACY-PARAGRAPH-phone.md` in this folder). Submit the form only after that text is live.
2. If a later version turns on "Send to StarkLLM" for answer reports (opt-in, text shown before sending), this form
   changes: **App activity > Other user-generated content** or **Messages**, collected, optional, purpose app
   functionality / developer communications. Not in this version.

## Checked for 0.5.0 on 2026-12-31

Read against `main` for version 0.5.0 (versionCode 5); the answers above did not change, two rows were corrected:

- `app/src/main/AndroidManifest.xml`: the same seven permissions as in `CLOSED-TEST.md` (internet, network state,
  camera, microphone, notifications, biometrics, foreground service of type `shortService`); `allowBackup="false"`,
  `data_extraction_rules.xml`; no plain HTTP (`network_security_config.xml`).
- `app/build.gradle.kts`: no Firebase, Google Play services, analytics, crash reporting or advertising library.
- Network code (`data/StarkApi.kt`, `Pinning.kt`, `Direct.kt`, `RelaySocket.kt`, `Udp.kt`): the paired computer (home
  network, or directly away from home), the relay named in the pairing code or by the computer (`wss://` to a public name only), and one STUN server,
  `stun.cloudflare.com:3478` (`UdpEndpoint.STUN_SERVERS`). No other host. The relay's own STUN server
  (`docs/privacy-network.md` D14d) is asked by the computer, not by this version of the phone app.
- Answer reports (`AnswerReports.kt`, `StarkApi.reportAnswer`): kept on the user's computer;
  `AnswerReports.SEND_TO_STARKLLM` is `false`. The row said the text was only shown to copy: corrected.
- Contact (`ui/Contact.kt`): a `mailto:` link that opens the user's mail app; added as a row.
- Stored on the phone: as in `docs/android-companion.md`, "Stored on the phone"; nothing of it leaves the phone.

Not checked here: the relay as it runs on its server (only `relay/server.js` in the repository was read: none of its log lines names an IP address),
and what the published privacy policy says today.
