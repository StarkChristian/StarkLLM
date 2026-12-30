"""The chat model chosen by the language of the message (2.10, section 5 of docs/design/speed-and-routing-2.10.md).

The first start chooses the chat model by the language of the app's menus (model_tiers.json, "text_by_language").
Someone with German menus who writes Persian then gets the model that writes Persian worse. Here, for every chat
question, the model is chosen again by the language the message is written in, under these rules (owner, 25 Dec 2026):

- only when the chosen model is one the app chose for this PC: a model of the PC's tier in model_tiers.json (its own
  text model, its "text_also" and "text_by_language" models). A model the user picked themselves is never replaced;
- the candidate is the tier's "text_by_language" model of that language, else the tier's own text model; nothing
  outside the tier's list is ever a candidate;
- only an installed model: nothing is ever downloaded. Never a cloud model, never a community copy whose safety
  training was removed (model_list.is_uncensored), never one graded "poor" in that language, never one too large;
- a turn with the user's own tools (MCP) or a tool result keeps a model that has tools;
- once per chat: a chat keeps its model until the user writes SWITCH_AFTER messages in a row in another language. On a
  slow PC a change of model costs a load of the model (and with 8 GB the other one leaves the memory).

Off with the chat setting "route_by_language" (Settings > Chat). The choice is kept in memory only.

Arabic script in escapes (docs/RULES.md, R2).
"""
import logging
import re
import threading
from typing import List, Optional

from app.core import netguard, this_computer
from app.services import model_choice, model_fit, model_languages, model_list

logger = logging.getLogger(__name__)

SWITCH_AFTER = 2       # messages in a row in another language before a chat changes its model
MAX_CHATS = 500

_lock = threading.Lock()
_chats: dict = {}      # chat id -> {"model", "code", "other", "count"}


def tier_models(tier: dict) -> List[str]:
    """The chat models of a tier: its own, then the others it names, without repeats."""
    names = [tier.get("text"), *(tier.get("text_also") or []), *(tier.get("text_by_language") or {}).values()]
    return list(dict.fromkeys(n for n in names if n))


def _usable(name: str, installed: List[dict], hw: dict, code: str, tools_needed: bool) -> Optional[str]:
    """The installed name of the candidate when it may answer this question, else None."""
    entry = next((m for m in installed or [] if isinstance(m, dict) and m.get("name")
                  and model_choice.installed_name(name, [m["name"]])), None)
    if entry is None:
        return None
    real = entry["name"]
    if netguard.is_cloud_model(real) or model_list.is_uncensored(real):
        return None
    if model_languages.grade(real, code) == "poor":
        return None
    if tools_needed and model_languages.tools(real) is not True:   # a turn with tools: only a model measured with them
        return None
    if model_fit.assess(entry.get("size") or 0, hw, installed=True)["fit"] == "no":
        return None
    return real


def _other_writer(model: str, installed: List[dict], hw: dict, code: str, tools_needed: bool) -> Optional[str]:
    """When the tier's own model is poor in the language and the tier's better writer is not installed: the best other
    installed model that writes it (usable or good), fits the PC and is neither a cloud nor an uncensored model; a model
    that fits well before one that only fits tightly, then the smaller one. None when there is none: never a download.
    Topol, 27 Dec 2026: qwen3:4b-instruct recalled 1 of 5 facts of a long Persian chat, every other model 5 of 5."""
    if not code or model_languages.grade(model, code) != "poor":
        return None
    found = []
    for m in installed or []:
        name = m.get("name") if isinstance(m, dict) else None
        if not name or model_choice.installed_name(model, [name]) or model_languages.grade(name, code) == "poor":
            continue
        if model_languages.grade(name, code) == "unknown" or not _usable(name, installed, hw, code, tools_needed):
            continue
        fit = model_fit.assess(m.get("size") or 0, hw, installed=True)["fit"]
        found.append((-model_languages.rank(name, code), fit != "good", m.get("size") or 0, name))
    return min(found)[3] if found else None

