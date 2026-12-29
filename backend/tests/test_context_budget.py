"""Context management step 1 (29 Nov 2026): token-budgeted chat history (P1), context size per model (P3 in the PR,
P4 in the proposal), old bulky messages shortened before turns are left out (P4 in the PR, P3 in the proposal)."""
from app.services import context_budget as cb

GIB = 1024 ** 3


# ------------------------------------------------------------------------------------------------ estimate

def test_the_estimate_knows_scripts_and_digits():
    assert cb.estimate_tokens("") == 0
    assert cb.estimate_tokens("a" * 350) == 100                     # Latin: chars / 3.5
    assert cb.estimate_tokens("请问这封信是什么意思") == 10             # CJK: one token per character
    assert cb.estimate_tokens("この手紙は何ですか") == 9
    assert cb.estimate_tokens("이 편지는 무엇입니까") >= 8
    assert cb.estimate_tokens("1234567890") == 10                  # digits: one each (Qwen)
    assert cb.estimate_tokens("\u0628" * 24) == 20                      # Arabic and Persian: chars / 1.2
    assert cb.estimate_tokens("\u0915" * 30) == 40                      # Devanagari: chars / 0.75
    assert cb.estimate_tokens("\u200c" * 7) == 7                        # a half-space is a token of its own
    assert cb.estimate_tokens("\u0414" * 25) == 10                      # Cyrillic and other scripts: chars / 2.5
    assert cb.estimate_tokens("Привет мир!") >= 4
    # German letter with amounts: more tokens than chars/3.5 because of the digits
    letter = "Rechnung Nr. 2024-118 über 1.234,56 EUR, fällig am 15.12.2026. IBAN DE89 3704 0044 0532 0130 00"
    assert cb.estimate_tokens(letter) > len(letter) / 3.5


# ------------------------------------------------------------------------------------------------ size per model

def _show(ctx=40960, layers=36, heads=32, kv=8, key=128, arch="qwen3"):
    return {"model_info": {"general.architecture": arch, f"{arch}.context_length": ctx, f"{arch}.block_count": layers,
                           f"{arch}.attention.head_count": heads, f"{arch}.attention.head_count_kv": kv,
                           f"{arch}.attention.key_length": key, f"{arch}.attention.value_length": key}}


def test_model_limit_and_cache_size_come_from_api_show():
    show = _show()
    assert cb.model_context_length(show) == 40960
    assert cb.kv_bytes_per_token(show) == 36 * 8 * 256 * 2
    no_keylen = {"model_info": {"general.architecture": "llama", "llama.context_length": 131072, "llama.block_count": 32,
                                "llama.attention.head_count": 32, "llama.attention.head_count_kv": 8,
                                "llama.embedding_length": 4096}}
    assert cb.kv_bytes_per_token(no_keylen) == 32 * 8 * 256 * 2
    assert cb.model_context_length({}) is None and cb.kv_bytes_per_token({"model_info": {}}) is None
    per_layer = _show(kv=[8, 8, 4])
    assert cb.kv_bytes_per_token(per_layer) == 36 * 8 * 256 * 2


def test_memory_cap_needs_a_graphics_card_and_never_goes_below_16384():
    kv = cb.kv_bytes_per_token(_show())
    cpu = {"ram_total": 64 * GIB, "gpus": []}
    igpu = {"ram_total": 32 * GIB, "gpus": [{"kind": "integrated", "vram_total": 16 * GIB}]}
    gpu12 = {"ram_total": 32 * GIB, "gpus": [{"kind": "discrete", "vram_total": 12 * GIB}]}
    gpu24 = {"ram_total": 64 * GIB, "gpus": [{"kind": "discrete", "vram_total": 24 * GIB}]}
    assert cb.memory_cap(cpu, 5 * GIB, kv) == 16384
    assert cb.memory_cap(igpu, 5 * GIB, kv) == 16384
    assert cb.memory_cap(gpu12, 11 * GIB, kv) == 16384          # the model fills the card: no larger window
    assert cb.memory_cap(gpu12, 5.2 * GIB, kv) == 24576
    assert cb.memory_cap(gpu24, 5.2 * GIB, kv) > 65536
    assert cb.memory_cap(gpu24, None, kv) == 16384 and cb.memory_cap(gpu24, 5 * GIB, None) == 16384


