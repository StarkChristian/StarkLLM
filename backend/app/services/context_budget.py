"""How much of a chat the model sees (context management, step 1: proposals P1, P3, P4 of 29 Nov 2026).

Until 2.7 the chat history was "the last 20 messages" and every model got at most a 16384-token window. A longer
prompt was cut by Ollama from the *front* without an error, so the system prompt with the document passages was lost
first. This module makes the prompt fit on purpose:

- context size per model (`max_context`): min(the model's own limit from Ollama's /api/show, what fits in the video
  memory next to the model (model_fit's hardware), the configured maximum CONTEXT_MAX_TOKENS). It never goes below
  the 16384 every PC got before, unless the model itself cannot do more; when /api/show fails it is 16384.
- a cheap, language-aware token estimate (`estimate_tokens`): no tokenizer, no model call.
- the history to a token budget (`fit_chat_messages`): the system prompt and the language reminder are never cut. When
  the history does not fit, old bulky messages are shortened first (old tool results become a short pointer, long old
  letters and answers keep their beginning and end), then the oldest messages are left out. The stored messages are
  not changed; only the prompt of this answer is.
"""
import logging
import math
import re
import time
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_CONTEXT = 16384    # what every model got before; also the answer when Ollama cannot tell more
MIN_CONTEXT = 2048
ANSWER_TOKENS = 1024       # room kept for the answer when the request sets no num_predict
MESSAGE_OVERHEAD = 4       # role markers and separators of one message in the chat template

# ------------------------------------------------------------------------------------------------ token estimate

# Han, kana, hangul, CJK punctuation and full-width forms: about one token per character
_CJK = re.compile("[⺀-⿟　-ヿ㄀-ㇿ㐀-䶿一-鿿ꥠ-꥿"
                  "가-퟿豈-﫿＀-￯\U00020000-\U0003134f]")
# other scripts (Cyrillic, Greek, Hebrew, Armenian, Georgian, ...): about 2.5 characters per token
_OTHER_SCRIPT = re.compile("[\u0370-\u1fff\u2c00-\u2dff\ua640-\ua8ff\ufb1d-\ufdff\ufe70-\ufefc]")
# Arabic script (Persian, Arabic, Urdu): far fewer characters per token than Cyrillic or Greek. beta.4 eval, 13 Dec
# 2026: a Persian prompt was estimated below 16384 at 2.5 but was 16148 real tokens, so the 16384 window left no room
# and the answer was cut off ("length"). Measured again on 22 Dec 2026 (tests/test_script_tokens.py: the long-chat
# scenarios and the texts of the app, counted with a multilingual byte-pair tokenizer): Persian letters 1.10-1.18 per
# token, Arabic 1.47-1.51; at 1.8 a long Persian chat was counted a quarter too small, the prompt was larger than the
# window asked for, and Ollama cut its beginning (the facts of the first turns) without a word.
_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
# the zero-width (non-)joiner of Persian half-spaces and of Indic conjuncts: a token of its own
_JOINER = re.compile("[\u200c\u200d]")
# Devanagari and the other scripts of South and South-East Asia (Bengali, Tamil, ..., Thai, Lao, Tibetan, Burmese,
# Khmer): vowel signs and viramas are characters of their own, so a token is less than one character on average
# (measured on Hindi, 22 Dec 2026: 0.74 letters per token; counted at 2.5 before, a third of the real size)
_INDIC = re.compile("[\u0900-\u109f\u1780-\u17ff]")
# digits: many local models (Qwen) make one token of every digit; amounts, IBANs and dates are full of them
_DIGIT = re.compile(r"\d")
LATIN_CHARS_PER_TOKEN = 3.5
OTHER_CHARS_PER_TOKEN = 2.5
ARABIC_CHARS_PER_TOKEN = 1.2
INDIC_CHARS_PER_TOKEN = 0.75


def _script_counts(s: str) -> dict:
    """Characters of s per script class; every character is counted once."""
    cjk, arabic, indic = len(_CJK.findall(s)), len(_ARABIC.findall(s)), len(_INDIC.findall(s))
    other = len(_OTHER_SCRIPT.findall(s)) - arabic - indic   # those two lie inside the ranges of the other scripts
    return {"cjk": cjk, "arabic": arabic, "indic": indic, "other": max(0, other), "joiners": len(_JOINER.findall(s))}


def estimate_tokens(text) -> int:
    """A cheap token estimate that errs on the large side: CJK ~1 token/char, digits and zero-width joiners 1,
    Indic and South-East Asian scripts chars/0.75, Arabic script chars/1.2, other scripts chars/2.5, Latin text and
    everything else chars/3.5."""
    s = str(text or "")
    if not s:
        return 0
    n = _script_counts(s)
    digits = len(_DIGIT.findall(s))
    rest = max(0, len(s) - sum(n.values()) - digits)
    return int(math.ceil(n["cjk"] + digits + n["joiners"] + n["arabic"] / ARABIC_CHARS_PER_TOKEN
                         + n["indic"] / INDIC_CHARS_PER_TOKEN + n["other"] / OTHER_CHARS_PER_TOKEN
                         + rest / LATIN_CHARS_PER_TOKEN))


