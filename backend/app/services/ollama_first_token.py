"""The streamed answer of Ollama: the wait for its first word, and an answer that was only thinking (2.8.1).

MSI, 10 December 2026:
- an Ollama model reload hung ("timed out waiting for llama-server to start") and the chat stream sent nothing for 23
  minutes, then an empty answer. Ollama sends nothing, not even the HTTP header, while it loads the model and reads
  the prompt. first_line() does the request in a second thread and looks at the clock: every
  settings.MODEL_LOADING_NOTICE_SECONDS it calls on_status(MODEL_LOADING) (the page shows "The model is loading…"),
  after settings.FIRST_TOKEN_TIMEOUT_SECONDS it ends the connection (Ollama sees that and drops the request) and
  stream() asks once more; the second time it is an LLMBackendError(kind="timeout"), never an empty answer. After the
  first line the stream is read directly: a normal answer costs one short thread and nothing per piece.
- inkling-2-mini:26b-a5b wrote only thinking and no answer on 2 of 10 Persian questions (about 8.5k prompt tokens,
  num_ctx 24576, about 110 s, empty_answer). Some models think even with "think": false, and then the token budget is
  gone before the answer begins. Such a request is asked once more with thinking off and ANSWER_NOW at the end; the
  thinking itself is never passed on.

MSI, 19 December 2026 (2.8.3, qwen3.8:27b): 2 of 150 requests with a tool ended with "returned an empty answer": the
model ended at once, without a word and without thinking. The same request is asked once more (once_more); only a
second empty answer is the error.

beta.4 eval, 13 Dec 2026: a Persian answer stopped mid-sentence: the window (num_ctx 16384) was full and Ollama ended
with done_reason "length", which was not read, so the cut answer was saved as complete. Such an answer is now logged
and marked ("cut": True in the stream stats, see llm_service.take_stream_stats) when the request set no num_predict
of its own (then "length" is the user's own limit, not a full window).

Topol, 19 December 2026 (long chats, qwen3:14b): an answer that was not asked for as a stream ended after 150 s with
"did not answer" and nothing of it was left. Without a stream Ollama is silent until the last word, so the limit held
for the whole answer. The limits of an answer, all here: only silence is limited, never the length of an answer
(an answer that repeats itself, or runs past the window, is ended by endless_answer.py).
- before the first word: first_word_limit(), twice; the page shows that the engine still waits;
- between two pieces: stream_socket_timeout(); the page keeps and saves what was written (answer_runs). A piece of
  a thought counts as a piece. The page has its own wait for a word and never sees a thought: every
  settings.MODEL_LOADING_NOTICE_SECONDS of thinking it gets on_status(THINKING), so that it goes on waiting;
- an answer nobody reads while it is written (a summary, minutes, stream=false) is streamed too: whole().

Small PC (8 GB, no graphics card), December 2026: answers that took too long were lost, see slow_answer.py. A model
that falls silent after it wrote something ends its answer, cut and with a note; the wait for the first word follows
the speed at which this computer read its last prompts.
"""
import itertools
import json
import logging
import threading
import time
from typing import Optional

import requests

from app.core import netguard
from app.core.config import settings
from app.services import always_thinks, endless_answer, one_system, slow_answer

logger = logging.getLogger(__name__)

ANSWER_NOW = ("Answer now, directly, in the language of the user's question. Do not think aloud and do not explain "
              "your reasoning; write only the answer.")

# The engine's status notes inside a streamed answer, for the page only (api/chat.py, ChatRequest.stream_status): a
# small JSON object between two ASCII record separators, which a model never writes. The page takes them out of the
# answer text (frontend utils/streamStatus.js); they are never saved with the answer.
MODEL_LOADING = "model_loading"
# the model thinks and the thought is not shown: the page gets no word, but must know that the model works. Its own
# wait for a word (180 s without a piece, frontend App.jsx) would else end an answer that is still being thought out
THINKING = "thinking"
STATUS_MARK = "\x1e"


def status_marker(status: str) -> str:
    return f"{STATUS_MARK}{json.dumps({'status': status})}{STATUS_MARK}"


