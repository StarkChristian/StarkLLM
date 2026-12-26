# Adding a language

StarkLLM is not tied to one country. English is the source language and the fallback everywhere; German and French are
the other interface languages. A language has up to six separate parts, and each one can be added alone. Nothing needs to
be wired together by hand.

| Part | What it does | What to add |
|---|---|---|
| 1. Interface | texts of the app, dates and numbers in the language | one file `frontend/src/i18n/<code>.json` |
| 2. Letters | dates, amounts, reference numbers, deadlines, kinds of letters, signs of a scam | fragments in `backend/app/services/locale_rules.py`, plus a fixture letter and a test |
| 3. Photos and scans (OCR) | the Tesseract language | nothing in the code; the user downloads it in Settings (see below) |
| 4. Speech | voice for reading answers aloud; speech recognition | a voice package ([reading-aloud.md](reading-aloud.md)); recognition already knows about 100 languages |
| 5. Studio | headings of generated documents in the language | optional: a block in `HEADINGS` in `backend/app/api/studio.py` |
| 6. Desktop app | dialogs, tray menu, start screen and start-up problems of the Windows app | one file `desktop/locales/<code>.json` and the code in `LANGUAGES` in `desktop/i18n.js` |

The owner decides which interface languages are offered (docs/RULES.md, R2): today English, German, Spanish, French, Italian, Portuguese, Russian, Hindi, Indonesian, Turkish,
Arabic, Persian, Simplified Chinese and Japanese (Android: `values-ar`, `values-fa`, `values-zh-rCN`, `values-ja`).

