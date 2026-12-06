# AGENTS.md: guide for coding agents

StarkLLM is a private AI assistant for letters and documents that runs on the user's own PC. This file is the short
map for automated coding agents (and new contributors). The full rules are in [docs/RULES.md](docs/RULES.md) and
[docs/CHANGES.md](docs/CHANGES.md); [CONTRIBUTING.md](CONTRIBUTING.md) is the human version.

## Where things are

| Folder | What | Language |
|---|---|---|
| `backend/app/api/` | the engine's HTTP endpoints (FastAPI) | Python |
| `backend/app/services/` | the engine's logic: reading documents, search, dates, models | Python |
| `backend/app/core/`, `backend/app/db/` | settings, network guard, security; database models | Python |
| `backend/tests/`, `backend/scenarios/` | engine tests; answer-quality scenarios (measured, not run in CI) | Python |
| `frontend/src/` | the app window (React + Vite); texts in `frontend/src/i18n/*.json` | JS/JSX/CSS |
| `desktop/` | the Windows/macOS app (Electron): engine start, updates, web tasks, phone link; texts in `desktop/locales/` | JS |
| `mobile/android/`, `mobile/ios/` | phone apps (Kotlin, Swift); texts in `res/values-*` and `.xcstrings` | Kotlin/Swift |
| `relay/` | the small relay that introduces the phone to the PC | JS |
| `tests/injection/` | prompt-injection cases (text in documents is data, never instructions) | Python/JSON |
| `scripts/` | repository checks (languages, architecture, third-party list) | Python |
| `docs/` | lasting guides; design notes and plans | Markdown |

Layers: `api` calls `services`, `services` call `core`/`db`, never the other way round. In the desktop app, the
`*-core.js` modules hold the logic without Electron and are what the tests load. `scripts/check-architecture.py`
enforces both and the size budgets below.

## How to test

Run the tests of the part you changed; CI runs everything else.

```bash
cd frontend && npm ci && npm test && node scripts/check-i18n.mjs && npm run build   # app window, all languages
cd desktop  && npm ci && npm test                                                    # desktop app
cd backend  && python -m pytest -q tests --ignore=tests/run_rigorous_e2e.py          # engine
python3 scripts/check-languages.py && python3 scripts/check-architecture.py          # repository rules
```

- The backend tests are meant to run inside the engine image (`backend/Dockerfile`), as CI does; they also pass with
  no network at all (`docker run --network none`). Do not add a test that needs the internet or a language model.
- Accessibility: `cd frontend && npm run build && npm run a11y` (needs Playwright and axe-core, see `checks.yml`).
- Android and iOS are built and tested by `.github/workflows/android.yml` and `ios.yml`.

## Rules

1. **Every user-visible text in every language.** English is the source (the key); add the translation to all of
   `frontend/src/i18n/{ar,de,es,fa,fr,it,ja,tr,zh}.json` (and to `desktop/locales/` or the phone string files when the
   text is there). `check-i18n.mjs` fails on a missing key. Plain everyday words, no technical terms.
2. **Persian word for "computer":** always the plain form (U+0631 U+0627 U+06CC U+0627 U+0646 U+0647). Never add the
   ezafe mark U+0654 after it, and never the suffix ZWNJ + U+06CC.
3. **Public text only in the approved languages** (code, comments, docs, commits, pull requests: English, German,
   Spanish, French, Italian, Turkish). Arabic script only in the translation files listed in
   `scripts/check-languages.py`.
4. **No security details in public text.** This repository and its pull requests are public. Never describe a
   weakness, a way around a protection or an audit finding in code comments, commits, pull requests or docs; describe
   the fix in neutral words ("tighten the check", "add a test") and report problems as in [SECURITY.md](SECURITY.md).
5. **Nothing leaves the PC by surprise.** A new network connection goes through the network guard
   (`backend/app/core/netguard.py`, `desktop/netguard.js`) and is listed in
   [docs/privacy-network.md](docs/privacy-network.md). Secrets are never logged or committed.
6. **No new giant files or functions.** A source file stays under 800 lines and a backend function under 150; the
   older large files are listed in `scripts/architecture-budget.json` and may not grow. Split instead.
7. **Small pull requests, one topic each,** using `.github/pull_request_template.md`, with the test that would have
   caught the problem. Changes to how answers are made are measured with `backend/scenarios` before and after (R4).
8. **Agents do not merge and do not release.** The owner approves every merge into `main` and every release (R1).
