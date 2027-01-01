# App Store texts (drafts)

Listing texts for the StarkLLM iPhone/iPad app, one folder per App Store locale, in the layout that fastlane `deliver` reads:

    store/<locale>/name.txt              App name
    store/<locale>/subtitle.txt          Subtitle
    store/<locale>/promotional_text.txt  Promotional text (can be changed without a new build)
    store/<locale>/description.txt       Description (plain text, no markdown)
    store/<locale>/keywords.txt          Search keywords
    store/<locale>/release_notes.txt     What's New: the next version, replaced with each release

Locales: en-US, de-DE, es-ES, fr-FR, it, tr, ar-SA, zh-Hans, ja.

Persian is not an App Store Connect language. The Persian texts (same six files) are in `../store-extra/fa/`, for the website only.

These are drafts. Nothing is uploaded to App Store Connect without the owner's yes.

## Limits (Apple)

| Field            | Limit |
|------------------|-------|
| name             | 30 characters |
| subtitle         | 30 characters |
| promotional text | 170 characters |
| description      | 4000 characters |
| release notes    | 4000 characters |
| keywords         | 100 characters in total, comma-separated, no space after a comma, no words from the name |

Check them with:

    python3 -I mobile/ios/store-tools/check.py

It checks every locale folder in `store/` and `store-extra/`. The Persian spelling of the word for computer is checked by `scripts/check-languages.py`, as everywhere in the repository.

## Style

Plain, calm, short sentences; no hype words, no emoji, no prices, no ratings, no speed numbers. The name is "StarkLLM" everywhere. Forms of address: German "Sie", French "vous", Spanish "usted", Turkish "siz", Chinese 您; Italian uses "tu", as Italian apps usually do.

## Facts each claim rests on

- The AI runs on the user's own PC (StarkLLM desktop app with local models). The phone app is a companion, needs a PC with StarkLLM, and does no AI on the device.
- Questions about letters and documents on the PC; answers show which document they come from.
- Camera: a photographed letter goes to the PC, which reads it.
- Share sheet: files from other apps go to the PC.
- Deadlines from letters: a list, a home screen widget, optional reminders.
- Signs of scam letters are pointed out ("check before paying").
- Dictation: the user speaks a question, the PC writes it down.
- Pairing with a QR code shown on the PC. At home over the home network; away from home directly where the networks allow it (docs/phone-away-ios.md), otherwise through StarkLLM's relay; always inside an encrypted connection pinned to the PC's own certificate, so the relay cannot read it.
- Documents stay on the PC. No account with us, no tracking, no ads, no analytics.
- App lock with Face ID.
- Ten app languages: English, German, Spanish, French, Italian, Turkish, Arabic, Persian, Chinese (Simplified), Japanese.
- A demo with sample letters works without a PC ("Try the demo"): it is in Release builds since #490 (merged 11 Dec 2026). The button names in the descriptions are the app's own labels (`demo_try` in Localizable.xcstrings).

## Release notes

`release_notes.txt` is written for the version that goes with StarkLLM 2.10 on the computer. It names only what is merged in
the iPhone app; what needs an iPhone feature that is still missing, or a language that is not shipped (Portuguese, Russian,
Hindi, Indonesian), stays out. The first version in the App Store has no "What's New" field: until then the text serves as
"What to Test" in TestFlight. The full list with its pull requests is in `RELEASE-2.10.md` beside this file.

## Open points before upload

- Keywords: the check counts characters. If App Store Connect rejects a Chinese, Japanese or Arabic keyword line as too long, shorten it there.
- `check.py` and this README are in `store-tools/`, so `store/` holds only the locale folders that `deliver` reads.