def without_thinking(payload: dict) -> dict:
    """The same request once more: thinking off, and ANSWER_NOW as the last message."""
    again = dict(payload, think=False)
    again["messages"] = list(payload.get("messages") or []) + [{"role": "system", "content": ANSWER_NOW}]
    return always_thinks.without_thought(again)


def once_more(payload: dict) -> Optional[dict]:
    """The same request for a model that ended without a word, or None when it is not asked again: a picture without
    text is described with an empty answer (vision_service). At a temperature near 0 the same request gives the same
    answer, so it is raised a little."""
    if any(m.get("images") for m in payload.get("messages") or []):
        return None
    options = dict(payload.get("options") or {})
    if options.get("temperature") is not None and options["temperature"] < 0.3:
        options["temperature"] = 0.3
    return dict(payload, options=options)


def ask_again(payload: dict, thought: bool, once=None) -> Optional[dict]:
    """The second request after an answer without a word of text, or None. once (empty_answer.Once): the messages of the
    second request after a tool, which offer no tools."""
    if once is not None:
        payload = always_thinks.without_thought(dict(payload, messages=once.messages()))
    again = without_thinking(payload) if thought else once_more(payload)
    if again:
        logger.warning(f"Model '{payload.get('model')}' " + ("wrote only thinking and no answer; asked once more without thinking"
                                                             if thought else "ended without a word; asked once more"))
    return again


def window_full(data: dict, payload: dict) -> bool:
    """True (and a warning in the log) when Ollama's last line says the answer stopped at the length limit and the
    request set no num_predict: the context window was full, the answer is cut off."""
    if (data or {}).get("done_reason") != "length":
        return False
    options = (payload or {}).get("options") or {}
    if options.get("num_predict") is not None:
        return False
    logger.warning(f"Model '{payload.get('model')}' stopped because the context window was full (num_ctx "
                   f"{options.get('num_ctx')}, prompt {data.get('prompt_eval_count')} tokens, answer "
                   f"{data.get('eval_count')} tokens): the answer is cut off")
    return True


# A long prompt is read before the first word, and Ollama says nothing while it reads: a PC without a graphics card
# reads some tens of tokens a second. What is longer than a usual prompt gets more time, up to LONGEST_FIRST_WORD.
USUAL_PROMPT_TOKENS, READ_TOKENS_PER_SECOND, LONGEST_FIRST_WORD = 2000, 20, 600


def first_word_limit(payload: dict) -> float:
    """Seconds to wait for the first word: settings.FIRST_TOKEN_TIMEOUT_SECONDS, more for a long prompt, and more on
    a computer that was measured to read slowly (slow_answer.note_read)."""
    from app.services import context_budget
    limit = max(0.01, float(settings.FIRST_TOKEN_TIMEOUT_SECONDS))
    tokens = context_budget.estimate_messages((payload or {}).get("messages"))
    needed = max(limit + (tokens - USUAL_PROMPT_TOKENS) / READ_TOKENS_PER_SECOND,
                 slow_answer.read_seconds((payload or {}).get("model"), tokens))
    return max(limit, min(needed, LONGEST_FIRST_WORD))


def stream_socket_timeout(payload: dict = None) -> float:
    """The read timeout of a streamed answer: longer than the watch of the first word, so that the watch decides."""
    from app.services.llm_service import REQUEST_TIMEOUT_SECONDS
    return max(REQUEST_TIMEOUT_SECONDS, first_word_limit(payload) + 10)


class NoFirstWord(Exception):
    """Ollama sent nothing at all within first_word_limit()."""


def no_first_word_error(model: str, seconds: float):
    from app.services.llm_service import LLMBackendError
    e = LLMBackendError(
        f"Model '{model}' did not start to answer within {int(seconds)} seconds, also on a second try. It may still be "
        f"loading, or it does not fit in the memory of this computer next to the other models. Try again in a moment, "
        f"or choose a smaller model.", "timeout", 504)
    e.slow = True  # the chat says it in its own language (slow_answer.note)
    return e


