# App Store answers: drafts for the owner to decide

Drafts for the iPhone app (`mobile/ios`, bundle `com.starkllm.app`). Nothing here has been sent to App Store Connect; the
owner reads, changes what is wrong, and enters the answers himself. Checked against the code on 11 Dec 2026.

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
  questions and the deadlines for the widget.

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
- No French encryption declaration is needed for a mass-market app with standard encryption (App Store Connect still
  asks for France separately: answer as above).

This is not legal advice; the owner gives the answer.

## Privacy manifests (done in this PR)

- The app, the widget and the share extension each have their own `PrivacyInfo.xcprivacy`: no tracking, no tracking
  domains, no collected data types.
- Required-reason APIs: UserDefaults only, with **CA92.1** (the app's own settings) and **1C8F.1** (the app group
  `group.com.starkllm.app`, shared by the app and its extensions).
- The file size of an upload is now read with `URLResourceValues.fileSize` instead of `FileManager.attributesOfItem`,
  so no file-timestamp reason is needed.
- Not checked yet: whether SwiftNIO or NIOSSL need manifests of their own (Apple's list of SDKs that must ship one
  does not include them today). Xcode's privacy report (Product → Archive → Generate Privacy Report) shows the result
  once signing works.

## Other review notes (for later)

- Release demo mode for Apple's reviewer (planned: the app needs a paired PC otherwise).
- Background fetch: used only for the deadline reminders, off by default.
- Local network: used only to reach the paired PC at home.
