# AI notices: where StarkLLM tells people that an AI is talking or writing

Design of 26 December 2026 (Line S). **Status: the owner chose to ship the notices on 26 Dec; a lawyer may adjust the
wording later.** Nothing here is announced or described as meeting the AI Act. The sources are in the desk research of
Line R (`eu-ai-act.md`, in the coordinator's notes folder; information, not advice from a lawyer). Article numbers below
are quoted from that report; the lawyer checks them.

What the Act asks, in two lines:

- **Art. 50(1):** a person who talks to an AI system is told that it is one, clearly and from the first contact, in
  words that fit the audience. Voice needs a spoken statement at the start.
- **Art. 50(2):** text, audio, image and video made by an AI system are marked in a machine-readable way and can be
  recognised as made by AI, as far as this is technically feasible. Translation, spelling and grammar fixes,
  dictation and text recognition are outside.

StarkLLM already shows several notices and marks (section 2). This design lists what is left, gives the words in all
11 languages ([ai-notices-wording.json](ai-notices-wording.json)) and says what is built first.

## 1. Rules for every notice

1. **Plain words, in the language of the app.** Not "uses LLMs" and not a vague "assistant". It says: an AI, not a person.
2. **Always visible where the user talks to the AI.** No close button, no "do not show again". The first-start screen,
   the tour and the guide can repeat it, but never replace the note at the message box.
3. **Not only a colour, a tone or an icon.** The words are there. A tone alone never counts as the notice for voice.
4. **Accessible.** The note is real text with `role="note"`, so a screen reader reads it when the user enters the area.
   It scales with the text size (85 to 200 percent), has the contrast of the theme (4.5 : 1) in every theme, wraps
   instead of being cut, and is mirrored for Arabic and Persian. The notice for voice is spoken by the voice itself
   and is also written on the screen.
5. **The marks hold no personal data.** A mark says "made by StarkLLM, AI", the program version, the model name and the
   time. Not the user's name, not the question, not the path. The visible line of an agent message names the user,
   because the user is the sender (section 3, surface 5).
6. **Switching the model never removes a notice or a mark.** The notice does not depend on the model.
7. **Nothing leaves the PC for a notice.** All of it is text in the app and in the files the user makes.

## 2. What exists today (checked on main, 26 December 2026)

| Surface | What is there | Where | Gap |
|---|---|---|---|
| Start page, first-start screen | A sentence: StarkLLM is an AI assistant, answers can contain mistakes | `StartPage.jsx`, `StartScreens.jsx` | Words say "assistant", not "not a person" |
| Chat, always | A note under the message box, with the small robot | `InputBar.jsx` (`aiNote`) | Same wording; no truthful answer when the user asks "are you a person?" |
| Chat export (Markdown, JSON, HTML, text) | Front matter and meta tags `ai-generated`, a visible line "Created with AI assistance (StarkLLM)" | `chatExport.js`, `chatExportActions.js` | No model name, no time of making in the mark |
| Word file | Properties (creator, keywords, comments) and a footer line | `backend/app/services/docx_export.py` | Same: no model, no custom properties |
| PDF file | Document information (producer, creator, keywords, subject), the line in the page | `desktop/export-pdf.js`, `desktop/pdf-info.js` | Same |
| Printable page | Meta tags, a footer line in the language of the user | `exportDocs.js` | Same |
| Reply letters | The visible line in the language of the letter | `reply_letters.py` (`AI_NOTE`) | The visible line is in eleven languages; the mark has no model name or time |
| Studio (briefing, podcast) | A note under the result; the saved Markdown has front matter | `StudioModal.jsx` | The saved file has no visible line |
| Read-aloud audio | A mark in the WAV file's info chunk and a response header | `voice_service.py`, `api/voice.py` | Live and read-aloud speech: no spoken or visible "AI voice" notice |
| Copy to clipboard | Nothing (text on the clipboard carries no metadata) | `ChatArea.jsx` | Open point, section 6 |
| Phone apps (Android, iOS) | The chats are answered on the PC; the apps show no AI note at the message box | `mobile/` | A note on both phones |
| Live voice (2.10, #978) | Not built yet | `line-j/plan` | Spoken notice at the start, badge, reminder |
| Agent (#985) | Not built yet | `line-i/safe-agent-design` | Label in every message sent outward |
| Proactive notices (line M) | Not built yet | | A label in front of every notice that comes by itself |

What is outside the duty and gets no mark: translations, spelling and grammar fixes, dictation, text recognition of a
scan, source code, short interface texts, the deadline cards that are counted by fixed code (the card says so itself).

## 3. The notices, by surface

The exact words are in [ai-notices-wording.json](ai-notices-wording.json), in 11 languages. English and German:

| # | Surface | English | Deutsch | Key |
|---|---|---|---|---|
| 1 | Chat, under the message box (replaces the current wording) | You are talking to an AI, not to a person. Answers can contain mistakes. | Sie sprechen mit einer KI, nicht mit einem Menschen. Antworten können Fehler enthalten. | `chat_note` |
| 2 | Live voice, spoken when a session starts, answer made on this computer | Hello, this is StarkLLM. I am an AI voice, not a person. I run on your computer. | Hallo, hier spricht StarkLLM. Ich bin eine KI-Stimme, kein Mensch. Ich arbeite auf Ihrem Computer. | `spoken_start` |
| 2a | Live voice, spoken instead when an online AI service makes or may make the answer | Hello, this is StarkLLM. I am an AI voice, not a person. My answers come from an online AI service. | Hallo, hier spricht StarkLLM. Ich bin eine KI-Stimme, kein Mensch. Meine Antworten kommen von einem KI-Dienst im Internet. | `spoken_start_online` |
| 2b | Live voice, written at the top of the panel for the whole session (a note for screen readers) | You are talking to a computer program (AI), not a person. Your voice stays on this computer. | Sie sprechen mit einem Computerprogramm (KI), nicht mit einem Menschen. Ihre Stimme bleibt auf diesem Computer. | `talk_panel` |
| 2c | Live voice, written after 2b with the places on the internet the words reach | Your words go to {list} and the answers come from there. | Ihre Worte gehen an {list}, und die Antworten kommen von dort. | `talk_panel_online` |
| 2d | Live voice, again after a pause of about ten minutes, a time in the background, or 30 minutes of unbroken talk | This is still StarkLLM, a computer program. | Hier spricht weiterhin StarkLLM, ein Computerprogramm. | `talk_reminder` |
| 3 | Live voice and read-aloud, visible label while the voice speaks (screen readers: "StarkLLM's AI voice is speaking") | Computer voice | Computerstimme | `voice_badge` |
| 4 | A message the agent writes for the user to send (mail, form text, chat on a third-party site), first or last line | Written with the help of StarkLLM, an AI assistant, on behalf of {name} | Mit Hilfe von StarkLLM (einer KI) im Auftrag von {name} geschrieben | `agent_outward_line` |
| 5 | Every notice StarkLLM shows by itself (reminders, morning summary), first words | StarkLLM (AI): … | StarkLLM (KI): … | `proactive_label` |
| 6 | Exported files and letters | Created with AI assistance (StarkLLM) (exists, eleven languages) | Mit KI-Unterstützung erstellt (StarkLLM) | `Created with AI assistance (StarkLLM)` |

### Surface by surface

**1. Chat (PC and phones).** The note stays at the message box (always seen when typing). The start screen keeps its
sentence. On the phones the same note goes under the message field (Line E for Android, strings below; iOS later through the coordinator, one string in the phone files).
New: the system prompt asks the model to say plainly that it is an AI program when the user asks whether it is a
person; this changes how answers are made, so it is measured with `backend/scenarios` before and after (AGENTS.md
rule 7) and is not part of the first pull request.

**2. Live voice (Line J).** At the start of a session the voice speaks `spoken_start` (or `spoken_start_online` when an
online AI service makes or may make the answer) in the language of the app, and `talk_panel` stays written in the
session window. After a pause of about ten minutes, when the session continues after the app was in the background, or
after 30 minutes of unbroken talk, `talk_reminder` is said and written. The written sentences are notes for screen
readers (`role="note"`), so they are read also when the voice is off. A visible badge (`voice_badge`) shows while the
voice speaks; screen readers name it "StarkLLM's AI voice is speaking".
Reading an answer aloud is a quicker form of the same: the badge is shown, no sentence is spoken before each answer.
No voice that sounds like a known real person. No emotion or intention is read from the voice (the report lists this
as a different kind of system with its own duties). The sentence is spoken with the voice chosen for the language of the
app; where no voice exists for that language, the sentence is shown in writing and a short message says why.

**3. Agent (Line I).** Every message that the agent writes for the user to send outward gets the line `agent_outward_line`
as its first or last line. It is on by default. The user sees it in the confirmation card, with the full text and the
recipient, and may edit or remove it before sending. The card says "You send this as yourself". If the line is removed,
the machine-readable mark (section 4) stays in what the program can mark. When the agent writes into a chat or form on a
third-party site where a person may read it at once, it either shows the line or does not take part. Everything the agent
sends still asks first (design of #985).

**4. Proactive notices (Line M).** A notice that comes without a question starts with `proactive_label`, then a colon.
Each has "Why am I seeing this?" and "Turn off this kind of notice". Facts only, no urgency words.

**5. Exports.** The visible line (surface 6) is in every export that has a page or a text body. The mark of section 4
is in every format that has a place for it. Both are made by one function per runtime (page, engine, desktop), and a test
in CI fails when an export path forgets one (section 4).

## 4. The mark (Art. 50(2)): what is written into a file

One record, the same in every format:

```
ai_generated   true
generator      StarkLLM <version>
model          the name of the model that wrote the text, for example qwen3:8b (not for mixed or translated text)
created        the time in UTC (ISO 8601, ending in Z)
kind           chat-answer | letter | summary | studio | audio
```

| Format | Where the record is written |
|---|---|
| Markdown | Front matter at the top of the file |
| JSON | Fields at the top level (`ai_generated`, `generator`, `model`, `created`, `kind`) |
| HTML and printable page | `<meta>` tags (`ai-generated`, `generator`, `starkllm-ai-note`) and the footer line |
| Word | Core properties (creator, keywords, comments) and custom properties for the five fields; a footer line |
| PDF | Document information (producer, creator, keywords, subject) and the custom entries; the footer line of the page |
| WAV | The info chunk, as today |
| Plain text | The last line of the file; no place for a machine-readable record |

Not marked: the clipboard (no place for metadata, see section 6), and the user's own typed text.

**A check that stays in CI.** A test builds every export format from a fixed chat with two different model names and
fails when a format has no mark or no visible line. This also covers the rule "switching the model never removes a mark".

**Local check of a file.** A later function "Is this file from StarkLLM?" reads the record and says in plain words
"made with StarkLLM's AI on <date>" or "no StarkLLM mark found". It runs on the PC. The result is readable by people and
needs no account. It is not part of the first pull requests.

**Signature.** The Code of Practice asks for signed, time-stamped metadata. For a local program the Code waives the
safe handling of the key. Open question for the lawyer and for Line I's safe: a signature made with a key that stays on
the PC proves only "unchanged since this PC made it". A first step without a signature is possible; a signed record can
follow.

## 5. Watermarking text with local open-weight models: feasibility note

The Code of Practice asks for an imperceptible watermark for free-form text above about 200 tokens, in addition to
metadata where the format allows. Metadata cannot travel with copied text. This note says what we know and what we have not
measured. **No measurement has been made yet.** The conclusion "technically feasible or not" is for the lawyer, with this
note as the file that shows how it was decided.

**What a watermark needs.** Most text watermarks change the choice of the next token while the model writes (a secret
key marks part of the vocabulary as preferred at each step), and a detector with the key counts how often the preferred
tokens occur. The method needs the program to take part in the choice of each token.

**What StarkLLM has.** The text is written by a model that the user chooses and that runs in Ollama (llama.cpp). The
chat sends a request and receives the finished tokens. As far as we know, the interfaces we use give no hook for a custom
choice of tokens, and a bias of single tokens is not offered by Ollama's interface; this must be re-checked against the
engine versions we ship before it is written into a decision.

| Option | What it would mean | Problems we see | Status |
|---|---|---|---|
| Key-based token bias during writing | Bring or patch a sampler in the engine | A fork of the engine to maintain on three systems; every model family and tokenizer (Persian, Arabic, Japanese) needs checking; quality loss on short or factual text (deadlines, amounts must stay exact); the detector needs the key, so only this PC could check | Not measured; the cost is high |
| Marking after the writing (change words) | A second pass that swaps words | Changes the text of letters and the dates and amounts in them; against the rule that the program does not change what the model said without showing it | Rejected |
| Invisible characters in the text | Hidden Unicode marks | Removed by any editor or copy tool; confuses screen readers; our own checks treat hidden characters in text as suspicious | Rejected |
| Metadata and a visible line in every file; a local record of the files StarkLLM made (hash and time, kept on this PC only) | What section 4 says | Does not travel with copied text; a local record is private to the PC | Planned; the realistic path |
| A local "check a file" function | Section 4 | Detects only what carries the mark | Planned |

Constraints for any watermark: the user may use any open-weight model; mixed human and AI text; translation or
paraphrase removes a watermark; most answers of StarkLLM are shorter than 200 tokens; letters need exact figures and names.

**Plan for the gap analysis (not done):** (1) read the interfaces of the shipped engine versions for a sampler hook;
(2) if a hook exists, measure quality on the everyday kit in ten languages with and without it, and detection after a copy,
a translation and a paraphrase; (3) write the result as a short public file, with the gap against each measure of the Code;
(4) the owner decides whether to sign the Code or to document by other means (question Q12 of the report).

## 6. Open points

- **Clipboard (owner decides; not built).** Today a copied answer carries no mark. A visible line added to every copy
  would annoy users and break letters pasted into a mail. Options:

  | Option | What the user sees | Cost |
  |---|---|---|
  | A. Plain copy stays plain (today) | Nothing changes | The measures are the note at the message box and the marked exports |
  | B. Plain copy stays plain, plus a second entry "Copy with AI note" | One extra menu entry; the copy ends with the line "Created with AI assistance (StarkLLM)" | One string in 11 languages; the user chooses |
  | C. Every copy ends with the line | Always a line | Breaks letters and mails; users delete it |
  | D. Setting "Add the AI note when I copy" (off by default) | A switch in Settings | One setting and its text in 11 languages |

  Proposal: B (with D as a later step if users ask). The owner decides; the lawyer is asked whether A is enough
  (question in the summary). Nothing is built until both have answered.
- **"Created with AI assistance".** Fits an answer that the user edits; for a text that is fully written by the model
  "Written by AI" may be the more exact wording. Only the first exists today; if the lawyer prefers
  "Written by AI", we add it to the wording file in 11 languages and change the line.
- **Read-aloud.** The report asks whether reading text aloud in a generic voice needs a mark, and whether live speech
  that is not saved is covered by the exception for content that is consumed at once. Until answered: label while
  speaking, mark on every saved audio file.
- Questions for the lawyer: [ai-notices-lawyer-summary.md](ai-notices-lawyer-summary.md).

## 7. Order of work

| Step | What | Who | State |
|---|---|---|---|
| 1 | This design and the wording file | Line S | this pull request |
| 2 | Chat note: new wording in 11 languages, `role="note"`, phone note texts | Line S (PC), Lines E and F (phones) | next pull request |
| 3 | One mark function; model, time and kind in every export; the CI test; visible line in the saved Studio file | Line S | next pull request |
| 4 | Spoken start, badge, reminder | Line J, with `spoken_start` and `voice_badge` | owner chose to ship 26 Dec; lawyer may adjust the wording later |
| 5 | Outward line and the card text | Line I, with `agent_outward_line` | after the wording is read |
| 6 | Label of proactive notices | Line M, with `proactive_label` | when Line M builds notices |
| 7 | Truthful answer to "are you a person?" in the system prompt, measured | Line J for Talk mode (#1054, measured with backend/scenarios); Line B with Line S for typed chat | Talk mode: waits for the measurement |
| 8 | "Is this file from StarkLLM?" | Line S | later |
| 9 | Feasibility measurements for a text watermark; gap analysis against the Code | Line S | later, after the lawyer's first answer |

Every text is in all 11 languages before a pull request is ready (AGENTS.md rule 1). The owner chose to ship the notices on
26 Dec; a lawyer may adjust the wording later.
