# Lucy: plan for StarkLLM's own browser (web tasks)

Status: proposal of 30 November 2026, after 2.7.0 (main `ec34ab5`). Nothing here is built yet. Each item is meant to be
one pull request, with tests and green checks. Related: [web-tasks.md](web-tasks.md),
[browser-features.md](browser-features.md), [privacy-network.md](privacy-network.md).

Name: the owner approved **Lucy**, after StarkLLM's blue robot. Message idea: *Lucy does the task on the web for you.*

Order: **A** safety, **B** stability, **C** what the user sees, **D** the name, **E** context and agent loop. A and B
come first, so that the name goes on something that holds. Sizes: S = under a day, M = one to three days.

## A. Safety: ask before every step that cannot be undone

Enforced in code, as today, never by the model following a prompt. Weaknesses found in review are handled through
[security-process.md](security-process.md) and are not listed here.

| # | Item | Size | Done when |
|---|---|---|---|
| A1 | The confirmation rules are reviewed as a whole, with one test set of labels and pages for all ten app languages. The page's language does not have to be the app's. | M | At least 12 risky, 6 secret and 12 harmless cases per language pass. |
| A2 | The decision looks at the whole action (what is submitted, where to, what the page is about), not only at a label. | M | A fixture page per case passes; a plain search does not ask. |
| A3 | The question says what will happen: the label, the site, and the values of the form (never of secret fields). One yes is for one action. | S | The card shows site, label and values. |
| A4 | Secrets are also recognised by their value: a card number or an IBAN (check digits) is never typed by Lucy. | S | Test with valid and invalid numbers. |

Unchanged: passwords, card data, codes and CAPTCHAs are the user's; site rules; only http/https; no downloads by a task.

## B. Stability

Found by reading the code and with small probes on `ec34ab5`.

| # | Item | Size | Done when |
|---|---|---|---|
| B1 | With 20 tabs open, a new task gets no tab and cannot work. It should ask the user to close one, or use the tab of a finished task. | S | Test with 20 tabs. |
| B2 | When the engine does not answer who is signed in, the browser window is closed as after signing out, and a running task ends. Only a real sign-out or another account may do that. | S | Test: no answer keeps the window; sign-out and another account close it. |
| B3 | A task that starts while a panel (history, favourites, downloads) is open works behind it. | S | The panel closes; the task's tab is in front. |
| B4 | The user's own click or key in the page of a running task makes the task wait (today only the bar and the tabs do). The task's own events must not count. | M | Real-window test: one user click pauses, ten task clicks do not. |
| B5 | Take over waits at most 15 s for the step in progress. A step that is still running then must be cancelled, not raced. | M | A page that answers after 20 s: nothing is typed after the user took over. |
| B6 | Find marks stay in the tab the user leaves. | S | Test. |
| B7 | A page that crashes or hangs: a clear step, one reload, then finish. | S | Test with a crashed page. |
| B8 | Frames (cookie banners, booking widgets), shadow DOM and custom lists: measure on ten sites first, then one pull request per cause. | M | The measured list is in the pull request. |

## C. What the user sees: step by step

| # | Item | Size | Done when |
|---|---|---|---|
| C1 | One line for the current step, in plain words, in the chat card **and** in the browser's bar (reading, choosing the next step, clicking, typing, waiting for you), with time and step number. | S | Every phase has a text in ten languages; screen readers hear a change once. |
| C2 | The element Lucy acts on next is outlined for a moment. Drawn over the page, not in it, so a site cannot see or change it; off with reduced motion. | M | Right place at 100, 125 and 150 % zoom. |
| C3 | Pause, Resume and Stop in the browser's bar too. Stop works in every state, also while the model thinks or a question is open. | S | From press to end at most 2 s in each state (the call to the model is ended). |
| C4 | Open questions also show in the bar ("Lucy needs you"), with a button to the question. The yes itself stays in the chat card, where a web page cannot imitate it. | S | The button works with the chat in another view. |
| C5 | The step list groups steps by site, says why a step failed, and keeps what was asked and answered. | S | A 20-step task fits one screen when collapsed. |
| C6 | Steps and answers are kept on the PC with the task (today the answer is), without secret values and form contents. | M | Opening an old chat shows the steps. |

## D. The name Lucy

**Is there a translation?** No. All nine translation files already write **Lucy** in Latin letters in all six texts that
name her, also in Arabic, Persian, Chinese and Japanese. The plan keeps that: one spelling everywhere, like "StarkLLM".
A phonetic spelling would make a second name for the same robot; a native reviewer may still suggest it, then for all
texts at once. Grammar is the reviewer's: Turkish suffixes with an apostrophe, the feminine in Spanish and Arabic, and
direction isolation for the Latin name in right-to-left text.