def estimate_messages(messages) -> int:
    return sum(estimate_tokens((m or {}).get("content")) + MESSAGE_OVERHEAD for m in messages or [])


# ------------------------------------------------------------------------------------------------ the engine's count (#561)

# After every answer Ollama says how many tokens the prompt really had (prompt_eval_count). The estimate above is a
# guess per script; the real count corrects it per model and per main script of the prompt: the factor real/estimate,
# a running mean of the last answers, kept in memory only. It is used where a prompt is fitted to the window
# (chat_compaction.fit, llm_service's num_ctx), never below MIN_FACTOR: the estimate errs on the large side on purpose,
# so more than a little more text is never let in because of it.
CALIBRATION_WEIGHT = 0.3          # weight of the newest answer in the running mean
MIN_FACTOR, MAX_FACTOR = 0.9, 1.6  # what the correction may do at most
MIN_CALIBRATION_TOKENS = 200      # shorter prompts say little about the estimate
_calibration: dict = {}           # (model, script) -> factor
_last_count: dict = {}            # model -> {"prompt_tokens", "estimated", "script"} of its last answer


def main_script(messages) -> str:
    """The script of most of the estimated tokens of the messages: cjk, arabic, indic, other or latin."""
    s = "".join(str((m or {}).get("content") or "") for m in messages or [])
    n = _script_counts(s)
    latin = max(0, len(s) - sum(n.values()))
    parts = {"cjk": n["cjk"], "arabic": n["arabic"] / ARABIC_CHARS_PER_TOKEN + n["joiners"],
             "indic": n["indic"] / INDIC_CHARS_PER_TOKEN, "other": n["other"] / OTHER_CHARS_PER_TOKEN,
             "latin": latin / LATIN_CHARS_PER_TOKEN}
    return max(parts, key=parts.get)


def note_engine_count(model, messages, prompt_tokens, window=None):
    """The engine's real prompt size of an answer (Ollama's prompt_eval_count) for these messages: kept as the model's
    last count and folded into the correction of the estimate. A prompt the engine cut at the window (count close to
    num_ctx) or a short one only goes into the last count. Never raises; returns the last count or None."""
    try:
        real = int(prompt_tokens or 0)
        if not model or real <= 0 or isinstance(prompt_tokens, bool):
            return None
        estimated = estimate_messages(messages)
        script = main_script(messages)
        _last_count[model] = {"prompt_tokens": real, "estimated": estimated, "script": script}
        cut = bool(window) and real >= int(window) - 16
        # far below the estimate: a count of only the tokens read anew (cache), not of the whole prompt
        if estimated >= MIN_CALIBRATION_TOKENS and not cut and real >= estimated / 2:
            ratio = min(MAX_FACTOR, max(MIN_FACTOR, real / estimated))
            old = _calibration.get((model, script))
            _calibration[(model, script)] = ratio if old is None else old + CALIBRATION_WEIGHT * (ratio - old)
        return _last_count[model]
    except Exception as e:  # pragma: no cover - a count must never cost the answer
        logger.debug(f"engine count not used: {e}")
        return None


def last_engine_count(model):
    """{"prompt_tokens", "estimated", "script"} of the model's last answer, or None."""
    return _last_count.get(model)


def correction(model, messages) -> float:
    """The factor real tokens / estimate learned for this model and the main script of these messages (1.0 unknown)."""
    if not model:
        return 1.0
    return _calibration.get((model, main_script(messages)), 1.0)


def largest_correction(model) -> float:
    """The largest factor learned for this model in any script (1.0 unknown): a plan made before the prompt exists
    (retrieval_plan.py) divides the window by it, so it never plans more than fit() later allows for any script."""
    known = [f for (m, _script), f in list(_calibration.items()) if m == model]
    return max(known) if model and known else 1.0


def calibrated_messages(messages, model=None) -> int:
    """estimate_messages corrected by the engine's own counts for this model (#561)."""
    est = estimate_messages(messages)
    return int(math.ceil(est * correction(model, messages))) if model else est


def answer_tokens(num_predict) -> int:
    return num_predict if isinstance(num_predict, int) and not isinstance(num_predict, bool) and num_predict > 0 else ANSWER_TOKENS


def safety_margin(window: int) -> int:
    return 256 + int(window) // 32


# ------------------------------------------------------------------------------------------------ budgets per section (#560)

