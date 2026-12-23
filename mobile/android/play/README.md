# Google Play store listing

The texts and images of the Google Play page of StarkLLM for Android, one folder per language
(`en` is the default language of the listing).

| File | Play Console field | Limit |
| --- | --- | --- |
| `title.txt` | App name | 30 characters |
| `short-description.txt` | Short description | 80 characters |
| `full-description.txt` | Full description | 4000 characters |
| `feature-graphic.jpg` | Feature graphic | 1024 × 500 |
| `phone-*.jpg` | Phone screenshots, in this order | 9:16, 1080 × 1920 |
| `../icon-512.png` | App icon (same for all languages) | 512 × 512 |

The website's page about the phone (`src/i18n/langs/*/phone.ts` in the website repository) is shorter and has its own
words, in ten languages. The two must not contradict each other: when the app changes, check both. What the app keeps on
the phone is listed in `docs/android-companion.md`, "Stored on the phone".

The screenshots are the phone pictures of the six-language tour (`www.starkllm.com/tour`, invented letters of an
invented person), with a caption on top; `make-images.js` renders them with Playwright and the website's font.
The icon is the app's launcher icon: the gold mark on the app navy `#0A0D14`, made with the iOS and launcher icons
by `scripts/gold_mobile_icons.sh` from `frontend/public/logo-gold.svg` (the source of the Windows and Mac icons).