def choose(model: str, installed: List[dict], hw: dict, language: Optional[str], chat_id=None,
           tools_needed: bool = False, enabled: bool = True, tiers: list = None) -> str:
    """The model that answers this question: model itself, or the tier's better writer of the message's language.
    language: the language of the message ("fa"), None when it cannot be told. Never raises."""
    try:
        return _choose(model, installed, hw, model_languages.code_of(language), chat_id, tools_needed, enabled, tiers)
    except Exception as e:  # pragma: no cover - the choice must never cost the answer
        logger.warning(f"model by language not chosen: {type(e).__name__}: {e}")
        return model


def _choose(model, installed, hw, code, chat_id, tools_needed, enabled, tiers) -> str:
    if not enabled or not model:
        return model
    tier = model_fit.choose_tier(hw or {}, tiers)
    if not tier.get("text") or not model_choice.installed_name(model, [tier["text"]]):
        return model     # only away from the tier's own model: one the user picked, or gemma3:4b they have, is kept
    kept = _chats.get(chat_id) if chat_id else None
    if not code:                                        # the language cannot be told: the chat keeps its model
        return (kept and _usable(kept["model"], installed, hw, kept["code"], tools_needed)) or model
    if kept and kept["code"] != code:
        with _lock:
            kept["count"] = kept["count"] + 1 if kept.get("other") == code else 1
            kept["other"] = code
        if kept["count"] < SWITCH_AFTER:
            return _usable(kept["model"], installed, hw, kept["code"], tools_needed) or model
    candidate = (tier.get("text_by_language") or {}).get(code) or tier["text"]   # a language not named: the tier's own
    chosen = ((_usable(candidate, installed, hw, code, tools_needed) if candidate else None)
              or _other_writer(model, installed, hw, code, tools_needed) or model)
    if chat_id:
        with _lock:
            _chats[chat_id] = {"model": chosen, "asked": model, "code": code, "other": None, "count": 0}
            while len(_chats) > MAX_CHATS:
                _chats.pop(next(iter(_chats)))
    if chosen != model:
        logger.info(f"Chat model by the language of the message ({code}): {chosen} instead of {model}")
    return chosen


def for_turn(ct, installed: List[dict]) -> str:
    """The model of this chat question (api/chat.py): the chosen one, else the best installed one when it is not
    installed (model_choice.for_request), else the tier's better writer of the message's language. Sets ct.routed_from
    to the model it replaces when it chose by language."""
    from app.services import chat_settings
    from app.services.chat_pipeline.answer_text import _LANGUAGE_CODES, message_language
    req = ct.req
    model = model_choice.for_request(ct.wanted_model, installed, language=req.language)
    ct.routed_from = None
    if model != ct.wanted_model:            # the chosen model is not installed: that notice, no second choice on top
        return model
    language = message_language(req.message, getattr(ct, "_chat_lang", None))   # a name ("Persian"): its code
    language = _LANGUAGE_CODES.get(language, language)
    prefs = chat_settings.read(ct.current_user)
    tools_needed = bool(getattr(ct, "ext_tools", None)) or bool(getattr(ct, "tool_result_turn", False))
    hw = model_fit.detect_hardware()
    chosen = choose(model, installed, hw, language, ct.chat_obj.id, tools_needed, prefs["route_by_language"])
    ct.routed_from = model if chosen != model else None
    ct.route_hint, ct.route_again = None, repeats(model, language)
    if chosen == model and language and prefs["route_tips"] and (ct.route_again or language not in prefs["route_hints"]):
        ct.route_hint = missing_better(model, installed, hw, language, prefs["route_by_language"])
        if ct.route_hint and not ct.route_again:
            _hinted(ct, prefs, language)
    return chosen


def repeats(model: str, language: Optional[str]) -> bool:
    """The tip comes in every new chat (until "Don't show again") where the model answering is poor in the language
    (qwen3:4b-instruct in Persian and Turkish), else once per language and account. Topol, 27 Dec 2026: in a long
    Persian chat qwen3:4b-instruct recalled 1 of 5 facts, the other models 5 of 5."""
    return bool(language) and model_languages.grade(model, language) == "poor"


