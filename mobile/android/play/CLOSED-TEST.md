# Google Play closed test: the owner's checklist

For the Google Play developer account of a person (a "personal" account), Google asks for a **closed test with at least 12
testers who stay opted in for 14 days in a row** before the app may go to production. This is the list of what to do, in
order. The build and signing steps are the same as in `docs/android-companion.md` ("Release on Google Play"); the texts
and pictures of the store page are in this folder (see [README.md](README.md)).

Things that could not be confirmed from the code or the repository are marked **owner to confirm**. Play Console screens
change from time to time: if a name below does not match what you see, go by the meaning.

**Still open (owner):** only the reviewer video (App access).
Decided on 24 Dec 2026: the IP address seen by the STUN server is declared (Data safety); the testers are the owner's
own acquaintances (step 3); privacy policy `https://www.starkllm.com/privacy-policy` (step 7); feedback by email to
`info@starkllm.com` (step 5).

Do this only after StarkLLM 2.9.0 is published (the repository is at 2.9.2): nothing here changes the app.

## Version 0.5.0 (versionCode 5): ready, and what only the owner can do

Prepared in the repository (31 Dec 2026), nothing uploaded:

- Store texts (`title`, `short-description`, `full-description`) in fifteen folders: `en de es fr it tr pt pt-PT ru ar fa
  ja zh hi id`, all within the limits; they name the app's fourteen languages.
- Release notes for 0.5.0 (`<lang>/whats-new.txt`, at most 500 characters) in the same fifteen folders. They describe
  two changes that were still pull requests on 31 Dec: the notice within about 15 seconds when the computer goes away,
  comes back or removed the phone, and the attached document above the message box. If either is not in the bundle you
  upload, take its line out in every language first.
- Data safety answers, checked against the 0.5.0 code: [DATA-SAFETY.md](DATA-SAFETY.md).
- Screenshot plan: [SCREENSHOTS.md](SCREENSHOTS.md) (the pictures in the folders are older than the app; see there).
- Tester mail: [TESTERS.md](TESTERS.md).

Only the owner (account, keys, Console):

1. Merge the pull request that sets `versionCode = 5` and `versionName = "0.5.0"` (on `main` today: 4 and 0.4.0) and
   the pull requests the release notes describe.
2. Sign the bundle with the upload key on his own computer (step 1). Nobody else holds or sees the key.
3. Everything in the Play Console: Play App Signing, the closed-testing track, upload, release notes, testers, store
   listing and pictures, App content and Data safety, sending for review, and later "Apply for production".
4. The privacy policy page: put the paragraph of `PRIVACY-PARAGRAPH-phone.md` live before the Data safety form is sent.
5. The reviewer video (App access), and choosing and writing to the testers.

## 0. Before you start

- [ ] The Play Console account is verified and the app `com.starkllm.app` exists (name, default language English).
- [ ] **The store texts match the app** (checked against the code on the day of the change): home and away from home
      (direct or through the relay, only when switched on per phone, StarkLLM 2.6.0 or later on the computer), 25 themes
      (`ui/Themes.kt`), fourteen languages (`res/xml/locales_config.xml`), "no cloud storage". Checked for 0.5.0 on
      31 Dec 2026. Read them once more against the app version you upload, and change them in all fifteen folders if
      the app changed since.
- [ ] Testers need a **computer with StarkLLM**: Windows with 2.4.0 or later, or a Mac with Apple silicon with 2.9.0 or
      later. They must be on the same home network as the phone when they pair (pairing is never possible through the
      relay). Choose testers who can do this, or give them the installer
      from `www.starkllm.com`. This is the hardest part of reaching 12.

## 1. Build and upload the bundle

- [ ] Raise `versionCode` (and `versionName`) in `mobile/android/app/build.gradle.kts` in a pull request; merge it.
      For this release: `versionCode = 5`, `versionName = "0.5.0"`. Play refuses a bundle whose `versionCode` it has
      already seen.
- [ ] Download the artifact **`starkllm-android-release-aab`** of the `android` workflow run on `main`
      (it holds the **unsigned** `.aab`; CI never signs).
- [ ] Sign it on your PC, with the upload key that never leaves your PC (the script asks for the key password; it stores
      nothing):
      `powershell -ExecutionPolicy Bypass -File mobile\android\play\sign-bundle.ps1 -Bundle .\app-release.aab -Keystore C:\Keys\starkllm-upload.jks`
      It writes `app-release-signed.aab` and checks the signature. (The other way, building on your PC with the
      `STARKLLM_UPLOAD_*` settings, is in `docs/android-companion.md`.)
