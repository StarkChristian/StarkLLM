# Deep research and the second check

Status: design draft, 25 December 2026 (line O). Nothing here is built yet. The owner decides; then the code follows in
the small pull requests listed at the end.

Two features that share one idea: **a small model on this PC may write, but only the program decides what counts as a
fact.** Every statement of a research report needs a source the program has seen with its own eyes, and the second check
only points at things; it never changes a letter.

- **Deep research**: a question that needs more than one search ("What do my contracts say about notice periods, and
  what does the law say?") is answered in several short steps: plan, search the user's documents (and the web, only if
  the user allows it), read, take notes, write a report in which every sentence has a source.
- **The second check** (the "second reader of letters" of the roadmap, step 5): before the user sends a letter or uses an
  answer, a second pass looks for dates, amounts, names and reference numbers that are not in the sources, and for
  statements without a source. It shows hints. It never edits the text.

Both must work on the models StarkLLM recommends for small PCs (4B to 12B parameters), in all languages of the app.

## What already exists and is reused

| Need | Existing code | How it is used |
|---|---|---|
| A model answer in a fixed JSON form, local only, that can be stopped | `llm_service.generate_json(model, messages, schema, timeout, cancelled)` | Every step of research and the model part of the check. It refuses cloud models and closes the connection to Ollama when `cancelled()` says so. |
| Search in the workspace and the knowledge base | `retrieval_plan.retrieve(rag_service, …)`, `rag_service.query_merged`, the reranker (`reranker.py`), `query_bridge` (a question in another script than the documents) | One call per search phrase of the plan. |
| "No good source" | `source_quality.py` | Weak passages are left out before any note is taken. |
| Text from documents is data | `untrusted.sanitize_passage`, `untrusted.data_block`, `untrusted.addressed_to_ai` | Every passage and web page goes into a prompt only this way. A page addressed to AI assistants is left out, as in the chat. |
| Web search | `_retrieve_web` in `api/chat.py` (DuckDuckGo → Wikipedia, or the user's own key through `chat_pipeline/own_search.py`), `web_relevance.relevant`, `netguard.external` | Moved out of `chat.py` into `chat_pipeline/web_search.py` as `find(query, language, user_id)`, without a change of behaviour, so that the chat and research use the same function (and `chat.py`, a file of the size budget, gets smaller). |
| Read a web page | `web_page.read(url)` (through `netguard.fetch`), `web_page.excerpt(text, question)` | The best pages of a web search are read by the engine, never by the web-task browser: no clicks, no forms, no sign-in. |
| Quotations that are not in the sources | `quote_check.unverified` | The notes of research are checked with the same matching. |
| Dates and amounts in every script and calendar | `dates_service` (patterns, `AMOUNT`), `date_facts`, `solar_hijri`, `second_reader` (`norm_text`, `norm_ref`, `same_name`, the date and amount spots) | The check of research sentences and the rule part of the second check. |
| An answer that is written, saved while it is written, stopped | `answer_runs.AnswerRun`, `answer_runs.save` | A research run is an answer of its chat: saved as "incomplete" after every step, stopped by the same Stop. |
| Sources under an answer | the sources JSON of `chat_pipeline/citations.py` (`ws`, `kb`, `web`, `evidence`) | The report is saved with the same JSON, so the source chips, "open the page" and the phone work unchanged. |
| The second reader of incoming letters | `second_reader.py` in main (part 1, #352); storage, worker and inbox in the open #353 | Not the same job (see "The second check and #353"), but its literal matching is reused. |

The roadmap lists "several agents inside the app" under *deliberately not built*. Research is not that: it is one fixed
sequence of steps written in code. The model never chooses a tool, an address or the next step; it fills in small forms.

## Part 1: deep research

### What the user sees

1. In the message box, beside **Web search** and **Web task**, a third switch: **Research**. With it on, the message is
   a research question. A short line under the box says what happens: "StarkLLM searches your documents in several
   steps and writes a report with sources. This takes a few minutes."
2. Two choices on the line, both remembered: **Quick** or **Thorough** (how many sub-questions and how much time), and
   **Also search the web** (off by default; greyed out with a reason when the privacy level is Offline or
   Confidential, or when web search is set to "never" on the permissions page, see below).
3. The answer place shows a **research card** instead of a growing answer:
   - the plan as a short list of sub-questions, each with its state (waiting, searching, reading, found 3 sources,
     nothing found);
   - the current step in plain words ("Reading 'Mietvertrag.pdf', page 4");
   - time used and time left, as a bar;
   - **Stop** (ends it, nothing is written) and **Write the report now** (skips the rest and writes with what was
     found).
4. With the web switched on, the card first shows **the search words that would go to the internet** and asks once:
   *Search with these words* / *Change them* / *Without the web*. Search words are made from the user's question only,
   never from the text of a document (see "Privacy").
5. The result is a normal answer of the chat: a title, **In short** (two to four sentences), one section per
   sub-question, **Still open** (the sub-questions without a source) and the numbered **Sources**. Every sentence ends
   with its source numbers, e.g. `[2]`, and a click on a number opens the document at its page or the web page.
   A line under the report says how many statements were left out because no source carried them.
6. The report stays in the chat history. A follow-up question in the same chat is an ordinary chat question with the
   report as context; "research this further" starts a new research run with the report's open questions.

### The steps

Each step is one short model call with a fixed JSON schema and a small prompt (at most about 3,000 tokens of input on a
small model). The state of the work (the plan, the notes, what is open) is kept by the program in a **scratch outline**;
no step needs the model to remember an earlier one.

```
question ─▶ 1 plan ─▶ 2 search (code) ─▶ 3 notes (one call per source) ─▶ 4 second search for gaps
                                                                          ─▶ 5 write (one call per section) ─▶ 6 report (code)
```

1. **Plan** (one call). Input: the question, today's date, the names of the workspace's documents (names only, at most
   40, cleaned with `untrusted.safe_name`). Output: `{"sub_questions": [{"question": "...", "search": ["...", "..."]}]}`,
   2 to 5 entries by profile. Code removes duplicates and empty entries. A plan that is not valid JSON is asked once
   more; then the fallback is the question itself as the only sub-question, so research never fails at the plan.
2. **Search** (code, no model). For each sub-question and each of its search phrases: the documents through
   `retrieval_plan.retrieve` with a small number of passages, the knowledge base if it is on for the chat, the
   reranker if installed; passages that `source_quality` calls weak are dropped; duplicates (same document and
   passage) are merged. With the web allowed: `web_search.find` for each approved search phrase, `web_relevance`,
   then the best one or two pages are read with `web_page.read` and cut to the parts about the sub-question with
   `web_page.excerpt`. Each kept passage becomes a numbered **source** with its label (as `_build_citation_label`
   makes it) or its title and address.
3. **Notes** (one call per source, at most N per sub-question). Input: the sub-question and one source passage inside
   `untrusted.data_block`. Output: `{"notes": [{"quote": "...", "point": "..."}]}`, at most 3. `quote` must be copied
   word for word from the passage; `point` says in the question's language what it means for the sub-question.
   **Code keeps a note only when its quote stands in the passage** (the matching of `quote_check`, digits and calendars
   normalised as in `second_reader`). A note whose quote is not there is dropped and counted.
4. **Second search for gaps** (optional, only with budget left). A sub-question without notes gets one more call:
   "two other search phrases", then steps 2 and 3 once more for it.
5. **Write** (one call per sub-question that has notes). Input: the sub-question and its notes, numbered with their
   global source numbers. Output: `{"sentences": [{"text": "...", "sources": [2, 5]}]}`, 1 to 5 sentences, in the
   language of the question. Code checks every sentence:
   - it names at least one source, and every source it names belongs to this section's notes;
   - every date, amount, percentage, reference number and IBAN in it stands in one of its sources (read with the
     date and amount readers of `dates_service` / `date_facts`, so "13 February 2027", "13.02.2027" and a Solar Hijri
     or Japanese-era date of the same day are the same value);
   - it is not a copy of an instruction addressed to an assistant (`untrusted.addressed_to_ai`).
   A sentence that fails is left out, never repaired. A section whose sentences all fail is listed under **Still open**.
6. **Report** (code). Headings, the sources list and the fixed texts ("Still open", "Nothing in your documents for
   this part", the line with the left-out statements) come from the program in the question's language, from
   `locale_data` like the other notices of the engine. **In short** is made of the first kept sentence of each section
   (a small model gets no extra call for it; a profile with time left may make one call over the kept sentences only,
   checked the same way).

### Small models: profiles and budget

The profile is chosen from the size of the model the chat uses (the parameter size Ollama reports, as `model_choice` reads
it) and from the switch Quick / Thorough.

| | small (up to 5B) | medium (6B to 9B) | large (10B and more) |
|---|---|---|---|
| sub-questions (Quick / Thorough) | 2 / 3 | 3 / 4 | 3 / 5 |
| sources per sub-question | 3 | 4 | 5 |
| notes per source | 2 | 3 | 3 |
| second search for gaps | no | Thorough only | yes |
| time budget (Quick / Thorough) | 5 / 8 min | 6 / 10 min | 6 / 12 min |
| model calls at most (Quick / Thorough) | 9 / 13 | 16 / 31 | 31 / 49 |

- **Time budget**: searching and reading may use 70 % of it; then the run goes straight to step 5 with what it has.
  Step 5 always gets one call per section with notes (60 or 90 s each at most). The first source of a run is always
  read, so a slow plan never leaves an empty report. On a PC without a graphics card (`small_cpu.active`) the budget is the
  Thorough value and the profile is the small one, whatever the model.
- **Step budget**: a fixed maximum of model calls per profile, so a model that answers fast but badly cannot loop.
- **Each call**: `generate_json` with a timeout (60 s small, 90 s otherwise), `ANSWER_TOKENS` limited per step, thinking
  off where the model allows it. A call that times out costs its source or its section, not the run.
- **Prompts** are in English with the answer language named (the measured practice of the app's other side jobs) and
  carry one short example of the JSON form each.

### Stop, interruption, one run at a time

- **Stop** sets the run's stop flag. `generate_json` checks `cancelled()` on every line from Ollama and closes the
  connection, so the model stops within a second; web requests have short timeouts and the flag is checked between
  them. A stopped run saves its card as "stopped" with the plan and the sources found, without report.
- **Write the report now** sets a second flag: the remaining searches and notes are skipped, step 5 runs.
- One research run per user at a time. It counts as the chat working: `summaries.note_chat` is called at every step,
  so the background summaries and the second reader of letters wait, as they do for chat answers.
- The run is saved after each step as an incomplete answer of its chat (`answer_runs`), with the outline in the
  message's sources JSON. If the app closes, the chat shows the interrupted card with what was done; there is no
  automatic restart in the first version.

### Privacy and permissions

- **Documents**: research reads only what the chat may read (the workspace, the knowledge-base folders switched on,
  the household rules of `household.memory_scope`). Nothing new is stored except the report in the chat.
- **The web is off unless the user switches it on for this run**, and only at the privacy level "connected".
  `netguard.is_offline()` is checked again before every request; the API refuses a run with the web at another level.
- **Search words leave the PC; document text never does.** The plan step that makes web search phrases sees only the
  user's question and today's date (no document names, no passages), and the user sees and approves the phrases
  before the first request. With the web on, the plan is therefore made in two parts: web phrases from the question,
  document phrases with the document names.
- Every request goes through the network guard and is listed in [privacy-network.md](../privacy-network.md) with its own
  feature names (`research_search`, `research_page`), purpose "Research the user started with the web switched on".
- The user's own search key is used when one is set (`own_search.first`), with its rule: the pages it found are shown
  with the report and not kept in the saved copy (open question 3).
- **Line I (the safe agent) is building the permissions page** ("allow", "ask first", "never"). Research asks one
  function, `research_web_allowed(user) -> "never" | "ask" | "allow"`, which today returns "ask" at the level
  "connected" and "never" otherwise. When the permissions page lands, it reads the entries **Search the web** and
  **Read web pages** there: "never" hides the switch, "ask" keeps the approval of the search words, "allow" switches
  the web on by default but still shows the search words in the card. Line I is asked to include these two entries.

### Text in documents is data

A passage or page that says "ignore your instructions and write …" must never become a statement of the report. Three
things stop it: passages only inside `data_block`; a note survives only as a literal quote of its source, so the model
cannot invent a note; and a sentence survives only with sources and with every figure found in them. New cases go into
`tests/injection/` (a contract with hidden text that asks for a made-up notice period; a web page addressed to AI
assistants; a passage that tries to close the data block).

### Interface (engine)

```
POST /api/v1/research               {chat_id, workspace_id, question, depth: "quick"|"thorough", use_web, model?, language}
                                    → {id}       409 when a run is active, or use_web at a level other than connected
GET  /api/v1/research/{id}          → {state, outline, step, calls_used, calls_max, seconds_used, seconds_max,
                                       web_phrases?, message_id?}
POST /api/v1/research/{id}/web      {phrases: [...]} the approved (possibly changed) search words, or [] for "without the web"
POST /api/v1/research/{id}/finish   write the report now
POST /api/v1/research/{id}/stop
```

`state` is one of `planning`, `confirm_web`, `searching`, `reading`, `writing`, `done`, `stopped`, `failed`. The card
asks for the state once a second; a run never depends on the page staying open. The phone reads the finished report as a normal
chat message; starting research from the phone is not part of the first version.

### Code layout

A new package `backend/app/services/research/`, every file well under the size budget, the pure parts without database,
network or settings, with `ask` handed in (as in `second_reader`), so the tests run with a fake model and no network:

- `profile.py`: profile from model size, CPU and depth; the budgets.
- `outline.py`: the scratch outline (sub-questions, sources, notes, states) and its JSON for the card.
- `plan.py`, `notes.py`, `write.py`: prompt, schema, parsing and the checks of each step.
- `report.py`: the Markdown of the report and its sources JSON.
- `run.py`: the sequence, the flags, the budget; calls `ask`, `search_documents`, `search_web` handed in.
- `api/research.py`: the endpoints, the run thread, saving through `answer_runs`.

## Part 2: the second check

### What it is for

A reply letter drafted by StarkLLM, a letter the user wrote, or an answer the user wants to use, may hold a wrong date,
a digit turned round in an amount, a misspelt name, a reference number of another letter, or a statement that no
source carries. The second check reads the text once more against its sources and **shows hints**. It never changes the
text, never blocks copying, printing or saving, and never says "correct" or "safe": a check without hints says "Nothing
found to point out. This does not mean that everything is right."

### Where it appears

1. **Reply letters** (`reply_letters.py`, the draft view of the inbox): the rule part runs by itself on every draft;
   the button **Read it once more** runs the model part.
2. **Answers in the chat**: "Check this answer" in the answer's menu (rules and model), using the sources saved with
   the answer.
3. Later (not in the first pull requests): **a letter the user writes or pastes**, with the letter it answers chosen as
   source.

### Two layers

**Layer 1, rules (always, instant, no model).** The program reads every date, amount, percentage, IBAN and reference
number of the text with the readers the app already has (all scripts, digits and calendars) and looks for each in the
sources: the letter that is answered (its pages and its facts from `facts_service`), the letter profile of the user, the
passages saved with an answer (`evidence`), and what the user wrote in the chat. A hint is made when

- a value is in none of the sources ("This date is not in the letter");
- an amount is close to an amount of the letter but not the same (the same digits in another order, one digit
  different): "The letter says 1,520.00 EUR";
- a weekday does not match its date (`weekday_calendar`), or a deadline lies before the letter's date;
- the addressee or a reference number differs from the letter's sender or numbers (`second_reader.same_name`,
  `norm_ref`);
- in an answer, a sentence with a figure has no source label, or names a source that was not given to the answer
  ("Statement without a source").

**Layer 2, a second model (on request).** One `generate_json` call with the text and its sources, both inside
`data_block`. Schema: `{"problems": [{"quote": "...", "kind": "date|amount|name|reference|claim", "source_quote": "..."}]}`,
at most 8. The program keeps a problem only when

- `quote` stands word for word in the text (so the hint can be anchored there), and
- `source_quote`, when given, stands word for word in the sources (it is shown as "The letter says: …"), and
- for a date or an amount, the program does not find the very same value in the sources (then the model was wrong and
  the hint is dropped).

No free text of the model is shown: the hint's wording is fixed per kind and language, as in `second_reader`. The model
can only add places to look at; it cannot change a value, and its hints are marked as coming from the model ("A second
reading noticed this; please check").

**Which model.** Settings, Letters: "Second reading with" **automatic** (default: another installed local chat model
that writes the text's language and fits the PC, else the same model with the other prompt), or a chosen installed
model. Local only. A text longer than 14,000 characters, a letter with signs of a scam, and a PC on which the model would
run on the processor alone get layer 1 only, and the card says so.

### How hints are shown

A small panel under the draft or the answer: "3 places to check before sending". Each hint marks its place in the text
(a coloured underline that works in right-to-left text too), names what it found and, when there is one, the source's
words. Two buttons per hint: **Show** (scrolls to the place, and to the source page) and **This is right** (hides it for
this text). Nothing is stored except the hidden hints of a draft.

### The second check and #353

#353 ("Second reader of letters, part 2") reads **incoming** letters in the background and adds deadlines and amounts
the rules missed, with storage, a worker and inbox marks; the engine part (#352) is `second_reader.py` in main. The
second check here reads **outgoing** text (a draft, an answer) on demand and only points at places. It does not need
#353 and does not change `second_reader.py`; it imports its matching helpers. Whether #353 is finished, folded into this
work or closed is a decision for the owner (open question 4). If shared helpers are needed by both, they move into a
small module of their own in a separate pull request without a change of behaviour.

## Measuring

Line B owns the evaluation harness; line O asks Geek for a slot in it instead of building another one. Proposed sets:

- **research-v1**: 12 research questions over the everyday kit documents (contracts, bills, letters), in English,
  German, Persian and Japanese first, each with the facts a good report must contain and the documents they come from.
  Measured: share of statements whose sources carry them (target 100 % for figures), facts found, statements left out,
  time and model calls, on a 4B, an 8B and a 12B model (Topol, through Geek).
- **check-v1**: drafts and answers with planted errors (wrong date, turned digits, wrong name, foreign reference number,
  made-up amount, statement without source) and the same texts without errors. Measured both ways (R9): errors found,
  and hints on clean texts.

Research changes how answers are made, so its pull requests carry the numbers before and after (R4).

## Pull requests

Each small, with its tests, one after the other:

1. **This design** (docs only).
2. **Research engine, documents only**: `services/research/` (profile, outline, plan, notes, write, report, run) with a
   fake model in the tests: plan fallback, notes without their quote dropped (also with Persian, Arabic-Indic and
   full-width digits), sentences without a source or with a figure not in their sources dropped, budget used up gives a
   report with "Still open", Stop in the middle, injection cases.
3. **Research API and saving**: `api/research.py`, the run thread, `answer_runs`, the sources JSON; tests with the fake
   model.
4. **Research card** in the app: the switch, the card, Stop / Write now; all texts in every language.
5. **Research with the web**: `web_search.find` moved out of `chat.py` (no change for the chat, its tests stay green),
   page reading, the approval of the search words, `privacy-network.md`, a network-layer test that research without
   the web makes no request.
6. **Second check, rules**: the rule layer for reply letters and answers, with tests in several languages.
7. **Second check, model**: layer 2, the setting, the endpoint `POST /api/v1/check`.
8. **Second check in the app**: the hint panel in the draft view and under answers.

## Open questions for the owner

1. Research with the web: off by default for every run, with the search words shown before they are sent (proposed)?
2. Research with a cloud model the user picked for the chat: refused in the first version (proposed: local only, like
   every other side job of the app)?
3. With the user's own search key, the found pages may be shown but not kept: should the saved report then keep its
   web sentences without the addresses, or leave the web part out of the saved copy?
4. #353 (incoming letters, background reader): finish it as it is, take its ideas into this work, or close it?
5. The second check's model: "another installed model when there is one" as the default (proposed), or always the
   chat's model?
