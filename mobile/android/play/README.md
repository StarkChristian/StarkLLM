# Google Play store listing

The texts and images of the Google Play page of StarkLLM for Android, one folder per language
(`en` is the default language of the listing). There are fifteen languages: `en`, `de`, `es`, `fr`, `it`, `tr` (texts and
pictures) and `pt`, `pt-PT`, `ru`, `ar`, `fa`, `ja`, `zh`, `hi`, `id` (texts only, see below). The steps for the closed test before production
are in [CLOSED-TEST.md](CLOSED-TEST.md).

| File | Play Console field | Limit |
| --- | --- | --- |
| `title.txt` | App name | 30 characters |
| `short-description.txt` | Short description | 80 characters |
| `full-description.txt` | Full description | 4000 characters |
| `feature-graphic.jpg` | Feature graphic | 1024 × 500 |
| `phone-*.jpg` | Phone screenshots, in this order | 9:16, 1080 × 1920 |
| `../icon-512.png` | App icon (same for all languages) | 512 × 512 |
| `whats-new.txt` | Release notes ("What's new") of the next release | 500 characters |

**Release notes.** `whats-new.txt` is the text of the next release, in every app language, and is replaced with each
release; it now describes version 0.5.0 (versionCode 5). In the Console the
languages are `en-US`, `de-DE`, `es-ES`, `fr-FR`, `it-IT`, `tr-TR`, `pt-BR` (`pt`), `pt-PT`, `ru-RU`, `ar`, `fa`,
`ja-JP`, `zh-CN`, `hi-IN` and `id`. The file says which version of StarkLLM on the computer a new feature needs.

The website's page about the phone (`src/i18n/langs/*/phone.ts` in the website repository) is shorter and has its own
words, in ten languages. The two must not contradict each other: when the app changes, check both. What the app keeps on
the phone is listed in `docs/android-companion.md`, "Stored on the phone".

The screenshots are the phone pictures of the six-language tour (`www.starkllm.com/tour`, invented letters of an
invented person), with a caption on top; `make-images.js` renders them with Playwright and the website's font.
The icon is the app's launcher icon: the gold mark on the app navy `#0A0D14`, made with the iOS and launcher icons
by `scripts/gold_mobile_icons.sh` from `frontend/public/logo-gold.svg` (the source of the Windows and Mac icons).

**Pictures of the nine newer languages.** `pt`, `pt-PT`, `ru`, `ar`, `fa`, `ja`, `zh`, `hi` and `id` have texts only, no
pictures of their own yet.
Until `make-images.js` can render them (it knows the six older languages), Google Play shows the default (`en`)
pictures on those pages: do not upload pictures for them in the Play Console. The texts are translated from `en` and have
not been read by native speakers yet. `pt-PT` is European Portuguese (`ecrã`, `ficheiro`, `telemóvel`); `pt` stays
Brazilian. Menu names of StarkLLM on the computer are quoted as the computer shows them (the computer has Brazilian
Portuguese only, so `pt-PT` says `Configurações > Celular`, as the app does). Every text file stays within its limit (the table above, counted in characters);
Arabic and Persian script is allowed in `ar/` and `fa/` only (`scripts/check-languages.py`).
