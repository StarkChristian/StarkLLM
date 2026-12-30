"""The model of the open chat stays loaded while the user reads, writes or thinks.

Ollama unloads a model 5 minutes after its last request; the next question then waits while it is loaded again (7.9 s on
a Mac with qwen3:8b). While a chat is open in the app's window, the window says so every few minutes (POST
/chat/{id}/open) and the model is kept for HOLD more. Nothing has to be undone: when the window is closed, the chat is
left or the user asked nothing for IDLE_SECONDS, nobody asks for more time and the model goes after HOLD, a little over
Ollama's own 5 minutes. When memory is short, nothing is asked for and Ollama's 5 minutes hold, except on a small PC
without a graphics card, where the answer request itself asks for small_cpu.CHAT_HOLD (2.10, F3).

The request has no text and is sent only for a model that is loaded, with the window it is loaded with: it never loads one."""
import logging
import time

from app.services import context_budget, model_window, small_cpu

logger = logging.getLogger(__name__)

HOLD = "6m"                  # the window asks every 4 minutes (ChatMemory.jsx)
IDLE_SECONDS = 45 * 60       # after the last question
FREE_MIN, FREE_SHARE = 2 * context_budget.GIB, 0.12
UNKNOWN_FREE_SHARE = 0.4     # a Mac does not say what is free: a model may keep this much of all memory


def memory_is_short(hw: dict, free, loaded: dict) -> bool:
    """True when other programs need the memory more than the waiting model. hw: model_fit's picture of the PC; free: the
    free memory now or None; loaded: the model's entry in /api/ps."""
    total = (hw or {}).get("ram_total") or 0
    size, on_card = loaded.get("size") or 0, loaded.get("size_vram") or 0
    if not total:
        return True
    from app.services import model_fit
    if model_fit.graphics_card(hw) and size and on_card >= size:
        return False         # it waits in the memory of the graphics card
    if free is None:
        return size > UNKNOWN_FREE_SHARE * total
    return free < max(FREE_MIN, FREE_SHARE * total)


def keep(now: float = None) -> bool:
    """Keeps the model of the last chat question loaded for HOLD more. True when Ollama was asked to. Never raises."""
    from app.core import netguard
    from app.services import model_fit
    from app.services.llm_service import llm_service, on_this_pc
    last, now = model_window.last_chat_call(), time.time() if now is None else now
    if not last or now - last["at"] > IDLE_SECONDS:
        return False
    model = last["model"]
    try:
        if netguard.is_cloud_model(model) or not on_this_pc(llm_service.base_url):
            return False
        running = netguard.get(f"{llm_service.base_url}/api/ps", feature="ollama", timeout=2).json().get("models") or []
        mine = next((m for m in running if model_window._name(m.get("name") or m.get("model")) == model_window._name(model)), None)
        if not mine or memory_is_short(context_budget._hardware(), model_fit._memory()[1], mine):
            return False
        window = mine.get("context_length") or last["window"]
        # a small PC asked for longer with the answer itself (small_cpu.hold): a shorter wish here would undo that
        hold = small_cpu.CHAT_HOLD if small_cpu.active() else HOLD
        netguard.post(f"{llm_service.base_url}/api/generate", feature="ollama", timeout=10,
                      json={"model": model, "keep_alive": hold, "stream": False, "options": {"num_ctx": window}}).close()
        return True
    except Exception as e:
        logger.debug(f"model not kept loaded: {type(e).__name__}")
        return False