def whole(url: str, payload: dict, once=None) -> dict:
    """The answer in one piece, in the form Ollama gives without a stream: its last line with the whole text."""
    from app.services import llm_service as L
    before = getattr(L._stream_stats, "value", None)  # the speed of an answer on the page is not this one's
    last: dict = {}
    try:
        text = L.strip_role_marker("".join(stream(url, payload, last=last, once=once)))
    finally:
        L._stream_stats.value = before
    return dict(last, message=dict(last.get("message") or {"role": "assistant"}, content=text))


def stream(url: str, payload: dict, on_status=None, last: dict = None, once=None):
    """The answer of Ollama, piece by piece (llm_service.LLMService._stream_response). A request that got no word
    within the hard limit and an answer that was only thinking are asked again once, before anything of the answer
    was shown. last: gets Ollama's last line (its counts and done_reason)."""
    from app.services import llm_service as L
    model = payload.get("model")
    waited_again, asked_again = False, False
    try:
        while True:
            try:
                wrote, thought = yield from _once(url, payload, on_status, last)
            except NoFirstWord:
                if waited_again:
                    raise no_first_word_error(model, first_word_limit(payload))
                waited_again = True
                logger.warning(f"Model '{model}' wrote nothing within {first_word_limit(payload):g} s: "
                               f"request given up, asked once more")
                continue
            if wrote:
                return
            again = None if asked_again else ask_again(payload, thought, once)
            if again:
                asked_again, payload = True, again
                continue
            raise L.empty_answer_error(model, thought)
    except L.LLMBackendError as e:
        logger.error(f"LLM Streaming API Error ({e.kind}): {e}")
        if getattr(e, "slow", False) and on_status is not None:
            _tell(on_status, slow_answer.TOO_SLOW)
        raise
    except requests.exceptions.RequestException as e:
        logger.error(f"LLM Streaming API Error: {e}")
        if slow_answer.silence(e):
            if on_status is not None:
                _tell(on_status, slow_answer.TOO_SLOW)
            raise slow_answer.error(model, stream_socket_timeout(payload)) from e
        friendly = L._transport_error(model, e, stream_socket_timeout(payload))
        if friendly:
            raise friendly from e
        raise


def _once(url: str, payload: dict, on_status=None, last: dict = None):
    """One request to Ollama: yields the pieces of the answer, returns (wrote, thought). Raises NoFirstWord."""
    from app.services import llm_service as L
    response, lines, first = first_line(url, payload, on_status)
    with response:
        if response.status_code == 404:
            raise L.ModelNotFoundError(f"Model '{payload.get('model')}' not found in Ollama. Please ensure it is pulled (e.g. ollama pull {payload.get('model')}).")
        if response.status_code >= 400:
            raise L.explain_ollama_error(payload.get("model"), L._ollama_error_text(response), response.status_code)
        wrote, thought = False, False
        watch = endless_answer.Watch(payload)
        L._stream_stats.value = None
        told = time.monotonic()
        lines = slow_answer.Lines(itertools.chain((first,), lines) if first is not None else ())
        for line in lines:
            if line:
                data = json.loads(line)
                if data.get("error"):
                    # Ollama reports a runner crash (often out of memory) as an error line inside a 200 stream
                    raise L.explain_ollama_error(payload.get("model"), str(data["error"])[:300])
                if data.get("done"):
                    L.note_call(payload, data)
                    slow_answer.note_read(payload.get("model"), data.get("prompt_eval_count"), data.get("prompt_eval_duration"))
                if data.get("done") and last is not None:
                    last.clear()
                    last.update(data)
                if data.get("done") and data.get("eval_count") and data.get("eval_duration"):
                    L._stream_stats.value = {"tokens": int(data["eval_count"]),
                                             "seconds": float(data["eval_duration"]) / 1e9}
                if data.get("done") and data.get("prompt_eval_count"):  # the real prompt size (#561)
                    from app.services import context_budget
                    context_budget.note_engine_count(payload.get("model"), payload.get("messages"),
                                                     data["prompt_eval_count"], (payload.get("options") or {}).get("num_ctx"))
                    L._stream_stats.value = dict(L._stream_stats.value or {"tokens": 0, "seconds": 0.0},
                                                 prompt_tokens=int(data["prompt_eval_count"]))
                if data.get("done") and window_full(data, payload):
                    stats = L._stream_stats.value or {"tokens": 0, "seconds": 0.0}
                    L._stream_stats.value = dict(stats, cut=True)
                message = data.get("message") or {}
                # thinking ("message.thinking") is only noted, never passed on: the user sees the answer alone
                # some models think without saying so: the limit is reached, and there is no text
                thought = thought or bool(message.get("thinking")) or (data.get("done_reason") == "length" and not wrote)
                if message.get("content"):
                    wrote = wrote or bool(message["content"].strip())
                    yield message["content"]
                    told = time.monotonic()
                elif message.get("thinking") and on_status is not None and \
                        time.monotonic() - told >= max(0.01, float(settings.MODEL_LOADING_NOTICE_SECONDS)):
                    told = time.monotonic()
                    _tell(on_status, THINKING)
                why = None if data.get("done") else watch.why(message.get("content") or message.get("thinking") or "")
                if why:  # leaving closes the connection, and Ollama stops writing
                    if wrote:
                        L._stream_stats.value = {"tokens": 0, "seconds": 0.0, "cut": True, "endless": why}
                        if last is not None:
                            last.update(done=True, done_reason="length", endless=why)
                    break
        if lines.silent:
            seconds = stream_socket_timeout(payload)
            if not wrote:
                raise slow_answer.error(payload.get("model"), seconds)
            # what it wrote stays, with the note that it is not whole (endless_answer.note)
            logger.warning(f"Model '{payload.get('model')}' wrote nothing more for {seconds:g} s: the answer ends here, cut")
            L._stream_stats.value = {"tokens": 0, "seconds": 0.0, "cut": True, "endless": slow_answer.SLOW}
            if last is not None:
                last.update(done=True, done_reason="length", endless=slow_answer.SLOW)
            if on_status is not None:
                _tell(on_status, slow_answer.TOO_SLOW)
        return wrote, thought


