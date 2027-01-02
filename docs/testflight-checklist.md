# TestFlight, for the owner only: checklist

Prepared 24 Dec 2026. Build 2 was uploaded the same day with the owner's OK. Build 3 was uploaded on 25 Dec 2026, again with his OK;
nothing has been sent to App Review. This is about
**internal** testing: the owner alone, on his own iPhone and iPad. The store page comes later (`app-store-answers.md`).

## What the first build is

| | |
|---|---|
| App | StarkLLM, `com.starkllm.app`, with the widget and the share extension |
| Version | 1.0.0 (2), then 1.0.0 (3). The version stays 1.0.0 until the App Store; every upload gets the next build number |
| Build number | given when the archive is made (`CURRENT_PROJECT_VERSION=2`), so no commit is needed for an upload. The number and the commit of each upload go into the table at the end |
| Runs on | iOS and iPadOS 17 or later |
| Languages | en, de, es, fr, it, tr, ar, fa, zh-Hans, ja |
| Built with | Xcode 27.3, iOS 27.3 SDK (Apple asks for Xcode 26 or later) |

`scripts/release/ios-archive-check.sh 2` makes the Release archive without a signature and checks bundle names, versions,
privacy manifests, languages and permission texts. On 24 Dec 2026, on `b66f1e53`, everything was right; the app has 20 MB.

## Steps

Done on 24 Dec 2026, with the owner's OK:

1. **App IDs**: `com.starkllm.app`, `.widget`, `.share` and the group `group.com.starkllm.app`, registered by Xcode.
2. **App record**: iOS, name StarkLLM, first language English (USA), SKU `starkllm-ios`.
3. **Distribution certificate**: a cloud-managed one, made by Xcode at the export. Its key is with Apple, not on the Mac.
4. **Countries**: 173 of 175, without France and mainland China. It only counts once the app is published.
5. **Encryption questions** answered for build 2 (below).
6. **Tester**: the internal group "Owner" with the owner alone. It gets every new build by itself.

For each new build:

7. `mac-check.sh` green on the commit, then `ios-archive-check.sh` with the next number. Never from a pull request branch.
8. Signed archive (`xcodebuild archive -allowProvisioningUpdates`), then `xcodebuild -exportArchive` with the method
   `app-store-connect` and `testFlightInternalTestingOnly`. Such a build cannot go to outside testers or the App Store. The Mac's
   screen must be unlocked for the export: with a locked screen Xcode cannot read its Apple account and says "No Accounts" and
   "No signing certificate".
9. Answer the encryption questions again, as long as `ITSAppUsesNonExemptEncryption` is not set.
10. On the iPhone: the list "What to test".

**Beside the test app:** a TestFlight build is the release app (`com.starkllm.app`). The debug build
(`com.starkllm.app.debug`) stays next to it with its own data, and the PC has to be paired again.

A build can be tested for 90 days.

## Encryption

The app brings its own TLS library (BoringSSL in SwiftNIO SSL): standard encryption that is not the one of iOS. Apple's
table for that case asks for one document, a **French encryption declaration, only if the app is distributed on the App
Store in France**. The older note here said that France needs nothing; that was wrong.

- Answered for build 2: standard algorithms in addition to Apple's; not distributed in France. App Store Connect asked for no
  document. Until a build is answered it is marked "Missing Compliance".
- The owner decided on 24 Dec 2026 to leave France out for now. Before France is added, the declaration is needed.
- `ITSAppUsesNonExemptEncryption` stays unset for now. `NO` would spare the questions for each build, but must be taken out
  again before France is added.

This is not legal advice.

## Privacy

- **App Privacy** ("Data Not Collected", `app-store-answers.md`): Apple asks for it to distribute on the App Store. Whether App
  Store Connect wants it earlier will show when the record exists; the answer is ready.
- The question about the relay's logs is answered by our own privacy page: the relay stores no content and logs neither content nor IP
  addresses. The code agrees: `relay/server.js` writes the first six characters of a PC's random ID and no address. What
  Cloudflare in front of it keeps is not known here.
- **The privacy page does not name the iPhone app.** `www.starkllm.com/datenschutz` describes the phone's connection from the
  PC's side. Proposed text, for the owner to approve (the website is not changed by this):

> **StarkLLM für iPhone und iPad.** Die App ist die Begleit-App zu StarkLLM auf Ihrem PC. Fragen, Fotos, Aufnahmen und
> Dateien gehen nur an den PC, den Sie gekoppelt haben, und werden dort verarbeitet. Kamera und Mikrofon werden nur benutzt,
> wenn Sie sie antippen. Auf dem Gerät liegen die Adresse und der Zugangsschlüssel Ihres PCs, Ihre Einstellungen, wartende
> Fragen und Ihre Fristen. Die App hat kein Konto bei uns, keine Werbung, keine Analyse und kein Tracking. Für eine direkte
> Verbindung unterwegs fragt sie einen Server von Cloudflare nach ihrer öffentlichen Adresse; dabei sieht Cloudflare die
> IP-Adresse des Geräts.

