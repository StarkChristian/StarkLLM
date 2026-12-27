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
| The phone's IP address, seen by the StarkLLM relay (`relay.starkllm.com`) | the relay, run by the developer behind Cloudflare's network (Cloudflare passes the connection on and sees the address too), only while the phone is used away from home and the user allowed that for this phone | yes, processed ephemerally: the relay keeps it in memory for the connection and the abuse limits and does not write it to its log; Cloudflare sees it as part of carrying the connection |
| The phone's IP address, seen by Cloudflare's public STUN server | Cloudflare, one request, only away from home with "Try a direct connection first" on at the computer | yes (a third party sees it as part of the request) |
| An answer report ("Report this answer") | nowhere: the app shows the text to copy, and sending it is not offered in this version | no |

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
