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
   data folder (`data/models/voices`), so an update keeps them, and can be removed in Settings > Language & Locale.
5. A voice is offered only when the recordings **and** the voice it was trained on from may be used in a free app and
   commercially. "Unknown", "see the website" and non-commercial licences are a no.

## Voices

Every package is one voice of about 63 MB from https://huggingface.co/rhasspy/piper-voices.

| Language | Voice | Recordings | Trained on from |
|---|---|---|---|
| English | en_US-mike-medium (in the setup) | CC0 | CC0 |
| German | de_DE-thorsten-medium (in the setup) | CC0 | CC0 |
| French | fr_FR-siwis-medium | CC BY 4.0 (SIWIS) | Hi-Fi TTS 92, CC BY 4.0 |
| Spanish | es_ES-davefx-medium | CC0 | rdh, CC0 |
| Italian | it_IT-paola-medium | CC0 | Hi-Fi TTS 92, CC BY 4.0 |
| Arabic | ar_JO-clartts-medium: classical Arabic, every ending spoken | CC BY 4.0 (ClArTTS) | rdh, CC0 |
| Chinese | zh_CN-chaowen-medium | CC0 | Hi-Fi TTS 92, CC BY 4.0 |
| Persian | not offered yet: fa_IR-reza_ibrahim-medium says CC0 in its model card, the page of the recordings names no licence | - | rdh, CC0 |
| Japanese | none of our own: the voice needs OpenJTalk, a native library the setup does not have | - | - |
| Turkish | none of our own: the only Piper voice is not for commercial use | - | - |

Chinese characters are turned into syllables by pypinyin (`backend/app/services/speak_chinese.py`). Piper's own way
would fetch another 113 MB by itself.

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

Persian: Whisper splits words that are written together and gets 26 of 100 words of real people wrong, so the letters
say more here. Reading takes about a tenth of the length of the sound. Japanese is left to the computer's voice: what its
voice needs to find out how a word is read takes 338 MB (OpenJTalk with two dictionaries).
