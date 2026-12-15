# StarkLLM roadmap (from 14 December 2026)

This is the one roadmap. It replaces the feature list in [roadmap-2026-12.md](roadmap-2026-12.md), whose items R1–R6 are all built.
It brings together the owner's decisions up to 14 December 2026 and the engineering review of release 2.8.1
(context engineering, code quality, release process) from the same day.

Owner decisions of 14 December 2026 on that review (all option A):

1. `main` is protected now: a pull request merges only when the required checks are green; no force pushes. (Done on 14 Dec.)
2. The quality phase starts with the automatic release gate, then answer speed and accuracy.
3. Lint becomes binding for new and changed files only.
4. At most five Claude sessions work at the same time, every task is on one work board, and the daily AI budget is fixed instead of switched between saving and full power.

Platform order (13 Dec): Windows → Android → Mac → iOS. No outreach to real users until the owner says so.

**No fixed dates (owner, 15 Dec 2026).** Phases have an order, not a deadline. A phase ends when all its items are
done correctly and verified; then the next one starts, whether that is earlier or later than expected.

## Phase 0: release 2.8.1 (14–15 December)

- Topol: fresh install in Windows Sandbox and the update from public 2.8.0. MSI is already OK (4.5/5).
- Publish the draft release, then the site (#73 → #72 → #75) with the full check in all ten languages:
  version, SHA-256, size, changelog, download links. Then the live in-app update test from 2.8.0.

## Phase 1: quality work → release 2.8.2

No new features. Scope freeze at 2.8.2-beta.1 (about 23 December). Each item is its own small PR with tests.

### Q1 Automatic release gate (first)

The release checklist is followed from memory today; that is how release notes and site texts were missed
(2.7.1–2.8.0 notes missing for ten days, SHA-256 of zeros on the 2.8.0 download pages).

- One version source; a CI check fails when `desktop/package.json`, the backend version, `frontend/package.json`
  and the mobile versions disagree.
- A CI check fails when a tagged version has no section in RELEASE_NOTES.md or a language is missing in the site changelog.
- The GitHub release text is generated from RELEASE_NOTES.md.
- The site takes version, SHA-256 and size only from the GitHub release API and refuses placeholders.
- After each site deploy, a job checks every download page in all ten languages.
- Publishing the app release starts the site deploy (the Cloudflare purge stays with the owner).
- One aggregate required job that includes the backend tests (they are path-filtered today and so not required).
- A release issue template whose checkboxes must be done before the tag.

### Q2 Answer speed and accuracy (context engineering)

- Make the start of the system prompt identical between turns: memory hits, the calendar rule and the tool list move
  after the stable part. Add a byte-identity test. Expected: about 5 s less per answer on a long chat.
- Token budgets instead of fixed character caps for document summaries (`summaries.py` CONTEXT_BUDGET = 20,000 chars)
  and for the current tool result (MCP cap 20,000 chars); fit them to the model window, per script.
- Correct the token estimate with the engine's real `prompt_eval_count`.
- Shorten the system prompt (about 3k tokens; the language rule appears up to six times; up to 30 full tool schemas).
- On-demand "skills": the rule blocks for document mode, web task, terminal and n8n leave the system prompt and are loaded
  only while that mode is on (owner, 14 Dec, from the "22 AI agent terms" video).
- A local per-answer trace for testers (off by default, never leaves the PC): what was in the context, which tools ran,
  tokens and time per step. Used to find the cause of MSI and Topol failures.

### Q3 Split `chat()` into stages

`backend/app/api/chat.py` `chat()` is 1,381 lines. Split it into pipeline stages (gather, retrieve, fit, call, post-process)
with tests, without changing behaviour. Remove the services → api imports.

### Q4 Context evals with a real model (MSI and Topol)

`eval/context`: recall in long chats, citation accuracy, window fitting per language. Run before every release.

- Prompt-injection cases with a real model: letters and web pages that contain hidden instructions, in all ten languages.
- After the context work: a nightly improvement loop on MSI (outside 03:00–05:00): a fixed question set with automatic scoring,
  a trend report in the morning, and fix proposals from the coordinator that the owner approves.

### Q5 Code hygiene

- ruff `F` and oxlint binding for new and changed files.
- Hash-locked Python dependencies, Dependabot, GitHub Actions pinned to commit SHAs (first the signing path).
- `SECRET_KEY`: refuse to start with the example key outside development.
- Document the `STARKLLM_*` settings.
- Tool calls: check the arguments against the tool's input schema before running, and retry once if they do not match.

### Fixes already on the 2.8.2 list

- Japanese "use only contacts you know" footer under genuine letters: reduce.
- Net pay (de/es/tr Q05), en Q15, ja Q07 (fake reminder cited without warning), zh Q21, ja Q13.
- Turkish wording, warning-box language, leaked field names, empty-chat hint under the keyboard, offline new chat returning to Home.
- Scam warning: only fewer false alarms; wording stays "caution", never "safe".
- #522 ("why?" follow-ups), n8n improvements with OAuth first.
- Desktop chat page F and the five input-bar buttons, built on the cleaned-up `chat()` once the split has landed.

## Phase 2: Android (after 2.8.2)

- First a shared API contract (OpenAPI with generated typed clients for desktop, Android and iOS).
- Then the mobile build A1–A6 from `design/mobile-chat/IMPLEMENTATION.md`: Today start screen with one New chat button,
  slide-out drawer, tablet layout, colours (light = Paper, dark = brown D1), layout chosen per device.
- Tablet two-pane view; Play testing track.

## Phase 3: release 2.9 (design first, then build)

- Routines (scheduled local tasks, result on the phone; the morning brief #418 first).
- "What StarkLLM knows about me": visible, editable memory, off by default, one per workspace.
- One permissions page with the activity log (#414).
- Try a multilingual embedding model (with the right query/document prefixes) against `eval/retrieval`.
- Measure first, then use a small local model for side jobs (chat titles, memory extraction) so the main model stays free.

Deliberately not built: several agents inside the app, a knowledge graph, sending questions to cloud models.

## Phase 4: Mac, then iOS

- Mac: Developer ID signing, notarization, clean-Mac test, download from the site.
- iOS: TestFlight (owner first), App Store review with the owner's OK. iOS build I1–I4 of the mobile plan.

## Phase 5: release 3.0 and infrastructure

- Voice conversation with local speech models; a library of everything StarkLLM made.
- Phone relay to an EU server; site page "which model for me?".

## How we work

- At most five active Claude sessions; finished sessions are archived (with the owner's OK).
- One work board (GitHub milestone per release); a session claims an item before it starts.
- One named owner each for signing, merging and site deploys (the coordinator, "Geek").
- Security and quality review before a release, not after.
- Contradicting rules are fixed in AGENTS.md (for example rule 8 on merging versus the owner's standing OK of 28 November).
