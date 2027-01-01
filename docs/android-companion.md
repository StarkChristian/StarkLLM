# StarkLLM for Android (companion app)

StarkLLM for Android is a companion of StarkLLM on a Windows PC. The phone asks, the PC answers: documents, the index
and the AI model stay on the PC. The phone reaches the PC over the home network only, encrypted, and only after the
user paired it in Settings > Phone on the PC.

## What the phone does

| Feature | How |
|---|---|
| Pair with PCs | Settings > Phone on the PC shows a QR code; the app scans it once. Several PCs (home, office) can be paired; the drawer switches between them. |
| Home | A greeting, a large "Photograph a letter" button (the camera app takes the photo into the chosen workspace), the next deadlines, new documents and example questions; a question asked here starts a chat in the chosen workspace. New documents show sender · kind · amount as the PC read them (`dashboard/home`: `sender`, `letter_kind`, `asked_amount`, else the amount of the letter's deadline); the file name only when the PC found neither sender nor kind. The PC's flags are shown as they are: a letter with signs of a scam (`suspicious`) gets a red "Possible scam" tag and no amount; a letter with a hidden note to AI (`ai_note`, ignored by the PC) gets a calm, neutral "Check before paying" tag and keeps its amount. TalkBack reads what each tag means. |
| Waiting questions | A question asked while the PC cannot be reached (`UNREACHABLE`, `UNREACHABLE_AWAY`, fully offline) waits on the phone, encrypted with its own Android Keystore key (`QuestionQueue`, `KeystoreBox`, at most 20). Home lists them ("Waiting for the PC", Cancel); a chat shows its own. While the app is open it asks the paired PC every 30 seconds (only the hello), then sends them one after the other to the same PC and workspace; answered ones can be opened from home. A question the PC refuses is marked and not tried again. Nothing is sent while the app is closed, and nothing goes anywhere but the paired PC. |
| Drawer | Home, workspaces, deadlines, This PC, settings, and the latest chats of all workspaces. |
| Ask about documents | Workspaces, chats, answers that stream in, formatted (headings, lists, bold, code), with the documents used as chips, the page "Sources of this answer" behind them (per document its places and the passages word for word, from the `evidence` the PC saves with the answer; an older PC without it: the names only), the warning for quotations that are not in the documents, the request to check figures that were read from a picture (the `photo_check` of the PC: under the first answer of a chat about that picture, and on the sources page of each), Copy, and Report: an answer the PC saved can be reported (offensive or harmful, wrong or misleading, something else, an optional note); the report is kept on the PC with the answer (`PUT`/`DELETE /api/v1/chat/message/{id}/report`) and nothing is sent anywhere else. Report is offered only when the PC says it keeps reports (`answer_reports` in the `features` of hello). The report sheet and Settings > About give StarkLLM's contact address (info@starkllm.com, reply within 14 days). Sending a report to StarkLLM as well is prepared as an unticked choice that shows the exact text first (reason, note, answer, app version, and the question only with a second unticked "Include my question"); it stays off until a server receives reports (`AnswerReports.SEND_TO_STARKLLM`). Choice of the AI model (the PC's local chat models; Ollama's cloud models are not offered) and of the knowledge base. An answer goes on when the chat or the app is left (a short foreground service while it comes in). |
| Add | Camera (photo of a letter), photos, files (PDF, EPUB, Word, PowerPoint, text, images) into a workspace; the PC reads them, also the text in photos. "Share" from other apps does the same (only `content://` files of other apps); shared text goes into the question field. Photos are deleted on the phone after sending. |
| Dictation | Hold the microphone button; the recording is turned into text by the speech model on the PC (not an online service) and lands in the question field. |
| Deadlines | Overdue, today, this week, later, done; "Done" marks it on the PC. Colours by urgency from the PC's state (overdue red, today and this week amber, later neutral); the phone never counts days itself. "Add to calendar" opens the phone's calendar app with an all-day event filled in (Android's insert intent; no calendar permission, the app reads no calendar); the user saves it there, and a synced calendar then has it in its account. Reminders (off by default) check the PC every few hours while the phone is at home; no cloud push. When the PC is off or the phone is away from home, they come from the open deadlines last read from the PC, kept on the phone (encrypted) and counted again for the phone's day, so a deadline read as "in 3 days" is reminded as due today three days later; the reminders' work needs no network. A home-screen widget shows the next three. |
| This PC | Connection, StarkLLM version, AI model, automatic backup, protection at rest, what this phone may do; at "manage": back up now and switch fully offline, each confirmed with the fingerprint (or face, or the phone's PIN) on the phone. The PC trusts the phone's token for these actions; the fingerprint protects against someone else picking up the unlocked phone, not against a copied token. |
| Settings | App lock (fingerprint when the app opens; while it is on, no screenshots or recent-apps preview, and the widget shows only how many deadlines are open), reminders (private on the lock screen), the calendar of the dates (by language, Gregorian, Solar Hijri, Islamic; it goes to the paired PC as `X-StarkLLM-Calendar` unless it is by language), shortcuts (Quick Settings tile "Ask StarkLLM", widget, share). |
| Languages | The languages of the desktop app: English, German, Spanish, French, Italian, Turkish, with formal address. Larger system text is followed by 40 %; at Android's largest text and display size no button, heading or deadline is cut (tested). |
| Galaxy Z Flip | Flex mode (half folded): home and chats put the cards and answers above the fold, the question field, camera button and examples below it (Jetpack WindowManager, `ui/Posture.kt`). Cover screen (Flex Window): the app leaves out decoration in small windows (height under 520 dp); the widget "StarkLLM deadlines (cover screen)" can be added under Settings > Cover screen > Widgets (Samsung's `sub_screen` metadata, `res/xml/samsung_widget_cover.xml`). The cover screen is visible on the closed phone: with the app lock on, the widget shows only how many deadlines are open. Whether the app itself opens on the cover screen is up to Samsung's settings (Labs / Good Lock), not the app. |
| Tablets | On a large window (tablet, unfolded foldable) the content is at most 680 dp wide and centred with the theme's background at both sides, instead of stretching over the whole screen; a phone is narrower and does not change. On a smallest width of 600 dp or more the app says "device" instead of "phone" (resource folders `values-<language>-sw600dp`; "Settings > Phone" is the name of the PC's menu and stays). Chinese is `values-zh` (simplified), so "zh", "zh-Hans" and "zh-CN" all get it; before, only "zh-CN" did (`values-zh-rCN`) and a plain "zh" fell back. Traditional Chinese (zh-TW, zh-HK) is not translated and shows English. The Arabic and Persian texts have no tablet wording yet and keep "phone". |
| Accessibility | Every button has a label for TalkBack (tested on each main screen); switches are one row with title and state; section titles are headings; the theme tiles are one group of choices. |

### Stored on the phone

Everything is in the app's own storage: Android closes it to other apps and, on phones that came with Android 10 or later,
encrypts it (file-based encryption). Nothing is in a cloud backup or goes to a new phone (`allowBackup="false"`, `data_extraction_rules.xml`).

| What | Where | Protection |
|---|---|---|
| Device token of each paired PC | `link` (`LinkStore`) | encrypted by the app: AES-256-GCM, key in the Android Keystore; the key is deleted with the last PC |
| Name, addresses, port, certificate fingerprint, device id and relay (its relay id; while it moves to its own, also the shared one) of each paired PC | `link` | Android's |
| Waiting questions, at most 20, with their workspace and chat | `queue` (`QuestionQueue`) | encrypted by the app: AES-256-GCM, a Keystore key of its own |
| All open deadlines of the PC in use, as last read (sender, amount and the text quoted from the letter) | `app` (`AppPrefs`, `KeptTexts`) | encrypted by the app: AES-256-GCM, a Keystore key of its own; deleted when the PC is changed or unpaired |
| Names of the workspaces of each paired PC | `app` (`AppPrefs`, `KeptTexts`) | encrypted by the app with the same key; deleted when the PC is unpaired |
| Settings, the chosen workspace and model, which permissions were asked for, which reminders were shown | `app` | Android's |
| A photo for the PC, a dictation | cache | Android's; deleted after sending or cancelling, leftover photos at the next start |

Chats, answers, the passages of "Sources of this answer" and documents are not stored; they are in memory while they are shown. Text shared from another app goes
straight into the question field and is not stored by the app; a question being typed is part of the state Android keeps
while the app is in the background. The widget has no storage of its own: it shows the next three of the deadlines
above, with the app lock on only how many are open (the app itself still keeps them all).

Deadlines and workspaces that an earlier version stored without its own encryption are encrypted at the first start
after the update; the old copy is deleted last. When the Keystore key is gone, they count as never read: the app reads
them from the PC again, and until then the widget says "Open StarkLLM to see your deadlines." It says the same before
the first read. After a restart of the phone, Android starts the app, the widget's updates and the reminders only once
the phone was unlocked (the app is not direct-boot aware); reminders that were due follow after that.

No analytics, no crash reporting service, no Firebase, no Google Play services: the app can also be offered outside
Google Play.

Permissions: internet (the home network), camera (QR code and photos, only after a tap), microphone (only while the
button is held), notifications (reminders, and while an answer comes in), biometrics (app lock, actions on the PC).

## The phone link on the PC (`desktop/phonelink.js`)

The engine keeps listening on `127.0.0.1` only (`docker-compose.yml`, the engine without Docker). The phone link is a
small HTTPS server in the desktop app (Electron main process) in front of it:

1. **Off by default.** Settings > Phone > "Turn on" starts it; "Turn off" closes the port. While the app is fully
   offline it is closed too, and it opens again when the user goes back online.
2. **Its own certificate.** At the first start the app creates an EC P-256 key and a self-signed certificate
   (`desktop/selfcert.js`, Node's crypto, no package) in the profile folder (`phone/`). The key is sealed by the key
   store of the computer (DPAPI on Windows, the Keychain on macOS; `phone-link-key.sealed`, `desktop/phone-keep.js`);
   a plain key file of an older version is sealed and removed at the next start. Without a key store it stays a file
   only this user may read.
3. **Pairing by QR code.** "Show QR code" makes a one-time code (128 bits, valid 5 minutes, works once; closed after
   10 wrong codes). The QR code holds
   `starkllm://pair?v=1&n=<PC name>&a=<addresses>&p=<port>&f=<SHA-256 of the certificate, base64url>&c=<code>`.
4. **Certificate pinning.** The app connects to one of the addresses and accepts the TLS connection only if the
   server's certificate has the fingerprint `f`. No certificate authority is trusted, so nobody else in the Wi-Fi can
   pose as the PC. A device with another certificate at one address is skipped (nothing is sent to it) and the next
   address is tried; when none has the pinned certificate the app says that another device answered and keeps the
   pairing. Only the PC's own `not-paired` answer over the pinned connection removes the pairing on the phone.
   **Renewal without pairing again** (`desktop/pin-rollover.js`): a certificate is planned for 2 years. 104 days
   before that, the PC makes the next one and `hello` over the current certificate names it: `next_pin` (its
   fingerprint) and `pin_switch` (the latest date, 90 days later). The app keeps it next to its pin, accepts both,
   and sends it back as `X-StarkLLM-Next-Pin` on `hello` to say it is ready. The PC switches once every phone in use
   is ready, at the latest on that date; the app takes the new fingerprint as its pin only after the first `hello`
   answered 200 with its token over the new certificate. A phone that missed the notice is listed in Settings > Phone
   as needing to pair again. The rules and cases both apps follow: `desktop/test/fixtures/pin-rollover.json`.
   On Android (`data/PinRollover.kt`) a link keeps an id of its own (older links: their fingerprint), so the token,
   waiting questions and settings stay put when the pin changes. A phone that missed the change meets a certificate
   that is neither pin nor next pin and says, as for another device at the computer's address, that nothing was sent
   and to pair again with a new QR code if StarkLLM was reinstalled or the phone was not used for a long time.
   Each answer is judged by the certificate of the connection that carried it (read from that connection's TLS
   session in the network interceptor, `Reached.certificate`), never by whether the connection is new, so a kept
   or HTTP/2 connection is read correctly. This relies on one thing on the PC: when it switches, it closes every
   open connection (`onSwitch` in `desktop/phonelink.js` stops and starts the server, which destroys them), so no
   answer without `next_pin` can still arrive over the old certificate and make the phone drop its next pin.
5. **Allowed on the PC.** `POST /phone/v1/pair {code, name, nonce}` with the right code waits (up to 2 minutes)
   until the person at the PC clicks "Allow" in Settings > Phone. Both screens show the same six-digit code, which
   each side works out on its own from `c`, `f` and the phone's random `nonce` (`pair-confirm.js`; shared cases in
   `desktop/test/fixtures/pair-match.json`). "Do not allow" answers 403 `pairing-refused`, no click in time 410
   `pairing-timeout` (both close the code); a second phone meanwhile gets 409 `pairing-busy`. A phone that cancels
   leaves nothing stored and the code open. An older app without `nonce` is asked about too, without a code.
6. **Device token.** After "Allow" the pairing returns a random 256-bit token. The app keeps it in the
   Android Keystore; the PC keeps only its SHA-256 hash (`phone/phone-link.json`). Every later request carries it in
   `X-StarkLLM-Device`. Settings > Phone lists the paired phones (at most 10) with "Remove", which takes effect at once.
   A phone not used for 180 days is no longer let in (`401 pairing-expired`; Settings > Phone says to pair it again;
   `desktop/phone-keep.js`).
7. **Allow-list and levels.** A paired phone reaches only these engine calls (`ALLOWED` in `phonelink.js`), each at a
   level; everything else gets 404, also with `..` or encoded slashes in the path. Settings > Phone sets the level of
   each phone ("This phone may:"); a new pairing gets "ask" (one paired before levels existed keeps "work"); a call above the phone's level gets 403.
   So a newly paired phone can ask, dictate and read, but it cannot send documents or photos of letters, delete chats or
   mark deadlines as done until someone at the PC chooses "Ask and send documents" (or more) for it in Settings > Phone.

   | Level | Method | Path (`/api/v1/...`) |
   |---|---|---|
   | ask | GET | `auth/me`, `workspaces/`, `chat/sessions/{ws}`, `chat/session/{id}`, `chat/messages/{id}`, `chat/models`, `documents/{ws}`, `documents/{ws}/documents/{id}/status`, `dashboard/home`, `dashboard/inbox`, `dashboard/inbox/count`, `dashboard/deadlines`, `dashboard/system-status`, `brief` (the morning brief), `brief/ahead` (the next 30 days of deadlines and the days a hint starts, kept so reminders come while the PC is off; a deadline's `key` and a hint's `deadline_key` are opaque, `d:` and 32 hex digits, with no amount or name in them: the phone keeps them as they are and sends the same `key` to `dashboard/deadlines/done` and for reminders; there is no `id` field), `hints` (hints before deadlines; choosing "Not now" stays on the PC) |
   | ask | POST | `auth/login`, `chat/`, `chat/stop` (the phone's own answers only, see below), `chat/sessions/{ws}`, `voice/transcribe` (dictation with the PC's speech model), `voice/again` and `voice/done` (the same recording in another of the user's languages; the text was sent) |
   | work | POST, PUT, DELETE | `documents/{ws}/upload`, `dashboard/deadlines/done`, `chat/session/{id}`, `chat/save-partial` |
   | manage | POST | `/phone/v1/actions/backup-now`, `/phone/v1/actions/go-offline`: actions of the desktop app, not of the engine; the phone app asks for the fingerprint first (checked on the phone, not on the PC) |

   `GET /phone/v1/status` tells every paired phone its level and what the desktop app knows about the PC (backup,
   protection; no paths, keys or file names). Not reachable from the phone: engine settings, model downloads,
   backup files, protection keys, knowledge base, tools (MCP), the OpenAI compatible API, imports from the web, and
   everything of the system. A phone question stays on the PC: a chat request loses `provider`, `api_key`,
   `base_url` and `use_web_search`, a request for one of Ollama's cloud models is refused, and `chat/models` lists no
   cloud models. The phone app therefore shows no Web switch. A PC whose phone link lets a phone's question search the
   web says so in its hello: `"features": ["web_search"]`; the switch then appears without a new phone app. No PC up to
   2.8.3 sends `features`.

   Why a document was refused or could not be read (2.10): a refused upload answers `{"detail": text, "reason": code}`
   with `unsupported_type`, `too_large`, `empty_file`, `disk_full` or `save_failed`. The upload and status answers of a
   document carry `reason` (null unless it failed) and `reindex_helps`: for status `failed` the code is
   `index_model_mismatch`, `no_text`, `damaged_file`, `password_protected`, `embedding_unavailable`, `disk_full` or
   `unknown`; for `missing` it is `missing`. `reindex_helps` is true for `index_model_mismatch`: Re-index of the
   document on the computer moves the workspace's search index to the current embedding model. A PC up to 2.9 sends
   no `reason`. The codes are listed in `backend/app/services/failure_reason.py`.
   Stop: the phone sends `"request_id"` with its question (`POST chat/`), an id it makes up: 1 to 36 letters, digits and
   dashes, for example a UUID, a new one for every question. `POST chat/stop` with `{"request_id": "<the same id>"}` ends
   that answer; the PC saves what there is with the status `stopped` and ends the stream of the question. The answer is
   `{"stopped", "ended", "chat_id", "question_id", "message_id", "content"}`. In both calls the phone link puts
   `phone:<device>:` in front of the id, so a phone never stops an answer of another phone or of the PC. An odd id gets 400
   in `chat/stop` and is dropped from a question (it is answered). The stop may come before the question or after the
   closed connection, and may be repeated. Only closing the connection ends the model too, but the answer is then saved as
   `incomplete`. A PC up to 2.8.3 answers `chat/stop` with 404 and drops `request_id`: the app then closes the connection.
   An answer that was stopped before its first word is saved as `*[Generation stopped]*`; the app shows its own words.
   Limits: request bodies up to 1 MB (documents 110 MB, dictation 25 MB); 20 wrong pairing codes or 5 wrong passwords
   block the address for 10 minutes; wrong codes do not close the pairing of the person at the PC. A device without a
   pairing that tries the port is listed as refused in Settings > Privacy and permissions (once per 10 minutes).
7. **Who is signed in.** With one user on the PC (the usual case) the phone link adds the local user's session, so the
   phone needs no password. With several accounts, a phone belongs to the account that was signed in in StarkLLM's
   window when its QR code was shown (Settings > Phone lists it as "account <name>"). The desktop app then gets a
   session for that phone from the engine (`POST /auth/phone-session`: only with the desktop key and the account's own
   session; 90 days, renewed by the desktop app with the phone's own session once it is 30 days old and the phone is
   used; a new password of the account ends it) and keeps it in `phone-link.json`, encrypted by Windows
   (safeStorage, DPAPI). So the phone stays paired after restarts and when the window stays closed. Signing out of that
   account in the window removes its phones. Without Windows encryption, and for phones paired before, the phone link
   uses that account's session of the window: the window hands it over when the account signs in, the desktop app checks it with
   the engine (`auth/me`) and keeps it in memory only, never on disk. It never uses another account's session. When the
   PC has no session for the phone's account (signed out for more than 7 days, or a phone paired before 2.5.0 on a PC
   with several accounts), the PC answers `signed_in: false` and the app asks to sign in on the PC, or to pair again
   while the own account is signed in (`Problem.NOT_SIGNED_IN`, text `several_accounts`). The app has no login screen.
8. **Only the home network.** The port listens on the PC's home addresses only (one listener each, `home-listen.js`;
   never on all addresses), and on Windows not on adapters of a network that Windows marks as Public
   (`net-profile.js`; Settings > Phone then says so). The TLS server itself is on 127.0.0.1, where the relay and the
   direct way hand over their connections. Addresses are read again every 30 seconds; a listener whose network went
   away or became Public is closed with its connections. Connections from addresses that are not private
   (RFC 1918, link-local, this PC) are closed before TLS. Each connection of a phone is recorded in Settings > Privacy and permissions as "Paired phone
   (incoming)" (feature `phone_link`, method `IN`); see [privacy-network.md](privacy-network.md), D11.
9. **Windows Firewall.** Windows may ask once whether StarkLLM may be reached on networks. StarkLLM never changes the
   firewall itself; the settings page tells the user to allow private networks only.

Away from home: since 2.6.0, per phone and only when switched on, through the StarkLLM relay (end-to-end encrypted); with option 15 directly where the networks allow it (IPv6, or a router port the user turned on), and over IPv4 behind NAT by UDP through the routers (`Udp.kt`; the app asks Cloudflare's public STUN server `stun.cloudflare.com` for its public address), the relay as the fallback; see [phone-away.md](phone-away.md). A phone paired before 2.10 moves to a relay id of its own when the PC names it in `hello` (`relay_id`): it opens the relay with its own id, and with the PC's shared id once only when the relay does not know its own (404); it forgets the shared id after the PC's first answer on its own id, or when the PC says on the shared id that it already moved the phone (`RelayIds.kt`; the rules and cases are shared with the PC and the iPhone app in `desktop/test/fixtures/relay-id-move.json`). A phone paired without a relay (the pairing code named none) takes the relay the PC names in `hello` (`relay_url` with `relay_id`), only a `wss://` address to a public name; a pairing that has a relay keeps its address.

## The Android app (`mobile/android`)

- Kotlin, Jetpack Compose, Material 3; minimum Android 10 (API 29).
- OkHttp with a trust manager that checks the pinned fingerprint, kotlinx.serialization, CameraX and ZXing core for
  the QR code. Nothing from Google Play services.
- Built with Gradle in CI (`.github/workflows/android.yml`): unit tests and the screens' tests, a debug APK and an
  unsigned release bundle (AAB) for every pull request. Play App Signing; the upload key belongs to the project owner
  and never leaves the owner's PC, so CI never signs a release (see "Release on Google Play").
- Version: `versionCode` and `versionName` in `mobile/android/app/build.gradle.kts`; each release raises `versionCode`
  by one (0.4.0 = 4). Debug builds are `com.starkllm.app.debug`, version `…-debug`.
- Tests (`app/src/test`, `./gradlew testDebugUnitTest`): JVM tests of the data layer, and the screens' tests with
  Robolectric and Compose (`screens/`): home, deadlines, chat, This PC, settings and workspaces with demo data, at the
  Galaxy Z Flip5's size and 130 % text, at the largest text and display size, half folded and on the cover screen.
  They check the TalkBack labels, cut texts and the layout, and write screenshots to `app/build/outputs/screens`
  (in CI: the `android-reports` artifact). The screens' test activity (`ScreensTestActivity`) is in debug builds only.
- Screen-reader walk (`screens/AccessibilityWalkTest`): every screen (home, chat, menu, documents, workspaces, chats,
  deadlines, computer, settings, privacy, guide, pairing, lock, intro) on the phone at 130 % text, at the largest
  display and text size, in Persian (right to left) and on a tablet. It fails when something that can be tapped says
  nothing, is smaller than 24 x 24 dp without room around it (WCAG 2.2; Compose itself widens every touch area to
  48 of the app's dp), repeats its words, or a screen has no heading. Sizes in the report are in the phone's dp; the
  app follows a raised display zoom only by half, and under Robolectric that shrinking is at its strongest. For each screen it writes what
  TalkBack would read, in order, to `outputs/screens/a11y/<setup>-<screen>.txt` (in the `android-reports` artifact):
  read these files instead of walking the phone with TalkBack by hand. A real TalkBack run on a device is still worth
  doing before a release for gestures and announcements, which the walk does not cover.
- Google Play "Data safety": the answers are in `mobile/android/play/DATA-SAFETY.md` (only the IP address, seen by the
  relay and by Cloudflare away from home, is declared); what the app keeps stays on the phone (see "Stored on the phone").
- Play path for a personal developer account: internal test, then a closed test with at least 12 testers for 14 days,
  then production.

## Getting the app

The app is installed from Google Play; while it is being tested, through the Google Play test. If you have no Google
Play, or want to join the test, write to info@starkllm.com. The app itself needs no Google Play services, so it also
runs on phones and tablets without them.

## Debug builds (development only)

The debug APK from CI (artifact `starkllm-android-debug`) is for developing and testing on the project's own devices,
not for everyday use: do not install it to use StarkLLM. On a test device it is installed from a PC with USB debugging
on: `adb install -r app-debug.apk` (the debug build is `com.starkllm.app.debug` and installs next to a store version).
Its version name carries its commit (`0.4.0-debug+<sha>`; `adb shell dumpsys package com.starkllm.app.debug` or
Settings > About).

**Huawei (HarmonyOS), test device MatePad Pro with HarmonyOS 4.2 (Android 12, API 31):** an app that does not come from
AppGallery is installed from a PC only after the device's own install protection: it shows a "risk detected" warning
and asks for the Huawei ID of the device. This is Huawei's check of every app from outside AppGallery, not a finding
about StarkLLM. Continue anyway and confirm with the Huawei ID on the device. HarmonyOS also makes a refused camera
permission permanent at once: the app then shows a dialog with a button to its settings page instead of asking again.

## Release on Google Play

Google Play signs the app for the phones (Play App Signing). The owner signs only the upload: an upload key that is
created and kept on the owner's PC and never given to CI, GitHub or anyone else. StarkLLM's repository contains no
release key and no password.

Once (on the owner's PC):

1. Create the upload key with the JDK's `keytool` and keep the file and its password safe (a backup on a stick in a
   drawer, not in the cloud):
   `keytool -genkeypair -v -keystore C:\Keys\starkllm-upload.jks -alias upload -keyalg RSA -keysize 4096 -validity 10000`
2. In the Play Console: create the app `com.starkllm.app`, choose Play App Signing ("Let Google manage and protect your
   app signing key"), and register the upload key's certificate when Play asks for it
   (`keytool -export -rfc -keystore C:\Keys\starkllm-upload.jks -alias upload -file upload_certificate.pem`).

Each release:

1. Raise `versionCode` (and `versionName`) in `mobile/android/app/build.gradle.kts` in a pull request; after it is
   merged, CI builds the bundle on `main`.
2. Sign the bundle on the owner's PC, one of two ways:
   - The bundle from CI: download the artifact `starkllm-android-release-aab` of the run on `main`, then
     `powershell -ExecutionPolicy Bypass -File mobile\android\play\sign-bundle.ps1 -Bundle .\app-release.aab -Keystore C:\Keys\starkllm-upload.jks`
     (jarsigner asks for the password; it writes `app-release-signed.aab` and checks it).
   - Or build it on the PC: set `STARKLLM_UPLOAD_STORE` (path of the keystore), `STARKLLM_UPLOAD_STORE_PASSWORD` and, if
     they differ from the defaults, `STARKLLM_UPLOAD_KEY_ALIAS` (default `upload`) and `STARKLLM_UPLOAD_KEY_PASSWORD`
     for the PowerShell session (`$env:STARKLLM_UPLOAD_STORE = "C:\Keys\starkllm-upload.jks"`, the password with
     `Read-Host`), then `cd mobile\android; .\gradlew bundleRelease`. Without these settings the bundle stays unsigned.
3. Play Console: Testing > Internal testing > Create release, upload the signed AAB, release notes in the six
   languages, roll out. Store texts and images are in `mobile/android/play/`.
4. For a personal developer account: a closed test with at least 12 testers for 14 days before production; then
   promote the tested release to production.

## APK for a GitHub release (prepared; publishing needs the owner's OK)

For phones and tablets without Google Play, a released version is also offered as an APK on GitHub Releases. It is the
"signed, universal APK" that Google Play makes from the released bundle, so it has the same app identity as the app from
Google Play: Android updates one with the other, and no key of our own is used for it.

1. Release the bundle on Google Play (see above). In Play Console: Test and release > App bundle explorer > the version >
   Downloads > Signed, universal APK. Note the app signing key's certificate fingerprint from Test and release >
   App integrity > App signing ("SHA-256 certificate fingerprint").
2. On the owner's PC (needs the Android SDK build-tools, a JDK and `ANDROID_HOME`):
   `powershell -ExecutionPolicy Bypass -File mobile\android\play\prepare-github-apk.ps1 -Apk .\universal.apk -CertSha256 <fingerprint> -ExpectedVersion 0.4.0`
   It checks that the APK is `com.starkllm.app`, no debug build, the expected version, and signed only with the app
   signing key's certificate. It writes `starkllm-android-<version>.apk`, `SHA256SUMS.txt` and `release-notes.md` to
   `github-release\`. It publishes nothing.
3. The owner looks at the APK, its SHA-256 and the notes; the GitHub release is published only with the owner's OK.

Data safety form: no data collected, none shared (the app talks only to the user's own PC and, when the user allows it,
directly or through the end-to-end encrypted relay; addresses for the direct way are exchanged inside that encryption and
never stored; for the UDP way the app sends one STUN request to Cloudflare's public STUN server for its own public
address, so Cloudflare sees the phone's public IP address for that request; Cloudflare, Inc. already processes the
relay's traffic).