- [ ] Play Console, once: **Release > Setup > App signing**: use **Play App Signing** (Google keeps the app signing key;
      the key above is only the upload key). Register the upload key's certificate if Play asks.

## 2. Create the closed-testing track

- [ ] **Test and release > Testing > Closed testing > Create track** (a name such as "Testers"). Create the release,
      upload `app-release-signed.aab`, paste the release notes from `<lang>/whats-new.txt` (one per language, at least
      `en`; the Console's language codes are in [README.md](README.md)).
- [ ] **Countries/regions**: choose where testers live. **Testers**: see step 3. **Feedback**: step 5.
- [ ] Send the release for review. The first review of a new app can take several days: do this early.

## 3. Testers (at least 12, aim for 15 to 20)

Owner decision (24 Dec 2026): the testers are the owner's own acquaintances. No tester service, no paid testers.

- [ ] Make the list. Two ways, pick one:
      - **Google Group** (best: you add people later without changing the release). Create a group, set it so that
        members need no approval for you to add them, add its address under **Testers**.
      - **Email list** in the Console (**Testers > Email lists > Create email list**): type the addresses or upload a
        CSV file, one address per row. Each address must be a Google account (Gmail or another address that is a
        Google account). Limits: up to 2,000 addresses per list, 50 lists per track, 200 lists per developer account.
        A list can be reused for other apps, but each tester opts in again for each app. Lists can only be managed in
        the Console, not through the Play Developer API (the API takes Google Groups only).
- [ ] **Play sends no invitation email.** Adding an address only allows that account to join. The owner writes to each
      acquaintance himself (one personal mail with the opt-in link and the Google account address he put on the list).
- [ ] Every tester needs a **Google account** and an **Android 10 or later** phone (the app's minimum).
- [ ] Copy the **opt-in link** (web link of the track, **Testers > How testers join**) and send it to everyone. Each
      tester must open it with the Google account on the list, press **Become a tester**, then install from the Play
      Store link on the next page (or search "StarkLLM" while logged in as that account).
- [ ] Count: **Statistics** or the testers tab shows how many are opted in. You need 12 opted in **at the same time**.

## 4. The 14-day clock

- [ ] The 14 days count from the moment at least 12 testers are opted in, and they must **stay opted in** (no one may
      press "Leave the program"). If the count falls below 12 you may have to start the days again: **owner to confirm**
      the exact rule in the Console's "Apply for production" box (it shows the progress).
- [ ] Keep a margin of 3 to 8 more testers than 12. Note the start date in your calendar; write to testers on day 1, 7 and
      13 ("please stay in the test and keep the app installed").
- [ ] Ask testers to open the app a few times during the 14 days (Google also looks at activity), and to answer the
      feedback channel (step 5).
- [ ] After 14 days: Console > **Dashboard** > **Apply for production** and answer Google's questions (how you ran the
      test, what you changed after feedback, how you found testers). Review takes a few days. Write the answers from the
      tester feedback, truthfully.

## 5. Feedback channel

- [ ] In the track: **Feedback URL or email** (the Console asks): **`info@starkllm.com`** (owner decision, 24 Dec 2026;
      the address the app and the website already name).
- [ ] Tell testers: Play's own **Feedback** button on the store page also reaches you privately (Console > **Quality >
      Ratings and reviews** / Android vitals show crashes without any tester doing anything).
- [ ] Fix real problems in a new `versionCode` and add the new bundle to the **same** track (testers stay opted in).

## 6. What each tester tries (about 10 minutes a day)

Send this list to testers. Day numbers are suggestions; the point is to use the app on different days.

1. **Day 1, pairing.** On the PC: StarkLLM > Settings > Phone > turn on > "Show QR code". On the phone: tap to open the
   camera and scan it (if it cannot read the code within 10 seconds, the app gives a tip; if the PC did not accept the
   phone in time, use "Scan again"). The phone and PC must be on the same home network. The PC then asks whether the phone may connect: click "Allow" (if the phone
   shows a six-digit code, check that the PC shows the same one). Check the top bar says "Connected".
   A new phone may only ask questions at first. Before step 3, on the PC: Settings > Phone > your phone > "This phone
   may:" > "Ask and send documents". Without it, sending a letter or marking a deadline as done is refused.