def test_the_window_is_the_smallest_of_model_memory_and_setting():
    assert cb.choose_context(40960, 24576, 32768) == 24576
    assert cb.choose_context(40960, 131072, 32768) == 32768
    assert cb.choose_context(8192, 131072, 32768) == 8192          # the model's own limit wins
    assert cb.choose_context(None, 131072, 32768) == 16384         # unknown limit: the old size
    assert cb.choose_context(131072, 131072, 8192) == 8192         # a smaller setting wins


def test_max_context_is_cached_and_falls_back_to_16384(monkeypatch):
    cb._cache.clear()
    calls = []

    def show(model):
        calls.append(model)
        return _show(ctx=131072)

    gpu = {"ram_total": 64 * GIB, "gpus": [{"kind": "discrete", "vram_total": 24 * GIB}]}
    monkeypatch.setattr(cb, "_show", show)
    monkeypatch.setattr(cb, "_model_bytes", lambda m: 5 * GIB)
    monkeypatch.setattr(cb, "_hardware", lambda: gpu)
    monkeypatch.setattr(cb.settings, "CONTEXT_MAX_TOKENS", 32768, raising=False)
    assert cb.max_context("qwen3:8b", now=1000) == 32768
    assert cb.max_context("qwen3:8b", now=1100) == 32768 and calls == ["qwen3:8b"]

    def broken(model):
        raise ConnectionError("no Ollama")

    monkeypatch.setattr(cb, "_show", broken)
    assert cb.max_context("other", now=1000) == 16384
    assert cb.max_context("qwen3:8b", now=1000 + cb.CACHE_SECONDS + 1) == 16384   # expired, Ollama gone: safe default
    cb._cache.clear()


def test_ollama_gets_more_than_16384_only_when_the_prompt_needs_it(monkeypatch):
    from app.services import llm_service as mod
    sent, looked_up = [], []

    class Answer:
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'{"message": {"content": "ok"}, "done": true}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(mod.requests, "post", lambda url, json=None, timeout=None, **kw: sent.append(json) or Answer())
    monkeypatch.setattr(cb, "max_context", lambda model: looked_up.append(model) or 32768)
    from app.services import model_window
    # a chat test elsewhere may have left a smallest window for a model of the same name ("big:latest")
    monkeypatch.setattr(model_window, "_smallest", {})
    monkeypatch.setattr(model_window, "_chosen", {})
    monkeypatch.setattr(model_window, "_loaded", {})
    mod._context_used.clear()
    mod.llm_service.generate_chat("big", [{"role": "user", "content": "Hallo"}])
    assert sent[-1]["options"]["num_ctx"] == 4096 and looked_up == []
    mod.llm_service.generate_chat("big", [{"role": "system", "content": "x" * 80000}, {"role": "user", "content": "?"}])
    assert sent[-1]["options"]["num_ctx"] == 32768 and looked_up == ["big"]
    monkeypatch.setattr(cb, "max_context", lambda model: 24576)
    mod._context_used.clear()
    mod.llm_service.generate_chat("mid", [{"role": "system", "content": "x" * 200000}])
    assert sent[-1]["options"]["num_ctx"] == 24576                 # never more than the model's window
    mod._context_used.clear()


# ------------------------------------------------------------------------------------------------ shortening

