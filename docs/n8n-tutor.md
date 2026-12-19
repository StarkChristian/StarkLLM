# n8n tutor: the workflow is built in front of the user

When the assistant creates a simple n8n workflow (`create_workflow_simple`, `desktop/n8n-simple.js`), the tool card can
offer two ways:

- **Show me in the n8n editor**: StarkLLM's browser (Lucy by StarkLLM) opens the normal n8n editor and builds the
  workflow there, click by click, with the visible pointer and the slow typing of web tasks. Each step gets one plain
  sentence in the chat, in the chat's language. The user learns n8n by watching.
- **Create it in the background**: as before, through n8n's MCP access.

The AI model decides only *which* workflow and *which values* (time, feed address, name), the same way as for the
background creation (`n8n-simple.js`, `n8n-fill.js`). The clicks are not decided by a model: every template has a
designed, tested step plan.

The offer comes first on every path: also for a malformed call of a small model that the app can build from the user's
message (`offerOrCreate`), and while the answer is still being written (the editor button then waits until it is done).

## Files

| File | What it does |
|---|---|
| `desktop/n8n-tutor-core.js` | the runner: opens the editor, checks the version, runs the steps, waits for save and run, reads the result (pure, tested with a fake editor) |
| `desktop/n8n-tutor-plans.js` | the step plans and every sentence of the chat (`t()` keys, `desktop/locales/`) |
| `desktop/n8n-tutor/n8n-<major.minor>.json` | the marks (`data-test-id`) of the n8n editor of one version, the node names, the hour labels |
| `desktop/n8n-tutor-page.js` | the page script that finds an element by its marks; exactly one visible match, else nothing |
| `desktop/n8n-tutor.js` | Electron glue: the web task tab as the page, and the card's question `n8n:tutor-offer` |
| `desktop/testdata/fake-n8n-editor.js` | a small fake of the n8n editor with the same marks, for the tests |
| `desktop/tools/n8n-tutor-try.js` | runs the real plan against a real n8n with Playwright (developer check, not shipped) |
| `frontend/src/utils/n8nTutor.js`, `frontend/src/components/N8nTutorChoice.jsx` | the choice on the tool card |

The tutor runs as a web task (`webtask:start` with `tutor`): the same window, tab, pointer, take-over and hand-off.
An element the plan finds gets a number in the page script of web tasks (`window.__starkllmNumber`), so the click
and the typing are exactly the ones of any web task.

## First template: `news_text`

Schedule Trigger (every day at the chosen time) → RSS Read (the feed address) → Aggregate (`title`, so only the
headlines are kept, as text). The workflow is named, saved (n8n saves by itself; the step waits until the address has
the workflow's number), and run once with "Execute workflow", so the headlines appear in n8n's own "Logs" panel and in
the chat. It is never switched on: "Publish" stays the user's decision.

## Rules

- **Never guess a click.** Every target must match exactly one visible element. When an element is missing or
  appears more than once, the tutor stops at that step, says which step, and offers the background creation.
- **Version check first.** The n8n version is read from the editor page before any click. Without a data file for
  that major.minor version (or when the version cannot be read), nothing is clicked; the chat says so and offers the
  background creation.
- **Nothing twice.** When the workflow is saved but the run failed or took too long, or n8n's result panel looks
  different after the run, the card does not offer the background creation: the workflow is already in n8n.
- **Sign-in is the user's.** On n8n's sign-in page the tutor hands over to the user (the hand-off card of web tasks);
  it never types n8n credentials. After "Continue" it checks again (twice at most).
- **Only the user's own n8n.** The address comes from the n8n settings, and it must be in the user's list of local
  tools (Settings › Privacy & network › Local tools on this PC); otherwise the card offers nothing new. No new network
  connection: the tutor only opens the local n8n page in the web task window.
- **One run, never switched on.** The choice on the card says that the workflow is run once; that choice is the
  user's yes for this one run (privacy-network.md, D12b). "Publish" is never clicked.
- **No AI model needed**: the tutor does not ask a model; it works also when no local model is installed.

## Checked against n8n

`n8n-3.5.json` was found and checked against n8n 3.5.4 (Docker image of December 2026, English editor): a full run
built, saved and ran the workflow (20 headlines of a public feed), the workflow read back through n8n's REST API had
the three nodes, their values and connections, and was not active. A run with a feed that does not exist stopped with
"the run did not work" (the node is marked with `canvas-node-status-mark-error`). Without a session the tutor handed
over the sign-in.

## Adding a template or a version

- Template: a plan in `n8n-tutor-plans.js` (`PLANS`), the match in `offerFor` (`n8n-tutor-core.js`), the sentences in
  all languages, a test with the fake editor, and a real run with `desktop/tools/n8n-tutor-try.js`.
- Version: copy the data file, check every mark with a real run of that version, set `checkedWith`.

Tests: `desktop/test/n8n-tutor.test.js`, `frontend/tests/n8nTutor.test.mjs`.

First-time setup (n8n's account, its MCP access, the sign-in, the address for StarkLLM's browser) is led by the checklist
"First steps with n8n" in Settings ([connections.md](connections.md#n8n-the-users-own-instance)).