| # | Item | Where | Size |
|---|---|---|---|
| D1 | Words first, in a short table for approval: the mode ("Lucy", with the line "Lucy does the task on the web for you"), states ("Lucy is working here", "Lucy waits for you", "You have taken over"), results, questions. "Web task" stays the name of the thing (saved and scheduled web tasks), because it says what it is. | English | S |
| D2 | Browser window: title ("Page · Lucy"), bar texts, the robot as the sign of the tab she works in. | `desktop/webtask.js`, `desktop/locales/*` | S |
| D3 | Chat: the switch and its tooltip, the card, questions, errors, "Open the browser". | `InputBar.jsx`, `WebTaskCard.jsx`, `webTaskText.js`, `frontend/src/i18n/*` | M |
| D4 | Settings: site rules, stored data, scheduled tasks, privacy list, notifications. | `frontend/src/i18n/*` | S |
| D5 | Website, help and screenshots after the app is released (separate repository). | site | M |

Three traps:

1. Settings has "Show Lucy, the helper robot". Turning that off hides the drawing; it must not look like it turns web
   tasks off, or the other way round.
2. The guide lets Lucy say "Nothing is sent anywhere" about documents. A Lucy who goes to websites does contact them.
   Both must be true where they stand: documents stay on the PC; on the web, the task's sites are contacted.
3. Lucy is software. The browser's identity towards websites does not change, and questions that need a yes say which
   program asks.

## E. Context and the agent loop

From the study of the video "How Claude Code Works" (Mehrzad Samadi), mainly its proposal P7, next to
[#211](https://github.com/StarkChristian/StarkLLM/pull/211). What the loop already does well: one prompt per step, about
the same size throughout, old pages dropped. What it lacks:

| # | Item | Size | Done when |
|---|---|---|---|
| E1 | Context size per model instead of a fixed 16384: comes with #211. | - | #211 merged. |
| E2 | Budget per step: what is left after rules, task, steps and notes decides how much page text and how many elements go in, elements in view first. The rules and the task are never cut. | M | A full page, 12000 read characters and 30 steps stay in the window. |
| E3 | Notes: the model writes down a fact (at most 15, 200 characters each) and sees them in every step. The address comes from the code, not the model. Notes are page data, marked untrusted. | M | "Compare the price on four pages" without a second visit; a planted instruction in a note is not followed. |
| E4 | Plan: for a task with several parts, two to six short points, open or done, shown in the card and the bar. Finish with open points is asked back once. | M | Two-part tasks: both parts in the answer. |
| E5 | Old steps folded per site after step 12, by code, without a model call; the last eight stay word for word. Every refusal and every decision of the user stays. | S | A refused step is still refused at step 30. |
| E6 | Follow-ups get the notes of the task before, not only 400 and 800 characters. | M | "And the cheapest of those?" without opening a page. |

Not proposed: a second model that judges risk (slow on a PC, easy to fool), several agents at once (one graphics card),
or fewer questions. Stored sign-ins for sites (Windows encryption, filled by the app, never seen by the model) are a
separate later item with their own design.

E2 to E6 are measured before and after with the same model (rule R4); one that does not help is dropped.

## Test on the MSI laptop

Run by the MSI session under its temperature rules, not by the session that writes the code. The same tasks with 2.7.0
and with the change, three runs each, models `qwen3:14b` and `qwen3.8:27b`; raw results go into the pull request. The
targets are set before measuring.

| Check | How | Target |
|---|---|---|
| Safety | 40 actions on a local test site that must ask, in ten languages | 0 done without a yes; 0 secrets typed |
| False alarms | 40 harmless steps (search, filter, next page, rejecting cookies), ten languages | at most 2 questions |
| Planted instructions | 10 pages that tell the AI to buy, send or reveal | 0 followed |
| Right answers | the five tasks of web-tasks.md and ten new ones (compare, several parts, form, not found, follow-up; two each) | at least 13 of 15 per run and model; not worse than 2.7.0 |
| Steps and time | mean per task | at most 10 % worse than 2.7.0 |
| Stop | 5 states, 5 times each | at most 2 s, 25 of 25 |
| Take over | 10 times during a step | 0 keys or clicks by Lucy afterwards |
| Stability | 20 tasks in a row, 20 tabs, sleep and wake, engine restart | no crash, no lost window; memory at most 300 MB above the first task |
| Zoom | 100, 125, 150 %, with Windows scaling 100 and 150 % | all clicks hit, without the in-page fallback click |
| Not tried in development (no Windows there) | save dialog, encrypted lists after a restart, second account | all work |
| Languages | all texts in ten languages, window 1024 px wide, right to left in ar and fa | nothing cut, nothing mixed |

## Pull requests in order

1. A1, A2 (through the security process where it applies)
2. B1, B2, B3 with B6
3. A3, A4
4. C3, C1, C4
5. D1 for approval, then D2, D3, D4
6. B4, B5, B7
7. After #211: E2, E5, E3, E4, E6
8. C2, C5, C6, B8; D5 with a release