> **StarkLLM for iPhone and iPad.** The app is the companion of StarkLLM on your PC. Questions, photos, recordings and files go
> only to the PC you paired and are processed there. The camera and the microphone are used only when you tap them. The device
> keeps the address and the access key of your PC, your settings, waiting questions and your deadlines. The app has no account
> with us, no ads, no analytics and no tracking. For a direct connection away from home it asks a Cloudflare server for its
> public address; Cloudflare then sees the IP address of the device.

With TestFlight, Apple itself collects crash reports and the feedback a tester sends. For more testers than the owner, the page needs a sentence
about that too.

## Texts for TestFlight

Beta description (Apple asks for it when other people test):

> StarkLLM asks the AI on your own PC about your letters and documents. This app is the companion: it needs a PC with the
> StarkLLM desktop app, or tap "Try the demo" to look around without one.

What to test, build 2:

> 1. Pair with the PC (Settings > Phone shows the code) and ask about a letter.
> 2. Photograph a printed letter: does it arrive with sender and amount? (M05)
> 3. Put the PC to sleep during an answer and wake it: does the answer come without asking again? (M09)
> 4. Dictate a question in German, English and Persian. (M15)
> 5. Turn Wi-Fi off and ask on mobile data.
> 6. Add the deadlines widget, and share a PDF from Files.

What to test, build 3, besides the list above:

> 1. On the Mac: open the app, hide its window, work in another app for a few minutes, open it again. It must not have been
>    closed ("quit unexpectedly").
> 2. Later, with a desktop app that has the new lock (Settings > Protection): while StarkLLM is locked on the PC, the phone says
>    so and keeps the question.

Feedback address: the owner's choice.

## Pictures

Not needed for TestFlight. For the App Store: 1 to 10 for each size, no transparency. Apple's page now lists the 6.3" iPhone (1206 x
2622) as required and 6.9" as optional, while our set has only 6.9" (1320 x 2868) and iPad 13" (2064 x 2752). **To be checked in App
Store Connect** before new ones are taken; until then plan for all three.

The present set is from `5b95aa5e` (11 Dec); 40 commits have changed the app since. Take the new one once, from the commit
that is submitted, with `mobile/ios/scripts/store-screenshots.sh`, in the nine store languages (and Persian for the website):

| | Screen | Shows |
|---|---|---|
| 1 | Home | the question field, recent chats |
| 2 | Chat | an answer with its sources |
| 3 | Deadlines | dates from letters |
| 4 | This PC | the paired PC and its state |
| 5 | Pairing | the code, and "Try the demo" |

## Known at the upload

- The full `mac-check.sh` was not run on `b66f1e53` itself. It passed on #954, which is the same app code plus that change.
- App Store Connect says that apps with AI need a declaration and a security assessment for mainland China. The owner decided on
  24 Dec 2026 to leave mainland China out and to file nothing there. Chinese stays as a language of the app.

- Amounts from letters in the app's language (#954) is finished but not merged. It is not in builds 2 and 3.
- The iPhone app stays available on Macs with Apple silicon (owner, 24 Dec 2026). There it is `/Applications/StarkLLM.app`, the
  same name as the desktop app: to be solved before the App Store.
- Build 2 on a Mac (macOS 27.2.1): the system ends it with `0xdead10cc` each time it pauses it, 30 to 75 seconds after its
  window is hidden and another app is in front. Cause (24 Dec 2026): Metal keeps its cache file `archiveUsage.db/lock.mdb`
  locked without the mark that allows a pause; with the mark the app survives. No file of the app is locked, and iPhones were
  not affected in a short test. The fix (#976) is in build 3; it was tried with a local test build, not yet with build 3 itself.
- Texts marked `needs_review`: 74 or 75 of 323 in each of es, fr, it, tr, ar, fa, zh-Hans and ja, and three of the four permission
  texts. No obstacle for the owner's own test, but one for the App Store.
- M05, M09 and M15 have not been done by hand on a real iPhone.

## Uploads

| Build | Commit | Date | Result |
|---|---|---|---|
| 1.0.0 (2) | `b66f1e53` | 24 Dec 2026 | accepted, "Ready to test", internal only, 90 days; owner invited |
| 1.0.0 (3) | `cb8d7415` | 25 Dec 2026 | accepted, "Ready to test" since 26 Dec 2026, internal only, 90 days; encryption answers as for build 2; installed on the owner's device. `mac-check.sh` passed on this commit; the exported file was checked (versions, ten languages, privacy manifests, distribution signature) |

## Where Apple says it

App Store Connect Help, read on 24 Dec 2026: "TestFlight overview", "Add internal testers", "Provide test information", "Provide
export compliance information for beta builds", "Export compliance documentation for encryption", "Manage app privacy",
"Screenshot specifications"; and developer.apple.com/news/upcoming-requirements.