def notice_line(ct) -> str:
    """The line in front of the answer when another model than the chosen one answers."""
    if getattr(ct, "routed_from", None):
        return notice(ct.routed_from, ct.model_name, ct._notice_code)
    if ct.model_name == ct.wanted_model:
        return (hint(ct.model_name, ct.route_hint, ct._notice_code, once=not getattr(ct, "route_again", False))
                if getattr(ct, "route_hint", None) else "")
    return model_choice.notice(ct.wanted_model, ct.model_name, ct._notice_code)


def of_chat(chat_id, model: str, enabled: bool = True) -> str:
    """The model of a request beside a chat (a side question, a summary made by hand): the model that answers the chat
    when it was chosen here in place of the asked one, else model. On a small PC another model would push the chat's
    model out of the memory, and the next question would wait for it to load again (Topol Job C, 26 Dec 2026)."""
    kept = _chats.get(chat_id) if enabled and chat_id and model else None
    if kept and kept.get("model") != model and model_choice.installed_name(model, [kept.get("asked") or ""]):
        return kept["model"]
    return model


def forget(chat_id) -> None:
    with _lock:
        _chats.pop(chat_id, None)


# ------------------------------------------------------------------------------------------------ the notice

TEXTS = {
    "en": "This answer is by {model}, which writes the language of this message better than {wanted} on this PC.",
    "de": "Diese Antwort kommt von {model}, das die Sprache dieser Nachricht auf diesem PC besser schreibt als {wanted}.",
    "fr": "Cette réponse vient de {model}, qui écrit la langue de ce message mieux que {wanted} sur ce PC.",
    "es": "Esta respuesta es de {model}, que escribe el idioma de este mensaje mejor que {wanted} en este PC.",
    "it": "Questa risposta è di {model}, che su questo PC scrive la lingua di questo messaggio meglio di {wanted}.",
    "pt": "Esta resposta é do {model}, que neste PC escreve a língua desta mensagem melhor do que o {wanted}.",
    "tr": "Bu yanıtı {model} verdi: bu bilgisayarda bu mesajın dilini {wanted} modelinden daha iyi yazıyor.",
    "ar": "\u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0645\u0646 {model}\u060c \u0641\u0647\u0648 \u064a\u0643\u062a\u0628 \u0644\u063a\u0629 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631 \u0623\u0641\u0636\u0644 \u0645\u0646 {wanted}.",
    "fa": "\u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0627\u0632 {model} \u0627\u0633\u062a \u06a9\u0647 \u0632\u0628\u0627\u0646 \u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645 \u0631\u0627 \u0631\u0648\u06cc \u0627\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u0628\u0647\u062a\u0631 \u0627\u0632 {wanted} \u0645\u06cc\u200c\u0646\u0648\u06cc\u0633\u062f.",
    "zh": "此回答由 {model} 生成：在这台电脑上，它写这条消息的语言比 {wanted} 更好。",
    "ja": "この回答は {model} によるものです。この PC では、このメッセージの言語を {wanted} より上手に書きます。",
    "ru": "Этот ответ дал {model}: на этом компьютере он пишет на языке этого сообщения лучше, чем {wanted}.",
    "uk": "Цю відповідь дала {model}: на цьому комп’ютері вона пише мовою цього повідомлення краще, ніж {wanted}.",
}
_LRI, _PDI = "\u2066", "\u2069"


def notice(wanted: str, model: str, language: Optional[str]) -> str:
    """The line in front of the first answer of a chat that another model of the tier wrote (also read on the phone)."""
    code = model_languages.code_of(language)
    code = code if code in TEXTS else "en"
    if code in ("ar", "fa"):  # a model name keeps its direction inside the sentence
        wanted, model = f"{_LRI}{wanted}{_PDI}", f"{_LRI}{model}{_PDI}"
    return this_computer.named(TEXTS[code]).format(wanted=wanted, model=model) + "\n\n"


