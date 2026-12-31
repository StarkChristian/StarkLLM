# StarkLLM roadmap

Updated 31 December 2026 (decisions for 2.11 added at the end of the owner's decisions). This is the one roadmap. It replaces the version of 25 December 2026. Versions 2.8.1 to 2.8.5 and
**2.9.0** are published (see [RELEASE_NOTES.md](../RELEASE_NOTES.md)), so their phases are no longer listed here as work to do.

2.9.0 was published on 25 December 2026 for Windows together with the first public Mac version. Android and iOS follow, each device
keeps testing and preparing in the meantime. No invitations to real users, campaigns or public posts until the owner says so.

**The order of the versions:** 2.9.2 → stability → 2.10, ears and language → 2.11, the safe agent → eyes → memory → everywhere. The relay in the EU is set up before the phone
apps are public. A new language goes out with each update, one at a time.

**The owner's decisions of 25 December 2026**

1. Live voice is the main feature of 2.10, together with the language of the answer (ears and language). After it, in 2.11, the main focus is
   the safe agent (an agent that asks before it acts). The other lines go on in parallel.
2. The agent works only in StarkLLM's own browser and in connected apps, and asks before every sending, payment and deletion.
   It never types a password or a secret.
3. The technical design of the safe agent is written now, beside the work on 2.10. Its code lives on branches until the design is agreed.
4. The limit of eight helpers at the same time is removed. Every line works in its own chat, so that the memory of each chat stays small.

**More decisions of the owner (25 and 26 December 2026)**

5. A quick **2.9.1** comes before 2.10, with two fixes: a paying step in a web task is always the user's own, and answers from documents and web search are marked correctly.
6. The whole app, its help, the website and the phone apps say "computer", not "PC". "PC" stays only where something is for Windows only.
7. The privacy promise reads "StarkLLM sends nothing unless you turn on an online feature", and the few exceptions are named on the same
   page. On the phones it reads "No cloud account". No absolute word is used without its exceptions.
8. Text that the AI made is marked in the open: a visible line and the fields model, time and kind on every export and every copy.
   A public note says why there is no hidden mark in text yet; a test of a text watermark comes later, with an engine that allows it.
   For live speech a hidden mark is tested; the voice says at the start that it is a computer voice and not a person, and the screen always says "Computer voice".
9. The legal action cards: an agent reviews them now, and a lawyer reads them before a stable release switches them on for everyone.
10. Persian speech stays on Whisper in 2.10. A speech model whose training audio was taken from videos or films without clear rights is not used.
11. The relay that introduces the phone to the computer runs on a server in the EU before the phone apps are public.
12. Each update brings one new language: Russian, then Hindi, then Indonesian.
13. Two new items (26 December): in 2.10 a label next to each model in the model list that says whether it fits this computer; in 2.11 a side-by-side comparison of two models on the same question. Both work on the computer itself.

**More decisions of the owner (31 December 2026, for 2.11)**

14. **TinyASR is the speech engine of 2.11** for Talk and dictation on the computer, and for the phone apps. In the measurement it makes
    7.5 % word errors over 15 languages (whisper base 36.9 %, small 18.2 %, large-v3-turbo 8.2 %), and it writes down 0.06 to 0.5 seconds after
    the user lets go. Each step is tested before it goes out; nothing of it reaches main before 2.10 is published. The plan was
    written by line J, with the measurements.
15. **Whisper stays as a fallback.** Where a TinyASR pack for the language is here, whisper base is no longer fetched on first use. Whisper is
    fetched only for a language without a pack, for the English noise fallback, or when the user chooses it.
16. **Noise fallback.** English with room noise is the weak spot of TinyASR (22 % errors against 6 to 9 % for whisper small or turbo). When the
    room is noisy, StarkLLM uses whisper small or large-v3-turbo for English and large-v3-turbo for German, below about 15 dB of difference between
    the speech and the room, and only when that whisper model is already on the computer. No model is fetched for the fallback. For Persian,
    Arabic and the other languages there is no fallback: TinyASR stays at 7 % or below in noise.
17. **Packs** come only from Hugging Face, at a pinned revision, with a SHA-256 for every file, and the user agrees before they are downloaded.
    The phone apps always recognise speech on the phone itself: the sound never leaves the phone.
18. **Decided (31 December, the owner):** CC BY is clear rights. The training audio of TinyASR comes from a public set of videos with a
    free licence (YODAS v3, CC BY 3.0), so decision 10 does not stop it: TinyASR stays in 2.11, and Persian may move to it after its
    own tests. YODAS v3 is named with its licence in the licence list of the app (line J adds the credit with its change).
    **Still open, for the owner:** where the sound goes on a phone without the pack after "not now" (nowhere, or to the user's own
    computer as in 2.10).
19. **Ukrainian** is the one new language of 2.11 (29 December): one language per update, so Portuguese, Russian, ..., then Ukrainian. It means the
    whole app (desktop, Android, iPhone), and the help pages. Line D translates. Line B ran Ukrainian through the answer-quality
    test (StarkEval R4) under the no-loss rule on 31 December, so the model side is ready.
20. **The reading stack goes out with 2.11, not 2.10.** Line L has three held changes that merge in this order: grainy and noisy photos (#1264),
    other scripts, Chinese and Japanese (#1268: facts found 343 to 477 of 644, none lost), and Chinese no longer read as Japanese (#1245).
    A combined measurement of the three runs first, then the merge order is fixed.

**No fixed dates.** The steps have an order, not a deadline. A step ends when its items are done and verified.
Nothing is published before the owner has seen all changes and the working preview of the website and has agreed.

Marks: **[published]** in a version that users can install · **[main]** built and merged, not published yet · **[work]** a pull request
or a measurement is open · **[planned]** agreed, not started · **[design]** a design first, then the owner's decision, then the code.

## The order of the steps

| Step | Subject | In which version |
|---|---|---|
| – | Quick fixes: 2.9.1 is published (a paying step in a web task is always the user's own; answers from documents and web search are marked correctly). 2.9.2: n8n runs always ask, and web tasks say which steps are the user's own | 2.9.1 (published), 2.9.2 |
| – | Stability: before new features, fixing crashes, engine restarts, and update and install problems on all devices | after 2.9.2, before 2.10 |
| 1 | Ears and language: live voice, speed, the model chosen by the language of the message, one new language, a label for each model that says whether it fits this computer. With it: "computer" instead of "PC", the privacy promise, the AI marks, hints before deadlines, PDF forms, the legal action cards | 2.10 |
| 2 | The safe agent: permissions page and activity log, the confirmation card, the stop at paying steps, a preview of jobs (off by default), then the multi-step agent, routines, deep research; two models side by side | 2.11 (design agreed; the stop at paying steps and the questions of n8n are in 2.9.1 and 2.9.2 already) |
| 3 | Eyes: guided scan and scanner button, a letter photographed with the phone, measuring vision models | after 2.11 |
| 4 | Memory and proactive help: calendar of deadlines, what StarkLLM knows about me, reminders on the phone while the computer is off | after step 3 |
| 5 | Everywhere: the phone away from home with a direct, encrypted connection; fully two-way voice | after step 4 |
| 6 | Groups of agents: one model writes, a second one checks; an own model only by a joint decision | later |

Android, iPhone and iPad and the Mac go on beside these steps (see "Devices"). The lines of work are listed at the end of this file.

## Published: version 2.9.0 (25 December 2026)

Windows 2.9.0 and the first public Mac version (the former steps 1 and 3 of this file). The full list is in the release notes.

- [published] Answers: in the language of the question; models offered by language; dates are counted by code, also in the Persian calendar;
  long chats keep their facts; one letter, one answer; a safety line when a pasted message asks for money, a code or a click;
  notice before the end of a contract.
- [published] Memory: what StarkLLM knows about the user is readable, can be changed and deleted, and can be switched off per workspace.
  Only the user writes to it.
- [published] Documents: saved e-mails with their attachments (#415), tables of a PDF with a preview and as CSV or Excel (#409),
  long documents show their progress, scans that are hard to read say so.
- [published] Models: one data file for the model list, every card shows its model id (#848); a closed section for uncensored models,
  never chosen automatically; the mark "Cloud" for a model that runs on Ollama's servers.
- [published] Voice: dictation in the languages the user speaks, reading aloud with one voice per language.
- [published] Look and use: settings with ten pages and a search, trash that only the user empties, "Open with StarkLLM", text size from 85
  to 200 percent and a choice of fonts, browser with tabs, the badge "connected, offline or confidential", Portuguese as the 11th language.
- [published] Slow computers: an answer that takes too long is not lost; shorter prompts for knowledge-base questions on small computers.
- [published] Mac: signed and notarised disk image for Apple silicon, macOS 15 or newer, built on GitHub. No unsigned version for users,
  never advice to get round the protection of macOS. Notice of a new version with a link to the download page (#850).
  The app starts even when the keychain asks or refuses.
- [published] Android and phone: the new chat page, "Today" as the start page, the side menu, tablet view, language switch before pairing.
- Not on the Mac in this version, and said so on the website: terminal, web tasks, connections that start a program, update inside the app.

## Published: version 2.9.1 (26 December 2026), one quick fix

- [published] **A paying step is always the user's own.** A web task never takes a step that pays, orders or sends money: it stops, shows
  the step and the user does it. The fix for the published version is on the branch of 2.9.x (#1035, version 2.9.1), the same fix for main is #1036.
- [published] The page itself decides too whether a step pays: on a checkout page, an order review that shows a stored card or a total with a
  way to pay, and a form that moves money, no button that acts is pressed.
- [published] **Marked answers.** Answers from documents and web search are marked correctly again (#1039).
- Nothing else goes into 2.9.1. The release notes are in English, as for 2.8.5; the phone apps are not changed.
- The release checklist applies as for every version. Nothing is published before the owner has seen the changes and agreed.

## Next: version 2.9.2

- [main] **n8n runs always ask.** StarkLLM asks before it runs an n8n workflow and before it test-runs one, every time; the question says
  what will happen. A test run keeps StarkLLM's own test data (#1072, merged into the 2.9.x branch).
- [main] **Web tasks say which steps are the user's own.** The text under the input and the question for a click that might pay say that paying,
  buying, money transfers and signing in are the user's own steps (#1077, merged into the 2.9.x branch). [main] The help line says the same (#1081, merged into the 2.9.x branch).
- [main] The version number and the release notes (#1086, merged into the 2.9.x branch). What is left for 2.9.2 is the release itself, by the checklist.
- Nothing else goes into 2.9.2: texts and questions only, no change to how answers are made. The release notes are in English.
  The release checklist applies as for every version.

## Next: stability

- [planned] **Before new features:** fixing crashes, engine restarts, and update and install problems on all devices (computer, Android, iPhone and iPad).
  Stability comes first: the features of 2.10 start when these are fixed and measured, not before.
- Texts, questions and small fixes only; no change to how answers are made. Each fix has the test that would have caught it, and the release
  checklist applies as for every version.

## Open items from 2.9.0

These go on beside the steps. Each one is finished and measured on its own; none of them holds back a version.

### Answers and long chats

- [work] Such questions no longer swap models back and forth on a small computer (#894).
- [planned] Lucy suggests a new chat with a summary when a chat gets long.
- [planned] Deadlines: a last day written as a date, more plain contracts, the Persian and Arabic wordings, a third independent test set.
  [work] A discount's end is not the contract's end (#918).
- [work] "in my flat" in a letter must not switch to the documents only (#916).
- [work] The weekday of a Solar Hijri date is worked out by the app, in plain chat too (#915).
- [work] Fewer false scam warnings (#570): a question whether a letter is phishing or fake counts as a scam question in every
  language (#914). The warning never says "safe", and the Japanese note about known contacts does not stand under genuine letters.
- The answer faults #592, #633, #663, #664 and #667 have their fixes in main. They stay open until a measured rerun confirms each one;
  only then are they closed.

### Pictures, scans and handwriting

- [work] Test bank for poor scans and handwriting (#838). [planned] Real handwriting in it, notes in the margin.
- [planned] Compare the text recognition with a picture model and mark the differences.
- [planned] Barcodes and QR codes: not read at all today. Crooked photos and scans with a low resolution. For complex documents the
  quality is measured first, then decided.

### Models

- [work] The final list of recommended models, one for every size of graphics card, chosen by our own measurements. Old models
  that were never measured leave the recommendation; installed models are never removed or replaced by the app.
- [work] Uncensored models: one model for every size of graphics card. Never chosen automatically and never recommended. The
  confirmations before sending, paying and deleting stay. The section's texts are provisional until the owner agrees.
- Shared models are installed and deleted by the administrator only. `dolphin3` may stay the automatic choice on a computer with little memory.
- [planned] New models are checked regularly with the same test (languages, documents, pictures, tools, speed, licence). One replaces
  a current one only when it is better and in no language worse, and the owner agrees.
- [planned] The ranking knows new model families (Qwen 4, Qwen 3.8). The same defaults for Docker, the README and the app.
- [planned] The first start names the size of the model before the download; the health page names the model that is really used.
- [planned] A better model for Arabic and Japanese (qwen3 instead of gemma3): the owner decides after our measurement.

### Look, settings and everyday use

- [work] Persian voice, as loud as the others (#836). [planned] Fixed word pairs, the place for the voice files.
- [planned] Check that Persian and Arabic see the offer of the larger speech model at the first use of the microphone, with the note
  that it takes longer.
- [planned] Every option in every language, including the notifications of the backup. The offline page leads to Settings.
- [planned] "Lucy by StarkLLM" as the one wording in the app and on the website. One button for privacy with three levels that says what each
  level turns off. Check the small findings of 2.8.1 again (deleting a workspace, cut titles, direction of source labels).
- [planned] Long chats stay fast while an answer is written (#741). Reading long documents no longer loads the model for every page.
- [planned] Backup: the right number of documents; a new workspace opens while a backup runs.
- [work] The guide and the help of every version are updated in all languages (2.9.0: #917, and again after the release).
  Release notes and the list of third-party parts (#910).

### Connections, n8n and web tasks

- [planned] Every one of the 13 connections is tested with its real app and labelled "tested with version …"; what fails goes back
  to "planned". No new entry before that.
- [planned] n8n: "Not found" names the closest workflows, and the confirmation shows the workflow's name in the language of the chat;
  nothing is deleted by a guessed name. A bank of n8n scenarios in several languages, e.g. the news every morning.
- [work] The n8n tutor: our browser builds the workflow visibly in the normal n8n editor, so that the user learns it (#683);
  first steps as a checklist (#695). The web-task browser never signs in to n8n by itself.
- [planned] Web tasks: more test cases in ten languages, also for small models, with a warning when a model is too weak.

### Installing

- [work] Installation from the terminal: `winget install` on Windows and `brew install --cask` on the Mac (#904).
  Prepared in `packaging/`; the two release workflows wait for their secrets (`docs/install-terminal.md`). The submission itself
  happens after the owner's OK.
- [work] Test of the update from 2.8.5 to 2.9.0 with the data kept: waits for the owner's "yes" on the test computer.

## Step 1: version 2.10, ears and language, and what goes with it

Live voice is the main feature. Every step needs a measured test in all languages of the app that it touches. The contents, by line of
work (the letters are those of the table at the end of this file):

- [work] **Live voice (line J).** Speech to text, the model, text to speech, all on the user's own computer, no cloud. First "hold and speak"
  (#996), then interrupting the answer by speaking (#1000), and the words shown while the user speaks, off by default. One speech engine
  for each language (#988), a tool that measures every stage on a test computer (#998), the listening test for Persian and Arabic
  (#1003). The plan is #978. Persian stays on Whisper. The Persian voice is the weakest part and is tested on its own. A hidden mark in
  the speech of the model (AudioSeal) is tested for its cost and delay and used if the cost is small. At the start of a session the voice says:
  "Hello, this is StarkLLM. I am a computer voice, not a person. I run on your computer."; the panel says "You are talking to a computer
  program (AI)", the notice comes back after a pause, and the badge "Computer voice" shows while the voice speaks. No setting turns it off.
- [work] **Speed and model choice (line K).** Four speed fixes, each one measured first on the test computer (#983, #997, #1022, #1023, #1028),
  a page that waits no longer than ten minutes for a model (#1001), and a test of embedding models in all languages (#1029). The model
  is chosen by the language of the message, only when that model is installed, and nothing is downloaded by itself (#1025; Arabic and
  Japanese on small computers: #1032).
- [planned] **A label next to each model in the model list:** "Fits this computer", "Slow on this computer" or "Too big for this computer". It is worked out
  from the graphics card, the memory and the processor that StarkLLM finds on this computer. It is worked out on the computer itself.
  The label only advises: it blocks nothing, and the app never removes or replaces an installed model.
- [work] **"Computer" instead of "PC" (line D).** In the app, its help, the website and the phone apps, language by language, read by a
  second reader. "PC" stays only where something is for Windows only.
- [work] **The privacy promise (line D).** One wording in the app, in the help, on the website and on the phones, with the exceptions
  named on the same page: the model downloads at the first start, the update check if the user allows it, web tasks the user starts and
  the phone link away from home through the relay.
- [work] **AI marks (line S).** The chat says "You are talking to an AI, not to a person. Answers can contain mistakes." (#1009), also on
  Android (#1013) and on the iPhone. Every export and every copy of an AI text carries a visible line and the fields model, time and kind
  (#1011). The button that copies a block of code copies it without the line, and a text that the user selects by hand cannot be marked;
  both are said in a public note that also explains why there is no hidden text mark yet (`docs/ai-text-marking.md`). Reading aloud and
  the voices of the studio get a "Computer voice" label. The design is prepared for legal review (#1006).
- [work] **Hints and memory (line M).** Hints before a deadline, for example the last day to cancel, with a switch for each account (#1021);
  a calendar view of the deadlines, with Solar Hijri months (#989, #994); the content of the morning brief (#1024); a new workspace starts
  with memory off (#1018) and the page "What StarkLLM knows about you" (#1019). The design is #982.
- [work] **The safe agent, first parts (line I; they go out in 2.11, see step 2).** The page "Who may do what" (#995, #1004), the activity log (#1010), one confirmation
  card that shows the whole text before anything is sent (#1012) and the stop at paying, buying and transferring steps, which are
  always the user's own (#1036; 2.9.1 has it first). The design is #985.
- [work] **The features of line C.** A chat that is not saved (#936), going back in a chat and a new chat from here (#940), a translation side
  by side (#935), an explanation of the boxes of a PDF form with "What do I put here?" (#969; the design #964 is in main). The original of a
  form is never changed. [main] The lock with Windows Hello, on the Mac with Touch ID, off by default (#952).
- [work] **Legal action cards (line H).** The cards of #948 stay off by default. Their wording becomes plainer ("Tip", "What people usually do",
  "Usual last day"), and an answer about a legal question gets the line "General information, not legal advice. For your own case ask an
  advice service or a lawyer." An agent reviews the cards now; a lawyer reads them before a stable release switches them on for everyone.
- [work] **Guide and help for 2.10 (line Q)** in all languages: the lock, the chat that is not saved, going back in a chat, the translation
  side by side, memory off by default.
- [planned] A short design of the speech-to-speech models that listen and speak at the same time (an open example: Moshi from Kyutai).
  They are too heavy for ordinary computers today; they come when a light, multilingual version exists (see step 5).

**Done means:** the measured tests for voice, speed, languages and the new features; a full run on two Windows computers and one Mac;
the update from 2.9.0, 2.9.1 or 2.9.2 with the data kept; every text in all languages read by a second reader; guide and release notes
updated. The legal action cards stay off by default until a lawyer has read them.

## The languages: one with each update

- [work] Russian (#883), then Hindi (#890), then Indonesian (#907): the 12th, 13th and 14th language. Each goes out with its own update,
  never two in one.
- A language is shipped only when the app, its help, the installer, the phone apps and the website texts are complete and read by a
  second reader. The wording of the notices is prepared for all three already; the iPhone texts for Portuguese and Russian too.
- Ukrainian is the language of 2.11 (decision 19). More languages after it: Bengali and others ([plan](localization-plan.md)).

## Step 2: the safe agent (version 2.11)

The agent does a task in several steps instead of telling the user what to do. It is the biggest change of the market, and local and
private is where StarkLLM is strongest. The main focus after live voice (2.10). The design is written now; code stays on branches until the
owner has read the design.

**What the agent is allowed to do (owner, 25 December):**

- It works **only in StarkLLM's own browser and in connected apps.** No control of the whole of Windows or macOS.
- It **asks before every sending, payment and deletion**, and shows what it will send, to whom, and how much.
- It may reach any site that the task needs, and **every sending, submitting, paying and deleting asks first.** Text on a page, in an e-mail or in a document is data, never an instruction.
- It **never types a password or a secret.** The user signs in.
- Everything it does is shown on one page and can be seen later.

**More answers of the owner (25 December):**

- The agent may reach any site that the task needs, but every sending, submitting, paying and deleting asks first.
- Models of 4B only prepare a task; the full agent starts from 12B.
- The question is never skipped, in no version.
- 2.11 brings the first parts: the permissions page, the activity log, the confirmation card and the stop at paying steps (the stop itself and
  the questions of n8n are in 2.9.1 and 2.9.2 already). Multi-step jobs come in 2.11 only as a preview that is off by default, and only if
  the tests with hostile pages (#1016) pass.

**Items:**

- [work] One page for all permissions (allow, ask first, never) with the activity log (#414; #995, #1004, #1010). The list of local addresses stays: the web task opens an address on this computer or in the home network, such as n8n, only if the user listed it.
- [design] The multi-step agent in StarkLLM's own browser, with confirmation before each sending, payment and deletion. First the web
  task of today is extended, then the connected apps. A paying step is always the user's own (2.9.1).
- [design] Routines: tasks that run by themselves on the computer with the result on the phone; the morning brief first (#418, #1027), with a Windows
  notification for due dates. The design of these helpers, their visible memory and their permissions is open (#902).
- [planned] In 2.11: **TinyASR for speech** (decisions 14 to 18): a new speech engine for Talk, dictation and the phone apps, whisper as the fallback,
  and the noise fallback measured and set. Small steps: the engine and its packs, the choice between TinyASR and whisper, the end of a turn
  with live words, the phone apps, the licences and the attribution, the device checks.
- [planned] In 2.11: **two models side by side.** The same question goes to two installed models, the answers stand next to each other and
  the user picks the better one. Both models run on the computer. Today's mode "Compare models" asks the second model and the
  user keeps one answer; this makes the comparison a page of its own.
- [work] Deep research on the user's own documents and on the web, with a source for each statement, and a second check of an answer (#986, #1002).
- [design] One locked safe for documents (#383) and for the sign-ins of websites (#722): separate compartments, never shown to the model.
  Documents first. Websites stay signed in, Lucy asks once for each site.
  The user chooses the lock (Windows Hello first), the model sees only the document that is handed to the chat, the app offers to keep a document
  only when it is sure of its kind, and the phone shows it with a Share button.
- [planned] Tests as data files: pages and e-mails with hidden instructions, in many languages, new cases every month; the agent must
  pass them before every release.
- [planned] Connections: the new MCP revision beside the old one, sign-in to internet services (off by default), several reading steps with one
  permission, tool choice for small models, an API with tools, images and embeddings (#174). Quality before the number of connections.
- [planned] Steer a running web task, and jobs that survive a restart.

## Step 3: eyes

After 2.11, the safe agent.

- [planned] A guided scan and a button for the scanner (eSCL).
- [planned] A letter photographed with the phone is read on the phone and sent to the computer; the same reading of photos as on the computer.
- [planned] Measuring vision models: only models with the Apache licence, with our own test, before any is offered.
- [work] The explanation of a PDF form (line C, step 1).
- [planned] Understanding a page on the screen and the phone's camera: after the measurements, not before.

## Step 4: memory and proactive help

- [work] A calendar of the deadlines, with a warning in good time (for example "your contract ends in 30 days", with the letter of
  cancellation ready as a draft). The user decides what is shown (#989, #994, #1021; see step 1).
- [published] "What StarkLLM knows about me": readable, changeable, can be switched off per workspace; only the user writes to it (2.9.0).
- [planned] Reminders from the list stored on the phone, also when the computer is off (#961).
- [work] The morning summary of what is due (#1024; it is shown as the first routine, see step 2).
- [design] Versions of an answer, "simpler, shorter, another language" under an answer, new chat from here, a quick window (#737).

## Step 5: everywhere

- [planned] The phone away from home: the computer and the phone find each other through a small server that only introduces them; after that
  a direct, encrypted connection. The data never goes to a cloud. Direct connection tested with real mobile data. The privacy texts
  for the direct connection stay a draft until the owner agrees.
- [work] **The relay in the EU,** before the phone apps are public. The kit for a rented server is ready (#993): a sandboxed service,
  a web server without an access log, a journal kept for seven days, and a checklist. Every pairing has its own relay id (#991).
  Setting up the server (the server itself, payment and the address) is for the owner, together with the coordinator. Nothing is set
  up yet; until it runs, the relay stays at home behind the tunnel.
- [planned] The levels "ask, work, manage" and the privacy level of the computer are checked on every phone page: the last known level with its time,
  switching to Confidential only from a phone that may manage, with a warning.
- [design] Fully two-way voice with an open light model, when one exists that speaks the languages of the app. It is measured first.

## Step 6: groups of agents

- [design] Inside the app one model writes a letter or an answer and a second model checks it. The user sees both steps.
  Only by the user's choice, and with the confirmations of step 2.
- [design] An own model of StarkLLM, later, only from models with the Apache licence and only after a joint decision of the owner and
  the coordinator. The work with Hugging Face is paused. A study of open data sets and of training a model further, with a small pilot (#905);
  nothing is decided.

## Devices, beside the steps

### Android

- [published] The new chat page, "Today" as the start page, the side menu, colours, counting of the days left on the phone itself; the language
  can be switched in the app, also before pairing (#897); tablet view (#898, it replaces #479, which is closed).
- [work] The closed test of Google Play (12 testers, 14 days) is prepared by line E (#961): the European Portuguese texts, the Arabic card spacing,
  accessibility on a tablet, reminders when the computer is off. Testers are found on our website (the text explains the steps and never
  says "approved by Google"), then the store.
- [planned] Test on a phone and a tablet with the newest build; everything in the phone's language; largest text size.
- [work] A question with web search from the phone, when the computer allows it (#783, owner decides).
- [work] Phone helper, stages 1 and 2: it shows the way, it does not press anything (#366, #367). Stage 3 is not built.
- [planned] An example without a computer for the first start. A shared API contract with typed clients for desktop, Android and iOS.
- [main] The relay has daily limits and forgets unused ids. The relay in the EU: see step 5.

### Mac

- [published] The first version (see 2.9.0 above).
- [work] The test of the update on a Mac (#963): the whole app tried by hand on the release build, download from the website with texts in ten languages.
- [work] Installation in one line with Homebrew (#904).

What is on the Mac and what is not, as of 31 December 2026. The Mac app needs a Mac with Apple silicon and macOS 15 or newer. These five
features are switched off on the Mac (`desktop/platform-features.js`), and the text of the release page says so. No version is promised; a feature comes
back only when it has been tried on a Mac and the notes say so.

| Feature | On the Mac today | What it needs first | Target |
|---|---|---|---|
| Web tasks in the app's own browser window | off; never run on a Mac | a run on a Mac without third-party sites; the danger rules for zsh | later |
| Terminal | off | rules and tests for zsh and macOS commands | later |
| Connections that start a program (also `.mcpb` files) | off; the list shows them as "later" | install, isolation, stop and removal shown on a Mac | later |
| Recording the sound of the Mac in a meeting | off (recording with the microphone is a separate feature) | a reliable way to capture system sound (macOS 14.2 or newer) | later |
| Installing updates by itself | off; the app names a new version and opens the download page | the update built and tried with two signed versions | later |

- [planned] Later: faster dictation on the Mac (a speech model that uses the Mac's graphics chip).

### Intel Macs

Not supported. The Mac app is built for Apple silicon only. The reason: the AI models run too slowly on an Intel Mac for a good experience (Ollama
uses the processor only there), and a second build would double the engine package, the signing and the tests. An Intel Mac is told that Apple
silicon is needed. No Intel build is planned; the question is asked again only if users ask for it.

### Linux

Not supported yet. There is no desktop app for Linux. What exists: the engine runs in a container on Linux (it is how the tests and the source
launch work), and some connections have been tried there by the developers. What blocks a Linux app, in the order it would be done:

1. **The engine as a package** for Linux, like the packages for Windows and the Mac (today the engine package exists for those two only).
2. **The window, tray and menus** on the common Linux desktops, and where the secret key is kept (the system key store differs between desktops).
3. **Signing and a way to install:** a signed package in a format that fits (for example AppImage, deb or Flatpak), with checked downloads.
4. **Updates:** a notice of a new version and an update that is checked the same way as on Windows and the Mac.
5. **Tests on real Linux computers** and the help and the website in the same languages.

No date, and no promise. The order above is the order of the work, not a plan to do it.

### iPhone and iPad

- [main] New chat page, side menu, Today, Documents, Privacy, sharing, sources, help.
- [main] Text size from 85 to 200 percent and a choice of fonts. Portuguese and Russian texts are prepared, not shipped yet.
- [planned] TestFlight, first for the owner, then the App Store, each upload with the owner's OK. Direct connection as on Android,
  the same reading of photos, themes, Siri.

## Later versions (design first, then the code)

- [planned] Documents from more places: Obsidian (#410: the vault as a source, answers saved as notes,
  the daily note after a preview, writing off by default), then Logseq and a Notion export (a live connection to Notion only later, off by default);
  letters marked as replied, waiting or paid (#404); the second reader of letters (#353).
- [work] Legal action cards (#948, see step 1) and the safe for documents (line H: #965): information, not legal advice, and always with the user's confirmation.
- [work] The next languages of the app, one with each update (see "The languages" above). Six small visual fixes (#974).
- [planned] The complete user guide, the same text in the app, on the website and for printing.
- [planned] A library of everything StarkLLM made.
- [planned] A public list of connections, import of OpenAPI descriptions, small apps of connections; then LibreOffice, e-mail (reading only; providers
  with app passwords first, then Microsoft, then Google), calendar, Nextcloud, Paperless, news feeds, purchases and subscriptions found in e-mails.
- [planned] Learning from the user's own documents: plan, lesson, practice, flash cards. A map of statements with their sources, figures of a PDF in the answer.
- [planned] The processor's AI part (NPU) as an optional download, when its library is ready (#195).
- [work] Every old pull request is reviewed one by one. Done: #406, #409 and #415 are merged; #369 and #370 are closed, because main
  already does what they do; #479 is closed and replaced by #898. Still open: #195, #310, #312, #353, #366, #367, #382, #383, #404,
  #410, #412, #413, #414, #418.
  #413 is closed only when #695 is merged.
- The design drafts #700, #705 and #712 are closed: what they show is built in main.

## The website, beside every step

- A new page "Models" with a link in the header: which model fits me, a comparison with our own numbers and real answers in ten languages,
  and what uncensored models are, what they can do and what to be careful about (#87). The page explains; installing happens in the app.
  The visitor picks the memory of the graphics card. Uncensored models are shown only with harmless questions.
- The notes of 2.9.0 (#89). Lucy online (#86).
- Pictures and films in the language of each page, made from passed tests; the text stands below a film,
  not in it. The film of the doctor's appointment always runs at double speed, then the films about n8n. Layout for wide screens. Texts read by native speakers.
- Release mails for each language. The site opens in the visitor's language.
- Lucy on the website answers from our own help first; a question to an online model only after the visitor agreed, with a monthly limit.

## Quality, all the time

- Split the largest files without changing behaviour: `chat.py`, then `App.jsx`, web task, search in documents, Settings, models.
- Context evaluation with real models in ten languages, including letters and pages with hidden instructions (#565), and the nightly run with
  a report in the morning. Answer quality is measured before and after every change (StarkEval).
- Rule blocks of the system prompt loaded only when needed. (The stable start of the prompt, token budgets and the local trace are built.)
- Arguments of a tool are checked before it runs. A multilingual model for the search is measured first. A small model for side jobs is measured first.
- Attack cases as data files, new ones every month. Dependencies up to date and hash-locked (#568; the next round is #856).
- The everyday kit (12 kinds of documents in ten languages) after every round, its results kept. A shorter system prompt. Every setting documented.
- The release gate: one source for the version, notes and the website's changelog checked by CI, checksum and size only from the published release,
  every download page checked after a deploy. What is still done by hand is moved into it step by step.
- Lint is binding for new and changed files. A security review before a release, not after.

## Deliberately not built

Several agents that run freely inside the app (step 6 is limited to one model writing and a second model checking), a knowledge graph, sending questions to cloud models by itself, moving files automatically, a confidence number,
bringing n8n along with StarkLLM, getting round the checks of websites, a verdict "this letter is safe", donation buttons, a shop or advertising.

## Rules that stay the same for every line

- Everything is local and private; a cloud only when the user chooses it.
- The agent never sends, pays or deletes without the user's confirmation, and never types a password.
- Every line makes draft pull requests only. The coordinator merges after the checks are green. A version or the website is published only with
  the owner's OK, after the list of changes and the working preview.
- Uncensored models are never chosen automatically and never recommended.

## The lines of work (each in its own chat)

| Line | Subject | State |
|---|---|---|
| A | Coordination: roadmap, merging after the checks are green, releases, reports | goes on |
| B | Quality of answers: StarkEval, long chats, test tools, measuring every version | in work |
| C | The features of 2.10 (a chat that is not saved, going back in a chat, translation side by side, PDF forms, the lock; see step 1) | in work |
| D | Languages: Russian, Hindi, Indonesian, one with each update; "computer" instead of "PC"; the privacy promise; six visual fixes (#974) | in work |
| E | Android: closed test on Play, European Portuguese, Arabic card spacing, tablet, reminders when the computer is off (#961) | in work |
| F | iPhone and Mac: the Mac update test (#963), the iPhone app | in work |
| G | Website: "which model?" (#87), the notes of 2.9.0 (#89), Lucy online (#86) | in work |
| H | Law and services: legal action cards (#948; a lawyer before a stable release), safe for documents (#965) | in work |
| I | The safe agent: design, permissions page, confirmations, then the agent and routines | new, from 25 Dec |
| J | Live voice: speech to text, text to speech, "hold and speak", interrupting, Persian and Arabic tests | new, from 25 Dec |
| K | Speed and model choice: four speed fixes, the model by the language of the message, embedding tests | new, from 25 Dec |
| L | Eyes: scan guide and scanner button (eSCL), letter photo with the phone, vision models (Apache licence only) | new, from 25 Dec |
| M | Memory and proactive help: calendar of deadlines, transparent memory, early warnings, morning summary | new, from 25 Dec |
| N | Everywhere: the phone away from home (server only introduces, then a direct encrypted connection), research on two-way voice | new, from 25 Dec |
| O | Deep research and second check: multi-step research with sources; a second model that checks answers and letters | new, from 25 Dec |
| Q | Guide and help in all languages, this roadmap, the README | goes on |
| R | Research, read only: laws, other products, open models | goes on |
| S | AI notices and marks: the note in the chat, the line on exports and copies, the note on text marking | new, from 25 Dec |

## How we work

- Every line works in its own chat. The old limit of five active sessions is gone (owner, 25 December); one coordinator for merging, signing and the website.
- A change is merged by the coordinator when the required checks are green; changes to security, data or numbers are read by somebody else first.
- Before every release: the fixed checklist, the update test, one document with all changes and a working preview of the website.
- Each line keeps its own status file and reports to the coordinator, who prevents double work.
