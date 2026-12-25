# Live voice (2.10): implementation plan

Status: plan, 25 December 2026. Owner's decisions of the same day: live voice is the main feature of 2.10; speech to
text with Whisper for every language (Persian included), nemotron streaming for Arabic, Turkish, German and Chinese once
its licence has been read in full, Vosk (or Moonshine) for a PC without a graphics card, the graphics card through
Vulkan. Everything runs on the user's own PC; there is no cloud speech service.

This plan builds on what StarkLLM already has: dictation (`services/dictation.py`, `hooks/useDictation.js`,
[dictation-languages.md](../dictation-languages.md)) and reading aloud (`services/voice_service.py`,
`services/voice_packages.py`, `hooks/useReadAloud.js`, [reading-aloud.md](../reading-aloud.md)).

## 1. What the user gets

**Talk mode.** A button "Talk" beside the microphone in the message box opens a small voice panel over the chat:

1. The user holds the button (or the space bar) and speaks; on release the words appear as their message.
2. The answer is written in the chat as always, and read aloud sentence by sentence while it is still being written.
3. The user can interrupt: pressing the button or the space bar again stops the voice at once and starts listening;
   with "Interrupt by speaking" on, simply talking does the same (barge-in).
4. The conversation is an ordinary chat: it is saved, searchable and can be continued by typing (or, with the unsaved
   chat of line C, not saved at all).

Everything that is said is also shown as text. The voice never says anything that is not in the chat.

**Live text while speaking** (the dictation design, phase 1 in 2.10 if time allows, else 2.11): the words appear while
the user speaks, in the message box and in Talk mode; at the end the local model may offer a clearer version, and the
user chooses. That part needs a WebSocket in the engine and is planned in §9.

Not in 2.10: a wake word or a microphone that is always on, voice on the phones (the phones keep sending a finished
recording through the phone link), voices that imitate a person, any cloud service.

## 2. The pipeline

```
 microphone ─► record (hold to talk) ─► speech to text ─► chat model ─► sentence splitter ─► text to speech ─► speaker
                 16 kHz mono, in RAM      Whisper/Vosk/     the chat's     first sentence as     Piper voice for the
                                          nemotron          own model      soon as it ends       language of the answer
                         ▲                                                                         │
                         └────────── barge-in: user speech while the speaker plays stops all ◄─────┘
```

Each stage keeps what works today:

- **Speech to text** is the dictation of 2.9: the language is chosen among the user's languages, the silence and
  invention filter and the name hints apply, the recording stays in memory only (`dictation.hold/release`).
- **Chat model**: the message goes through the normal chat request, with documents, workspace and history. Talk mode
  adds one instruction (short, speakable answers, no tables) only when the user is in Talk mode; that changes how
  answers are made and is measured with `backend/scenarios` before and after (rule R4), in its own pull request.
- **Sentence splitter**: `utils/playParts.js` already reads an answer along while it is written. Talk mode reuses it
  and makes the first part short (the first sentence, at most ~120 characters) so the voice starts early.
- **Text to speech**: the Piper voice for the language of the answer (`voice_for_text`), Persian through
  `speak_persian.py`, Chinese through `speak_chinese.py`; else the voice of the computer, as reading aloud does today.

### 2.0 Why a chain and not one speech-to-speech model (line N, 25 December)

Line N looked at the open full-duplex speech models: none speaks Persian or Arabic today, the few with an acceptable
licence speak only a few languages, they need 12 to 16 GB of graphics memory, and none can answer from the user's
documents. Decision: keep the chain, and add to it what makes it feel live: streaming, a voice activity detector
(Silero VAD) and a detector for the end of a turn (smart-turn v3, BSD-2-Clause), next to interrupting. The engine
interface below stays, so a talker-plus-backend design (as AmphionLive) can plug in later.

### 2.1 One interface, swappable engines

A full-duplex speech-to-speech model (Moshi-like, line N researches them) will one day replace the whole chain. So the
chain is one implementation of an interface, on both sides.

**Engine side** (`backend/app/services/speech_engines.py`, new):