# A better writer of the message's language that the tier names and that is not installed: one tip per language and
# account (chat_settings "route_hints"); the user installs it in the Model Hub or not. Never a download from here.
HINTS = {
    "en": "Tip: on this PC, {model} writes the language of this message better than {wanted}. You can install it in the Model Hub if you want; nothing is downloaded without you. This tip is shown only once.",
    "de": "Tipp: Auf diesem PC schreibt {model} die Sprache dieser Nachricht besser als {wanted}. Sie können es in der Modellverwaltung installieren, wenn Sie möchten; ohne Sie wird nichts heruntergeladen. Dieser Tipp erscheint nur einmal.",
    "fr": "Conseil : sur ce PC, {model} écrit la langue de ce message mieux que {wanted}. Vous pouvez l'installer dans la gestion des modèles si vous le souhaitez ; rien n'est téléchargé sans vous. Ce conseil n'apparaît qu'une fois.",
    "es": "Consejo: en este PC, {model} escribe el idioma de este mensaje mejor que {wanted}. Puede instalarlo en la gestión de modelos si lo desea; no se descarga nada sin usted. Este consejo se muestra solo una vez.",
    "it": "Suggerimento: su questo PC {model} scrive la lingua di questo messaggio meglio di {wanted}. Se vuole, può installarlo nella gestione dei modelli; senza di Lei non viene scaricato nulla. Questo suggerimento appare una sola volta.",
    "pt": "Dica: neste PC, o {model} escreve a língua desta mensagem melhor do que o {wanted}. Você pode instalá-lo no gerenciamento de modelos, se quiser; nada é baixado sem você. Esta dica aparece só uma vez.",
    "tr": "İpucu: bu bilgisayarda {model} bu mesajın dilini {wanted} modelinden daha iyi yazıyor. İsterseniz model yönetiminden kurabilirsiniz; siz istemeden hiçbir şey indirilmez. Bu ipucu yalnızca bir kez gösterilir.",
    "ar": "\u0646\u0635\u064a\u062d\u0629: \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631 \u064a\u0643\u062a\u0628 {model} \u0644\u063a\u0629 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0623\u0641\u0636\u0644 \u0645\u0646 {wanted}. \u064a\u0645\u0643\u0646\u0643 \u062a\u062b\u0628\u064a\u062a\u0647 \u0641\u064a \u0625\u062f\u0627\u0631\u0629 \u0627\u0644\u0646\u0645\u0627\u0630\u062c \u0625\u0646 \u0623\u0631\u062f\u062a\u061b \u0644\u0627 \u064a\u064f\u0646\u0632\u064e\u0651\u0644 \u0634\u064a\u0621 \u062f\u0648\u0646 \u0645\u0648\u0627\u0641\u0642\u062a\u0643. \u062a\u0638\u0647\u0631 \u0647\u0630\u0647 \u0627\u0644\u0646\u0635\u064a\u062d\u0629 \u0645\u0631\u0629 \u0648\u0627\u062d\u062f\u0629 \u0641\u0642\u0637.",
    "fa": "\u067e\u06cc\u0634\u0646\u0647\u0627\u062f: \u0631\u0648\u06cc \u0627\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 {model} \u0632\u0628\u0627\u0646 \u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645 \u0631\u0627 \u0628\u0647\u062a\u0631 \u0627\u0632 {wanted} \u0645\u06cc\u200c\u0646\u0648\u06cc\u0633\u062f. \u0627\u06af\u0631 \u0628\u062e\u0648\u0627\u0647\u06cc\u062f \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0622\u0646 \u0631\u0627 \u062f\u0631 \u0628\u062e\u0634 \u0645\u062f\u06cc\u0631\u06cc\u062a \u0645\u062f\u0644\u200c\u0647\u0627 \u0646\u0635\u0628 \u06a9\u0646\u06cc\u062f\u061b \u0628\u062f\u0648\u0646 \u0645\u0648\u0627\u0641\u0642\u062a \u0634\u0645\u0627 \u0686\u06cc\u0632\u06cc \u062f\u0627\u0646\u0644\u0648\u062f \u0646\u0645\u06cc\u200c\u0634\u0648\u062f. \u0627\u06cc\u0646 \u067e\u06cc\u0634\u0646\u0647\u0627\u062f \u0641\u0642\u0637 \u06cc\u06a9 \u0628\u0627\u0631 \u0646\u0634\u0627\u0646 \u062f\u0627\u062f\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f.",
    "zh": "提示：在这台电脑上，{model} 写这条消息的语言比 {wanted} 更好。如果您愿意，可以在模型管理中安装它；未经您同意不会下载任何内容。此提示只显示一次。",
    "ja": "ヒント：この PC では、{model} はこのメッセージの言語を {wanted} より上手に書きます。必要ならモデル管理でインストールできます。あなたの操作なしに何かがダウンロードされることはありません。このヒントは一度だけ表示されます。",
    "ru": "Совет: на этом компьютере {model} пишет на языке этого сообщения лучше, чем {wanted}. Если хотите, установите его в управлении моделями; без вас ничего не загружается. Этот совет показывается только один раз.",
    "uk": "Порада: на цьому комп’ютері {model} пише мовою цього повідомлення краще, ніж {wanted}. Якщо хочете, встановіть її в Центрі моделей; без вас нічого не завантажується. Цю пораду показано лише один раз.",
}


