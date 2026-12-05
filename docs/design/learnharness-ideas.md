# Four ideas for reading and learning with one's own documents

The owner looked at LearnHarness (a learning tool under AGPL-3.0) and chose four ideas for StarkLLM. This page says how
each one fits our code. **Ideas only:** none of its code, prompts or texts is used or reworded here; everything below
is designed from our own modules, and it has to stay that way when the ideas are built (StarkLLM is Apache-2.0).

What holds for all four: everything runs on the user's PC with the model of the local Ollama, nothing is sent
anywhere, what is stored is stored in the same places as the chat and the documents (so protection at rest, backups
and "delete" cover it without extra work), and text taken from documents is handed to the model as data, never as
instructions (`backend/app/services/untrusted.py`).

| | Idea | State | Effort |
|---|---|---|---|
| 1 | Side question about a selected text | built with this page | S |
| 2 | Learning mode from one's own documents | design | L |
| 3 | Knowledge map, and figures from a document in answers | design | L (map), M (figures) |
| 4 | Steering a running web task, jobs that survive a restart, context meter | design, not before the 2.8 browser work is merged | M |

## 1. Side question (built)

**What the user gets.** While reading an answer or a document, select a few words, choose **Ask about this**, and ask
a short question in a small panel. The answer streams into the panel. The chat is not interrupted and not changed; a
web task that is running goes on.

**How it fits our code.**

- Engine: `backend/app/services/side_question.py` builds the prompt (the selected text and the last turns of the chat
  on screen as quoted data, then the question). `backend/app/api/side_questions.py` answers `POST
  /api/v1/chat/side-question` as a text stream, the same way the chat and the image question stream
  (`StreamingResponse` over `llm_service.generate_chat`), through the same answer cleaning (`AnswerSanitizer`). It is
  a call of its own: no tools, no search in the documents, no web search, no memory.
- Model: the model of the chat when it runs in the Ollama of this PC, else the account's local default. A side
  question never goes to an online provider; the phone rule of the chat (`_chat_model`) applies unchanged.
- Interface: `frontend/src/components/SideQuestion.jsx` is rendered once by `App.jsx`. Text can be asked about where
  an element carries `data-side-ask`: the answers in `ChatArea.jsx` and the text in `DocumentViewerModal.jsx` (its
  value names the file and page). The helpers are in `frontend/src/utils/sideQuestion.js`. A button above the chat
  opens the panel without a selection (keyboard users, and to read earlier side questions again).
- The chat learns of it: the next question in that chat gets one extra system message with the last three side
  questions asked since the turns it sees (`side_question.note_for_chat`, added in `api/chat.py`). Nothing is added
  to the saved messages, so export, search, "regenerate" and the phone see the chat as before.

**Data stored.** Table `side_questions` (chat, selected text, where it is from, question, answer, time), text columns
protected like `messages.content`. Kept only when a chat is on screen; a question about a document opened from the
document list is answered and not kept. Deleted with the chat, the workspace, or one by one in the panel.

**Privacy.** Local model only, nothing leaves the PC. The selected text and the quoted chat are marked as data.

**Limits, said to the user in the panel.** The answer comes from the selected text and the chat on screen; the
documents are not searched again. If the PC's Ollama answers one request at a time, a side question asked while the
chat is still writing waits for it (it does not stop it).

**Later, if wanted:** the Android and iOS apps (same endpoint), selection in the inbox cards, "ask with the
documents" as a second button that sends the question to the normal chat.

## 2. Learning mode from one's own documents (design)

**What the user gets.** "Learn this" on a document or a folder (a textbook chapter, lecture notes, a manual). StarkLLM
first asks a few questions to see what the user already knows, shows a plan of steps, then teaches one step at a
time: *predict* (what do you think happens?), *explain* (from the document, with the page), *check* (one question).
At the end: practice problems and flashcards. Everything can be stopped and continued later.

**How it fits our code.**