def _tell(on_status, status: str) -> None:
    try:
        on_status(status)
    except Exception as e:  # a note for the page must never end the answer
        logger.warning(f"status note not sent: {e}")


def first_line(url: str, payload: dict, on_status=None):
    """(response, the iterator of its lines, its first line or None), watched until Ollama sends something. The
    connection is also given to whoever listened in this thread (answer_runs: Stop). The messages go as the model takes
    them: a model that refuses a system message after the first one is asked once more with one (one_system.py)."""
    sent = one_system.for_model(payload)
    response, lines, first = _first_line(url, sent, on_status)
    if response.status_code >= 400 and response.status_code != 404:
        from app.services.llm_service import _ollama_error_text
        if one_system.learn(sent, _ollama_error_text(response)):
            response.close()
            return _first_line(url, one_system.for_model(payload), on_status)
    return response, lines, first


def _first_line(url: str, payload: dict, on_status=None):
    notice = max(0.01, float(settings.MODEL_LOADING_NOTICE_SECONDS))
    limit = first_word_limit(payload)
    outer = getattr(netguard._opened, "listener", None)
    sockets, got, ready = [], {}, threading.Event()

    def opened(sock):
        sockets.append(sock)
        if outer is not None:
            outer(sock)

    def ask():
        try:
            with netguard.connections_to(opened):
                got["response"] = netguard.post(url, feature="ollama", json=payload, stream=True,
                                                timeout=stream_socket_timeout(payload))
            if got["response"].status_code < 400:
                got["lines"] = got["response"].iter_lines()
                got["first"] = next(got["lines"], None)
        except BaseException as e:  # given to the thread that waits
            got["error"] = e
        finally:
            ready.set()

    threading.Thread(target=ask, name="ollama-first-word", daemon=True).start()
    started = time.monotonic()
    while not ready.wait(min(notice, max(0.0, limit - (time.monotonic() - started)))):
        if time.monotonic() - started >= limit:
            for sock in sockets:
                netguard.end_connection(sock)
            try:
                if "response" in got:
                    got["response"].close()
            except Exception:
                pass
            raise NoFirstWord()
        if on_status is not None:
            _tell(on_status, MODEL_LOADING)
    if "error" in got:
        raise got["error"]
    return got["response"], got.get("lines", iter(())), got.get("first")
