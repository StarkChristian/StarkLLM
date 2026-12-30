# Talk mode on phones and tablets: design

Status: draft for review, 30 December 2026. The owner asked for this design on the same day. Nothing here is built, no
version is set, and nothing comes before 2.10. Building it is a separate decision (section 11). On the evening of
30 December the owner agreed with the proposals; which questions that answers is in section 11.

Base: the plan for live voice on the computer (`docs/design/live-voice.md`, pull request #978) and Talk mode as it is
in main. That plan leaves voice on the phones out; this document fills the gap. Related:
[phone-anywhere.md](phone-anywhere.md), [ai-notices.md](ai-notices.md), [reading-aloud.md](../reading-aloud.md),
[dictation-languages.md](../dictation-languages.md).

## 1. In short

- The phone becomes the microphone and the speaker. The PC does the rest, as it does for Talk mode on the computer.
- **Speech to text: on the PC.** The phones already do this for dictation, at home and away.
- **The voice of the answer: the PC's voice first.** The phone's own voice is the second choice, only when it works
  without the internet, and the user is told.
- **Hold to speak first**, with a button to interrupt. Interrupting by speaking comes later, after tests on real phones.
- **Only while the app is open and in front.** No microphone in the background, no wake word.
- The phone needs three more calls to the PC, all at the level "Ask only" (section 6). This is a change to what a phone
  may do and needs its own yes.

## 2. What is there today

| | Android | iPhone and iPad |
|---|---|---|
| Recording | hold the microphone; Ogg/Opus, 16 kHz, 24 kbit/s | hold the microphone; AAC, 16 kHz, 32 kbit/s |
| Speech to text | on the PC (`/voice/transcribe`, `/again`, `/done`) | the same |
| Text | goes into the message field; the user sends it | the same |
| Answer | arrives piece by piece as text | the same |
| Reading aloud, Talk panel, interrupting | none | none |
| In the background | a short service keeps an answer coming in (`AnswerService`) | a recording is cancelled when the app leaves the front |

So a phone can ask by voice today, but it cannot hold a conversation.

## 3. What the user gets

A Talk button next to the microphone opens a panel over the chat:

1. The app shows and speaks the AI notice (section 7).
2. The user holds the button, speaks and lets go. The text appears as "Sending in a moment: …" with Cancel.
3. The answer is written in the chat and read aloud part by part while it is still being written.
4. Pressing the button while the voice speaks stops the voice and the answer, and listens again.
5. The conversation is an ordinary chat on the PC.

Kept from the computer: "Tap to start and stop", "Always confirm before sending", "Read answers aloud", the offer to read
the rest of a long answer, "Nothing was heard", and one answer at a time in a chat. Everything spoken is also there as text.

On tablets and unfolded phones the panel is a strip above the message field, as wide as the field. On phones it is a
sheet at the bottom with a large button. The latest text stays visible above it.

## 4. Speech to text: phone or PC?

| | On the PC (chosen) | On the phone |
|---|---|---|
| Languages | the user's languages and the choice among them, as in dictation | depends on the phone, its version and downloaded languages |
| Privacy | the recording goes only to the user's own PC, encrypted end to end | stays on the phone only with the on-device recognisers; the usual ones may use Apple's or Google's servers |
| Same result everywhere | yes: same model, same filter for silence, same names | no: every maker differs |
| Data away from home | about 3 to 4 KB per second of speech | none |
| Time | sending the recording and the PC's work come after letting go | can show words while the user speaks |
| Work | none on the engine | a new recogniser per system, with its own tests |

**Decision proposed: the PC.** A 5-second question is about 15 to 20 KB, so the network is not the slow part.

**Live words** (the text appears while the user speaks) are a later step. There are two ways:

1. On the PC, which already makes them for the computer (`voice_live.py`, a WebSocket). The phone link drops `Upgrade`
   today (`phonelink.js`, `HOP_HEADERS`), so it would have to learn to carry that connection. Speech stays on the
   user's own devices and every phone gets the same result. This way is looked at first.
2. On the phone, under strict conditions. Android: `SpeechRecognizer.createOnDeviceSpeechRecognizer` (Android 12 and
   later; the app supports Android 10). Its documentation already marks it as due to be replaced by
   `EXTRA_PREFER_OFFLINE`, whose name speaks of a preference and not of a promise. iOS: `requiresOnDeviceRecognition`
   together with `supportsOnDeviceRecognition`. A recogniser that may send sound to a server is never used.

## 5. The voice of the answer: phone or PC?

| | The PC's voice (chosen first) | The phone's own voice |
|---|---|---|
| Privacy | made on the user's PC | iOS: the system's voices. Android: the text goes to the phone's speech program, a separate app that may be online |
| Languages | English and German in the setup; Chinese, Spanish, Arabic, French, Italian and Turkish after the user fetched them; none for the other six | what the phone has; differs per phone |
| Sound | the same voice as on the computer | differs per phone |
| Mark "made by AI" in the sound | yes (`mark_ai_generated`) | not possible; the label on the screen remains |
| Data away from home | about 44 KB per second, 2.6 MB per minute as WAV | none |
| What a phone may do | needs the new calls of section 6 | nothing new |
| PC under load | one more task while the chat model writes | none |

**Order proposed,** the same as on the computer ([reading-aloud.md](../reading-aloud.md), rule 3):

1. The PC's voice for the language of the text.
2. The phone's own voice for exactly that language, if it works without the internet. On Android a voice counts only when
   `Voice.isNetworkConnectionRequired()` is false and it is installed. The first time, the app says that the phone's
   voice reads, and on Android which program that is. The user can turn it off.
3. No voice: the answer stays text, with one sentence that says why.

**For six of the fourteen app languages the PC has no voice to offer:** Portuguese, Japanese, Russian, Hindi and
Indonesian have none, and the Persian one is built but not offered. There, step 2 or 3 is the normal case and not the
exception.

**How sure "without the internet" is:**

- Android: `isNetworkConnectionRequired()` and the "not installed" mark are what the speech program says about itself.
  The app can name the program (`getDefaultEngine()`), but cannot check it.
- iOS: Apple's pages on `AVSpeechSynthesizer` and `AVSpeechSynthesisVoice` do not say whether speech is made on the
  device, and we found no property that tells. Before iOS uses this step, it is tested in flight mode, and the text
  the user sees promises no more than we know.

That is why the PC's voice comes first and the phone's voice is announced.

**Less data.** 2.6 MB per minute is too much for a mobile connection that is paid by volume. Before Talk works away from
home, the PC should send compressed speech (Opus or AAC, about 24 to 32 kbit/s, some 0.2 MB per minute). The engine has
no such encoder in this path today; which one, its licence and its size are open. Until then: WAV on the home network,
and away from home only after the user agreed to the amount. The machine-readable AI mark must survive the compression.

## 6. The connection

Turn-based Talk needs only ordinary requests, like dictation. There is no permanent sound stream.

```
phone: record ─► POST /voice/transcribe ─► "Sending in a moment" ─► POST /chat (text comes in pieces)
                                                                      │ every finished part
speaker ◄── play in order ◄── POST /voice/synthesize ◄────────────────┘
```

New calls for a phone (`desktop/phonelink.js`, `ALLOWED`), all at the level "ask":

| Call | For | Limits proposed |
|---|---|---|
| `POST /voice/synthesize` | the sound of one part | at most 1,000 characters, 2 at a time per phone, only the fields text, voice and language |
| `GET /voice/voices` | which languages have a voice | none |
| `POST /voice/prepare` | load the speech model when Talk opens | must not start a download: today it loads "base" even when that model is not on the PC yet, which may fetch it |

"Ask" is enough: a phone at that level already reads the answers and sends recordings. The limits protect the PC, because
the engine sets none for the length of a text today. They fit what Talk sends: a part has at most about 320 characters,
and one part is made ahead while another plays. Each call writes a short temporary file on the PC, so there is also a
limit for each account; two phones of one account must not double the load. Fetching voices or speech models stays on the computer.

**Which way.** At home the phone uses the home network. Away from home it prefers the direct connection; the relay is
the fallback, as for everything else. The relay sees only encrypted bytes. Its limits (200 MB per minute and 60 new
connections per minute for each PC) are far above one conversation.

**New connections cost time.** Android keeps an idle connection for 20 seconds. After a pause in the conversation the
next turn builds a new one, through the relay in several steps. While the Talk panel is open, the connection should be
kept or opened as soon as the button is pressed.

**When it breaks.** The recording is sent once and never twice as a question. If the connection drops before the text is
back, the app says so and offers "Send again" for as long as the recording is in memory. If it drops while the voice
speaks, the parts already there are played, the answer stays on the PC, and the app says what happened. A dropped
connection never looks like a finished answer.

## 7. The AI notice

The rules of [ai-notices.md](ai-notices.md) apply: spoken at the start, written in the panel, a label while the voice
speaks, and a reminder after about ten minutes of pause, after time in the background, or after 30 minutes of
unbroken talk. If no voice exists for the language, the notice is written.

What fits and what does not:

| Text today | On a phone |
|---|---|
| "Hello, this is StarkLLM. I am an AI voice, not a person. I run on your computer." | true: the AI runs on the user's computer |
| "You are talking to a computer program (AI), not a person. Your voice stays on this computer." | **wrong**: the voice goes from the phone to the user's computer. A new text is needed |
| "Computer voice" | fits both voices |

Proposal for the panel, not yet reviewed: "You are talking to a computer program (AI), not a person. Your voice goes only
to your own computer." With an online model the second sentence of the computer version follows ("Your words go to …").
The phone must learn from the PC whether an online service may answer; today a phone may not choose a cloud model.

Line S reviews the wording, then the lawyer, then it is translated into all languages. **Nothing ships before that.**
The microphone texts that the systems show ("only while you record with the microphone button") are checked as well.

## 8. Android

- **Recording:** the existing `Dictation` recorder. Hold to speak needs no change to it.
- **Playing:** Media3 or `MediaPlayer` from memory; parts are queued without gaps. Audio focus is requested; a call or
  another player pauses or ends the voice. Since the app targets Android 15 or later, it gets the focus only while it
  is in front or runs a foreground service, which fits "only while the app is open". Bluetooth and wired headphones follow the system.
- **The phone's voice:** `TextToSpeech`, only with the check of section 5. Long parts are cut at
  `getMaxSpeechInputLength()`.
- **Staying alive:** Talk ends when the app leaves the front. The running answer still arrives through `AnswerService`.
  A microphone service in the background is not planned.
- **Interrupting by speaking (later):** recording with `VOICE_COMMUNICATION` and `AcousticEchoCanceler` where the phone
  has one. Phones differ, so it stays off until a phone passed the test, or with headphones.
- **Fold and tablet:** folding or turning keeps the conversation and stops no sound (Z Flip and tablet are test devices).
- **TalkBack:** its speech and the answer must not talk over each other. When TalkBack is on, answers are text by
  default, and the button offers "start" and "stop" instead of holding.

## 9. iPhone and iPad

- **Recording:** the existing recorder. Its audio session is record-only today; Talk needs `playAndRecord`, held for the
  whole conversation, so that no part is lost while switching.
- **Playing:** `AVAudioEngine` or a queue of `AVAudioPlayer`; the loudspeaker without headphones,
  otherwise the headphones. The option `defaultToSpeaker` alone is not enough: by Apple's description it stays on the
  loudspeaker even with headphones connected. The app has to follow the connected device itself.
- **The silent switch:** with `playAndRecord` the voice is heard although the phone is on silent. The user opened Talk on
  purpose, so this is accepted, but the panel has a visible button to mute the voice.
- **The phone's voice:** `AVSpeechSynthesizer`, for the languages that have a voice installed.
- **Interruptions:** a call or another interruption by the system ends the recording and stops the voice; the panel
  returns to rest and does not go on by itself. iOS 27 reports this in a new way and calls the old notification
  outdated; the app supports iOS 17 and later, so it needs both.
- **Staying alive:** Talk ends when the app leaves the front. No `audio` background mode is requested.
- **Interrupting by speaking (later):** Apple's voice processing (`setVoiceProcessingEnabled`), tested on real devices;
  the simulator says nothing about echo. Apple's page does not say whether it can be switched while sound is running.
- **VoiceOver:** as TalkBack above. `HoldToTalk` already has start and stop actions.
- **iPad:** the strip layout, the space bar of a connected keyboard to speak, Esc to stop.
- **App Store:** the microphone text and the privacy answers are checked again. The iPhone app on a Mac offers no Talk;
  the computer has its own.

**Interrupting by speaking, for both systems.** On the computer StarkLLM compares the microphone with the loudness of
its own voice, which it knows for every 20 ms before it plays (`voiceEcho.js`). On a phone this works with the PC's voice,
and with compressed sound if the loudness is taken from the decoded sound. It does not work with the phone's own voice;
there only the plain level rule is left (`voiceLevel.js`), which in practice needs headphones. The systems' echo
cancellation is a separate layer. Whether it also removes sound that is played as ordinary media differs between phones
and is part of the tests on real devices.

## 10. Speed and tests

Measured on 30 December on the Mac itself (not a phone): test copy of 2.9.2, qwen3:8b, speech model "base", English,
short questions: 3.2 to 3.3 s from letting go to the first sound in ten turns. 1.5 s of that is the pause with Cancel.
Long answers started after about 5 to 8 s. For phones **no numbers exist yet**, at home, direct or through the relay.

Targets for the first version, to be corrected after measuring: at home at most 1 s slower than the computer, away at
most 2 s slower.

Before building (nothing new is needed for this):

1. Dictation on the Z Flip and the tablet, at home and through the relay: time to the text and to the first words of
   the answer, in English, German and Persian (test block V1 to V8, slot to be named by the coordinator).
2. The time for one short answer part as WAV over the three ways, with a test tool and a test copy.

For each pull request: unit tests for the order of voices, the queue, stopping, dropped connections and the limits of
section 6, and a test that a phone without a pairing or with other fields gets nothing.

On real devices: ten turns in a row; stopping within 200 ms; a call in the middle; folding; headphones in and out; the
connection cut while recording and while speaking; TalkBack and VoiceOver; battery and warmth after ten minutes; and
that no recording or speech file is left on the phone.

Known problems that also affect phones (found on the computer on 30 December, taken by Line J): an English answer that
starts like an invoice gets no voice; addresses starting with "www." are read aloud; after changing the chat the next
answer can wait more than 30 s; "Send when I stop speaking" sent too early in 2 of 5 pauses. The phones need the same
rules for cutting and cleaning the text, so these are fixed first.

**One set of rules, three apps.** Which language a text has, what is not read, and where a part ends lives in the page's
JavaScript today (`speech.js`, `speakable.js`, `playParts.js`). Copies in Kotlin and Swift would drift apart. Proposal: a
shared file of examples (text in, parts out) that all three test suites must pass. The alternative is one call to the
PC that returns the parts; it adds a step in the connection.

## 11. Order of work and decisions

| Step | Content | Depends on |
|---|---|---|
| P0 | Measure (section 10) | a slot with the owner's phones |
| P1 | Shared examples for cutting and cleaning the text | Line J's fixes |
| P2 | PC: the three calls with their limits | the owner's and the coordinator's yes to section 6 |
| P3 | Notice texts for phones | Line S, lawyer, translations |
| P4 | Android: hold to speak, reading aloud, interrupting with the button | P1 to P3 |
| P5 | iPhone and iPad: the same | P1 to P3 |
| P6 | Compressed speech, then Talk away from home for everyone | the choice of an encoder |
| P7 | Later: interrupting by speaking, live words | tests on real phones |

Agreed by the owner on 30 December 2026 ("I agree with you"):

- The PC's voice first, the phone's own voice second.
- A phone at "Ask only" may have answers read by the PC. The change to the phone link still comes as its own pull
  request with the limits of section 6.

Open, because the draft made no proposal for them:

1. Whether and for which version it is built.
2. Whether the first version works only at home or also away from home. Proposal now: **at home first**, away from home
   as soon as the speech is compressed (P6).

Not planned: a wake word, listening in the background, phone calls, voices that imitate a person, any cloud service for
speech.

## 12. Sources and what is not checked

- Code read on main 914894d2f: `desktop/phonelink.js`, `backend/app/api/voice.py`, `voice_live.py`, `relay/server.js`,
  the recorders of both phone apps, `useTalkMode.js`, `playParts.js`.
- The choice of a chain instead of one speech model: `live-voice.md` 2.0 (#978). Line R's research on open full-duplex
  models was not at hand for this draft. Echo handling on the computer: Line J (`voiceEcho.js`, `voiceLevel.js`), who
  also reviewed sections 4 to 6.
- Points on the connection: Line N.
- Android and Apple: the statements on voices, recognisers, audio focus, the silent switch and interruptions were
  compared with the official reference pages on 30 December 2026. Where a page does not settle a point, the text says so.
- **Not tested:** nothing here was tried on a phone, neither the phones' own voices nor echo cancellation nor the audio
  sessions.
- The sizes are calculated from the settings: 22,050 samples per second with 16 bits for the PC's voice, 24 and
  32 kbit/s for the recordings.