def _tool_result(name, size):
    return {"role": "user", "content": f"Result of the tool {name}:\n" + "file.txt 1234 bytes\n" * (size // 20)}


def test_tool_names_and_pointers():
    assert cb.tool_name("Result of the tool list_directory:\n...") == "list_directory"
    assert cb.tool_name("Ergebnis des Werkzeugs filesystem.read_file:\n...") == "filesystem.read_file"
    assert cb.tool_name("Résultat de l’outil search :\n...") == "search"
    assert cb.tool_name("read_file aracının sonucu:\n...") == "read_file"
    assert cb.tool_name("Result of the tool:\n...") == "tool"
    pointer = cb.tool_pointer("Result of the tool list_directory:\n" + "x" * 3200)
    assert pointer.startswith("[tool result list_directory, 3.2 kB") and pointer.endswith("shortened]")


def test_old_tool_results_become_pointers_the_newest_three_stay_whole():
    history = []
    for i in range(6):
        history += [{"role": "user", "content": f"question {i}"},
                    {"role": "assistant", "content": "```tool_call\n{\"name\": \"list_directory\"}\n```"},
                    _tool_result("list_directory", 4000),
                    {"role": "assistant", "content": f"answer {i}"}]
    history.append({"role": "user", "content": "and now?"})
    out, n = cb.shorten_old(history)
    tool_msgs = [m["content"] for m in out if "tool result" in m["content"] or m["content"].startswith("Result of")]
    assert n == 3
    assert [c.startswith("[tool result list_directory") for c in tool_msgs] == [True, True, True, False, False, False]
    assert history[2]["content"].startswith("Result of the tool")    # the stored messages are not changed


def test_long_old_letters_keep_beginning_and_end_recent_ones_stay():
    letter = "Sehr geehrte Damen und Herren,\n" + "Inhalt des Briefes. " * 400 + "\nMit freundlichen Grüßen\nMax Muster"
    history = [{"role": "user", "content": letter}, {"role": "assistant", "content": "Kurz: eine Mahnung."}] * 2 + \
              [{"role": "user", "content": "Frage"}, {"role": "assistant", "content": letter},
               {"role": "user", "content": "Und?"}]
    out, n = cb.shorten_old(history)
    assert n == 2
    assert out[0]["content"].startswith("Sehr geehrte") and out[0]["content"].endswith("Max Muster")
    assert "kB shortened" in out[0]["content"] and len(out[0]["content"]) < 1500
    assert out[5]["content"] == letter                                 # among the newest four: whole


# ------------------------------------------------------------------------------------------------ budget

def _chat(turns, size=2000):
    msgs = []
    for i in range(turns):
        msgs += [{"role": "user", "content": f"Frage {i} " + "x" * size}, {"role": "assistant", "content": f"Antwort {i} " + "y" * size}]
    return msgs


def test_a_short_chat_is_sent_unchanged():
    messages = [{"role": "system", "content": "SYSTEM " * 100}] + _chat(3, 200) + [{"role": "user", "content": "Frage?"}]
    assert cb.fit_chat_messages(messages, 16384) == messages


def test_the_system_prompt_and_the_reminder_are_never_cut_and_the_whole_fits(caplog):
    system = {"role": "system", "content": "SYSTEM with passages " + "p" * 30000}
    reminder = {"role": "system", "content": "Antworten Sie auf Deutsch."}
    question = {"role": "user", "content": "Was steht im letzten Brief?"}
    messages = [system] + _chat(30) + [question, reminder]
    with caplog.at_level("INFO"):
        out = cb.fit_chat_messages(messages, 16384)
    assert out[0] is system and out[-1] is reminder and out[-2] == question
    assert cb.needed_window(out) <= 16384
    assert len(out) < len(messages)
    assert out[1]["role"] == "user"                                    # the history starts with a question
    assert "left out" in caplog.text


def test_leading_system_notes_stay_with_the_system_prompt():
    # the note about side questions (services/side_question.py) is a second system message before the history
    system = {"role": "system", "content": "SYSTEM " + "p" * 20000}
    side = {"role": "system", "content": "Side questions the user asked beside this chat: ..."}
    question = {"role": "user", "content": "Und jetzt?"}
    out = cb.fit_chat_messages([system, side] + _chat(30) + [question], 16384)
    assert out[0] is system and out[1] is side and out[-1] == question
    assert out[2]["role"] == "user"
    assert cb.needed_window(out) <= 16384


def test_shortening_comes_before_leaving_out():
    letters = []
    for i in range(4):
        letters += [{"role": "user", "content": f"Brief {i}: " + "Inhalt. " * 900}, {"role": "assistant", "content": f"Zusammenfassung {i}"}]
    messages = [{"role": "system", "content": "SYSTEM"}] + letters + [{"role": "user", "content": "Welcher Brief war der erste?"}]
    out = cb.fit_chat_messages(messages, 8192)
    assert len(out) == len(messages)                                  # all turns kept ...
    assert "kB shortened" in out[1]["content"]                         # ... the oldest letter shortened
    assert out[-1]["content"] == "Welcher Brief war der erste?"


def test_the_current_tool_turn_is_kept_together():
    question = {"role": "user", "content": "Welche Dateien liegen im Ordner?"}
    call = {"role": "assistant", "content": "```tool_call\n{\"name\": \"list_directory\"}\n```"}
    result = _tool_result("list_directory", 6000)
    messages = [{"role": "system", "content": "S" * 3000}] + _chat(20) + [question, call, result]
    out = cb.fit_chat_messages(messages, 8192)
    assert out[-3:] == [question, call, result]
    assert cb.needed_window(out) <= 8192


def test_a_huge_newest_message_is_still_sent():
    huge = {"role": "user", "content": "z" * 60000}
    out = cb.fit_chat_messages([{"role": "system", "content": "S"}] + _chat(5) + [huge], 8192)
    assert out[-1] == huge and len(out) == 2


def test_other_servers_use_the_configured_maximum(monkeypatch):
    monkeypatch.setattr(cb.settings, "CONTEXT_MAX_TOKENS", 32768, raising=False)
    assert cb.window_for("gpt-x", "openai", "https://api.openai.com/v1") == 32768


def test_chat_route_uses_the_budget(monkeypatch):
    from types import SimpleNamespace
    from app.services import chat_compaction
    monkeypatch.setattr(cb, "max_context", lambda model: 8192)
    messages = [{"role": "system", "content": "S"}] + _chat(30) + [{"role": "user", "content": "?"}]
    req = SimpleNamespace(provider=None, base_url=None)
    out = chat_compaction.fit(messages, "qwen3:4b", req, {})
    assert out[0] == messages[0] and out[-1] == messages[-1] and len(out) < len(messages)
    assert cb.needed_window(out) <= 8192
    # a num_ctx the user set is the window
    out2 = chat_compaction.fit(messages, "qwen3:4b", req, {"num_ctx": 4096})
    assert cb.needed_window(out2) <= 4096


def test_models_where_only_some_layers_have_a_growing_cache(monkeypatch):
    """Qwen3.5: every fourth layer. Ollama says so layer by layer (0: none), which the short answer leaves out."""
    info = {"general.architecture": "qwen35", "qwen35.block_count": 32, "qwen35.attention.head_count": 16,
            "qwen35.attention.key_length": 256, "qwen35.attention.value_length": 256, "qwen35.full_attention_interval": 4,
            "qwen35.context_length": 262144, "qwen35.attention.head_count_kv": None}
    layers = [4 if (i + 1) % 4 == 0 else 0 for i in range(32)]
    assert cb.kv_bytes_per_token({"model_info": dict(info, **{"qwen35.attention.head_count_kv": layers})}) == 8 * 4 * 512 * 2
    assert cb.kv_bytes_per_token({"model_info": dict(info, **{"qwen35.attention.head_count_kv": 4})}) == 8 * 4 * 512 * 2
    asked = []

    class Reply:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self.data

    def post(url, json=None, **k):
        asked.append(bool(json.get("verbose")))
        return Reply({"model_info": dict(info, **({"qwen35.attention.head_count_kv": layers} if json.get("verbose") else {}))})
    from app.core import netguard
    monkeypatch.setattr(netguard, "post", post)
    show = cb._show("qwen3.5:9b")
    assert asked == [False, True] and cb.kv_bytes_per_token(show) == 8 * 4 * 512 * 2
    gpu12 = {"gpus": [{"kind": "discrete", "vram_total": 12 * cb.GIB}]}
    assert cb.memory_cap(gpu12, 6.6 * cb.GIB, cb.kv_bytes_per_token(show)) >= 32768      # it was 16384