```python
class SpeechToText(Protocol):
    name: str                       # "whisper-small", "vosk-fa", "nemotron-0.6b"
    def languages(self) -> set[str]: ...
    streaming: bool                 # can give partial text while audio arrives
    def transcribe(self, audio: bytes, language: str | None, hint: str = "") -> Heard: ...

class TextToSpeech(Protocol):
    name: str                       # "piper", "tinyava", "system" (the voice of the computer, played by the page)
    def languages(self) -> set[str]: ...
    def synthesize(self, text: str, language: str, voice: str | None = None) -> bytes: ...   # WAV, marked as AI speech

class Conversation(Protocol):       # what Talk mode drives
    kind: str                       # "chain" now, "duplex" later
    def capabilities(self, language: str, hw: dict) -> Capabilities: ...
```

A registry lists every engine with its languages, licence, size, whether it is on this PC, and whether it streams.
`pick_stt(language, hw, measured)` and `pick_tts(language)` choose (§4). `GET /api/v1/voice/engines` returns, for the
user's languages, which engines would be used, what could be fetched (with size) and the expected latency class, so
the page never guesses. The existing `/voice/transcribe` and `/voice/synthesize` stay the chain's endpoints.

**Page side** (`frontend/src/utils/voiceTurn.js`, pure and unit-tested): a state machine for one conversation
`idle → listening → hearing (speech to text) → thinking (waiting for the first sentence) → speaking → idle`, plus
`interrupted` and `error`. It emits the same events whatever the engine: `heard {text, language}`,
`answer {delta}`, `audio {part}`, `done`. The chain implementation calls the three stages; a duplex implementation
would receive the same events over one WebSocket. The UI only knows the events.

## 3. Push to talk first, then interrupting

### 3.1 Push to talk (pull request J3)

- Hold the Talk button or the space bar (while the voice panel has the focus) to speak; release to send. A short
  press (< 300 ms) does nothing and says "Hold to speak".
- **Tap mode** for people who cannot hold a key: Settings > Voice > "Tap to start and stop". Esc always cancels; nothing
  is sent.
- Recording reuses `useDictation`'s recorder and `POST /voice/transcribe`; the answer of `transcribe` (text, language,
  `empty`) decides: empty → "Nothing was heard", no message is sent. The recognised text is shown for 1 s before it is
  sent, with "Cancel" (Esc); the setting "Check before sending" holds it until the user confirms.
- The answer is read with `useReadAloud`'s path (engine voice, else the computer's voice, else text only with the
  existing voice offer).