- The material: the layered summaries of large documents (`backend/app/services/summaries.py`, sections from the
  table of contents) already give a section list; a learning plan is built from those sections, not from the whole
  text. Small documents use their pages (`pdf_reader`, the indexed chunks in `rag_service`).
- A new service `backend/app/services/learning.py` with small, separate model calls that each return checked JSON:
  `placement(sections)` → 4–6 questions; `plan(sections, answers)` → steps with the section and pages each one uses;
  `step(step, passages)` → predict prompt, explanation, check question with the expected answer and the page;
  `practice(step)`; `cards(step)`. Each call gets only the passages of its step, so it works with a small context.
- Quotes and page numbers in an explanation are checked by rule against the document text before they are shown
  (`quote_check.py`, `answer_sources.py`), as answers are today (rule R8: what we show as written in a document
  stands in it).
- The existing Studio (`backend/app/api/studio.py`, `StudioModal.jsx`) already makes a one-shot study guide and quiz.
  Learning mode replaces that card with a guided course; the podcast and briefing stay.
- Interface: a new view `frontend/src/components/Learn.jsx` (plan on the left, the current step in the middle), entry
  points in `DocumentManager.jsx` and the Studio. The side question (idea 1) works inside it from the first day.
- Judging the user's answers: the model compares the answer with the expected one and the passage, and says
  "right / partly / not yet" with the sentence from the document. It is help for learning, not a grade; that is
  said in the view.

**Data stored.** Tables `learning_courses` (workspace, documents, plan JSON, state), `learning_steps` (course, order,
content JSON, result), `learning_cards` (course, front, back, source page, due date, ease). Flashcard repetition is a
plain spaced-repetition rule in code (no model). Protected columns like the chat. Deleted with the document or
workspace; export as Markdown/CSV for other card apps.

**Privacy.** Local only. What the user knows and gets wrong is personal: it is never part of the memory feature, is
private to the account in a shared household workspace, and is in the backup only as part of the database.

**Effort: L.** Order inside it: (a) plan + steps for one document, (b) check questions and results, (c) practice
and flashcards with repetition, (d) folders with several documents. Answer quality has to be measured before release
(rule R4): a small set in `backend/scenarios` with two textbook chapters per language group, counting invented
facts and wrong page numbers.

**Open questions.** Which model size is the floor (a 3–4 GB model may be too weak for good check questions)?
Languages of the course: the document's language or the interface language?

## 3. Knowledge map and document figures (design)

### 3a. Knowledge map

**What the user gets.** For a document or a folder: the main claims, and how they lead to each other ("because",
"therefore", "contradicts"), as a list and as a map. Every claim opens the page it stands on.

**How it fits our code.**

- Extraction runs in the background like the summaries (`summaries.py`: one document at a time, pausing while the
  user chats, gentle on a laptop), section by section: a model call returns claims with a **word-for-word quote**;
  a rule then finds that quote on the page (`quote_check.py`). A claim whose quote is not found is dropped, so the
  map never shows a sentence that is not in the document. Links between claims come from a second call per section
  group and are shown as "suggested".
- Storage next to the document like the summaries (`<file>.map.json` through the vault: encrypted with the file,
  in the backup, deleted with the document), plus the document status in the list.
- Interface: `frontend/src/components/KnowledgeMap.jsx`: a list first (works with screen readers and right-to-left
  scripts), the graph as a second tab drawn as plain SVG (no new library). A click opens `DocumentViewerModal` at the
  page with the quote highlighted (it already takes `initialPage` and `highlight`).
- In answers: the chat can be given the claims of the documents it cites as extra context ("Claims" block beside the
  passages) once the map has shown its value in the scenario set.

**Data stored.** One JSON per document: claims (text, quote, page), links (from, to, kind). **Effort: L** (the
extraction quality is the work, not the drawing).

### 3b. Figures from a document in answers

**What the user gets.** When an answer is about a diagram or a table on a PDF page, the answer shows that part of the
page as a picture, with numbered arrows or labels on it that the text refers to.

**How it fits our code.**