2. **Ask a question** about a document; watch the answer arrive and open "Sources of this answer".
3. **Send a letter**: take a photo of a letter (or share a PDF from another app); ask about it.
4. **Deadlines page**: open it, mark one as done, "Add to calendar".
5. **Reminders**: Settings > turn on reminders, allow notifications, check one arrives while the phone is at home.
6. **Widget**: add the "StarkLLM deadlines" widget to the home screen; check it shows the next three. Add the
   "Ask StarkLLM" tile to Quick Settings.
7. **Dictation**: hold the microphone button, speak, check the text.
8. **Languages**: Android Settings > Apps > StarkLLM > Language: try German, Arabic (right to left), Persian, Japanese,
   Chinese, Portuguese. Look for cut-off or overlapping text and say which screen.
9. **Largest font**: Android Settings > Display > Font size and Display size to the largest; look at home, chat,
   deadlines, settings.
10. **App lock**: turn it on, close the app, open it with the fingerprint.
11. **Several PCs / unpair**: (if you have two PCs) pair a second one; in Settings remove one.
12. **Computer away**: with the app open, quit StarkLLM on the PC or turn the PC off, then start it again: the app
    should say so within about 15 seconds each time.
13. **A document in a chat**: attach a photo or file in a chat; it shows above the message box until the answer comes,
    and the answer is about it (needs StarkLLM 2.10 on the PC).
14. Every day: note anything strange, a crash, a slow answer or text you did not understand.

## 7. Store listing (Grow users > Store presence > Main store listing, and Custom/translated listings)

- [ ] Default language **English**: `en/title.txt`, `short-description.txt`, `full-description.txt`.
- [ ] **Manage translations > Add**: for each of `de es fr it tr pt pt-PT ru ar fa ja zh hi id` paste the three texts
      from the folder of that language (Play's language names: German, Spanish, French, Italian, Turkish, Portuguese
      (Brazil) for `pt`, Portuguese (Portugal) for `pt-PT`, Russian, Arabic, Persian, Japanese, Chinese (Simplified),
      Hindi, Indonesian). Limits: 30 / 80 / 4000 characters, checked on 31 Dec 2026.
- [ ] The texts of the nine newer languages (`pt pt-PT ru ar fa ja zh hi id`) have **not been read by native speakers**:
      have one person per language read them before the production release (not needed to start the closed test).
- [ ] Pictures: see "Pictures" at the end.
- [ ] **Contact details**: email `info@starkllm.com`, website `www.starkllm.com`, and the **privacy policy URL**
      `https://www.starkllm.com/privacy-policy` (owner decision, 24 Dec 2026; the English page, the site's default
      language; it names the German page `https://www.starkllm.com/datenschutz` as the binding one). Both pages exist
      (checked 24 Dec 2026). **Before submitting:** the pages describe the direct connection and the IP addresses
      that phone and PC see, but do not yet say that Cloudflare's STUN server sees the phone's IP address (see the
      sentence under Data safety). Add it to both pages, so the policy matches the form.

## 8. App content (Policy > App content)

- [ ] **Privacy policy**: the URL from step 7.
- [ ] **Ads**: **No, the app contains no ads** (none in the code; `docs/android-companion.md`: no ads, no in-app purchases).
- [ ] **App access**: see "Instructions for the reviewers" below.
- [ ] **Content rating questionnaire** (category: utility/productivity, not a game): answer **No** to violence, sexual
      content, bad language, drugs, gambling and user-generated content shared between users. The app has no chat between
      people and no sharing with others: it talks to the user's own PC. It uses an AI model on the user's PC; answer
      Google's current question about AI-generated content truthfully (**owner to confirm** the wording in the form). The
      result should be a low rating (for example 3+/Everyone); take whatever the form returns.
- [ ] **Target audience and content**: age groups **18 and over** (not designed for children); answer that the app does
      not appeal to children. This avoids the Families policy.
- [ ] **News app**: No. **Government app**: No. **Financial features**: none (the app reads dates and amounts of letters
      but moves no money). **Health**: none. **COVID-19**: no.
- [ ] **Foreground service permissions** (the Console asks for each type in the manifest): the app uses one short
      foreground service (`foregroundServiceType="shortService"`, `AnswerService`) so an answer that is arriving is not cut
      off when the user leaves the app. **Owner to confirm** whether the form still asks for a video or explanation for this
      type.
- [ ] **Data safety**: step 9.
- [ ] **Advertising ID**: the app does not use it (no ad or analytics library; no Google Play services).

### Instructions for the reviewers (App access)

