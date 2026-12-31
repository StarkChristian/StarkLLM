# Dictation: the languages a user speaks

How the record button finds the language, what is remembered, what the apps send, and what was measured.
Code: `backend/app/services/dictation.py`, `speech_models.py`, `dictation_names.py`, `dictation_candidates.py`, `backend/app/api/voice.py`, `frontend/src/utils/dictation.js`,
`frontend/src/components/DictationLanguages.jsx`. What is stored: [privacy-network.md](privacy-network.md).

## The rules

1. **Among the user's languages.** The speech model gives a probability for each of about 100 languages. Only the
   user's languages are compared ("Languages I speak" in Settings > Look and language > Languages). With one language it is that one.
   **Until the user chose** (`dictation_candidates.py`) the candidates are the language of the app, the languages
   set on the phone a dictation comes from, the languages and keyboards set up in this computer (Windows: the
   registry of the user; macOS: AppleLanguages and the input sources; only read), and the languages of the user's own
   last 40 chat messages (one message is enough in Persian or another script of its own, two in Latin letters; longer
   texts count as pasted). Codes only, worked out when needed and not stored. Not read: the system of an engine in
   Docker or on Linux, and the keyboards of a phone: Apple does not allow an app to send them to another device, and the
   Android app does the same. So a German iPhone with only a Persian keyboard added is not recognised by this field; the
   signs of the PC and the question on the PC still find it. "ABC" and "U.S." of macOS do not count as English: macOS adds one beside every Persian keyboard.
   **The question** "Which languages do you speak?" comes once on the PC, before the first recording, with the candidates
   ticked: one click, or "Skip". Skipped, the candidates stay in use. A phone does not ask.
2. **Recent use counts a little.** It adds at most 0.10 to a language's share, so it can decide between two languages
   that are near each other and can never turn a clear sentence into another language.
3. **The other languages are always offered.** With two or more languages the app shows "Change to ..." after every
   dictation (`alternatives`; `uncertain` says that the two best were nearer than 0.15): the same recording is written down again in the other language. For that the recording stays in
   memory (never on disk) until the text is sent, or two minutes.
4. **A language the user did not name** is taken only when the model is very sure (0.90) and there are at least three
   seconds of speech. After the user kept such a text three times, the language is proposed. It is never added
   silently, and a declined language is not proposed again.
5. **Silence and noise give no text.** No speech found (voice detection), only doubtful segments, or one of the
   sentences the model is known to invent on silence: the answer is empty with a reason, and the app says so.
6. **A change of language in one recording** is followed passage by passage: a passage ends at a pause of 0.7 s and
   needs three seconds of speech and a clear language of its own. **Limit:** a change in the middle of a sentence, or
   a short insert in another language, is not found; it is written in the main language of its passage.
7. **The speech model** ("Speech model for dictation" in the same settings): "Automatic" takes the best of `base` and
   `small` that is on this PC and that the PC is quick enough for. A better one is offered with its size, once, and fetched
   only after a yes. `large` (Whisper large-v3-turbo, the model for recordings) is slow without a graphics card, so it is
   only taken when the user chooses it, except for Persian, Arabic and Hindi:
   - When one of the user's languages is Persian, Arabic or Hindi (`base` writes Hindi in Urdu letters), `large` is offered on a PC with 15 GB of memory (what a PC
     sold with 16 GB reports) and 8 processor threads, and `small` on every other PC, also a slow one. "Automatic" uses
     what was fetched.
   - `base` is not used silently for them: before the first dictation the app says that it makes many mistakes, with the
     better model one click away. "Dictate anyway" starts the dictation and is remembered per model and language.
   - Talk says the same when its panel opens, before the first turn, with "Fetch it" and "No, thanks" (the same "no" as
     for dictation). The model is fetched only after "Fetch it".
8. **Names.** The speech model gets a short hint (160 characters at most): StarkLLM, the open workspace and the names of its
   newest documents. It is made on this PC for each dictation. The own name is also put right afterwards: "stark l l m
   punkt com" and "starken Kom" become StarkLLM.com (`dictation_names.py`). Other words are never changed.

## Where the time went, and what happens now

- **The first dictation downloaded the speech model** (about 150 MB) and said nothing. Now the size and the progress are
  shown. When the pointer is on the microphone and no model is here, it can be fetched before.
- **The model was loaded after the recording.** Now loading starts when the microphone is pressed (`prepare`), while the user
  speaks. It stays in memory for 15 minutes after its last use.
- **The same sound was worked through twice**, to find the language and to write the text. The result of the first step is
  kept for the second. With one language and less than three seconds of speech the language is not looked for.
- **The processor only.** ctranslate2 needs libraries from NVIDIA that StarkLLM does not bring, and has no support for the
  graphics of a Mac.

## What the apps send

`POST /api/v1/voice/transcribe` (multipart):