- Rendering and cropping: `pdf_reader.py` already opens PDFs with pypdfium2, which renders a page region to an image.
  New endpoint `GET /documents/{workspace}/documents/{id}/page-image?page=&box=` (authenticated like `/file`),
  images made on demand and cached beside the upload.
- Where the figures are: at indexing, picture and drawing boxes of each page are recorded with the caption line under
  them ("Figure 3: …"); they become searchable chunks like text.
- Annotations: the model does **not** draw. It gets the labels the page really has (text boxes inside the figure with
  their positions, from `pdf_reader`) and chooses which to point at; the interface draws arrows and numbers as SVG
  over the image at those positions. So an arrow always points at something that is on the page. A vision model
  (`vision_service.py`) can be used later to describe figures without text labels.
- Interface: a `figure` block in the answer (`ChatArea.jsx`), opening the document viewer on click. Shown from this
  app only, like every image in an answer (`utils/markdown.js`).

**Data stored.** Figure boxes in the index metadata; cached crops beside the upload (vault). **Effort: M.**
**Order:** 3b before 3a: it is smaller, visible at once, and needed by the learning mode's explanations.

## 4. Steering a running web task (design only; not built now)

The web-task code is being reworked on `feat/browser-28` (frames, tabs, the browser bar), with open pull requests on
top of it. This idea is built **after** that work is merged, as one change on top of it, so the two do not collide.

**4a. New guidance while the task runs.** Today the user can pause, resume, stop, or answer a question the task asks
(`webtask:pause`, `webtask:resume`, `webtask:reply` in `desktop/webtask.js`; the loop is `runTask` in
`desktop/webtask-core.js`). New: a text field on the task card (`WebTaskCard.jsx`) and in the task window's bar
(`webtask-bar.html`). `webtask:steer` puts the text in a queue on the running task; `runTask` takes the queue at the
start of its next step, after the current tool call has finished, and adds it to `buildMessages` as a note from the
user ("The user adds: …"), the same place the answers to its questions go. The task is not stopped and its step
count goes on. Rules that do not change: guidance is the user's own words, so it can name a new address (like the
task text), but it never switches off a confirmation: buying, sending, signing in still ask. A scheduled task
(look-only) takes no guidance. Data: the guidance is kept in the task's record in the chat. **Effort: S–M.**

**4b. Jobs that survive a restart.** Scope first: background jobs of the engine already continue after a restart
where it matters (indexing retries in `core/index_retry.py`; the summaries keep their state per document). What is
lost today is a running web task and a long Studio run. Proposal: a small job table in the desktop app
(`userData/jobs.json`, written through the same sealing as the task profile): task, model, language, the steps done
(tool, result summary), state. After a restart the card shows "Interrupted: continue?"; continuing starts `runTask`
with the done steps as history and the page reloaded. It never continues by itself, and never repeats a step that
needed the user's yes. **Effort: M.** Scheduled tasks keep their own rule (a missed run runs once at the next start).

**4c. Context meter.** Ollama returns `prompt_eval_count` and `eval_count` with every answer; we set `num_ctx`
ourselves (`llm_service.generate_chat` grows it per model, the web task uses a fixed 16384). Engine: pass the two
counts and the window at the end of a stream (a response trailer line the interface strips, or a small
`GET /chat/session/{id}/usage`). Desktop: `runTask` emits them with each step event. Interface: a thin bar with
"12,400 of 16,384 tokens" under the message box and on the task card, in the locale's digits; at 80 % a hint "start a
new chat or let StarkLLM summarize this one" (the summarize button exists). Nothing stored. **Effort: S.**

## Suggested order

1. **Side question** (this change). Small, useful everywhere, and the learning mode builds on it.
2. **Context meter (4c).** Small, independent of the browser rework on the chat side; the task-card half waits for 2.8.
3. **Figures in answers (3b).** Medium, visible, reused by 2 and 3a.
4. **Steering a web task (4a)**, right after `feat/browser-28` and its pull requests are merged; then **4b**.
5. **Learning mode (2)**, in the four parts named above, each measured.
6. **Knowledge map (3a)**, last: the largest uncertainty about quality on small local models.
