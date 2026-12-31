# TinyASR: dictation with small speech packs (2.11)

StarkLLM 2.11 writes dictation and Talk turns with TinyASR when the speech pack of the language is on this computer,
and with whisper otherwise. Plan and measurements: Line J's notes (TinyASR plan for 2.11, runs 1-4).

## What it is

- **Library:** [dkaraush/tinyasr](https://github.com/dkaraush/tinyasr) at a pinned commit, Apache-2.0. Rust with a C
  API, built from its source with the engine package (`cargo build --release --features c-api`) and loaded with
  `ctypes` (`backend/app/services/tinyasr.py`). Where it is missing or does not load, nothing changes: whisper writes.
- **Packs:** `TelegramMessenger/TinyASR` on Hugging Face at one pinned revision, one pack per language group, about
  31-39 MB (`backend/app/services/speech_packs.py`). Each file is checked against its size and SHA-256. Packs are
  fetched only after the user said yes; the owner of the computer removes them in Settings. There is no other place
  they come from (owner, 31 Dec 2026). Network: E7e in [privacy-network.md](privacy-network.md).
- **Training data:** YODAS v3 (ESPnet, CC BY 3.0), credited with its authors in NOTICE, THIRD-PARTY.md and with every pack (`speech_packs.CREDITS`).

## Which engine writes a recording (`backend/app/services/speech_engine.py`)

1. The user chose a whisper model in Settings: whisper, as in 2.10.
2. Otherwise ("automatic"), when the library loads and a pack for one of the user's languages is here: TinyASR.
   Whisper "base" is then not fetched for these languages.
3. The language: the one given, the only one, or the language finder (tinylid) among the user's languages. A language
   without its pack goes to whisper, and the answer offers its pack (`pack_offer`, with its size).
4. **Noise:** the room is read before the speech starts (the microphone opens first). Below 15 dB of speech above
   the room, English is written by whisper large-v3-turbo or small, German by large-v3-turbo only, and only when that
   model is already here. Other languages stay with TinyASR.

Measured (FLEURS, 15 languages): word errors TinyASR 7.5 %, whisper base 36.9 %, small 18.2 %, large-v3-turbo 8.2 %.
In room noise 5 dB below the speech, English: TinyASR 27.9 %, small 13.2 %, turbo 7.9 %; German: TinyASR 18.1 %,
small 30.5 %, turbo 15.5 %.

## Not yet in this step

The library build in the engine packages, live words while speaking (`live_engines.py`), the app's offer and the
Settings list, the phone apps. See the plan.
