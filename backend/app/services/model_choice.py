"""Which chat model answers when the chosen one is not installed (any more).

The best installed model is taken, by the list of core/model_ranking.json and the memory of this computer: the same rule
as desktop/models.js chooseModels, which chooses at the start of the app (both are tested with
tests/model_choice_cases.json). A chosen model that is installed is never replaced. Never chosen: search (embedding)
models, models that only describe images, Ollama's cloud models, and community copies whose safety training was removed.
A model the user made from another one (`ollama create`) is taken only when no other chat model fits. A model too large
for this computer comes last; one that is poor in the user's language (model_languages.py) comes after the others that fit. Nothing is saved: the choice of the user counts again as soon as that
model is installed, and the user is told (the toast of the web UI, notice() in front of an answer).

The texts in fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import json
import re
from pathlib import Path
from typing import List, Optional, Tuple

from app.core import netguard, this_computer
from app.services import model_fit, model_languages, model_list

GIB = 1024 ** 3
POOR_IN_LANGUAGE = 2000  # more than the graphics card counts (1000); the same number in desktop/models.js
TINY_B = 3  # models below 3 billion parameters answer too poorly from documents
# a model the user made from another one (`ollama create`): the list knows its family, not its name. Never taken by the
# app while another chat model fits (2.9.0-beta.1: such a model, the newest one, became the chat model). As in models.js.
OWN_MODEL = 5000
_RULES = json.loads((Path(__file__).resolve().parent.parent / "core" / "model_ranking.json").read_text(encoding="utf-8"))
_RANK = [(re.compile(pattern), score) for pattern, score in _RULES["text_rank"]]
_VISION_ONLY = re.compile(_RULES["vision_only"], re.I)
_EMBEDDING = re.compile(r"embed|bge-|bert", re.I)
_SEES = re.compile(r"vl\b|-vl", re.I)


def _norm(name: str) -> str:
    """A name without a tag means ":latest" (Ollama's own rule)."""
    n = (name or "").strip().lower()
    return n if ":" in n.split("/")[-1] else n + ":latest"


def installed_name(wanted: str, names: List[str]) -> Optional[str]:
    """The installed model that the chosen name stands for, or None."""
    return next((n for n in names if _norm(n) == _norm(wanted)), None)


def details(m: dict) -> dict:
    d = m.get("details")
    return d if isinstance(d, dict) else {}


def is_modified(name: str) -> bool:
    """A community copy whose safety training was removed: never chosen by the app itself."""
    return model_list.is_uncensored(name)


def _can_chat(m: dict) -> bool:
    name = m["name"]
    capabilities = m.get("capabilities") or []
    return not (netguard.is_cloud_model(name) or is_modified(name) or _VISION_ONLY.search(name)
                or _EMBEDDING.search(f"{name} {details(m).get('family') or ''}")
                or (capabilities and ("completion" not in capabilities or "embedding" in capabilities)))


def own_model(m: dict) -> bool:
    """A model made by the user from another one: its family is in the ranking, its name is not."""
    known = lambda text: any(pattern.search(text) for pattern, _score in _RANK)
    return not known(m["name"].lower()) and known(str(details(m).get("family") or "").lower())


def params_b(m: dict) -> float:
    """Billions of parameters from Ollama's "14.8B" / "751.63M"; without it, estimated from the file size."""
    found = re.match(r"([0-9.]+)\s*([KMBT])?", str(details(m).get("parameter_size") or "").strip(), re.I)
    try:
        return float(found.group(1)) * {"K": 1e-6, "M": 1e-3, "B": 1, "T": 1e3}[(found.group(2) or "B").upper()]
    except (AttributeError, ValueError):
        return (m.get("size") or 0) / 1e9


def _memory(hw: dict) -> Tuple[int, int]:
    """(memory, video memory) for models, as desktop/hardware.js forModelChoice."""
    ram = int((hw or {}).get("ram_total") or 0)
    shared = model_fit.unified_graphics(hw)
    if shared:
        return ram, min(int(shared["vram_total"]), model_fit.ram_budget(ram))
    card = model_fit.graphics_card(hw) or model_fit.integrated_graphics(hw)
    return ram, int(card["vram_total"]) if card else 0


def on_card(size: int, hw: dict) -> bool:
    """A model of this size fits the graphics card (or the part of the memory the graphics may use)."""
    vram = _memory(hw)[1]
    return vram >= 4 * GIB and size <= vram * 0.9


def fits_memory(size: int, hw: dict) -> bool:
    return size <= (_memory(hw)[0] or 8 * GIB) * 0.5


def best_chat_model(installed: List[dict], hw: dict, language: Optional[str] = None) -> Optional[str]:
    """The best installed chat model for this computer (and the user's language), or None. installed: the models of
    Ollama's /api/tags."""
    ranked = []
    for m in installed or []:
        if not isinstance(m, dict) or not m.get("name") or not _can_chat(m):
            continue
        size = m.get("size") or 0
        card = on_card(size, hw)
        fits = card or fits_memory(size, hw)
        key = f"{m['name']} {details(m).get('family') or ''}".lower()
        params = params_b(m)
        score = (next((s for pattern, s in _RANK if pattern.search(key)), 10) * 10 + min(params, 40) * 3
                 + (1000 if card else 0) - (400 if params < TINY_B else 0) - (30 if _SEES.search(m["name"]) else 0)
                 - (POOR_IN_LANGUAGE if model_languages.grade(m["name"], language) == "poor" else 0)
                 - (OWN_MODEL if own_model(m) else 0))
        # too large for this computer: after all others, the smallest of them first
        ranked.append(((1, score) if fits else (0, -size), m["name"]))
    return max(ranked, key=lambda r: r[0])[1] if ranked else None


def for_request(wanted: str, installed: List[dict], hw: Optional[dict] = None, language: Optional[str] = None) -> str:
    """The model that answers: the chosen one while it is installed (or the list is not known), else the best one."""
    names = [m["name"] for m in installed or [] if isinstance(m, dict) and m.get("name")]
    if not names or installed_name(wanted, names):
        return wanted
    return best_chat_model(installed, model_fit.detect_hardware() if hw is None else hw, language) or wanted


# ------------------------------------------------------------------------------------------------ the notice

TEXTS = {
    "en": "The AI model {wanted} is not installed. This answer is by {model}, the best installed model for this computer.",
    "de": "Das KI-Modell {wanted} ist nicht installiert. Diese Antwort kommt von {model}, dem besten installierten Modell für diesen Computer.",
    "fr": "Le modèle d'IA {wanted} n'est pas installé. Cette réponse vient de {model}, le meilleur modèle installé pour cet ordinateur.",
    "es": "El modelo de IA {wanted} no está instalado. Esta respuesta es de {model}, el mejor modelo instalado para este ordenador.",
    "it": "Il modello di IA {wanted} non è installato. Questa risposta è di {model}, il miglior modello installato per questo computer.",
    "pt": "O modelo de IA {wanted} não está instalado. Esta resposta é do {model}, o melhor modelo instalado para este computador.",
    "ru": "Модель ИИ {wanted} не установлена. Этот ответ написала {model} — лучшая из установленных моделей для этого компьютера.",
    "uk": "Модель ШІ {wanted} не встановлена. Цю відповідь написала {model} — найкраща зі встановлених моделей для цього комп’ютера.",
    "hi": "AI मॉडल {wanted} इंस्टॉल नहीं है। यह जवाब {model} ने लिखा है, जो इस कंप्यूटर के लिए इंस्टॉल किए गए मॉडलों में सबसे अच्छा है।",
    "id": "Model AI {wanted} tidak terinstal. Jawaban ini ditulis oleh {model}, model terinstal terbaik untuk komputer ini.",
    "tr": "{wanted} yapay zekâ modeli kurulu değil. Bu yanıtı, bu bilgisayar için kurulu en iyi model olan {model} verdi.",
    "ar": "\u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a {wanted} \u063a\u064a\u0631 \u0645\u062b\u0628\u0651\u062a. \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0645\u0646 {model}\u060c \u0648\u0647\u0648 \u0623\u0641\u0636\u0644 \u0646\u0645\u0648\u0630\u062c \u0645\u062b\u0628\u0651\u062a \u0644\u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631.",
    "fa": "\u0645\u062f\u0644 \u0647\u0648\u0634 \u0645\u0635\u0646\u0648\u0639\u06cc {wanted} \u0646\u0635\u0628 \u0646\u06cc\u0633\u062a. \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0627\u0632 {model} \u0627\u0633\u062a \u06a9\u0647 \u0628\u0647\u062a\u0631\u06cc\u0646 \u0645\u062f\u0644 \u0646\u0635\u0628\u200c\u0634\u062f\u0647 \u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u0627\u0633\u062a.",
    "zh": "未安装 AI 模型 {wanted}。此回答由 {model} 生成，它是最适合这台电脑的已安装模型。",
    "ja": "AI モデル {wanted} はインストールされていません。この回答は、このパソコンに最適なインストール済みモデル {model} によるものです。",
}
_LRI, _PDI = "⁦", "⁩"


def notice(wanted: str, model: str, language: Optional[str]) -> str:
    """The line in front of an answer that another model than the chosen one wrote (also read on the phone)."""
    code = (language or "en").lower().split("-")[0]
    code = code if code in TEXTS else "en"
    if code in ("ar", "fa"):  # a model name keeps its direction inside the sentence
        wanted, model = f"{_LRI}{wanted}{_PDI}", f"{_LRI}{model}{_PDI}"
    return this_computer.named(TEXTS[code]).format(wanted=wanted, model=model) + "\n\n"


_NOTICE = re.compile(r"\A(?:" + "|".join(re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", this_computer.either(re.escape(t))) for t in TEXTS.values())
                     + r")\s*(?:\n+|\Z)")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the notice in front of it."""
    return _NOTICE.sub("", answer or "")