def missing_better(model: str, installed: List[dict], hw: dict, code: Optional[str], enabled: bool = True,
                   tiers: list = None) -> Optional[str]:
    """The model the tier names for this language when the chat uses the tier's own model and that one is not
    installed (and would be allowed: local, not uncensored, not poor in the language), else None."""
    if not enabled or not code or not model:
        return None
    tier = model_fit.choose_tier(hw or {}, tiers)
    if not tier.get("text") or not model_choice.installed_name(model, [tier["text"]]):
        return None
    name = (tier.get("text_by_language") or {}).get(code)
    names = [m["name"] for m in installed or [] if isinstance(m, dict) and m.get("name")]
    if not name or model_choice.installed_name(name, names):
        return None
    if netguard.is_cloud_model(name) or model_list.is_uncensored(name) or model_languages.grade(name, code) == "poor":
        return None
    return name


# the tips without their last sentence ("This tip is shown only once."), for the tip that comes in every new chat
AGAIN = {code: re.sub(r"\s*[^.\u3002]+[.\u3002]$", "", text) for code, text in HINTS.items()}


def hint(model: str, better: str, language: Optional[str], once: bool = True) -> str:
    code = model_languages.code_of(language)
    code = code if code in HINTS else "en"
    if code in ("ar", "fa"):
        model, better = f"{_LRI}{model}{_PDI}", f"{_LRI}{better}{_PDI}"
    return this_computer.named((HINTS if once else AGAIN)[code]).format(wanted=model, model=better) + "\n\n"


def _hinted(ct, prefs: dict, code: str) -> None:
    """The tip is given once per language and account."""
    from app.services import chat_settings
    db = getattr(ct, "db", None)
    if db is None:
        return
    try:
        chat_settings.save(db, ct.current_user, {**prefs, "route_hints": [*prefs["route_hints"], code]})
    except Exception as e:  # pragma: no cover - the tip may come once more
        logger.warning(f"model tip not remembered: {type(e).__name__}")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the line in front of it."""
    return _STRIP.sub("", answer or "")


def _pattern(text: str) -> str:
    return re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", this_computer.either(re.escape(text)))


_STRIP = re.compile(r"\A(?:" + "|".join(_pattern(t) for t in [*TEXTS.values(), *HINTS.values(), *AGAIN.values()])
                    + r")\s*(?:\n+|\Z)")
_AGAIN = re.compile(r"(?m)^(?:" + "|".join(_pattern(t) for t in AGAIN.values()) + r")[ \t]*$")


def repeating_tip(text: str) -> bool:
    """Whether the notices in front of an answer hold the tip that comes in every new chat (not the one given once); a
    line about a scam letter may stand before it."""
    return bool(_AGAIN.search((text or "")[:2000]))
