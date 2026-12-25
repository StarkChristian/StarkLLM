# StarkLLM roadmap

Updated 24 December 2026. This is the one roadmap. It replaces the version of 20 December 2026. Versions 2.8.1 to 2.8.5 are published
(see [RELEASE_NOTES.md](../RELEASE_NOTES.md)), so their phases are no longer listed here.

The next version is 2.9.0. It is published for Windows together with the first public Mac version (owner, 22 December 2026).
[work] 2.9.0-beta.2 is tested now; after it passes, 2.9.0 is released together with the first Mac version.
After 2.9.0 come, in this order: quality (2.9.x), then version 2.10, then the new ideas below (owner, 23 December 2026).
Order of the platforms: Windows 2.9.0 with the first Mac version → Android → iOS. Each device keeps testing and preparing in the meantime.
No invitations to real users, campaigns or public posts until the owner says so.

**No fixed dates.** The steps have an order, not a deadline. A step ends when its items are done and verified.
Nothing is published before the owner has seen all changes and the working preview of the website and has agreed.

Marks: **[main]** built and merged, not published yet · **[work]** a pull request or a measurement is open ·
**[planned]** agreed, not started · **[design]** a design first, then the owner's decision, then the code.

## Step 1: version 2.9.0 for Windows

### Answers and long chats

- [main] The answer is in the language of the question. Models are offered by language: a model that cannot write the user's
  language is not recommended.
- [main] On a small PC with Persian, Turkish or Arabic the model that writes better is preselected; the second one is offered for web
  tasks, folders and n8n. Whoever updates keeps their model.
