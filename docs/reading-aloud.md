# Reading aloud

## Rules

1. The language comes from the text itself (`frontend/src/utils/speech.js`): other scripts by their letters, Latin ones
   by common words and letters. Only a short text that shows no language counts as the interface language.
2. A text is never read by the voice of another language. Without a voice the engine answers 404, and the chat says
   which voice is missing.
3. Order: StarkLLM's voice of the language, then, where StarkLLM has none, the voice of the computer for exactly that
   language (`localService` voices only), else nothing is read. Where a package exists but is not here, the user
   chooses between fetching it and the voice of the computer.
4. Each language is a package of its own: voice, its configuration, its model card. Nothing is fetched without a click
   on a button that shows the size; the files are pinned to a revision and checked against their SHA-256. They lie in the
   data folder (`data/models/voices`), so an update keeps them, and can be removed in Settings > Look and language > Languages.
5. A voice is offered only when the recordings **and** the voice it was trained on from may be used in a free app and
   commercially. "Unknown", "see the website" and non-commercial licences are a no.
6. The files come from the places in `PLACES` (`backend/app/services/voice_packages.py`), in that order: the page of the
   voice's maker, then a release of StarkLLM with the tag `voices` (it does not exist yet). To make our own release the
   first place, change the order there.
7. The German and the English voice come with the setup. 20 seconds after the start the engine copies them to the data
   folder, once; from then on an update without them takes nobody's voice away. `IN_THE_SETUP` in
   `packaging/bundled_voices.py` is the one switch for both builds (126 MB on the disk).
8. Where StarkLLM has no voice for a language, the note says what the system itself offers and where
   (`systemVoicePlace` in `speech.js`): Windows has no Persian voice (Microsoft, "Supported languages and voices"); macOS
   has one to download, "Dariush" (Apple's list of voices, System Settings > Accessibility > Read & Speak, before macOS
   26 Spoken Content).

9. A long answer is read part by part (`speechParts`, `playParts.js`): the first part is a sentence or two, so that it is
   heard soon; while one part is heard the next one is made. An answer that is still being written is read along to its
   end. Stop ends the sound and the request at once; so do another answer, another chat, another page and a new version
   of the answer. This is the same for every voice of StarkLLM; the voice of the computer gets the whole text at once.

Proposal for later, not built: a speed control (slower, normal, faster) next to the stop button and in Settings > Look and language > Languages
& Locale, remembered, for every voice. All programs for a voice take Piper's `--length-scale` (about 1.25, 1, 0.8), the
voice of the computer has `utterance.rate`.

## Voices

Every package is one voice of about 63 MB from https://huggingface.co/rhasspy/piper-voices, the Turkish one from
https://huggingface.co/ozgurguler/piper-tr-antalia-medium.