| field | meaning |
|---|---|
| `file` | the recording (up to 25 MB) |
| `languages` | `auto`: the user's languages as stored on the PC. Or codes, `de,fa`. |
| `ui_language` | the language of the app |
| `phone_languages` | from a phone: the languages set in its system, preferred ones first, `fa,de,en` (12 at most). Never its keyboards. Like `ui_language` it counts only until a choice was made on the PC |
| `language` | only apps from before send this: that language is used as given, as before |
| `model` | optional `auto`, `base`, `small` or `large` for this recording (else the user's choice) |
| `workspace_id` | the open workspace, for the hint with its names (only one the account may see) |

Answer: `text` as before, and `language`, `uncertain`, `outside`, `alternatives`, `id`, `hold_seconds`, `empty`,
`reason` (`no_speech`, `unclear`), `parts` (when the language changed), `model`, `offers` (`[{model, size_mb, slower, poor}]`: better speech
models for this PC and these languages, the best first). Errors: `413 too_large`,
`422 unreadable`, `503 no_model`, `500 failed` in `detail`.

- `POST /api/v1/voice/again` `{id, language}`: the same recording in another of the user's languages; `410 gone`
  after two minutes or once the text was sent.
- `POST /api/v1/voice/done` `{id, kept}`: the text was sent (or thrown away). The recording leaves memory; a kept
  text counts for the user's languages. Answers `{propose}`: a language to offer for the list, or null.
- `POST /api/v1/voice/prepare?ui_language=de`: the microphone was pressed; `{model, state, here, size_mb}`. `GET /api/v1/voice/progress`:
  `{dictation: {stage, done, seconds}, download: {model, state, received_mb, size_mb}}`. `POST
  /api/v1/voice/model/download` `{model}`: after the user's yes; `409 offline`. Only for the app on the PC.
- `GET`, `PUT`, `DELETE /api/v1/voice/languages`, `POST /api/v1/voice/languages/proposal`: the list itself. A paired
  phone may call `transcribe`, `again` and `done`; the list is changed on the PC.

**Old and new together.** A new app with a PC from before: the PC ignores `languages` and `ui_language` and finds
the language itself among all languages (no chip, no memory). An app from before with a new PC: its `language` is
used as given, as before; it still gets the new handling of silence.

## iOS: what to change (for the iOS session)

Today `DictationModel.release` passes `PCModel.language` (the language of the app) as `language`, which forces it on
every recording: Persian spoken on a German iPhone is written as German words.

1. `PhoneLink.transcribe(audio:fileName:mimeType:language:)`: send the fields `languages` = `auto` and `ui_language` =
   the app's language instead of `language`, and `phone_languages` = `Locale.preferredLanguages` as codes (12 at most). Never the keyboards nor anything derived from
   them: Apple's reasons for reading the active keyboards (3EC4.1, 54BD.1) forbid sending that off the device, and the PC is another device. A PC from before
   ignores the field. Return the whole `Transcription`, not only its text.
2. `Transcription` (StarkCore `Models.swift`): add optional `language: String?`, `uncertain: Bool` (default false),
   `outside: Bool` (default false), `alternatives: [String]` (default empty), `id: String?`, `empty: Bool`,
   `reason: String?`. A PC from before sends only `text`: every new field must decode when it is missing.
3. `PhoneLink`: `transcribeAgain(id:language:)` -> `POST /api/v1/voice/again`, `dictationDone(id:kept:)` ->
   `POST /api/v1/voice/done` (errors of `done` are ignored; `410` of `again` shows "The PC no longer has the
   recording. Please dictate again." and removes the offer).
4. `DictationModel`: keep the last `Transcription` that has an `id`. Empty text: `reason == "unclear"` shows "The
   recording could not be understood. Please try again.", else the existing `dictation_empty`.
5. `ChatView`: when `id != nil && !alternatives.isEmpty`, show one line above the field:
   "Written down as {language}." with up to two buttons "Change to {language}" and "Keep". "Change" calls
   `transcribeAgain` and puts the new text in the place of the old one in the field (typed text is never lost: when
   the old text is no longer there, the new one is added). Language names: `Locale.current.localizedString(forLanguageCode:)`.
6. When the question is sent: `dictationDone(id, kept:)`, kept = at least 60 % of the dictated words are in the
   question (the Android rule, `dictationKept` in `Models.kt`).
7. Texts in the ten languages of the catalog: `dictation_written_as`, `dictation_change_to`, `dictation_keep`,
   `dictation_unclear`, `dictation_gone` (the Android texts in `mobile/android/app/src/main/res/values*/strings.xml`
   can be taken over).
8. Tests (FakePC): the request has `languages` and `ui_language` and no `language`; an answer with only `text`
   decodes; `again` and `done` go to their paths; the offer is shown whenever `alternatives` is not empty.

## Which speech model (2026-12-19)

`python -m tools.measure_speech_models`, run by hand with `.github/workflows/speech-models.yml`. All models are MIT. The
distil models write only English and were left out.

Words written wrongly, in percent (Chinese and Japanese: characters), and seconds of work per second of speech. Real
people reading one sentence each (FLEURS), 12 per language, 8 for medium, on GitHub's Linux machine, processor only:

| model | MB | memory MB | en | zh | es | ar | fr | tr | de | ja | fa | it | all | s per s before | s per s now |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 148 | 230 | 10 | 39 | 9 | 48 | 33 | 30 | 17 | 24 | 90 | 22 | 30.7 | 0.19 | 0.12 |
| small | 486 | 672 | 8 | 16 | 5 | 28 | 20 | 22 | 9 | 15 | 58 | 8 | 17.7 | 0.55 | 0.34 |
| medium | 1531 | 2027 | 4 | 10 | 11 | 12 | 15 | 17 | 3 | 7 | 38 | 2 | 11.1 | 1.05 | 0.66 |
| large-v3-turbo | 1622 | 2027 | 4 | 8 | 2 | 7 | 13 | 9 | 4 | 4 | 26 | 2 | 7.6 | 0.97 | 0.51 |

On Windows (4 processor cores) and on a Mac (Apple chip, 3 cores), GitHub's machines, 5 sentences each in en, de, fa:

| system | model | en | de | fa | s per s before | s per s now | loading, s |
|---|---|---|---|---|---|---|---|
| Windows | base | 10 | 18 | 84 | 0.19 | 0.12 | 0.5 |
| Windows | small | 9 | 9 | 56 | 0.63 | 0.37 | 1.5 |
| Windows | large-v3-turbo | 6 | 3 | 37 | 2.41 | 1.25 | 4.3 |
| Mac | base | 11 | 18 | 81 | 0.19 | 0.12 | 0.4 |
| Mac | small | 9 | 7 | 57 | 0.66 | 0.38 | 1.7 |
| Mac | large-v3-turbo | 7 | 3 | 36 | 2.17 | 1.21 | 9.1 |

Names such as StarkLLM and Lindenallee, spoken by the two built-in voices: without the hint base brought 7 of 15 words
back, small 6; with the hint both 14.

- `base` is not usable for Persian and weak for Arabic, Chinese, French and Turkish. `small` makes about
  40 percent fewer mistakes over all languages; in Persian more than half of the words are still wrong.
- `large-v3-turbo` makes the fewest mistakes (Persian 26 percent, Arabic 7) and is quicker than `medium`, but needs 2 GB of
  memory beside the language model. On Linux it took half the speaking time, on Windows and the Mac with few cores 1.2
  times as long as the speech. It is offered for Persian
  and Arabic, and can be chosen for every language. `medium` has no advantage over it and is not in the app.
- The language of a short recording is often not found: of the first two seconds, base found 9 of 12 or more only in
  English (12), Arabic (10) and Chinese (9), and none in Japanese and Persian. So the language of the app is the default when nothing else is known.
- The same time is needed for every short recording, because the model always looks at 30 seconds.

## What was measured for the choice of the language

`python -m tools.measure_dictation` on the build server (2026-12-01): Whisper "base" (int8, CPU), 12 invented
sentences per language spoken by the built-in voices (German thorsten, English mike), each whole (about 3 s) and cut
to its first 2 s. Synthetic speech is clean and easy: these numbers are an upper bound, not what a person at a
laptop microphone gets.

| language right | German, whole | German, 2 s | English, whole | English, 2 s |
|---|---|---|---|---|
| among all languages (before) | 12/12 | 12/12 | 12/12 | 12/12 |
| among de, en | 12/12 | 12/12 | 12/12 | 12/12 |
| among fa, ar, de, en | 12/12 | 12/12 | 12/12 | 12/12 |
| among de, en, with a history of 100 uses of the other language | 12/12 | 12/12 | 12/12 | 12/12 |
| user named only the other language (rule 4) | 9/12 taken as heard | 0/12 (by design: too short) | 7/12 taken as heard | 0/12 (by design) |

- So for clean German and English the restriction changes nothing measurable; what is shown is that it does no harm
  and that a history never flipped a sentence (48 of 48).
- Rule 4 is strict: of 24 whole sentences in a language the user had not named, 16 were written in the language
  heard and 8 in the user's only language (below three seconds of speech, or the model under 0.90).
- Silence, noise, loud noise and a 50 Hz hum (4 s each): empty with `no_speech`, 4 of 4. Before, silence gave the
  invented text "You".
- German, English, German in one recording with pauses of 1.2 s: written as three passages, each in its language.
  Before, the English sentence was missing from the text altogether.
- Finding the language takes about 0.6 s per recording on two CPU cores, on top of writing the text.

**Not measured:** a real microphone in a room, and a short Persian sentence that the model takes for Arabic. That has to be
tried by a person on the real app.