- [main] On a small PC the suggested model depends on the user's language; Japanese gets the model that writes it better.
- [main] Long chats: the summary keeps what was right, dates and sums are checked by code, dates in two calendars.
- [main] Long chats: dates, totals and rules stay in the summary, an odd answer is asked again, weekdays come from the calendar (#837).
  Long chats in Persian and other scripts keep their facts.
- [main] Dates are calculated, not guessed; the days until "this deadline" are counted to the letter's date (#911).
- [main] A question about one letter gets that letter alone; "this letter" right after adding a letter means that letter; an answer
  that gives only the amount of a letter names that letter as its source. Letters are searched only when the question is about them.
- [main] Memory: what StarkLLM knows about the user is readable and can be switched off per workspace; it can look into earlier chats;
  a "keep this" card at the end of a chat; answer language and form of address are remembered. Only the user writes to it.
- [main] Slow computers: a long answer is not cut off while the model is still thinking, and an answer that takes too long is not lost.
  Shorter prompts for knowledge-base questions on small PCs. [work] Such questions no longer swap models back and forth (#894).
- [work] Lucy suggests a new chat with a summary when a chat gets long (#920).
- [main] StarkLLM knows who made it and who made the model that is running. The facts are updated with every version.
- [main] A safety line when a pasted message asks for money, a code or a click.
- [main] Deadlines: notice before the end of a contract. [planned] A last day written as a date, more plain contracts, the Persian
  and Arabic wordings, a third independent test set. [work] A discount's end is not the contract's end (#918, after 2.9.0).
- [work] "in my flat" in a letter must not switch to the documents only (#916, after 2.9.0).
- [work] The weekday of a Solar Hijri date is worked out by the app, in plain chat too (#915, after 2.9.0).
- The answer faults #592, #633, #663, #664 and #667 have their fixes in main. They stay open until a measured rerun confirms each one;
  only then are they closed.
- [work] Fewer false scam warnings (#570): a question whether a letter is phishing or fake counts as a scam question in every
  language (#914). The warning never says "safe", and the Japanese note about known contacts does not stand under genuine letters.

### Pictures, scans and handwriting

- [main] Figures read from a picture: the app asks the user to check them.
- [main] Numbers that are hard to read, or may stand in the wrong order, are named (#840, merged with #849).
- [main] Pictures are read by the best installed model; `llava` is no longer the recommendation (#842).
- [main] A scan that is hard to read says so; the amount to pay comes first.
- [work] Test bank for poor scans and handwriting (#838). [planned] Real handwriting in it, notes in the margin.
- [planned] Compare the text recognition with a picture model and mark the differences.
- [planned] Barcodes and QR codes: not read at all today. Crooked photos and scans with a low resolution. For complex documents the
  quality is measured first, then decided.

### Models

- [main] The model list is one data file, and every card in the model manager shows its model id (#848). [work] The final list of
  recommended models, one for every size of graphics card, chosen by our own measurements. Old models
  that were never measured leave the recommendation; installed models are never removed or replaced by the app.
- [main] Uncensored models: a closed section of their own, with a warning and an install button (#848, provisional). [work] One model
  for every size of graphics card. Never chosen automatically. The confirmations before sending, paying and deleting stay.
- Shared models are installed and deleted by the administrator only. `dolphin3` may stay the automatic choice on a PC with little memory.
- [planned] New models are checked regularly with the same test (languages, documents, pictures, tools, speed, licence). One replaces
  a current one only when it is better and in no language worse, and the owner agrees.
- [planned] The ranking knows new model families (Qwen 4, Qwen 3.8). The same defaults for Docker, the README and the app.
- [planned] The first start names the size of the model before the download; the health page names the model that is really used.

### Voice

- [main] Dictation in the languages the user speaks; reading aloud with one voice per language, installed only on demand.
- [work] Persian voice, as loud as the others (#836). [planned] Fixed word pairs, the place for the voice files.
- [main] The larger speech model is offered on a strong PC. [planned] Check that Persian and Arabic see the offer at the first use of the
  microphone, with the note that it takes longer.

### Look, settings and everyday use

- [main] Settings with ten pages and a search, trash that only the user empties, "Open with StarkLLM".
- [main] A deleted chat: Lucy asks what should happen to the facts she learned from it.
- [main] Chat: dots to jump to a question, search in the chat, spelling, unsent text is kept, Ctrl+Enter for a new line,
  an explanation on every round button.
- [main] Browser with tabs, websites opened from the chat, "Search in the browser", an own search key.
- [main] Text size from 85 to 200 percent and a choice of fonts. The buttons of the message box explain themselves (hover hints;
  the Portuguese wording in #913).
- [main] Portuguese as the 11th language of the app.
- [main] Long documents show their progress, a letter can be saved on its own, the chat window comes back after a web task.
- [main] Help and "what is new" in ten languages. Every version updates the guide; documents and chats are explained first.
  [main] Guide and help for 2.9.0 (#917). [work] Release notes and the list of third-party parts (#910).
- [work] Every option in every language, including the notifications of the backup. The offline page leads to Settings (#921).
- [planned] "Lucy by StarkLLM" as the one wording in the app and on the website. One button for privacy with three levels that says what each
  level turns off. Check the small findings of 2.8.1 again (deleting a workspace, cut titles, direction of source labels).
- [main] Stay signed in on this PC after a restored backup (#843, merged with #849). An encrypted backup can be saved by hand.
- [work] Long chats stay fast while an answer is written (#741, #926). Reading long documents no longer loads the model for every page (#928).
- [work] Backup: the right number of documents (#923). [main] A workspace opened while a backup runs no longer spoils it (#922).
- [main] The search index is built again before new text is added when most of it was deleted.

### Connections, n8n and web tasks

- [main] Connections: honest answers, search inside files, tool errors shown as errors.
- [main] Documents from more places: saved e-mails with their attachments (#415); tables of a PDF with a preview and as CSV or
  Excel (#409).
- [planned] Every one of the 13 connections is tested with its real app and labelled "tested with version …"; what fails goes back
  to "planned". No new entry before that.
- [main] n8n: values taken from the sentence, safer arguments; n8n asks before it builds or runs a workflow once the chat has read
  outside data. [planned] "Not found" names the closest workflows, and the
  confirmation shows the workflow's name in the language of the chat; nothing is deleted by a guessed name. A bank of n8n scenarios
  in several languages, e.g. the news every morning.
- [work] The n8n tutor: our browser builds the workflow visibly in the normal n8n editor, so that the user learns it (#683);
  first steps as a checklist (#695). The web-task browser never signs in to n8n by itself. This version's notes present n8n as a whole.
- [main] Web tasks leave a page that fails and go on. [planned] More test cases in ten languages, also for small models, with a
  warning when a model is too weak.

### Done means

- The measured tests for long chats, documents, pictures, n8n and web tasks in all languages of the app; a full run on two Windows PCs;
  an update inside the app from the last versions, with the data kept; all texts read by a second reader.
- [work] Installation from the terminal with 2.9.0 (owner, 22 Dec): `winget install` on Windows and `brew install --cask` on the Mac (#904).
  Prepared in `packaging/`; the two release workflows wait for their secrets (`docs/install-terminal.md`). The submission itself
  happens after the owner's OK.

## After 2.9.0: quality first (2.9.x)

Small models must give correct, honest answers on real letters. We measure first, then change.
Every new step can be switched off, so the test can compare with and without it.

### StarkEval-1: our own test set

- [planned] Test questions on letters in German, Persian and English first, then the other languages of the app.
- [planned] The right answers are checked by code, not by a model.
- [planned] A hidden part of the test set that is never used while we build, only to check.
- [planned] Small 4B models (`qwen3:4b`, `gemma3:4b`) are measured with it first, then the larger ones.

### What around the model helps small models

- [work] Every amount, date, account number and code in an answer is checked against the text that was read (#933).
- [work] Switches for the test: each step can be turned off on its own, to see what it really brings (#933).
- [work] Before answering, the model must name the exact sentence that answers the question; the program checks that the sentence
  is really there. No sentence found: the app says it found no good source (#932).
- [work] Fewer pieces of text for models of 4B or smaller, the best piece first (#932).
- [work] One second try when a check finds a mistake; the second try names the mistake (#934).
- [work] Which letter is meant: when it is not clear, the app asks instead of guessing (#931).
- [work] Answer shapes per kind of question, e.g. who, what, how much, by when, what you can do (#934).
- [work] A short card for every document, used when a question is about many documents (#939, off by default).
- [work] First take the facts out of the letter, then write the answer from the checked facts (#939, off by default).
- [work] One list of all answer checks, in a fixed order, with one shared second try (#951); done together with the split of `chat.py`.
- [work] A model made with `ollama create` never becomes the chat model by itself (#929). The model hub saves the chosen model
  to the account, like Settings (#930).
- [planned] Summaries of documents and chats are made with the user's own chat model.

## Version 2.10

- [work] Temporary chat: kept only while it is open (#936).
- [work] A warning before a password, PIN, code, card number or IBAN is sent in chat (#941).
- [planned] Lock the app with Windows Hello.
- [work] Translate a document side by side, in plain words (#935).
- [work] Go back to a message ("rewind to here", with undo) and start a new chat from here (#940).
- [planned] Then: fill in a PDF form, and explain one field of a form.
- [work] New language of the app: Russian (#883).

## New ideas after 2.10, in this order

1. [work] Check a photo before reading it (sharp, straight, whole page), and say what to do better (#946).
2. [work] A personal word list: words the user wants explained the same way every time (#945).
3. [work] For a letter about an appointment: a checklist of what to bring (#947).
4. [work] A Windows notification for deadlines: 3 days before and on the day (desktop app, can be switched off) (#943).
5. [planned] Reminders that come step by step (first reminder, second reminder, collection) shown as one line of steps.
6. [planned] Waiting for a reply: a reminder when an answer is late (#404).
7. [planned] All earlier letters of the same sender, in one place.
8. [planned] This year's bill next to last year's bill.

Also in work, with its place in this order still open: cards for official letters (what the letter asks, the deadline, the next step),
German law first, information and not legal advice, off by default (#948).

Later:

- [planned] A short speed test of the model at the first start.
- [planned] "Bad answer": the user can save the question, the answer and the pieces read into one local file, to send it only if they want.
- [planned] Short cards for newcomers that explain things like the tax ID, the health insurance or the registration of an address.
- [planned] Careful hints that a benefit may exist ("you could ask about …"), never a promise.
- [planned] Profiles for family members in one app.

## Training our own model: only after measuring

- Decided only after the StarkEval-1 measurements show where the gaps are.
- Training data only from local models with the Apache licence, and every example read by a person.
- No Hugging Face work (jobs, data sets, training) until the owner decides.

## Step 2: Android

- [main] The new chat page, "Today" as the start page, the side menu, colours, counting of the days left on the phone itself.
- [main] The language can be switched in the app, and texts and settings are there before pairing (#897). The answer text is
  only worked out again when it changed (#406).
- [main] Tablet: the list and the open page side by side in a wide window (#898; it replaces #479, which is closed).
- [planned] Test on a phone and a tablet with the newest build; everything in the phone's language; largest text size.
- [work] A question with web search from the phone, when the PC allows it (#783, owner decides).
- [work] Phone helper, stages 1 and 2: it shows the way, it does not press anything (#366, #367). Stage 3 is not built.
- [planned] Reminders from the list stored on the phone, also when the PC is off. An example without a PC for the first start.
- [planned] A shared API contract with typed clients for desktop, Android and iOS.
- [planned] The closed test of Google Play (12 testers, 14 days), testers found on our website (the text explains the
  steps and never says "approved by Google"), then the store.
- [main] The relay has daily limits and forgets unused ids. [planned] The relay runs on a server in the EU before the app is public. Direct connection tested with real mobile data.
  The privacy texts for the direct connection are a draft until the owner agrees.
- [planned] The levels "ask, work, manage" and the privacy level of the PC are checked on every phone page: the last known level with its time,
  switching to Confidential only from a phone that may manage, with a warning.

## Step 3: the first public Mac version (published together with 2.9.0, step 1)

- [main] Signed and notarised disk image for Apple silicon, macOS 15 or newer, built on GitHub. No unsigned version for users, never advice
  to get round the protection of macOS.
- [main] Notice of a new version with a link to the download page (#850). The app's texts say Mac instead of PC, with an own wording
  where a text names Windows. The app starts even when the keychain asks or refuses. The text for the release page, the checksum
  and the install script are ready.
- [planned] The whole app tried by hand on a Mac, the test plan M1 to M6 again on the release build, download from the website with texts in ten languages.
- Not in this version, and said so on the website: terminal, web tasks, connections that start a program, update inside the app.
- [work] Installation in one line with Homebrew (#904, see step 1).
- [planned] Later: update inside the app (built, switched off until it is tested with two signed versions), connections, faster dictation.

## Step 4: iPhone and iPad

- [main] New chat page, side menu, Today, Documents, Privacy, sharing, sources, help.
- [main] Text size from 85 to 200 percent and a choice of fonts. Portuguese and Russian texts are prepared, not shipped yet.
- [planned] TestFlight, first for the owner, then the App Store, each upload with the owner's OK. Direct connection as on Android,
  the same reading of photos, themes, Siri.

## Step 5: the versions after 2.9.0 (design first, then the code)

- [design] Tasks that run by themselves on the PC, the result on the phone; the morning brief first (#418). The Windows notification for
  deadlines comes earlier, as a small step of its own (see "New ideas after 2.10").
  The design for these helpers, their visible memory and their permissions is open (#902).
- "What StarkLLM knows about me" is built and in main (see step 1).
- [design] One page for all permissions (allow, ask first, never) with the activity log (#414).
- [design] One locked safe for documents (#383) and for the sign-ins of websites (#722): separate compartments, never shown to the model.
  Documents first. Websites stay signed in, Lucy asks once for each site.
  The user chooses the lock (Windows Hello first), the model sees only the document that is handed to the chat, the app offers to keep a document
  only when it is sure of its kind, and the phone shows it with a Share button.
- [design] Versions of an answer, "simpler, shorter, another language" under an answer, a quick window (#737). A chat that is not saved
  and a new chat from here come with 2.10 (#936, #940).
- [planned] Connections: the new MCP revision beside the old one, sign-in to internet services (off by default), several reading steps with one
  permission, tool choice for small models, an API with tools, images and embeddings (#174).
- [planned] Documents from more places: Obsidian (#410: the vault as a source, answers saved as notes,
  the daily note after a preview, writing off by default), then Logseq and a Notion export (a live connection to Notion only later, off by default);
  letters marked as replied, waiting or paid (#404); the second reader of letters (#353); court and legal letters.
- [work] The next languages of the app, one with each update: Russian with 2.10 (#883), then Hindi (#890), then Indonesian (#907).
- [planned] Steer a running web task, and jobs that survive a restart.
- [planned] The complete user guide, the same text in the app, on the website and for printing.
- [work] Every old pull request is reviewed one by one. Done: #406, #409 and #415 are merged; #369 and #370 are closed, because main
  already does what they do; #479 is closed and replaced by #898. Still open: #195, #310, #312, #353, #366, #367, #382, #383, #404,
  #410, #412, #413, #414, #418.
  #413 is closed only when #695 is merged.
- The design drafts #700, #705 and #712 are closed: what they show is built in main.

## Step 6: version 3.0

- Voice conversation with local speech models.
- A library of everything StarkLLM made.
- A public list of connections, import of OpenAPI descriptions, small apps of connections; then LibreOffice, e-mail (reading only; providers with app passwords first, then
  Microsoft, then Google), calendar,
  Nextcloud, Paperless, news feeds, purchases and subscriptions found in e-mails.
- Learning from the user's own documents: plan, lesson, practice, flash cards. A map of statements with their sources, figures of a PDF in the answer.
- More languages of the interface after Russian, Hindi and Indonesian (step 5): Bengali and others ([plan](localization-plan.md)).
- The processor's AI part (NPU) as an optional download, when its library is ready (#195).

## The website, beside every step

- A new page "Models" with a link in the header: which model fits me, a comparison with our own numbers and real answers in ten languages,
  and what uncensored models are, what they can do and what to be careful about. The page explains; installing happens in the app.
  The visitor picks the memory of the graphics card. Uncensored models are shown only with harmless questions.
- Pictures and films in the language of each page, made from passed tests; the text stands below a film,
  not in it. The film of the doctor's appointment always runs at double speed, then the films about n8n. Layout for wide screens. Texts read by native speakers.
- Release mails for each language. The site opens in the visitor's language.
- Lucy on the website answers from our own help first; a question to an online model only after the visitor agreed, with a monthly limit.

## Quality, all the time

- Split the largest files without changing behaviour: `chat.py`, then `App.jsx`, web task, search in documents, Settings, models; before the Mac version.
- Context evaluation with real models in ten languages, including letters and pages with hidden instructions (#565), and the nightly run with
  a report in the morning.
- Rule blocks of the system prompt loaded only when needed. (The stable start of the prompt, token budgets and the local trace are built.)
- Arguments of a tool are checked before it runs. A multilingual model for the search is measured first. A small model for side jobs is measured first.
- Attack cases as data files, new ones every month. Dependencies up to date and hash-locked (#568; the next round is #856).
- The everyday kit (12 kinds of documents in ten languages) after every round, its results kept. A shorter system prompt. Every setting documented.
- The release gate: one source for the version, notes and the website's changelog checked by CI, checksum and size only from the published release,
  every download page checked after a deploy. What is still done by hand is moved into it step by step.
- Lint is binding for new and changed files. A security review before a release, not after.
- A study of open data sets and of training a model further, with a small pilot (#905); nothing is decided (see "Training our own model").

## Deliberately not built

Several agents inside the app, a knowledge graph, sending questions to cloud models by itself, moving files automatically, a confidence number,
bringing n8n along with StarkLLM, getting round the checks of websites, a verdict "this letter is safe", donation buttons, a shop or advertising.

## How we work

- At most five active sessions, one work board, one coordinator for merging, signing and the website.
- A change is merged by the coordinator when the required checks are green; changes to security, data or numbers are read by somebody else first.
- Before every release: the fixed checklist, the update test, one document with all changes and a working preview of the website.