| Language | Voice | Recordings | Trained on from |
|---|---|---|---|
| English | en_US-mike-medium (in the setup) | CC0 | CC0 |
| German | de_DE-thorsten-medium (in the setup) | CC0 | CC0 |
| French | fr_FR-siwis-medium | CC BY 4.0 (SIWIS) | Hi-Fi TTS 92, CC BY 4.0 |
| Spanish | es_ES-davefx-medium | CC0 | rdh, CC0 |
| Italian | it_IT-paola-medium | CC0 | Hi-Fi TTS 92, CC BY 4.0 |
| Arabic | ar_JO-clartts-medium: classical Arabic, every ending spoken | CC BY 4.0 (ClArTTS) | rdh, CC0 |
| Chinese | zh_CN-chaowen-medium | CC0 | Hi-Fi TTS 92, CC BY 4.0 |
| Persian | fa_IR-mana-tinyava (tiny-ava v2, voice "mana", 69 MB with its reader): built, **not offered** until the owner has chosen | CC0 (Mana-TTS); the voice is CC BY 4.0, the reader MIT | nothing, from scratch |
| Japanese | none of our own: the voice needs OpenJTalk, a native library the setup does not have | - | - |
| Turkish | tr_TR-antalia-medium, **not yet heard by a native speaker** (the one in Piper's collection, dfki, is not for commercial use) | CC BY 4.0, the speaker agreed in writing | LJ Speech, public domain |

Chinese characters are turned into syllables by pypinyin (`backend/app/services/speak_chinese.py`). Piper's own way
would fetch another 113 MB by itself.

## How Persian is read

`backend/app/services/speak_persian.py` takes Piper's arguments and needs onnxruntime and numpy:

1. `persian_text.py` writes the text as a person says it: numbers, dates (Persian and Gregorian months, 1405/10/15),
   amounts, times, phone numbers and IBAN digit by digit, abbreviations, addresses, without the marks of the formatting
   and emoji. Its words are in `persian_words.json`. 18 made-up everyday answers are the test
   (`tests/fixtures/spoken_fa/answers.json`).
2. `persian_reader.py` turns letters into sounds and adds the ezafe: persian-g2p-tiny, computed with numpy from
   `model.safetensors` on the model's own page. Nothing had to be converted, so no file of ours has to be published.
   Words of numbers, months and weekdays have fixed sounds.
3. Latin words: known names from the list, capitals letter by letter, the rest by espeak-ng, all said with Persian sounds.
4. tiny-ava speaks, sentence by sentence, with the voice "mana" only.

Run 50564705918 (20 December 2026, `backend/tools/persian_check.py`, machines with 4 cores), through the app's own command
and with the files as the app fetches them:

| | Linux | Windows |
|---|---|---|
| the first sentence (7.6 s of sound), from the text to the finished sound | 0.9 s | 1.1 s |
| 6,177 characters at once (507 s of sound) | 28 s | 20 s |
| the numpy reader gives the same as the maker's library (transformers) | 70 of 70 pieces | 70 of 70 |
| ezafe said, the seven sentences below | 26 of 27 | 26 of 27 |

The fixed sounds were added while looking at these seven sentences; the reader alone says 25 of 27. Of the 18 answers
Whisper writes down 13 with at most 5 % wrong letters; the other ones hold Latin names, an address or an IBAN, which it writes
in other letters. A person has not listened to them yet. Known mistakes: "sham-e kami", "yadet".

40 more words have a fixed reading (`sounds_of_the_dictionary`). `backend/tools/persian_words_check.py` lets the reader read every
Persian text of the app and the made-up letters of the tests (5,397 pieces; 22,489 of their 30,056 words are in the dictionary) and
lists the words it says in another way than English Wiktionary marks for Iran (read through kaikki.org). Each reading in our list
is given there (apart from sounds that only change beside their neighbour, "mamba?" for "manba?") and was picked by hand: "sanad" was "sand", "menu" was "meno" or "manvi". Left out: words whose marked reading belongs to
another word. The joining -e between two words is in no dictionary entry.

**"No" and "nine"** are written alike, and the reader said "nine" for many a "no". Now it is always "no" (`_no_or_nine` in
`persian_text.py`), but for what is surely a number: directly before something counted (day, euro, percent), before "and a half", after
"hour", "number" or "page", after "twenty and". "Neither ... nor" and "not ... but rather" stay "no". The nine of a
digit carries its vowel sign and is always "noh". A nine in any other place is read as "no": the smaller harm.

**Set phrases** (`joined_pairs`, ten): "gharardad-e ejare", "shomare-ye telefon" and others from letters get their
joining -e always. To be confirmed by a person who speaks Persian.

## Measuring

`.github/workflows/voices.yml` lets every candidate read the paragraphs in `backend/tools/voice_samples`, writes them down
again with Whisper large-v3-turbo and counts the wrong words. The sound files are the artifact: the number says whether
the words can be understood, only a person can say whether the voice is pleasant.

Run 50558186075, 20 December 2026, wrong words (wrong letters) in %, one paragraph each:

| Voice | Wrong |
|---|---|
| en_US-mike, de_DE-thorsten, it_IT-paola, it_IT-serena, es_ES-sharvard | 0 (0) |
| zh_CN-chaowen, with pypinyin as with Piper's own model | 0 (0) |
| fr_FR-siwis | 2 (0) |
| es_ES-davefx | 2 (1) |
| fr_FR-mls | 3 (4) |
| ja_JP-kokoro | 6 (6) |
| ar_JO-clartts | 8 (2) |
| fa_IR-reza_ibrahim | 32 (7) |
| tr_TR-antalia, run 50561757241: as its maker sets it, and calmer, as StarkLLM uses it | 14 (5), 6 (3) |

Persian: Whisper splits words that are written together and gets 26 of 100 words of real people wrong, so the letters
say more here. Reading takes about a tenth of the length of the sound. Japanese is left to the computer's voice: what its
voice needs to find out how a word is read takes 338 MB (OpenJTalk with two dictionaries).

## Persian, waiting for a choice

Run 50561757241 (20 December 2026, `backend/tools/persian_samples.py`): three everyday sentences with a date, an amount and
a name, read by every voice whose licences are clear. The sound files are the artifact `persian-samples`.

| Voice | Licence | Recordings | Trained on from | Wrong words (letters) |
|---|---|---|---|---|
| tiny-ava v2, voice "mana", 36 MB | CC BY 4.0 | Mana-TTS, CC0 | nothing, from scratch | 16 (3) |
| Ava 82M, 327 MB and PyTorch | Apache-2.0 | Mana-TTS, CC0 | Kokoro-82M, Apache-2.0 | 22 (6) |
| alifthi/persian-TTS, 76 MB, seven speakers, a Piper voice | CC BY 4.0 | Mana-TTS, GPTInformal CC0; FLEURS CC BY 4.0; SeyedAli MIT | LibriTTS-R, CC BY 4.0 | 25 to 47 (6 to 11) |
| for comparison: reza_ibrahim, a Piper voice | open | no licence on their page | rdh, CC0 | 29 (5) |

Persian does not write its short vowels, nor the ezafe (the -e that joins "ghabz-e bargh"). Seven sentences with 27
places for it:

| Read by | Ezafe said | Wrong sounds |
|---|---|---|
| espeak-ng, as in every Piper voice | 6 of 27 | 6 % |
| espeak-ng, after persian-g2p-tiny (8.8 MB, MIT) has written the ezafe into the text | 21 of 27 | 2 % |
| persian-g2p-tiny alone, as tiny-ava needs it | 25 of 27 | 2 % |

Not possible: Mana-Persian-Piper and Gooya RizehPizeh (trained on from a podcast voice without proven consent; clean
only when trained again from a free voice of the same shape: rdh CC0, lj-med_1000 public domain), Khadijah and Musa (CC0,
but the page names a "reader" and not whose voice it is), every voice made from F5, Chatterbox Persian, OmniVoice or
MMS (not for commercial use).

## The listening test for Talk mode

Before the Persian voice is offered (and to judge the Arabic one for spoken answers), `.github/workflows/voices.yml`,
job `listening` (started by hand), lets each voice read 40 Persian and 20 Arabic everyday answers: dates in both
calendars, amounts, names, Latin brand names, lists, questions (`backend/tools/voice_samples/listening.json` and the
answers of `backend/tests/fixtures/spoken_fa/answers.json`). Whisper large-v3-turbo writes them down again. The
artifact `listening-fa` / `listening-ar` holds the sound files, `results.json` and `sheet.html`: three native
listeners per language rate every sentence from 1 to 5 (understandable, pleasant) and note wrong readings; the page
saves the ratings as a file and sends nothing. `python -m tools.listening_test score --results results.json
ratings-*.json` applies the bar of the plan ([design/live-voice.md](design/live-voice.md), section 6): under 15 %
wrong words, "understandable" 4 or more, no date or amount read wrongly. The owner decides.