**Arabic, Persian, Chinese and Japanese** (option 14): the interface, the desktop dialogs and the Android app are
translated; Arabic and Persian are laid out from right to left (`dir="rtl"`, CSS logical properties such as
`margin-inline-start`, mirrored arrows; code, paths, IBANs and amounts stay left to right). Fonts are the system fonts
of Windows (Segoe UI for Arabic and Persian, Microsoft YaHei, Yu Gothic UI), so nothing is added to the installer.
**Calendars** (owner's decision, 29 Nov 2026): the Persian UI writes its dates in the Solar Hijri calendar
(`fa-u-ca-persian`, for example "8 Azar 1405" in Persian digits and letters) everywhere a date is shown: deadlines, the inbox, chat timestamps, the
dashboard, the tax preview. A deadline taken from a letter also shows the Gregorian date the letter writes, so it can be
found on the page: next to it in the inbox and in the deadline list, in the tooltip of the date tiles
(`gregorianDay` in `frontend/src/i18n/locales.js`, `gregorian()` in `utils/locale.js`). Arabic stays Gregorian
(`ar-u-ca-gregory`: bills and letters in Arab countries are Gregorian; `ar-SA` alone would be the Islamic calendar); a
calendar the system locale names is kept. `localeFor` picks the calendar, so every `toLocaleDateString(UI_LOCALE)`
follows it; Electron's Chromium has the ICU data of the Persian calendar (Node too, the tests use it). The chat block
of what to pay (`payments_overview.format_date`) gives a Persian answer the Solar Hijri date with the Gregorian one in
brackets ("23 Azar 1405 (2026/12/14)", the month in Persian). The backend converts with its own algorithm (`locale_rules.jalali_to_gregorian`,
the one of jalaali-js), the same days as ICU from 1990 to 2100 (40,177 days compared).
**One digit system per language** (§53, `formatCount` in `frontend/src/i18n/locales.js`): every number the app writes
itself (counts, pages, days, years, sizes, and every number passed to `t()`) uses the locale's digits, the same as the
dates: Persian digits (U+06F0 to U+06F9) in the Persian UI, also in the Persian texts that hold counts, Latin digits in the Arabic UI (`ar`,
as the dates since #196). Text from a document or typed by someone keeps its digits: file names, IDs, reference
numbers, code, and amounts quoted from a letter. Such left-to-right values sit in `<bdi>` (or `isolate()` of
`utils/bidi.js` inside a text) so the right-to-left layout does not reorder them, and the text of a document takes the
direction of its own paragraphs (`dir="auto"`, class `doc-text`). Letters in these four languages are read by the
rules of part 2 (data files in `backend/app/services/locale_data/`). Not done yet: the tax-pack export (its file names
are ASCII, so it stays English) and the question words in `source_quality.py`.

**Native-speaker review is wanted.** The Spanish, French, Italian, Portuguese, Russian, Hindi, Indonesian and Turkish interface texts were drafted by an AI
assistant and have not been read by native speakers. Wrong or stiff wording is a bug: please open a pull request that
changes the value in `frontend/src/i18n/<code>.json`. The same holds for the Studio headings and the texts of the
desktop dialogs (`desktop/i18n.js`). Parts 2 to 5 do not change the
interface; they make the app useful with letters and documents from other countries.

## 1. Interface language

The English text is the key: `t('Knowledge Base')` returns the translation when the interface language has one, and
the English text otherwise. So a missing translation shows English, never a key.

1. Copy `frontend/src/i18n/fr.json` (or `de.json`) to `frontend/src/i18n/<code>.json` (the code is the ISO 639-1 letter code: `fr`,
   `es`, `it`, `tr`, ...). The key stays English, the value is the translation. `{name}` placeholders must stay the same.
2. Run `cd frontend && npm run i18n:check`. It checks every file in `src/i18n` against every `t('...')` in the code:
   missing translations, texts that are not used any more, placeholders that differ. It also fails on English written
   into a component without `t()`, on a network feature without a name on the privacy page, and on a text of the
   connections catalog (`desktop/connections/catalog.json`) without the new language: add it there and to `LANGS` in
   `desktop/connections-core.js`.
3. Use one form of address in every text, the polite one: German "Sie", French "vous", Spanish "usted", Italian "Lei", Portuguese "você" (mostly without the pronoun), Russian «вы» (lowercase), Hindi "aap", Indonesian "Anda" (capital A),
   Turkish "siz", Persian "shoma", Chinese "nin", Japanese desu/masu; Arabic speaks to one person. Short button texts
   may be bare verbs (Italian "Aggiungi", Turkish "Kaydet"), in Persian verbal nouns. Only what the user says to the
   assistant (the example questions) is familiar. The check knows the words that give the familiar form away
   (`frontend/scripts/i18n-address.mjs`); add them for the new language. Look at where a short text stands before you
   translate it: "Change" is a noun in the list of dates, "Reminder" is a demand for payment in the kinds of letters.
   One word for one thing: "chat" and "letter" have a single word in each language (French "conversation" and "courrier",
   Spanish "conversación" and "carta", German "Chat" and "Brief"). Giving notice on a contract is not the word of the
   Cancel button, and the name is always written StarkLLM, in Latin letters.
4. That is all. The language appears in Settings > Look and language with its name in English and in itself (the
   browser knows the names), and it is chosen automatically when the system language is that language. Right-to-left
   languages (`ar`, `fa`, `he`, `ur`) set the page direction by themselves.

Dates, times and numbers follow the language and the region of the system (`frontend/src/i18n/locales.js`): an English
interface on a US system shows `12/15/2026`, on a British one `15/12/2026`, a German interface on an Austrian system
uses Austrian formats. Money is written by `Intl.NumberFormat` with the currency of the amount (`utils/locale.js`).

Tests: `cd frontend && npm test` (choice of language, formats, speech language) and `npm run i18n:check`.

## 2. Letters (rule-based reading)

Everything a letter shows (type, sender, date, reference numbers, amounts, bank accounts, deadlines, warnings) is found
by fixed rules in the document text and carries the page and line it was read from. No language model is involved,
so adding a language cannot make the app invent a value. (The second reader, `services/second_reader.py`, asks the local
model too and shows what it adds as "Please check"; the words it uses to leave out paid, cancelled or refunded amounts are
in that file, and for Arabic, Persian, Chinese and Japanese under `second_reader` in `locale_data/<code>.json`.)

All words are in `backend/app/services/locale_rules.py`, one fragment (a regular expression) per language code:

* `MONTH_NAMES[<code>]`: the twelve months. Names without accents are added by themselves (scans lose accents).
* `RULES[<name>][<code>]`: `deadline`, `payment`, `by_date` (the words in front of a date: "avant le", "hasta el"),
  `by_date_after` (for languages that put the word behind the date), `appointment`, `letter_date_label`,
  `document_date_ref` ("facture du"), `fee`, `old_amount`, `from_date`, `replaces`.
* `TYPES`: the words of each kind of letter (reminder, fine, invoice, contract, ...), per language.
* `REFERENCE_LABELS`: "Numéro de client", "Número de póliza", "Müşteri numarası", ...
* `SCAM`: authorities by country, words for vouchers and crypto, urgency, arrest threats, prizes and advance fees,
  secrecy, announcements of a new bank account, and text that gives instructions to an AI.
* `CURRENCY_WORDS`: what is written next to an amount and the ISO code it means.
* `LANGUAGE_NAMES`: the English name of the language, used in prompts ("Write your answer in French").

**Portuguese** has its fragments in `backend/app/services/locale_data/pt.json` too (`locale_rules.py` is at its size
limit, so a new language goes into a data file). A data file in Latin script writes its own word limits (`\\b`) into its
fragments, leaves out `script`, `org_name` and `address_line`, and leaves out words another language already has; its
test is `backend/tests/test_letters_pt.py` with the letters in `backend/tests/fixtures/letters_pt/`. The words of the
interface are decided once per language in `docs/glossary/<code>.md`.

**Hindi** letters are read by `backend/app/services/locale_hi.py` (Devanagari digits, rupees with lakh and crore, the
word behind the date: "15 जनवरी तक"). Devanagari is shared with Marathi and Nepali: the language check tells them
apart only by a few frequent words, so a short text in Devanagari counts as Hindi.

**Indonesian** letters are data like the Portuguese ones (`backend/app/services/locale_data/id.json`): tagihan listrik
PLN, tagihan air PDAM, BPJS, pajak and PBB, surat tilang, sewa; amounts in rupiah ("Rp 1.500.000", "Rp 250.000,-",
"1,5 juta"), a slash date beside "Rp" is day first. Indonesia has no IBAN, so the language names no home countries for
accounts. Malay is close to Indonesian and is not told apart. The test is `backend/tests/test_letters_id.py` with the
letters in `backend/tests/fixtures/letters_id/`.

**Languages in another script** (Arabic, Persian, Chinese, Japanese) keep the same rules as data in
`backend/app/services/locale_data/<code>.json`, because Arabic script may only stand in data and translation files
(`scripts/check-languages.py` allows `locale_data/ar.json`, `locale_data/fa.json` and the kit fixtures in
`backend/tests/fixtures/intl4/`; Python code writes Arabic letters as `\u` escapes). `locale_rules.py` merges each file
into the tables above when it is loaded: `months` (and `jalali_months` for the Solar Hijri months), `currency`,
`rules`, `types`, `reference_labels`, `scam` (`ai_to` and `ignore_instructions` also feed the AI-note check of
`untrusted.py`; `negated_after` for a "never" written behind what it denies, as in Japanese; `letters` and
`language_words` tell the language of a letter), `home_accounts` (the IBAN countries a letter in that language pays
to; none for Chinese and Japanese), `org_name` and `address_line` (the sender line), and `payments` (the question
words, "this month", "end of the year" and the word for fraud of the chat's payment overview). Details:

* Text is read with Latin digits (`normalize_digits`: Persian digits U+06F0 to U+06F9, Arabic-Indic U+0660 to U+0669,
  full-width ０-９, the Arabic thousands separator U+066C and decimal sign U+066B), one character for one, so every
  page and line stays where it was.
* In an Arabic or Persian fragment every letter also matches its variants (alef with or without hamza, Arabic and
  Persian yeh and kaf), and vowel signs, tatweel, zero-width non-joiners and spaces may stand between letters (PDFs and
  photos put them inside words); an alternative that starts with `~` is taken as written.
* Chinese and Japanese have no spaces and Arabic letters join prefixes to a word, so a word of these scripts needs no
  word boundary (`WB`, `bounded()`).
* Dates: `2026年12月14日`, the Japanese eras (`令和8年` = 2026, `ERAS`), "23 Azar 1405" and `1405/09/23` (a Solar
  Hijri year in a date in figures), Arabic month names of the Gulf (Disambir) and of the Levant (Kanun al-Awwal),
  Persian names of the Gregorian months (Desambr). A date with the same day in another calendar in brackets behind it
  is one date.
* PDFs: lines in Arabic script are put in reading order from the places of their characters (`untrusted.rtl_line`).

Tests for these four: `backend/tests/test_intl4_letters.py` runs the 28 letters of the scenario kit 2.6.1
(`tests/fixtures/intl4/`, the text the app reads from the kit's PDFs) against the kit's expected facts.

A date format that is not day-month-year or month-day-year, a number format that is not covered by
`dates_service.parse_number`, or a bank format that is not an IBAN (`document_checks.bank_accounts`) needs a change in
the code, not only in the words.

To prove a language works, add:

1. a fixture letter `backend/tests/fixtures/letters/<code>_<kind>.txt` (a realistic letter: letterhead, address,
   place and date, numbers, amounts, a deadline, an appointment, a bank account);
2. its expected facts in `EXPECTED` in `backend/tests/test_international_letters.py` (type, sender, date, references,
   amounts with number and currency, accounts, dates), and a line for the language in the parametrised tests there
   (deadline sentences, kinds of letters, reference labels);
3. a fake letter and a genuine letter of an authority in `backend/tests/test_international_scams.py`;
4. optionally a block in `backend/scenarios/letters.py` (the generated benchmark; `python3 -m scenarios.letters 300`
   from `backend/` prints recall, precision and amount accuracy).

Run the tests as for every change:

```
docker run --rm -v $PWD:/repo -w /repo/backend <backend image> sh -c "pip install -q pytest; python -m pytest -q tests --ignore=tests/run_rigorous_e2e.py"
```

A slash date such as `03/04/2026` is never guessed. When another date in the letter shows the order (`15/12/2026` is day
first, `12/15/2026` month first) it is read that way; otherwise the fact is marked `ambiguous`, carries both readings
and its text as written (`literal`), and the inbox asks the user to choose (stored in the `date_choices` table). An
ambiguous date is used for no reminder, no calendar entry and no "next date" until the user has chosen; the chat gets
both readings and is told not to pick one.

Contract notice periods ("at least 30 days before 31 March 2027") are counted back: the fact is a deadline on the last
day to give notice (1 March 2027) with `notice: {base, count, unit}`, labelled "Last day to give notice", and its sentence
with page and line. The words are `NOTICE_WORDS`, `PERIOD_BEFORE`, `PERIOD_UNITS` and `NUMBER_WORDS` in `locale_rules.py`. The
start of a contract (`CONTRACT_START`) is not a deadline.

Known limits: the currency symbol `$` means US dollars (`R$` is the Brazilian real); a
two-digit year is read as 20xx; the Turkish "replaces the letter of ..." has no rule yet.

## 3. Photos and scans (OCR languages)

The program brings Tesseract with the fourteen languages of the app (`BUNDLED`). In Settings > Reading photos and scans the administrator picks up
to four languages. A language that is not installed has a Download button: it fetches that one language file (a few MB,
from the official `tessdata_fast` data of the Tesseract project at one fixed commit; `OCR_PACK_URL` can point to a mirror) into
`data/tessdata`. A file is used only when its size and checksum are those in `backend/app/services/ocr_pack_pins.py`;
a new language needs its entry there. Only the language file is requested, nothing about the user or the documents is sent. The bundled
data are never replaced: when a downloaded language is used, Tesseract reads from the data folder,
which also holds links to the bundled files.

The choice is stored in `data/ocr_settings.json`. Without a choice, `OCR_LANGUAGES` (default `eng+deu`) applies; when
the environment does not set it, the language of the app is read too (`OF_APP`, told by the app after the sign-in). A
page is read again only when it is added again; documents that were read before keep their text. The list of offered
languages is `CATALOG` in `backend/app/services/ocr_languages.py` (Tesseract codes such as `fra`, `spa`, `chi_sim`).

Tests: `backend/tests/test_ocr_languages.py`.

## 4. Speech

* **Speech recognition** (the microphone): Whisper finds the language of the recording itself. The API takes an
  optional `language` hint (`POST /api/v1/voice/transcribe`, form field `language`) for short recordings.
* **Reading aloud**: the voice follows the language of the text (`frontend/src/utils/speech.js` finds it by words and
  letters) and is never the voice of another language. English and German voices are built in; the others are packages
  the user fetches (`PACKAGES` in `backend/app/services/voice_packages.py`, rules in [reading-aloud.md](reading-aloud.md)).
  For a voice of your own put it into the folder named by `STARKLLM_VOICES_DIR`: the files `fr_FR-siwis-medium.onnx` and
  `fr_FR-siwis-medium.onnx.json` (voice names are `<language>_<REGION>-<name>-<quality>`). `GET /api/v1/voice/voices`
  lists what is installed.
* **Studio podcast** uses the voices of the browser for the language of each line, and says so when there is none.

To make the language detector know another language add its word list to `WORDS` in `speech.js` (and letters to
`LETTERS`) and a test in `frontend/tests/speech.test.mjs`.

## 5. Studio and answers

* The answer language follows the question (`language_of` in `backend/app/api/chat.py`); when the question is too short
  to tell, the interface language is used (the app sends it with every message). Names, amounts, dates and reference
  numbers from a document stay as written there.
* Studio texts are written in the interface language. Any ISO code works (`LANGUAGE_NAMES`). Headings the prompts
  name are translated by the model; for a language where the model keeps English headings, add a block to `HEADINGS`
  in `backend/app/api/studio.py` as for `de`.

## 6. Desktop app and installer

The Windows app (`desktop/`) shows dialogs (updates, Ollama install), the tray menu, the start screen and the page that
says what is missing in the language of the interface. Same idea as the web UI: the English text is the key
(`t('Quit StarkLLM')` in `desktop/main.js`), the translations are in `desktop/locales/<code>.json`, and a missing one
shows English. The language is the one chosen in Settings (the page tells the app through `window.starkllmDesktop.setLanguage`,
kept in `language.json` in the user-data folder), before that the language of Windows. The log file stays English.
`cd desktop && npm test` fails when a text asked for with `t('...')` or `status('...')` misses a translation.

The installer (NSIS) is built as a multi-language installer for the same languages (`nsis.installerLanguages` in
`desktop/package.json`); it starts in the language of Windows. Persian and Hindi are not in that list (their NSIS
language files break the build), so the installer is English there. The two log lines added in `desktop/build/installer.nsh`
stay English. A change to the installer is class **R**: test a fresh install and an update on a Windows PC.
