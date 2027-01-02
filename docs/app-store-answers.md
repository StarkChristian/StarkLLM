# App Store answers: drafts for the owner to decide

Drafts for the iPhone app (`mobile/ios`, bundle `com.starkllm.app`). Nothing here has been sent to App Store Connect; the
owner reads, changes what is wrong, and enters the answers himself. Checked against the code on 11 Dec and again on
19 Dec 2026.

## What the app does with data (the facts the answers rest on)

- The app talks only to the user's own paired PC: directly on the home network, over a direct connection away from
  home, or through StarkLLM's relay. Every one of these runs inside TLS pinned to the PC's certificate; the relay
  forwards encrypted bytes and can read none of them.
- What the user types, records, photographs or shares goes to that PC and is answered there. Nothing goes to us, to
  Apple, or to any other company.
- No analytics, no crash reporting SDK, no ads, no account with us, no tracking, no third-party SDK that collects data
  (the packages are SwiftNIO and NIOSSL).
- The direct UDP way (#482) asks `stun.cloudflare.com` for the phone's public address with a plain STUN request with no
  attribute; Cloudflare sees the phone's IP address and port, as any server it connects to does. Nothing else is sent.
- On the phone: the PC's address, fingerprint and token (Keychain), settings (UserDefaults and the app group), queued
  questions, workspaces and deadlines (encrypted by the app), a text shared from another app until the app is opened, and
  the next three deadlines for the widget (only their number with the app lock on).

## App Privacy ("nutrition label")

**Data Not Collected.**

Apple's definition: "collect" means data transmitted off the device in a way that allows the developer or its partners
to access it for longer than needed to answer the request in real time. Data sent only to the user's own PC is not
collected by the developer: the developer has no access to it. The relay passes only encrypted bytes it cannot read,
and keeps nothing.

Points for the owner to confirm before answering:

1. The relay keeps no logs with IP addresses beyond what is needed to forward a connection (if it does, and for how
   long: "Data Used to Track You: No", but possibly "Identifiers / Diagnostics: not linked to the user"; Apple lets
   data kept only briefly for operating the service be left out).
2. No crash or usage reports are added before the release.

## Export compliance (encryption)

Draft answers in App Store Connect:

- "Does your app use encryption?" **Yes**: TLS (NIOSSL/BoringSSL) to the paired PC, HMAC-SHA256 for the direct
  connection's handshake, the Keychain.
- "Does your app qualify for any of the exemptions?" **Yes**: the encryption is standard (TLS, HMAC, Apple's own), used
  to authenticate and to protect the app's own connections, with no proprietary algorithm, and the app is a mass-market
  product. This is the usual case for apps that only use HTTPS/TLS.
- Then `ITSAppUsesNonExemptEncryption` = `NO` can be set in the Info.plist, so the question is not asked for every
  build. It is **not set yet**; it will be added once the owner confirms the answer.
- France: Apple's table asks for a French encryption declaration when an app uses standard encryption that is not the one of iOS
  (BoringSSL here) and is distributed on the App Store in France. Corrected on 24 Dec 2026; before, this said none was
  needed. The owner decided on 24 Dec 2026 to leave France out for now (`testflight-checklist.md`).

This is not legal advice; the owner gives the answer.

## Privacy manifests (done in this PR)

- The app, the widget and the share extension each have their own `PrivacyInfo.xcprivacy`: no tracking, no tracking
  domains, no collected data types.
- Required-reason APIs: UserDefaults only, with **CA92.1** (the app's own settings) and **1C8F.1** (the app group
  `group.com.starkllm.app`, shared by the app and its extensions).
- The file size of an upload is now read with `URLResourceValues.fileSize` instead of `FileManager.attributesOfItem`,
  so no file-timestamp reason is needed.
- SwiftNIO and NIOSSL bring manifests of their own, and Xcode puts them into the app and the share extension (seen in an
  unsigned Release build, 19 Dec 2026). The `stat` calls in the binary are NIO's; its manifest gives the reason 0A2A.1.
- Still to do with the first signed archive: Xcode's privacy report (Product → Archive → Generate Privacy Report).

## Other review notes (for later)

- Demo for Apple's reviewer: "Try the demo" on the pairing screen works in Release builds (#490). The review notes must
  say so, because the app needs a paired PC otherwise.
- With a real PC, the review notes also say: after scanning, click "Allow" on the PC; a new phone may only ask questions
  until Settings > Phone > "This phone may:" is set to "Ask and send documents" on the PC.
- Background fetch: used only for the deadline reminders, off by default.
- Local network: used only to reach the paired PC at home.

## Open points before TestFlight (19 Dec 2026)

The steps, the test texts and the answers found since are in `testflight-checklist.md` (24 Dec 2026).

Only the owner can do these:

1. The agreements in App Store Connect: the owner accepted its Terms of Service on 19 Dec 2026; whether others wait is
   not known here.
2. The encryption answer (above); then `ITSAppUsesNonExemptEncryption` = `NO` goes into the Info.plist. Without it App
   Store Connect asks for every build.
3. The App Privacy answer, with the question about the relay's logs (above).
4. A distribution certificate and the App IDs of the release: `com.starkllm.app`, `.widget`, `.share`, the app group
   `group.com.starkllm.app` and the shared keychain group. This Mac has an "Apple Development" and, for the
   Mac app only, a "Developer ID Application" certificate.
5. The app's record in App Store Connect (name, language, category, age rating, support and privacy addresses).
6. The OK for the upload itself, and the testers.

What we prepare:

7. The build number: `CURRENT_PROJECT_VERSION` is 1; every upload needs a higher one.
8. New store pictures: the present ones are from 11 Dec (`5b95aa5e`), before the changes since, and the new side menu
   changes every screen. Take them once, after the design is merged.
9. Review notes: "Try the demo" shows the app without a PC.
10. A look by people who speak the language. The app's texts in es, fr, it, tr, ar, fa, zh-Hans and ja, and the
    permission texts, are reviewed by two models, not yet by a speaker.
11. Tests on the real iPhone that need the owner's hands (docs/mobile-scenarios.md: M05, M09, M15), and the direct
    connection away from home on real mobile networks.

## Accessibility audit (19 Dec 2026)

Xcode's audit (`AuditTests`, main at `af8ecbed`, demo, dark) ran over every screen in en, de, zh-Hans, ar and fa: on an
iPhone and an iPad simulator, and on the iPhone also with the largest text. All 15 runs went through every screen. The
test lists findings, it does not fail because of them.

- "Contrast failed" (about 640 findings): false alarms where measured. From pictures of the iPhone in English, the
  ratios of text to background are 7.0 to 14.1 to 1: card subtitle 7.0, deadline notes 7.0 to 9.0, pairing hint 8.1, Copy
  8.1, quote warning 9.0, "Choose a picture" 9.5, "About" in Settings 14.1. 4.5 is needed, and `ThemeTests` checks that
  for the colours of every theme. The other languages and the iPad use the same colours; they were not measured.
- "Hit area is too small" and "Label not human-readable" (2 each per run): source names that are no buttons, and file
  names.
- "Dynamic Type partially unsupported": the demo bar keeps its size on purpose. Other texts are named too (the PC's
  name, "About", the notes of Deadlines and Calendar): not examined.
- "Text clipped" (54): looked at in the pictures of the iPhone, in German and Persian also with the largest text, and the
  pairing screen drawn apart with the largest text. One finding was real: the hint of the question field was cut
  ("Fragen S…"); it now takes two lines (`FieldHintTests`). While looking, limits of lines were found that the audit does
  not name: the note and the file name of a deadline, the title of a new document and a waiting question ended after one
  to three lines. They have no limit with the accessibility sizes now (`TextLinesTests`). The pairing hint, the note of
  Deadlines, the greeting and the answers wrap and scroll to their end: false alarms. About half of the findings name no
  element, so they cannot be matched one by one.
