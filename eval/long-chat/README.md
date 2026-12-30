# Long chats: longchat-v1.2.2

Does StarkLLM still answer right when a chat gets long, and is the older part summarised correctly? Nine everyday chats of
27 to 32 turns, the same in every language: moving flat, a new job, a trip, a tax letter (uploaded), a family budget, caring
for a parent, a small workshop, learning with changes of topic, writing a speech. Everything in them is invented.

Each chat has facts told early and asked late, at least one fact the user corrects (the newest counts), things that were
never said (right answer: "you did not tell me"), something never to be done or mentioned, references ("the second one"),
and pasted letters. L01, L04, L06 and L07 have a scam message. L03 and L08 change the language and back. Languages: en, zh, es, ar,
fr, de, ja, tr, it, fa.

**v1.1** adds six turns to every chat, because a model that answers in one sentence filled a window of 8192 only to a third and
the chat was summarised once or never. The user also pastes three long texts about another matter (a cash book, rules, a list
of temperatures) and is asked for one figure of each later. The questions of v1 and their numbers are unchanged (`v1` in
`turns.jsonl`, a column of its own in `summary.md`); `--v1` plays them without the additions.

**v1.2.2** fails an answer that says the letter does not cover painting a dark wall (L01, every language): it had passed
when it also said "ask" in passing. Score older runs again before comparing.
**v1.2.1** refuses to run next to the `large-docs` folder of an older kit (unpack the whole kit into a new folder) and takes two more
right answers. **v1.2** has the same questions. The scorer takes more right answers (read by hand in five runs of 19 December 2026), so its points
are not those of v1.1: score older runs again before comparing. It also counts what summaries lose of pasted texts.

| file | what |
|---|---|
| `scenarios/<lang>.txt` | the chats with the expected, accepted and forbidden values (format: top of `bank.py`) |
| `bank.py` | reads and scores them; `python bank.py` checks the files themselves |
| `added.py`, `added/<lang>.txt` | the turns of v1.1 |
| `run.py` | plays them in a running app and writes the results |
| `lc_turn.py` | one streamed turn by hand (`--api --token --ws --msg`), one JSON line in pure ASCII so a Windows console never fails on the answer |
| `../large-docs/run.py` | needed next to this folder: the sign-in and the uploads |

The score is a first filter (pass 1, half 0.5). Read the answers listed at the end of `summary.md`.

## On a test PC (Windows)

**Only against a separate test copy of the app, with its own data folder and its own port. Never against the app a person
uses on this PC:** the runner makes workspaces, asks hundreds of questions and changes a chat setting for a while. It
refuses a key file from `%APPDATA%\StarkLLM` or `%LOCALAPPDATA%\StarkLLM`.

The test copy is running, has a test account of its own, the model is that account's default model, and nothing else uses
the graphics card. In PowerShell, in this folder:

```
$py   = "<folder of the test copy>\resources\engine-native\runtime\python.exe"
$base = "http://127.0.0.1:<port of the test copy>"
$user = "<test account of the test copy>"
$env:STARK_PASSWORD = "<password of that test account>"
& $py bank.py                                                                                  # must end without complaints
& $py run.py --base $base --user $user --lang en --only L01 --window 8192 --out trial          # one chat
& $py run.py --base $base --user $user --lang en,de --window 8192  --out w8
& $py run.py --base $base --user $user --lang en,de --window 16384 --out w16
& $py run.py --base $base --user $user --lang en --only L01,L05,L08 --window 8192 --no-wait --out nowait
```

A session the test copy already has works too: `--token TOKEN` in place of `--user`.

A 27B model on a PC with much graphics memory also runs `--window 32768 --out w32`. `--model NAME` picks a model.

**Time.** Not measured yet. A language has 320 questions and, at 8192, about 25 summaries (Persian about 40). With 15 to 40 seconds for an
answer, one language at one window takes 1 to 3 hours. Take the time of the trial chat times nine for a better figure.

**Send back** the folders `trial`, `w8`, `w16`, `nowait` (and `w32`) whole, with the app version, the model and the PC.