- Max 120 s per turn (the dictation's hold time).

### 3.2 Interrupting (barge-in, pull request J5)

- **By key or button: always.** Pressing Talk or the space bar while the answer is spoken stops the audio within
  100 ms, stops the answer being written (the existing stop of generation) and starts listening. The cut answer stays
  in the chat, marked "interrupted".
- **By speaking: optional** ("Interrupt by speaking", default on when the browser reports echo cancellation, else off).
  While the voice plays, the microphone stays open with `echoCancellation`, `noiseSuppression` and
  `autoGainControl`; an AudioWorklet computes the speech level every 20 ms. Speech is assumed when the level stays
  above a threshold for 300 ms; the threshold is set during the first 500 ms of each spoken answer (what the speaker
  leaks into the microphone after echo cancellation) plus a margin. Then the same as pressing the key.
- False interruptions (a cough, the voice itself through loudspeakers without echo cancellation) are the risk; they
  are measured on the test PCs (§8), and the threshold and the 300 ms are tuned there. With loudspeakers and no
  working echo cancellation the setting stays off and the panel says "Use headphones to interrupt by speaking".
- No audio is kept while listening for an interruption: the worklet only computes a level; recording starts only
  after the interruption.

## 4. Engines per language

### 4.1 Speech to text

Rules, first match wins; an engine that is not shipped is used only after the user fetched it (§5):

1. The engine chosen by the user in Settings, if it is on this PC.
2. A graphics card or integrated graphics with Vulkan, ≥ 2 GB free beside the chat model (Ollama `/api/ps`), and the
   whisper.cpp helper present → Whisper large-v3-turbo on the graphics card (phase 3, every language).
3. Arabic, Turkish, German, Chinese (and English) with nemotron streaming fetched and its licence cleared → nemotron.
   NVIDIA's model never for Persian (it has no Persian); Persian stays on Whisper (owner decision, §4.3).
4. Otherwise faster-whisper on the processor, the model chosen by `speech_models.pick` as today (`small`, or `large`
   for Persian and Arabic on a strong PC).
5. A weak PC (< 8 GB memory, < 4 cores, or `small` measured slower than 0.8 s per second of speech) → Vosk for the
   language if fetched, with a Whisper pass at the end; else Whisper `base` and the text arrives later.

| Language | 2.10 default (processor) | Strong PC | Weak PC | Later (phase 3) |
|---|---|---|---|---|
| en, de, es, fr, it, pt | Whisper small | Whisper small | Whisper base / Vosk | whisper.cpp turbo (Vulkan); nemotron en, de |
| tr | Whisper small | Whisper small | Whisper base / Vosk | nemotron |
| ar | Whisper small | Whisper large | Whisper small (poor) / Vosk | nemotron; whisper.cpp turbo |
| fa | Whisper small (58 % wrong words!) | Whisper large (26 %) | Vosk fa + Whisper pass | whisper.cpp turbo |
| zh, ja | Whisper small | Whisper small | Whisper base / Vosk | nemotron zh; whisper.cpp turbo |

### 4.2 Text to speech

| Language | Voice | Status |
|---|---|---|
| en, de | Piper mike, thorsten | in the setup |
| es, fr, it, zh, ar | Piper packages | fetched on demand (Settings > Language) |
| tr | Piper antalia | fetched on demand; not yet heard by a native speaker |
| fa | tiny-ava "mana" (`speak_persian.py`) | built, **not offered** until the owner chooses; the Persian test (§6) decides |
| ja | none of our own (needs OpenJTalk) | the computer's voice (Windows: Haruka/Ayumi; macOS: Kyoko) |
| pt | none yet | candidates pt_PT and pt_BR Piper voices after a licence check; meanwhile the computer's voice |

### 4.3 nemotron: licence and runtime check (25 December, read only, nothing downloaded)

Models read: `nvidia/nemotron-3.5-asr-streaming-0.6b` (NVIDIA, 40 locales incl. ar, tr, de, zh; no Persian) and
`mehdi-hf/nemotron-asr-streaming-farsi` (a community fine-tune for Persian, FLEURS-fa 9.0 % wrong words at 0.32 s
look-ahead, 8.8 % at 1.12 s, against 26 % for Whisper large on our own fa bank; the card's scoring treats ZWNJ as a
space, so our scenario bank must measure it again).

**Licence (OpenMDW-1.1, both models, read in full).** Use, change and pass on, also commercially, with no limit on
what the model writes. Conditions: whoever passes the files on includes the licence text and the notices (the Persian
model's `NOTICE` names NVIDIA and its four data sets); the rights end for anyone who sues over a patent or copyright in
the model. No warranty, and the licence puts on the user the duty to clear the rights of others in the model and its
data. For StarkLLM: allowed, with `LICENSE` and `NOTICE` kept next to the files and a row in `THIRD-PARTY.md`.

**Training data of the Persian model.** The card lists four sets, all marked MIT or CC0 by the people who uploaded
them: subtitles and sound from YouTube videos (649 h and 261 h), films and series from a streaming service (207 h) and
one narrator's recordings (Mana-TTS, 64 h, also behind our Persian voice). The uploaders of the YouTube and film sets
are not the owners of that sound, so whether MIT or CC0 can apply to it is open. Our rule for voices ("model and
training data free for commercial use; unknown = no", [reading-aloud.md](../reading-aloud.md)) has not been applied to
speech recognition so far: Whisper's training data is not published either.

**Owner decision (25 December):** for speech recognition models the licence must allow our use; the training data may
be unknown (as with Whisper), but not clearly from pirated or streaming-service sources. So Whisper and NVIDIA's own
nemotron model are allowed; the Persian fine-tune (YouTube and streaming-service sound) is **not used**, and Persian
speech input stays on Whisper.

**Runtime on Windows without a graphics card.**
- NVIDIA's model ships a ready Q8_0 GGUF file (742 MB) for **NeMo-Speech.cpp**, NVIDIA's native runtime (Apache-2.0,
  prebuilt for Windows, CPU, Vulkan, Metal, CUDA; no Python). NVIDIA reports 27 ms per 160 ms chunk on a processor,
  about 6× faster than real time, for the English sibling model. It also converts Silero VAD.
- The Persian fine-tune ships only `.nemo` and Transformers weights (2.5 GB each), no GGUF or ONNX. NeMo-Speech.cpp's
  converter (`convert_model.py`, Python with NeMo, run once by us, not on the user's PC) reads custom checkpoints
  with their own tokenizer; whether this one (new Persian tokenizer, new decoder) converts and streams correctly is
  not verified. The result (about 750 MB) would have to be hosted by StarkLLM with its licence files.
- Transformers or NeMo inside the engine is no option: neither PyTorch nor Transformers is in the engine today, and
  together they would add well over 1 GB.
- Community ONNX and sherpa-onnx exports exist for NVIDIA's model only, from single authors; not used.

**What follows for J9:** NeMo-Speech.cpp as a helper program (like the whisper.cpp helper: one new optional
download, its own process, through the network guard only for its model download); NVIDIA's GGUF for ar, tr, de, zh.
No Persian nemotron (owner decision above). `LICENSE` and `NOTICE` stay next to the model files. Measured on Topol
(job J-T5: chunk time on the processor and on the graphics card, wrong words on our ar, tr, de, zh banks against
Whisper); the download there goes through Geek with the owner's yes.

Arabic: the ClArTTS voice speaks classical Arabic with every ending; for answers in everyday Arabic that sounds formal.
It is part of the Arabic listening test (§6).

## 5. How models are offered

- Nothing is fetched by itself. Every engine and voice is offered with its size and a short purpose text, and fetched
  only after the user's yes, from one pinned revision, checked against SHA-256 (`core/pinned_download`), through the
  network guard with a feature of its own, refused when StarkLLM is offline. Settings > Voice lists what is here and
  removes it again.
- The first use of Talk mode checks `GET /voice/engines`: if the language has no voice, the panel says so and offers the
  package (as `VoiceOffer.jsx` does today), or the computer's voice, or text only. Talk mode works without any download
  for English and German.
- New engines (Vosk models, nemotron, the whisper.cpp helper with its ggml model) arrive in phase 3, each listed in
  [privacy-network.md](../privacy-network.md) and in `THIRD-PARTY.md` with its licence. nemotron ships only after its
  OpenMDW licence was read in full and the owner agreed.
- On the test PCs (Topol, the Mac) any model download is decided by Geek, who asks the owner where needed.

## 6. Persian and Arabic: the listening test

Persian text to speech is the weakest part. Before tiny-ava is offered:

1. **Sentences**: 40 everyday Persian answers of the kind StarkLLM gives (dates in both calendars, amounts in rial and
   toman and euro, names, Latin brand names, a list, a question), 20 for Arabic (Modern Standard and everyday), taken
   from `backend/tools/voice_samples` and the Persian test texts of `persian_text.py`, extended.
2. **Machine check** (`.github/workflows/voices.yml`, existing method): each voice reads all sentences, Whisper
   large-v3-turbo writes them down again, wrong words are counted. Voices: tiny-ava mana, alifthi persian-TTS (licence
   permitting), the macOS Persian voice (Dariush, only on the Mac, as a reference); Arabic: ClArTTS and the system voice.
3. **Listening check**: three native speakers per language rate each sentence 1 to 5 for "understandable" and
   "pleasant", and mark wrong readings (ezafe, numbers, dates). The sound files go to the owner and Geek; nothing is
   published.
4. **Bar**: tiny-ava is offered when the machine check stays under 15 % wrong words, the average "understandable" is
   ≥ 4 and no date or amount is read wrongly; the owner decides. Below the bar Persian Talk mode shows the answer as
   text and offers the computer's voice where there is one (macOS), with an honest note.

## 7. Latency budget

Measured from the end of the user's speech to the first sound of the answer, for a 5 s question and a 2-sentence
answer. The numbers are targets; the device jobs (§8) measure them.

| Stage | GPU PC (Topol: RTX 3060, 8 cores) | Strong PC, no GPU (8 threads, 16 GB) | Weak PC (4 cores, 8 GB) | Mac (Apple chip) |
|---|---|---|---|---|
| Speech to text (5 s of speech) | 1.0 s (small, CPU); 0.4 s (turbo on Vulkan, phase 3) | 1.7 s (small) | 0.6 s (base) to 1.7 s (small) | 1.2 s |
| Chat model: first sentence ready | 0.6 s | 3 s (4B model) | 6 s | 1.5 s |
| Text to speech: first sentence | 0.3 s | 0.6 s | 1.0 s | 0.4 s |
| **Target, speech end → first sound** | **≤ 2.5 s** | **≤ 5 s** | **≤ 9 s** | **≤ 3.5 s** |

What the plan does to stay inside the budget:

- The speech model is loaded when Talk mode opens (`POST /voice/prepare`), not when the user speaks.
- The chat model stays loaded (`model_stay.py`) and speech never asks Ollama to unload it.
- The voice is started with the first sentence; the next sentence is made while the first plays (`playParts`).
- Piper today starts a new process per part and loads the voice every time. Pull request J4 keeps one voice loaded in
  a resident worker per voice (closed after 5 minutes unused), and measures the gain.
- On a weak PC the heard text is shown at once, and "Answer by voice" can be off (text only) in the slow profile.

## 8. Tests

- **Unit tests in CI** (no network, no model): `tests/test_speech_engines.py` (registry, pick rules per language and
  hardware, capabilities answer), `tests/test_voice_api_engines.py`; frontend `voiceTurn.test.js` (every state change,
  barge-in, cancel, empty speech), `voiceLevel.test.js` (the interruption detector on synthetic levels), the sentence
  splitter for the first short part.
- **Accessibility**: the panel in `npm run a11y` (axe), keyboard only, screen reader names.
- **Device jobs** (Topol, Mac; sent to Geek as exact job descriptions): latency per stage with the real models, ten
  turns per language (de, en, fa, ar, tr, zh); false interruptions with loudspeakers and with headphones (20 answers
  each, a person stays silent, then interrupts 10 times); memory and graphics memory with the chat model loaded; no
  audio written to disk (folder watch on the temp, data and log folders).
- **Persian and Arabic listening test** (§6).

## 9. Live text while speaking (from the dictation design)

The detailed design is the owner's document of 25 December ("Design: live voice mode"). In short: an AudioWorklet sends
16 kHz PCM in 100 ms frames over a WebSocket (`POST /voice/live` gives a single-use ticket, sent as the first message,
never in the address); the engine decodes a sliding window with LocalAgreement-2 so committed words never change;
partial words are shown muted; the language is fixed on the first 2 s; a final pass with the user's model at the end.
Then voice corrections ("no, Tuesday, not Monday") and tapping a word to fix it, and the "clearer version" choice with
a program check that no name, number or date changed.

Prerequisite: uvicorn needs the `websockets` or `wsproto` package for a WebSocket; neither is in
`backend/requirements.txt` today. Adding it is a new dependency (licence, `THIRD-PARTY.md`, the engine package for
Windows and macOS) and gets its own small pull request first.

## 10. Accessibility

- Every state is shown as text and icon, never by colour alone: "Listening", "Writing down what you said", "Thinking",
  "Speaking", "Interrupted". The panel has `aria-live="polite"` for the heard text and the state.
- Captions always: what was heard and what is spoken stay readable in the chat (deaf and hard-of-hearing users, noisy
  rooms).
- Keyboard: Talk is reachable by Tab; space to talk (hold or tap mode), Esc to cancel, a shortcut to open Talk mode
  (Ctrl+Shift+Space, shown in the tooltip and in Help).
- Screen readers: when one is in use the spoken answer and the screen reader would talk over each other; Talk mode
  then offers "Answers as text only" and does not read the answer itself unless asked.
- Reduced motion: the level meter becomes a static indicator.
- Right to left: the panel mirrors for Arabic and Persian; heard text gets `dir="auto"` with isolation, so names and
  numbers stay in place.
- The voice speed (existing setting per voice) applies.

### 10.1 "You are talking to an AI" (EU AI Act, Art. 50(1))

The Commission's guidelines ask voice systems for a spoken statement at the start, reminders in long sessions, and a
truthful answer when the user asks whether they talk to a machine; a tone or a small label alone is not enough.
Talk mode therefore (wording and rules from line S, draft PR #1006, `spoken_start` and `voice_badge`):
- speaks "This is StarkLLM, an AI program on your computer." in the language of the app when a session starts,
  before the first "Listening", and writes it in the panel; with no voice for the language it writes the sentence
  and a short note instead;
- says it again after about ten minutes without speaking, and when the window comes back from the background after
  such a pause, never in the middle of an answer;
- shows the label "AI voice" while any answer is spoken (a tone alone is not enough);
- never uses a voice that sounds like a known person, and reads no feelings or intentions from the user's voice;
- leaves the answer to "Are you a person?" to the chat model, whose system prompt already says it is an AI assistant
  (to be checked in the J6 scenario run).
Pull request J11.

## 11. Privacy text

For Settings > Voice and the help page (all 11 languages):

> Talk mode runs on this computer. Your voice is turned into text here and is never sent anywhere. The recording stays
> in memory only while it is written down and is deleted right after; it is never saved. The answer is read aloud by a
> voice on this computer. The conversation is saved like a typed chat, unless you use a chat that is not saved.
> Speech models and voices are downloaded only when you agree, and only from the address shown.

For [privacy-network.md](../privacy-network.md): no new connection in phases 1–2; phase 3 adds the downloads of the new
speech models, each a feature of the network guard, made only after the user's yes.

## 12. Pull requests

Each one small, a draft, with its tests; Geek merges.

| # | Content | Depends on |
|---|---|---|
| J1 | this plan | – |
| J2 | `speech_engines.py`: interfaces, registry, pick rules, `GET /voice/engines`; Whisper and Piper as the first engines; tests | J1 |
| J3 | Talk mode, push to talk: `voiceTurn.js`, the voice panel, Settings > Voice (tap mode, check before sending, answer by voice), texts in 11 languages | J2 |
| J4 | faster first sound: resident Piper worker, short first part, a latency measurement tool for the device jobs | J3 |
| J5 | interrupting: by key always, by speaking with the level detector | J3 |
| J6 | spoken answers: the Talk-mode instruction, measured with `backend/scenarios` before and after | J3 |
| J7 | WebSocket dependency, then live text phase 1 (§9) | J2 |
| J8 | Persian and Arabic listening test: sentences, workflow, listening sheet | – |
| J9 | phase 3 engines: whisper.cpp helper (Vulkan, Metal), Vosk, nemotron (after its licence check is written down), as optional downloads | J2, owner's yes |
| J10 | Silero VAD for speech start and end, and smart-turn v3 to tell the end of a turn from a pause (hands-free turns, better interrupting); both ONNX, on the processor, optional download | J5, J7 |
| J11 | spoken "you are talking to an AI" notice at the start and in long sessions (§10.1), strings from line Q | J3, line Q |

## 13. Open questions

1. Persian voice: offer tiny-ava after the listening test, or wait for a better voice? (owner, after §6)
2. Should "Interrupt by speaking" be on by default where echo cancellation is reported? (after the device test)
3. nemotron: licence read and written down (§4.3); owner decided the training-data rule for speech recognition
   (NVIDIA's model yes, the Persian fine-tune no).
4. Live text (J7) in 2.10 or 2.11? (The WebSocket dependency is agreed: `websockets`, BSD-3-Clause.)
5. Talk mode in the unsaved chat by default? (line C's unsaved chat)
