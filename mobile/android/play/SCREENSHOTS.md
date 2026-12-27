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
