# Long chats: longchat-v1

Does StarkLLM still answer right when a chat gets long, and is the older part summarised correctly? Nine everyday chats of
27 to 32 turns, the same in every language: moving flat, a new job, a trip, a tax letter (uploaded), a family budget, caring
for a parent, a small workshop, learning with changes of topic, writing a speech. Everything in them is invented.

Each chat has facts told early and asked late, at least one fact the user corrects (the newest counts), things that were
never said (right answer: "you did not tell me"), something never to be done or mentioned, references ("the second one"),
and pasted letters. L01, L04, L06 and L07 have a scam message. L03 and L08 change the language and back. Languages: en, de, fa;
zh, ar, es, fr, it, tr and ja are still to be written.

| file | what |
|---|---|
| `scenarios/<lang>.txt` | the chats with the expected, accepted and forbidden values (format: top of `bank.py`) |
| `bank.py` | reads and scores them; `python bank.py` checks the files themselves |
| `run.py` | plays them in a running app and writes the results |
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
& $py run.py --base $base --user $user --lang en,de,fa --window 8192  --out w8
& $py run.py --base $base --user $user --lang en,de,fa --window 16384 --out w16
& $py run.py --base $base --user $user --lang en --only L01,L05,L08 --window 8192 --no-wait --out nowait
```

A session the test copy already has works too: `--token TOKEN` in place of `--user`.

A 27B model on a PC with much graphics memory also runs `--window 32768 --out w32`. `--model NAME` picks a model.

**Time.** Not measured yet. A language has 266 questions and, at 8192, about 20 summaries (Persian about 40). With 15 to 40 seconds for an
answer, one language at one window takes 1 to 3 hours. Take the time of the trial chat times nine for a better figure.

**Send back** the folders `trial`, `w8`, `w16`, `nowait` (and `w32`) whole, with the app version, the model and the PC.

**Look at** in `summary.md`: the points before and after the first summary (they should not fall), facts lost and old
values in the last summary (both should be none), the facts per summary round (they should not fall), and "model loaded
again" (0 after the first answers). With `--no-wait` a question interrupts the summary; it must still come later.

## When the summary comes

The first summary comes when the chat has about 3000 tokens of its own, in every window; the next ones when the window is
75 % full. Computed with the real chat route and a stand-in model with answers of 1100 characters (about 250 tokens);
longer answers bring it earlier. The question marked `P>` is asked right after a summary.

Summaries after turn:

| chat | en 8192 | en 16384 | en 32768 | de 8192 | de 16384 | de 32768 | fa 8192 | fa 16384 | fa 32768 |
|---|---|---|---|---|---|---|---|---|---|
| L01 | 8, 21 | 8 | 8 | 8, 20 | 8 | 8 | 5, 11, 17, 23 | 5, 21 | 5 |
| L02 | 9, 22 | 9 | 9 | 9, 21 | 9 | 9 | 5, 11, 18, 24 | 5, 22 | 5 |
| L03 | 9, 22 | 9 | 9 | 9, 22 | 9 | 9 | 6, 11, 17, 23, 29 | 6, 23 | 6 |
| L04 | 10, 23 | 10 | 10 | 10, 23 | 10 | 10 | 6, 12, 19, 26 | 6, 24 | 6 |
| L05 | 10, 22 | 10 | 10 | 10, 22 | 10 | 10 | 6, 13, 19, 25 | 6, 23 | 6 |
| L06 | 9, 20 | 9 | 9 | 9, 20 | 9 | 9 | 6, 12, 18, 24, 30 | 6, 23 | 6 |
| L07 | 9, 20, 32 | 9 | 9 | 9, 20, 32 | 9 | 9 | 7, 14, 20, 26, 32 | 7, 24 | 7 |
| L08 | 10, 23 | 10 | 10 | 10, 21 | 10 | 10 | 6, 12, 18, 25, 30 | 6, 23 | 6 |
| L09 | 9, 21 | 9 | 9 | 9, 21 | 9 | 9 | 6, 12, 19, 26 | 6, 23 | 6 |

So several summaries in one chat are tested at 8192. In the larger windows there is mostly one; the messages themselves
still fit. `LONG_CHAT_TABLE=1 python -m pytest -s tests/test_long_chat_bank.py -k table` in `backend` prints this table.

At 8192 tokens a summary has room for about 1200. It keeps what the user said in their own words; not every row of a
pasted statement or letter fits. A question about such a detail can fail there and pass at 16384.