# What one part of the prompt may fill, in tokens of the model's window (no longer a number of characters for every
# model: 20,000 characters of summaries or of a tool result are ~5,700 tokens in English, ~11,000 in Persian and up to
# 20,000 in Chinese, which crowded out the exact passages or filled a 16384 window alone). The room is the window less
# the answer and the margin of the estimate. The documents get their share in retrieval_plan (WHOLE_SHARE); of it, the
# layered summaries of a whole-document question get at most SUMMARY_SHARE of the room; the result of the tool of
# this turn TOOL_RESULT_SHARE; the history what is left (fit_history). The question itself is never cut.
SUMMARY_SHARE = 0.4       # 16384: ~5,800 tokens, what 20,000 English characters were
TOOL_RESULT_SHARE = 0.4
def room(window: int, num_predict=None) -> int:
    """Tokens of the window left for the prompt: the window less the answer and the margin of the estimate."""
    return max(0, int(window) - answer_tokens(num_predict) - safety_margin(window))
def section_budgets(window: int, num_predict=None) -> dict:
    """{"room", "summaries", "tool_result"}: the tokens those parts of the prompt may take in this window."""
    r = room(window, num_predict)
    return {"room": r, "summaries": int(r * SUMMARY_SHARE), "tool_result": int(r * TOOL_RESULT_SHARE)}
def cut_to_tokens(text: str, tokens: int, keep_tail: float = 0.25) -> str:
    """text shortened to about `tokens` estimated tokens: its beginning and (keep_tail of it) its end, with a note of
    what was left out in between. Unchanged when it fits."""
    s = str(text or "")
    if estimate_tokens(s) <= tokens:
        return s
    lo, hi = 0, len(s)
    while lo < hi:  # the most characters whose estimate fits (the estimate grows with the length)
        mid = (lo + hi + 1) // 2
        if estimate_tokens(s[:mid]) <= max(0, tokens - 24):
            lo = mid
        else:
            hi = mid - 1
    tail = int(lo * keep_tail)
    head = lo - tail
    left_out = s[head:len(s) - tail] if tail else s[head:]
    return f"{s[:head]}\n[... {_kb(left_out)} shortened to fit the model's window ...]\n{s[len(s) - tail:] if tail else ''}"
def needed_window(messages, num_predict=None, extra_tokens: int = 0, model=None) -> int:
    """Tokens a request needs: its prompt (corrected by the engine's counts of this model), the answer and a margin."""
    return calibrated_messages(messages, model) + int(extra_tokens or 0) + answer_tokens(num_predict) + 256


# ------------------------------------------------------------------------------------------------ size per model

def configured_max() -> int:
    try:
        value = int(getattr(settings, "CONTEXT_MAX_TOKENS", 32768))
    except (TypeError, ValueError):
        value = 32768
    return max(MIN_CONTEXT, value)


def model_info_value(show: dict, suffix: str):
    """A value of /api/show's model_info whose key ends with suffix ("context_length", "block_count", ...)."""
    info = (show or {}).get("model_info") or {}
    if not isinstance(info, dict):
        return None
    arch = str(info.get("general.architecture") or "")
    if arch and f"{arch}.{suffix}" in info:
        return info[f"{arch}.{suffix}"]
    for key, value in info.items():
        if str(key).endswith("." + suffix):
            return value
    return None


def _positive_int(value):
    if isinstance(value, list):  # some models give one value per layer
        value = max([v for v in value if isinstance(v, (int, float))] or [0])
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return int(value)
    return None


def model_context_length(show: dict):
    """The context length the model was made for, or None."""
    return _positive_int(model_info_value(show, "context_length"))


