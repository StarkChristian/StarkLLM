# Answers that finish without the phone (phone answer contract)

Since this change the PC writes every chat answer to the end and saves it, even when the asker is gone: the phone
lost its connection, the user left the app, or iOS suspended it after its ~30 s in the background. The model is read
by a worker on the PC (`backend/app/services/answer_runs.py`); the HTTP response of `POST /api/v1/chat/` only relays
what the worker writes. The Android and iOS apps fetch the finished answer from the chat when they come back.

## 1. Asking (unchanged)

`POST /api/v1/chat/` with `{workspace_id, chat_id?, message, stream: true, ...}`. The response is the same plain
text stream as before, and the chat's id comes in the `X-Chat-ID` header. Read `X-Chat-ID` as soon as the headers
arrive. You need it to fetch the answer later.

## 2. Fetching the chat: `GET /api/v1/chat/session/{chat_id}` (level `ask`)

```json
{
  "chat_id": 12,
  "title": "…",
  "generating": true,
  "answer_status": "generating",
  "messages": [
    {"id": 40, "role": "user", "content": "…", "timestamp": "…", "feedback": null, "sources": null, "status": "complete"},
    {"id": null, "role": "assistant", "content": "The answer so f", "timestamp": null, "feedback": null, "sources": null, "status": "generating"}
  ]
}
```

- **Session level.** `generating` (bool) is true while an answer of this chat is being written. `answer_status` is
  the state of the chat's latest answer: `"generating" | "complete" | "stopped" | "error"`, or `null` when the PC
  knows of no recent answer (for example after the PC restarted). A finished answer is reported for 10 minutes. When
  `answer_status` is `"error"`, `answer_error` holds the error text.
- **Message level.** Every message has a `status`:
  - `"complete"`: a normal answer. Older messages and user messages also show `"complete"`.
  - `"generating"`: the answer being written now. It is the **last** message and has `id: null`, `timestamp: null`
    and `sources: null`. Its `content` is the partial text so far, and it grows from fetch to fetch. It is not saved
    yet: do not send feedback or edits for it.
  - `"stopped"`: the answer ended early and holds what was written until then. It ended because of a Stop (the
    phone's or the desktop's), a new question in the same chat, or the time limit of 30 minutes.
  - `"error"`: the model failed partway. The text written until then is kept. The error itself is not saved in the
    message (see `answer_error`). If the model failed before it wrote anything, no message is saved and
    `answer_status` is `"error"`.
- When the answer is done, the `generating` entry is replaced by the saved message, which has a real `id`, its
  `sources` and status `complete`, `stopped` or `error`. Answers are saved once and never twice.
- `GET /api/v1/chat/messages/{chat_id}` also has `status` on every message. It does not show the growing answer.

## 3. Stop: `POST /api/v1/chat/session/{chat_id}/stop` (level `ask`)

**Closing the connection no longer stops an answer.** A phone that wants to stop must call this endpoint. It
returns once the worker has saved what it has (at most ~5 s):

```json
{"stopped": true, "message_id": 41, "generating": false, "answer_status": "stopped"}
```

`stopped: false` means no answer was being written. This is not an error, and the call is safe to repeat. If the
answer had nothing yet, `message_id` is `null` and nothing is saved. A chat of another user returns 404. The phone
link allows this call at level `ask`. The desktop's Stop (abort, then `POST /chat/save-partial`) also stops the
worker and saves the text the user saw, once. A new question in the same chat stops the earlier answer and saves it
first, so every answer stays under its own question.

## 4. Coming back (recommended client behaviour)

1. If the stream ended without the connection closing normally (an IOException, the app was suspended, a timeout),
   or the app returns to the foreground with a question whose answer did not finish, fetch
   `GET chat/session/{id}`.
2. While `generating` is true, poll every **2 s**. Show the last message (`status: "generating"`) as the growing
   answer. Stop polling after **2 minutes** without a change in `content`, or when the user leaves the chat. Then
   fetch once more when the chat is opened again.
3. When `generating` is false, show the saved messages. An answer with `status` `"stopped"` or `"error"` can get a
   small note ("Stopped", "The answer was cut off").
4. Polling uses no tokens and changes nothing on the PC. The answer is written whether or not anyone polls.

## 5. Limits

- An answer is cut after 30 minutes (`STARK_ANSWER_MAX_SECONDS`, saved as `stopped`). The model's token limit
  (`max_tokens`/`num_predict`) applies as before.
- A second answer for comparison (`compare: true`) is also written to the end, but it is never saved and does not
  appear as `generating` in the chat fetch. "Keep this answer" saves it, as before.
- The state of answers being written lives in the engine's memory. After a restart of the PC engine, an unfinished
  answer is lost (as before). The fetch then shows `generating: false` and `answer_status: null`.
