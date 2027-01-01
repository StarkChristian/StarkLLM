# Store screenshots: plan (not made yet, nothing uploaded)

## What Play needs

| Listing slot | Size used here | Notes |
| --- | --- | --- |
| Phone screenshots | 1080 × 1920 (9:16) | 2 to 8; Play refuses a side longer than twice the other, so a full Z Flip screen (1080 × 2640, 22:9) must be cut to 9:16 |
| 7-inch and 10-inch tablet screenshots | 1920 × 1200 (16:10, landscape) and 1200 × 1920 | optional for a closed test; needed to show the two-pane tablet layout on the store page |
| Feature graphic | 1024 × 500 | exists for six languages (`<lang>/feature-graphic.jpg`) |

Today `en de es fr it tr` have five phone pictures from the website tour (`make-images.js`). Their captions say "PC": the
new captions say "computer", as the app does. `pt ru ar fa ja zh` have none, so Play shows the English pictures there.

## Two ways, one for the store and one to check

**A. Rendered from the app's own screens, with made-up data (for the store).** `SiteShotsTest`
(`app/src/test/.../screens/SiteShotsTest.kt`) already draws the real chat and home screens with localized, invented
letters (every person, company, computer and document is fictional) for the website in ten languages. A new
`PlayShotsTest` does the same for the store, in all twelve languages, and CI saves the pictures as an artifact:

1. `phone-1-chat`: a question about an invented electricity bill, the answer with its sources.
2. `phone-2-deadlines`: overdue, today, this week, later.
3. `phone-3-home`: next deadlines and new documents.
4. `phone-4-add`: the add sheet (photo of a letter, pictures, files).
5. `phone-5-computer`: the computer screen with the connection state (`name · ready`) and the model, no address shown.
6. `tablet-1-two-pane` (landscape 1920 × 1200): list beside the chat.

Each at 1080 × 1920 (tablet 1920 × 1200), default theme, Robolectric, no network and no device. A caption on top in
each language comes from `make-images.js` (fonts with Arabic, Persian, Chinese and Japanese glyphs added; Line D checks the
captions). Arabic and Persian pictures are right to left.

**B. The debug app on the Z Flip and the tablet (to check that A looks like the real app).** Only
`com.starkllm.app.debug`, only after booking the device (`.devices/<serial>.txt`), and only with a test computer holding
made-up documents. Not with the owner's own computer or data, and no pairing with a real computer without the owner's
OK: **owner to decide** which test computer (for example a StarkLLM on a spare account with the tour's invented letters).
These pictures are compared with A side by side and are not uploaded. No phone status bar with notifications, no names,
no addresses, no QR code, no pairing code on any picture.

**Decided 26 Dec 2026 (owner, "A"):** the test computer for B is the Topol sandbox with made-up letters, held until the owner types his yes in Topol's chat (job: `JOB-line-e-play-screenshots-topol.md` in the shared notes). The CI pictures (A, `PlayShotsTest`) stay the fallback.

## Order of work

1. `PlayShotsTest` + caption texts (12 languages, Line D review), on a branch; CI makes the pictures.
2. Check A against B on both devices once the test computer exists.
3. The owner looks at all pictures; only then they go into `<lang>/` and, with his OK, into the Play Console.

## Plan for 0.5.0 (checked 2026-12-31)

**The pictures in the folders do not match 0.5.0.** `en de es fr it tr/phone-*.jpg` and the feature graphics were made
on 21 Nov 2026 from the website tour (`make-images.js`), before the new chat page, Today page and drawer (#708, 20 Dec),
before the app said "computer" instead of "PC" (#1043, 26 Dec), and before the add sheet and computer screen looked as
they do now. Their captions also say "PC", and the chat caption speaks of the home network only, while the app also
works away from home. `pt pt-PT ru ar fa ja zh hi id` have no pictures (Play shows the `en` ones).

**What exists now:** step 1 of "Order of work" is done in code: `PlayShotsTest`
(`app/src/test/java/com/starkllm/app/screens/PlayShotsTest.kt`) draws chat, deadlines, home, the add sheet, the computer
screen (no address, StarkLLM version and model from the repository, never "PC") and the two-pane tablet picture, in
12 languages (`SiteDemo.sites` and `storeOnly`: en de es fr it tr zh ja ar fa pt ru), and fails on cut-off text. The
`android` workflow keeps them in its reports artifact (`outputs/screens/play-<language>-*.png`).

**What 0.5.0 changes on these screens:** little. The new pairing camera, "Scan again" and the notice when the computer
goes away are not on any store picture. A document attached in a chat now shows above the message box until it is
answered; the demo chat has none attached, so `phone-1-chat` is still right. Nothing to change in `PlayShotsTest` for
0.5.0.

**To redo, and when:**

1. Before the store listing goes into the Console for the closed test (Play wants at least two phone pictures on the
   default page even for a test; **owner to confirm** in the Console): take `play-en-*` from the reports artifact of the `android` run on `main` that has
   0.5.0, and give them new captions. `make-images.js` still reads the website tour and has "PC" in its captions: it
   needs a change to take the `PlayShotsTest` pictures and new caption texts with "computer" (all languages, read by
   Line D). Until then, the closed test can start with the English pictures only.
2. Before production: the same for the other eleven languages of `PlayShotsTest`; `hi`, `id` and `pt-PT` need entries
   in `SiteDemo.storeOnly` first (made-up letters in those languages), or they keep showing the English pictures.
3. Compare with the debug app on the devices (way B) once the test computer exists; only then replace the files in
   `<lang>/`, after the owner has looked at all pictures.