The app **has no demo or sample mode** that a reviewer can open without a PC. The demo data in the code
(`ScreensTestActivity`, `Letters.kt` "demo data") exists in the debug build for automatic screen tests only and is not in
the release bundle. Without a paired PC the app shows the "Connect to your PC" screen and nothing else. So the owner must
provide one of these (**owner to decide**), and write it into **App access > Add instructions** (no password is needed by
the app itself; there is no login):

1. **A video** (public or unlisted link) of the full flow: PC window with "Show QR code", scanning, "Allow" on the PC,
   setting "This phone may:" to "Ask and send documents", a question and its answer, sending a letter, the deadlines
   page, the widget. Say clearly: "The app is a companion for StarkLLM on a Windows PC and needs a
   paired PC; here is a video of it working."
2. And/or **a PC left running** that a reviewer can use: not possible through the relay, because pairing works only on the
   same home network. So a remote test PC is not an option; the video is.
3. Text for the form, for example: "The app is the phone companion of a desktop program (StarkLLM, Windows). All features
   need a PC paired by scanning a QR code on the same Wi-Fi and allowed on the PC; a new phone may only ask until the PC
   lets it send documents. There is no account or login. Video: <link>. Download of the
   desktop program: www.starkllm.com."

If Google asks for more, the honest answer is that review needs a Windows PC with StarkLLM on the same network as the
phone; offer to be contacted.

## 9. Data safety form (App content > Data safety)

The answers to enter are in [DATA-SAFETY.md](DATA-SAFETY.md) (owner decision of 26 Dec 2026, "A": the IP address is
declared as **collected and shared**, processed ephemerally, optional, for app functionality; nothing else). That file
replaces the draft that stood here before (24 Dec 2026, which said "not shared"); it was checked against the code for
0.5.0 on 31 Dec 2026. Submit the form only after the privacy policy says the same (`PRIVACY-PARAGRAPH-phone.md`).

**Permissions in the manifest, and why** (these are the ones the Console and the testers will see; each is also in
`docs/android-companion.md`):

| Permission | Why the app needs it |
| --- | --- |
| `INTERNET` | Talks to the user's own PC (home network), and, when allowed, directly or through the relay; for the direct way over UDP, one address request to Cloudflare's STUN server (DATA-SAFETY.md). No other server. |
| `ACCESS_NETWORK_STATE` | Notices a change between Wi-Fi and mobile data and finds the way to the PC again. |
| `CAMERA` | Scans the pairing QR code and takes photos of letters, only after a tap; photos are deleted after sending. The camera feature is optional (`uses-feature ... required="false"`). |
| `RECORD_AUDIO` | Dictation, only while the microphone button is held; the recording goes to the PC and is deleted on the phone. Optional feature (`required="false"`). |
| `POST_NOTIFICATIONS` | Deadline reminders (off by default) and the notice while an answer arrives. |
| `USE_BIOMETRIC` | App lock and confirming actions on the PC with the fingerprint. |
| `FOREGROUND_SERVICE` | A short foreground service while an answer comes in (`AnswerService`, type `shortService`). |

No location, contacts, SMS, storage-wide, phone-state or advertising-ID permission is requested. Files are read only
through the system picker or the "Share" menu.

## Pictures (what each language needs)

Google Play needs, per language page (only the default is required; other languages fall back to it):
**phone screenshots** (at least 2, up to 8; 9:16, here 1080 × 1920, JPG/PNG), a **feature graphic** (1024 × 500) and one
**app icon** (512 × 512, the same for all).

| Language | Phone pictures (5: chat, deadlines, home, add, PC) | Feature graphic | Status |
| --- | --- | --- | --- |
| en (default) | `en/phone-1-chat.jpg` … `phone-5-pc.jpg` | `en/feature-graphic.jpg` | exists, but older than the app: redo first (SCREENSHOTS.md) |
| de, es, fr, it, tr | own pictures in each folder | own graphic in each folder | exists, but older than the app (21 Nov 2026, captions say "PC"): see the 0.5.0 plan in [SCREENSHOTS.md](SCREENSHOTS.md) |
| pt, pt-PT, ru, ar, fa, ja, zh, hi, id | **missing** | **missing** | Play shows the `en` pictures until `make-images.js` can render these languages; upload nothing for them now |
| all | | | Icon: `icon-512.png` exists (512 × 512) |

Not yet made, and optional: tablet screenshots (7" and 10") and a promo video. Play may ask for tablet pictures only if
the app is offered as a tablet app (the app does have tablet layouts, `values-sw600dp`): **owner to confirm** whether to add
them. Right-to-left pages (ar, fa) will show the English pictures with left-to-right captions until their own are made.