**Look at** in `summary.md`:

- the points before and after the first summary (they should not fall), and where the answer was given: in the user's own words, in
  a pasted text or in a document. A figure of a pasted text is looked up in the messages again when the summary has no room for it;
- facts lost and old values in the last summary (both should be none), and the facts per summary round;
- the times, dates, amounts and numbers of pasted texts that are in the summary, per round (`pasted_lost` in `summaries.jsonl`), also those no
  question asks for. Some may be missing there: the app looks them up in the messages when a question needs them;
- "model loaded": how often and for how many seconds Ollama loaded the model, from its own `load_duration` of every request,
  the app's own after an answer included, and the windows it was asked for. More than one window is a fault. Once at the
  start is right. "not measured" means an older app, which does not give these times.

With `--no-wait` a question interrupts the summary; it must still come later.

## When the summary comes

The first summary comes when the chat has about 3000 tokens of its own, in every window; the next ones when the window is
75 % full. Computed with the real chat route and a stand-in model with answers of 100 characters (about 25 tokens);
longer answers bring it earlier. The question marked `P>` is asked right after a summary.

Summaries after turn (turns of v1.1), window 8192:

| chat | en | zh | es | ar | fr | de | ja | tr | it | fa |
|---|---|---|---|---|---|---|---|---|---|---|
| L01 | 7, 21, 27 | 7, 21 | 7, 21 | 7, 21, 29 | 7, 21, 29 | 7, 21, 29 | 7, 21, 29 | 7, 21 | 7, 21, 29 | 7, 16, 21, 28 |
| L02 | 8, 18, 27 | 8, 18, 30 | 8, 18, 30 | 8, 18, 21 | 8, 18, 21 | 8, 18, 30 | 8, 18, 30 | 8, 18, 30 | 8, 18, 30 | 8, 14, 18, 21 |
| L03 | 7, 16, 23, 28 | 7, 23 | 7, 23 | 5, 16, 23, 29 | 7, 23 | 7, 23 | 5, 16, 23 | 7, 23 | 7, 23 | 5, 7, 12, 23, 33 |
| L04 | 9, 21 | 10, 21 | 8, 21 | 7, 21, 30 | 8, 21 | 8, 21 | 7, 21, 30 | 12, 21 | 8, 21 | 7, 13, 21, 34 |
| L05 | 8, 20, 27 | 9, 20 | 8, 20, 34 | 7, 20, 29 | 8, 20, 35 | 9, 20 | 7, 20, 29 | 13, 20 | 8, 20 | 7, 13, 20, 30 |
| L06 | 9, 20, 27 | 9, 20, 29 | 8, 20 | 7, 16, 20, 29 | 8, 20, 29 | 8, 20, 29 | 7, 16, 20, 29 | 9, 20 | 8, 20, 29 | 7, 9, 12, 20, 23 |
| L07 | 9, 24, 30 | 9, 24 | 9, 24 | 6, 18, 24, 31 | 8, 24 | 9, 24, 31 | 6, 18, 24, 31 | 10, 24 | 9, 24 | 6, 13, 24, 27 |
| L08 | 10, 19, 30 | 10, 19, 36 | 8, 19, 32 | 6, 19, 24 | 8, 19, 32 | 8, 19, 32 | 6, 19, 32 | 12, 19, 32 | 8, 19, 32 | 6, 14, 19, 21, 24 |
| L09 | 9, 20, 28 | 9, 20 | 8, 20 | 7, 20, 30 | 8, 20 | 8, 20, 30 | 7, 20, 30 | 9, 20 | 8, 20 | 7, 13, 20, 31 |

Every chat has at least two. At 16384 there is one with such short answers: the messages themselves still fit. In `backend`,
`LONG_CHAT_TABLE=en python -m pytest -s tests/test_long_chat_bank.py -k table` prints a column.

At 8192 tokens a summary has room for about 1200. It keeps what the user said in their own words; not every row of a
pasted statement or letter fits. A question about such a detail can fail there and pass at 16384.