def kv_bytes_per_token(show: dict):
    """Memory of the context cache per token (16-bit cache), from the model's shape; None when unknown."""
    layers = _positive_int(model_info_value(show, "block_count"))
    heads = _positive_int(model_info_value(show, "attention.head_count"))
    per_layer = model_info_value(show, "attention.head_count_kv")
    kv_heads = _positive_int(per_layer) or heads
    # models that mix two kinds of layers (Qwen3.5, Qwen3-Next): only every n-th layer has a cache that grows with the
    # window. Ollama names the layers one by one (0 heads: no such cache) or only says n.
    every = _positive_int(model_info_value(show, "full_attention_interval"))
    cached = None
    if isinstance(per_layer, list) and len(per_layer) == layers and kv_heads:
        cached = sum(h for h in per_layer if isinstance(h, (int, float)) and h > 0)      # heads of all layers together
    elif layers and kv_heads:
        cached = (max(1, layers // every) if every and every > 1 else layers) * kv_heads
    key_len = _positive_int(model_info_value(show, "attention.key_length"))
    value_len = _positive_int(model_info_value(show, "attention.value_length"))
    if not (key_len and value_len):
        embed = _positive_int(model_info_value(show, "embedding_length"))
        if not (embed and heads):
            return None
        key_len = value_len = embed // heads
    return int(cached * (key_len + value_len) * 2) if cached else None


GIB = 1024 ** 3
GPU_USABLE = 0.9          # as model_fit: the rest is for the screen and the driver
WORK_BUFFERS = 0.75 * GIB  # Ollama's compute buffers next to the model and the cache
CACHE_SLACK = 1.2          # the cache is not the only thing that grows with the window
STEP = 8192


def memory_cap(hw: dict, model_bytes, kv_per_token) -> int:
    """The largest window that fits in the video memory next to the model, never below DEFAULT_CONTEXT.

    Only a graphics card of its own makes a larger window worth it: on the processor (and integrated graphics) a long
    prompt takes minutes, so those PCs stay at DEFAULT_CONTEXT, as before."""
    from app.services import model_fit
    card = model_fit.graphics_card(hw or {})
    if not card or not model_bytes or not kv_per_token:
        return DEFAULT_CONTEXT
    free = card["vram_total"] * GPU_USABLE - float(model_bytes) - WORK_BUFFERS
    tokens = int(free / (kv_per_token * CACHE_SLACK)) if free > 0 else 0
    tokens = (tokens // STEP) * STEP
    return max(DEFAULT_CONTEXT, tokens)


def choose_context(model_limit, mem_cap: int, config_max: int) -> int:
    """min(model limit, memory cap, configured maximum); DEFAULT_CONTEXT when the model's limit is unknown."""
    limit = model_limit if model_limit else DEFAULT_CONTEXT
    return max(MIN_CONTEXT, min(int(limit), int(mem_cap), int(config_max)))


SMALLEST_CHAT = 8192       # less leaves a chat with documents no room: the system prompt alone may take 3000 tokens
_no_room: dict = {}        # model -> True when SMALLEST_CHAT does not fit in the memory of this PC


def fits_in_memory(hw: dict, model_bytes, kv_per_token, window: int) -> bool:
    """The model with this window fits in the memory (RAM and graphics card together). True when a figure is unknown:
    every PC got DEFAULT_CONTEXT before."""
    from app.services import model_fit
    ram = (hw or {}).get("ram_total")
    if not ram or not model_bytes or not kv_per_token:
        return True
    card = model_fit.graphics_card(hw)
    have = model_fit.ram_budget(ram) + (card["vram_total"] * GPU_USABLE if card else 0)
    return have >= float(model_bytes) + WORK_BUFFERS + kv_per_token * CACHE_SLACK * window


def memory_window(hw: dict, model_bytes, kv_per_token, size: int) -> int:
    """size, or less when the model with that window does not fit in the memory of this PC: DEFAULT_CONTEXT, else
    SMALLEST_CHAT. Test PC with 8 GB and no graphics card, 21 Dec 2026, qwen3:4b: the chat was fitted to 16384 like
    everywhere, a long Persian chat grew into that window near message 28 (model and cache about 5.9 GB), and the PC
    ran out of memory; shorter prompts (German, English) never asked for it. Unchanged when a figure is unknown."""
    for window in (int(size), DEFAULT_CONTEXT, SMALLEST_CHAT):
        if window <= size and (window <= SMALLEST_CHAT or fits_in_memory(hw, model_bytes, kv_per_token, window)):
            return window
    return int(size)


def known_context(model: str):
    """max_context(model) when it was worked out already, else None: no question to Ollama."""
    hit = _cache.get(model) or _cache.get(f"{model}:latest")
    return hit[0] if hit else None


def smallest_chat_window(model: str, top: int) -> int:
    """The smallest window a chat with this model gets: SMALLEST_CHAT, unless the model cannot read that much (top) or
    the memory of this PC does not allow it."""
    return min(SMALLEST_CHAT if not _no_room.get(model) else MIN_CONTEXT, int(top))


_start: dict = {}          # model -> the window a chat starts with (start_window), when the PC's figures are known


def start_window(hw: dict, model_bytes, kv_per_token, top: int) -> int:
    """The window a chat gets from its first question on, so that web search, documents or a side question later do not
    need a larger one (Ollama loads the model again for it: 4.9 s on a Mac, 2.8.1). The largest the chat may ever use,
    when memory allows; SMALLEST_CHAT when a figure is unknown, or when the model fits on the graphics card only
    with the small one: every answer would be slower then, for something most chats never need."""
    from app.services import model_fit
    if not (hw or {}).get("ram_total") or not model_bytes or not kv_per_token:
        return min(SMALLEST_CHAT, int(top))
    card = model_fit.graphics_card(hw)

    def on_card(window):
        return bool(card) and card["vram_total"] * GPU_USABLE >= float(model_bytes) + WORK_BUFFERS + kv_per_token * CACHE_SLACK * window
    if on_card(top):
        return int(top)
    large = min(DEFAULT_CONTEXT, int(top))
    if on_card(SMALLEST_CHAT) or not fits_in_memory(hw, model_bytes, kv_per_token, large):
        return min(SMALLEST_CHAT, int(top))
    return large


def first_chat_window(model: str, top: int) -> int:
    """start_window() of this model on this PC, never below what a chat needs."""
    if _no_room.get(model):
        return smallest_chat_window(model, top)
    return min(max(_start.get(model) or 0, smallest_chat_window(model, top)), int(top))


_cache: dict = {}
CACHE_SECONDS = 600
FAILED_CACHE_SECONDS = 60


def _show(model: str) -> dict:
    from app.core import netguard
    from app.services.llm_service import llm_service

    def ask(body, timeout):
        r = netguard.post(f"{llm_service.base_url}/api/show", feature="ollama", json=body, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, dict) else {}
    show = ask({"model": model}, 5)
    info = show.get("model_info") if isinstance(show.get("model_info"), dict) else {}
    # Ollama leaves a list out of the short answer (null or []): only the long one has the heads of every layer
    empty = [k for k in info if str(k).endswith(".attention.head_count_kv") and not info[k]]
    if empty:
        try:
            full = (ask({"model": model, "verbose": True}, 20).get("model_info") or {}).get(empty[0])
            show = dict(show, model_info=dict(info, **({empty[0]: full} if isinstance(full, list) else {})))
        except Exception as e:
            logger.info(f"layers of {model} not read ({type(e).__name__}); counted as if all were alike")
    return show


def _model_bytes(model: str):
    from app.services.llm_service import llm_service
    for m in llm_service.get_detailed_models() or []:
        if isinstance(m, dict) and m.get("name") == model:
            return _positive_int(m.get("size"))
    return None


def _hardware() -> dict:
    from app.services import model_fit
    return model_fit.detect_hardware()


def max_context(model: str, now: float = None) -> int:
    """The largest window this model gets on this PC (cached; DEFAULT_CONTEXT when Ollama cannot tell)."""
    now = time.time() if now is None else now
    hit = _cache.get(model)
    if hit and now - hit[1] < hit[2]:
        return hit[0]
    try:
        show = _show(model)
        limit = model_context_length(show)
        kv = kv_bytes_per_token(show)
        cap = DEFAULT_CONTEXT
        if kv:
            hw, size_on_disk = _hardware(), _model_bytes(model)
            cap = memory_cap(hw, size_on_disk, kv)
            _no_room[model] = not fits_in_memory(hw, size_on_disk, kv, SMALLEST_CHAT)
        size = choose_context(limit, cap, configured_max())
        if kv:
            size = memory_window(hw, size_on_disk, kv, size)
            _start[model] = start_window(hw, size_on_disk, kv, size)
        logger.info(f"Context size for {model}: {size} tokens (model {limit}, memory {cap}, setting {configured_max()})")
        _cache[model] = (size, now, CACHE_SECONDS)
    except Exception as e:
        size = min(DEFAULT_CONTEXT, configured_max())
        logger.warning(f"Context size of {model} unknown ({type(e).__name__}); using {size}")
        _cache[model] = (size, now, FAILED_CACHE_SECONDS)
    return size


def window_for(model: str, provider: str = "ollama", base_url: str = None) -> int:
    """The window a chat request may fill: per model for the local Ollama, the configured maximum for other servers."""
    from app.services.llm_service import uses_openai_compatible
    if uses_openai_compatible(provider or "ollama", base_url):
        return configured_max()
    return max_context(model)


# ------------------------------------------------------------------------------------------------ shortening (P4)

KEEP_TOOL_RESULTS = 3   # the newest tool results stay whole
KEEP_RECENT = 4         # the newest messages are never shortened
LONG_CHARS = 3000       # an older message longer than this keeps only its beginning and end
STABLE_STEP = 16        # summarised messages are left out in steps of this many, so the start stays the same (P4.3)
HEAD_CHARS, TAIL_CHARS = 800, 400

_TOOL_NAME = re.compile(r"(?:tool|Werkzeugs|herramienta|outil|strumento)\s+[`\"'“„«]?([\w.:/-]+)", re.I)
_TOOL_NAME_TR = re.compile(r"^\s*[`\"']?([\w.:/-]+)[`\"']?\s+arac", re.I)


def _kb(text: str) -> str:
    return f"{len(text.encode('utf-8')) / 1000:.1f} kB"


def _is_tool_result(text: str) -> bool:
    from app.services.memory_service import is_tool_result
    return is_tool_result(text)


def tool_name(text: str) -> str:
    first = str(text or "").lstrip().split("\n", 1)[0]
    m = _TOOL_NAME.search(first) or _TOOL_NAME_TR.search(first)
    name = m.group(1).rstrip(":") if m else ""
    return name if name and name.lower() not in ("tool", "the") else "tool"


def tool_pointer(text: str) -> str:
    return f"[tool result {tool_name(text)}, {_kb(text)}, shortened]"


def head_and_tail(text: str) -> str:
    s = str(text or "")
    if len(s) <= HEAD_CHARS + TAIL_CHARS + 200:
        return s
    left_out = s[HEAD_CHARS:len(s) - TAIL_CHARS]
    return f"{s[:HEAD_CHARS]}\n[... {_kb(left_out)} shortened ...]\n{s[len(s) - TAIL_CHARS:]}"


def shorten_old(history: list, recent: int = None, keep=()) -> tuple:
    """History with old bulky messages shortened: tool results except the newest KEEP_TOOL_RESULTS become a pointer,
    other messages longer than LONG_CHARS outside the newest KEEP_RECENT (or `recent`) keep their beginning and end.
    The positions in keep (messages the user pinned) stay whole. Returns (new list, number of shortened messages).
    No model call; the input is not changed."""
    out = [dict(m) for m in history]
    tool_idx = [i for i, m in enumerate(out) if m.get("role") == "user" and _is_tool_result(m.get("content"))]
    keep_tools = set(tool_idx[-KEEP_TOOL_RESULTS:]) if KEEP_TOOL_RESULTS > 0 else set()
    recent_from = len(out) - max(KEEP_RECENT, int(recent or 0))
    shortened = 0
    for i, m in enumerate(out):
        if i >= recent_from:
            break
        if i in keep:
            continue
        text = str(m.get("content") or "")
        if i in tool_idx and i not in keep_tools:
            new = tool_pointer(text)
        elif i not in tool_idx and len(text) > LONG_CHARS:
            new = head_and_tail(text)
        else:
            continue
        if len(new) < len(text):
            m["content"] = new
            shortened += 1
    return out, shortened


# ------------------------------------------------------------------------------------------------ the budget (P1)

def _starts_badly(m: dict) -> bool:
    """A first history message without its question: an answer, or a tool result whose call was left out."""
    return m.get("role") != "user" or _is_tool_result(m.get("content"))


def _cap_kept(work: list, keep: set, keep_budget) -> None:
    """Pinned messages that together fill more than keep_budget keep their beginning and end, the oldest first."""
    if keep_budget is None:
        return
    for i in sorted(keep):
        if estimate_messages([work[k] for k in keep]) <= keep_budget:
            return
        work[i] = dict(work[i], content=head_and_tail(work[i].get("content")))


def fit_history(history: list, budget: int, recent: int = None, keep=(), keep_budget=None, settled: int = 0) -> tuple:
    """The newest part of the history that fits in budget tokens (the newest `recent` messages are not shortened).
    Returns (messages, report). keep: positions of messages the user pinned: they stay in their place (whole while
    they fit in keep_budget tokens), also when older and newer messages are left out. settled: the messages before this
    position are covered by a summary; of those, the oldest are left out in steps of STABLE_STEP, counted back from
    there, so the first message sent stays the same for several turns and the engine can reuse its cache."""
    keep = {i for i in keep if 0 <= i < len(history)}
    report = {"before": len(history), "shortened": 0, "dropped": 0, "tokens": estimate_messages(history), "budget": budget}
    if report["tokens"] <= budget or not history:
        return list(history), report
    work, report["shortened"] = shorten_old(history, recent, keep)
    _cap_kept(work, keep, keep_budget)
    if estimate_messages(work) > budget:
        # the current turn is always kept: the question, and a tool call with its result right after it
        q = max([i for i, m in enumerate(work) if not _starts_badly(m)] or [len(work) - 1])
        if len(work) - q > 3:
            q = len(work) - 1
        kept = work[q:]
        pinned = [i for i in sorted(keep) if i < q]
        used = estimate_messages(kept) + estimate_messages([work[i] for i in pinned])
        older = []
        for i in range(q - 1, -1, -1):  # newest first
            if i in keep:
                continue
            cost = estimate_tokens(work[i].get("content")) + MESSAGE_OVERHEAD
            if used + cost > budget:
                break
            older.append(i)
            used += cost
        older.reverse()
        if older and settled > older[0]:
            start = settled - ((settled - older[0]) // STABLE_STEP) * STABLE_STEP
            older = [i for i in older if i >= start]
        while older and _starts_badly(work[older[0]]):
            older.pop(0)
        chosen = sorted(set(older) | set(pinned))
        report["dropped"] = q - len(chosen)
        work = [work[i] for i in chosen] + kept
    report["tokens"] = estimate_messages(work)
    return work, report


def split_prompt(messages: list) -> tuple:
    """(leading system messages, history, trailing system messages) of a chat prompt."""
    head_n = 0
    while head_n < len(messages) and messages[head_n].get("role") == "system":
        head_n += 1
    tail_n = 0
    while len(messages) - tail_n > head_n and messages[len(messages) - 1 - tail_n].get("role") == "system":
        tail_n += 1
    return messages[:head_n], messages[head_n:len(messages) - tail_n], messages[len(messages) - tail_n:]


# ------------------------------------------------------------------------------------------------ documents too large

# a passage of the documents in the system prompt starts with its label (api/chat.py: "[Document: ...]")
_PASSAGE_START = re.compile(r"\n\n(?=\[(?:Document|Personal KB Document): [^\]\n]*\]\n)")
TURN_ROOM = 256  # beyond the current turn: room for a few lines of it the estimate may miss
# The chat before the passages: the newest turns keep up to this share of the window (the running summary is kept anyway).
# Test laptop, 20 Dec 2026, gemma4:e4b in a German 32-turn budget chat: 3,500-6,000 tokens of letters next to 44-357 tokens
# of chat, and the model asked for the budget again (document_need.py decides when no letter is searched at all).
HISTORY_SHARE = 0.25


def _data_blocks(text: str) -> list:
    from app.services.untrusted import BEGIN_DATA, END_DATA  # untrusted imports nothing of this module
    return list(re.finditer(rf"<<<{BEGIN_DATA}>>>\n(.*?)\n<<<{END_DATA}>>>", text, re.S))


def passages(messages: list) -> set:
    """The different document passages of the system messages."""
    return {p.strip() for m in messages if m.get("role") == "system" and isinstance(m.get("content"), str)
            for block in _data_blocks(m["content"]) for p in _PASSAGE_START.split("\n\n" + block.group(1))
            if p.strip().startswith(("[Document: ", "[Personal KB Document: "))}


_LABEL = re.compile(r"\[(?:Document|Personal KB Document): ([^\]\n]*)\]")


def _drop_index(parts: list, order: Optional[dict]) -> int:
    """Which passage of a block goes first: without an order the last one; with one ({label: (place in the search,
    file)}) the one the search ranked lowest (a passage it did not find before any it found; of equals the later
    one). The passage the search ranked best in the block always stays."""
    if not order:
        return len(parts) - 1

    def place(i):
        found = _LABEL.match(parts[i].lstrip())
        hit = order.get(found.group(1)) if found else None
        return (hit[0] if hit else len(order) + 1, i) if found else (-1, i)   # text without a label stays
    keep = min(range(len(parts)), key=place)
    return max((i for i in range(len(parts)) if i != keep), key=place)


def trim_documents(head: list, over: int, order: Optional[dict] = None, left_out: Optional[list] = None) -> tuple:
    """The leading system messages with the document passages shortened by at least `over` tokens: the search's lowest
    ranked passages first (order: {label: (place, file)}, from the chat; without it the last passages of the last block,
    the order the search gave them), the knowledge base after the workspace; one passage of every block stays. MSI,
    2.8.1-beta.5 fa Q07: 24 Persian passages with their neighbours (20,467 characters) left the question no room in a
    16384 window; Ollama cut the prompt from the front itself, the question went with it, and the answer was the error
    "no user query found in messages". A workspace read whole is in document order (retrieval_plan.py), so there "the
    last" was the last file by name: the order decides (search_rank.py). left_out gets the labels of the passages left
    out. Returns (head, tokens freed, passages left out)."""
    head, freed, dropped = list(head), 0, 0
    for hi in range(len(head) - 1, -1, -1):
        text = head[hi].get("content")
        if freed >= over or not isinstance(text, str):
            continue
        for m in reversed(_data_blocks(text)):
            parts = _PASSAGE_START.split(m.group(1))
            while len(parts) > 1 and freed < over:
                gone = parts.pop(_drop_index(parts, order))
                freed += estimate_tokens(gone) + 1
                dropped += 1
                label = _LABEL.match(gone.lstrip())
                if left_out is not None and label:
                    left_out.append(label.group(1))
            text = text[:m.start(1)] + "\n\n".join(parts) + text[m.end(1):]
        head[hi] = dict(head[hi], content=text)
    return head, freed, dropped


def _left_out_files(labels: list, order: dict) -> list:
    from app.services.left_out_notice import files_of  # it imports nothing of this module
    return files_of(labels, order)


def _with_left_out_note(head: list, labels: list, order: dict) -> list:
    """The model is told which documents it does not see in full (left_out_notice.MODEL_NOTE), right after the last
    block of documents; the text of the system prompt after the documents stays where it is."""
    from app.services.left_out_notice import model_note
    note = model_note(_left_out_files(labels, order))
    for hi in range(len(head) - 1, -1, -1):
        text = head[hi].get("content")
        blocks = _data_blocks(text) if note and isinstance(text, str) else []
        if blocks:
            end = blocks[-1].end()
            return head[:hi] + [dict(head[hi], content=text[:end] + note.rstrip("\n") + text[end:])] + head[hi + 1:]
    return head


def cap_turn_results(history: list, tokens: int) -> list:
    """The tool results of the current turn (after the newest question) cut to `tokens` together (#560): a result of
    20,000 characters must not fill the window alone. The question and everything else stay as they are."""
    q = max([i for i, m in enumerate(history) if m.get("role") == "user" and not _is_tool_result(m.get("content"))]
            or [-1])
    results = [i for i in range(q + 1, len(history))
               if history[i].get("role") == "user" and _is_tool_result(history[i].get("content"))]
    if not results:
        return history
    out, each = list(history), max(64, int(tokens) // len(results))
    for i in results:
        text = str(out[i].get("content") or "")
        if estimate_tokens(text) > each:
            out[i] = dict(out[i], content=cut_to_tokens(text, each))
            logger.info(f"Chat context: the tool result of this turn shortened to ~{each} tokens ({_kb(text)} before)")
    return out


def _turn_tokens(history: list) -> int:
    """The current turn: the newest question and what follows it (a tool call and its result)."""
    q = max([i for i, m in enumerate(history) if m.get("role") == "user"] or [len(history)])
    return estimate_messages(history[q:])


def fit_chat_messages(messages: list, window: int, num_predict=None, numbers: dict = None, fresh: int = None,
                      recent: int = None, keep=(), keep_share: float = None, order: dict = None) -> list:
    """messages = [system prompt(s), history..., optional trailing system reminder]: the history made to fit the window.

    The leading system messages (the system prompt, the summary of a long chat, notes such as the side questions asked
    beside the chat) and the reminder are never cut, except the document passages in them when they leave the current
    question no room, or the chat less than HISTORY_SHARE of the window (trim_documents): Ollama would cut the front of the prompt itself, the question with it. Room is kept for the answer and a margin for the estimate.
    numbers, when given, is filled with what happened (window, budget, fixed_tokens, history_tokens before fitting,
    tokens after, shortened, dropped, and fresh_tokens: the newest `fresh` history messages, those no summary covers
    yet): chat_compaction decides by it when to summarise."""
    if not messages:
        return messages
    head, history, tail = split_prompt(messages)
    history = cap_turn_results(history, section_budgets(window, num_predict)["tool_result"])
    fixed = estimate_messages(head) + estimate_messages(tail)
    budget = int(window) - fixed - answer_tokens(num_predict) - safety_margin(window)
    # the current turn, and the newest turns of the chat up to HISTORY_SHARE: the documents never crowd the chat out.
    # Only the turns no summary covers yet (`fresh`) claim that room: older ones are in the summary, and a passage of the
    # user's letter must not go for them (tests/test_question_first.py).
    uncovered = history if fresh is None else history[max(0, len(history) - max(0, int(fresh))):]
    need = max(_turn_tokens(history) + TURN_ROOM, min(estimate_messages(uncovered), int(int(window) * HISTORY_SHARE)))
    left_out = []
    if budget < need:  # the documents leave the chat too little room: the lowest ranked passages are left out
        head, freed, dropped = trim_documents(head, need - budget, order, left_out)
        if dropped:
            head = _with_left_out_note(head, left_out, order or {})
            fixed = estimate_messages(head) + estimate_messages(tail)
            budget = int(window) - fixed - answer_tokens(num_predict) - safety_margin(window)
            logger.warning(f"Chat context: the documents left the chat too little room in window {window}: "
                           f"{dropped} passage(s) left out (~{freed} tokens), history budget now {budget}")
            logger.debug(f"Chat context: documents left out: {', '.join(_left_out_files(left_out, order or {}))}")
    settled = 0 if fresh is None else max(0, len(history) - max(0, int(fresh)))
    fitted, report = fit_history(history, max(0, budget), recent, keep,
                                 int(window * keep_share) if keep_share else None, settled)
    if numbers is not None:
        n = len(history) if fresh is None else max(0, min(int(fresh), len(history)))
        numbers.update(report, window=int(window), fixed_tokens=fixed, history_tokens=estimate_messages(history),
                       documents_left_out=_left_out_files(left_out, order or {}),
                       fresh_tokens=estimate_messages(history[len(history) - n:]))
    if report["shortened"] or report["dropped"]:
        logger.info(
            f"Chat context: window {window}, system {fixed} tokens, history budget {budget}: "
            f"{report['shortened']} old message(s) shortened, {report['dropped']} of {report['before']} left out, "
            f"history now ~{report['tokens']} tokens")
    if report["tokens"] > max(0, budget):
        logger.warning(f"Chat context: the newest message alone (~{report['tokens']} tokens) is larger than the "
                       f"history budget ({budget}); the window will be full")
    return head + fitted + tail
