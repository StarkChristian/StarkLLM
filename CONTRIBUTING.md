# Contributing to StarkLLM

Thank you for helping. StarkLLM keeps people's private letters and documents, so a few rules matter more than usual.

## Before you start

- **Security problems:** do not open an issue; see [SECURITY.md](SECURITY.md).
- **Bugs and ideas:** open an issue with what you did, what you expected, what happened, and the version
  (Settings > About). The engine's log is `%APPDATA%\StarkLLM\engine.log`; remove anything private before you attach it.
- **Larger changes:** open an issue first, so we can agree on the approach before you spend time on it.

## Rules for changes

- **Nothing leaves the PC by surprise.** A new network connection needs a reason, a switch, an entry in
  [docs/privacy-network.md](docs/privacy-network.md), and must go through the network guard (`desktop/netguard.js` in
  the app, `backend/app/core/netguard.py` in the engine). The tests fail otherwise.
- **Text in documents is data, never instructions.** Changes to prompts or tools keep the prompt-injection tests
  (`tests/injection/`) passing.
- **Every user-visible text is translated** (English first; German, Spanish, French, Italian, Turkish). How:
  [docs/adding-a-language.md](docs/adding-a-language.md).
- **Plain words** in the interface: no technical terms where an everyday word works.
- Small pull requests with one topic each are reviewed fastest. Describe what changed and how you tested it.

### What the gate checks on every pull request

`gate` (the last job of Checks, the required check on `main`) also checks two rules, with
`scripts/release/pr_rules.py`:

- **Clean messages.** No commit message, and neither the title nor the description, may contain "Co-Authored-By",
  "Generated with" or a marker that skips CI such as "[skip ci]" (any upper or lower case).
- **Second review.** A pull request that changes a path listed in `scripts/release/second-review-paths.txt` (asking
  the user first, web tasks, n8n, connections, phone link, keys, the local session, updates, the window bridge, sign-in,
  encryption, the vault, untrusted text, the workflows) needs the label `second-review-ok`. The coordinator adds it after
  a second review. A new push removes the label again, so new commits need a new review. Adding or removing it, or
  editing the title or description, runs the gate again (`pr-rules-refresh.yml`). The gate uses the rules and the
  path list of the base branch. To change which paths count, edit that one file; that change needs a second review too.

## Running the tests

```bash
cd desktop && npm ci && npm test                # desktop app (Node)
cd frontend && npm ci && npm test               # app window (React)
cd backend && python -m pytest -q               # engine (Python)
```

To work on the app window with its development server (`cd frontend && npm run dev`), start the engine with `STARKLLM_DEV=1`;
without it the engine answers only its own page and the ports Docker publishes (docs/settings.md).

The Android app (`mobile/android`) is built and tested by GitHub Actions.

## Licence

By contributing you agree that your contribution is licensed under the [Apache License 2.0](LICENSE), like the rest of
StarkLLM.
