"""What StarkLLM knows about itself: the one place for the facts the chat may tell about the app, its maker and the
language model that writes the answers (services/about_question.py recognises the questions and checks the answers).

Only facts that stand in the app's About page, its help or on the website already; tests/test_about_facts.py compares
them with the About page, the help and the version of the app. The postal address is not told in the chat: it stands in
Settings > About. About the maker the app knows the name, nothing else.

The sentences in the fifteen languages are in about_data/<code>.json ("texts"); those in hi, fr, es, it, pt, ru, uk, id, tr,
ar, fa, zh and ja are drafts. Arabic script may only stand there (docs/RULES.md, R2).
"""
import json
import os
import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional
from urllib.parse import urlparse

from app.core import netguard, this_computer
from app.core.config import settings

APP = "StarkLLM"
MAKER = "Christian Stark"
WEBSITE = "https://starkllm.com"
EMAIL = "info@starkllm.com"
LICENCE = "Apache License 2.0"

# what the app does, where it runs and what leaves the PC: the help (about, getting-started, privacy, phone) in short
FACTS = (
    f"{APP} is a private assistant for the user's letters and documents. It runs on the user's own PC: it reads PDFs, "
    "Word files, photos and scans, answers questions about them and shows where an answer comes from, lists deadlines "
    "and amounts, and warns about letters that look like a scam.",
    f"{APP} was made by {MAKER}. About {MAKER} the app knows only this: no age, family, home, job or past.",
    f"{APP} is free and open source under the {LICENCE}; the code is on GitHub.",
    f"Website: {WEBSITE}. E-mail: {EMAIL}. The postal address is in the app under Settings > Updates and about.",
    "Documents and chats stay on the PC. The app connects to the internet only for what the user turns on or asks for: "
    "downloads, an online AI model (it receives the question and passages of documents), web search (it receives the "
    "question), imports from the web, live prices and the update check. Settings > Privacy and permissions lists every "
    "connection.",
    "It is out for Windows 10 and 11 (64-bit) and for Mac (Apple silicon, macOS 15 or newer). The companion app for Android is in a closed test on Google Play.",
    "The app is available in fifteen languages: English, Chinese, Hindi, Spanish, Arabic, French, Portuguese, Russian, "
    "Indonesian, German, Japanese, Turkish, Persian, Italian and Ukrainian. The answer is in the language the user writes in; how "
    "good it is depends on the language model.",
)


# Features that are off on this computer. Which ones, the desktop app says (STARKLLM_OFF_HERE): the list is in
# desktop/platform-features.js and nowhere else; here are only the words for them (tests/test_this_computer.py).
OFF_WORDS = {
    "terminal": "the terminal",
    "webTasks": "web tasks in StarkLLM's own browser window",
    "programConnections": "connections that install or start a program",
    "appUpdates": "installing an update from inside the app (the app names a new version and opens the download page)",
}


def off_here() -> List[str]:
    """The facts about what this computer's version does not have yet: one sentence, or none."""
    words = [OFF_WORDS[f] for f in os.environ.get("STARKLLM_OFF_HERE", "").split(",") if f in OFF_WORDS]
    return [f"This is the Mac version. Not in it yet: {', '.join(words)}."] if words else []


class Maker(NamedTuple):
    pattern: str            # the whole name without its tag ("qwen3" of "qwen3:8b")
    family: str
    maker: str
    licence: Optional[str]  # only where it holds for every size of the pattern
    base: Optional[str] = None


# Who made a model, by its name in Ollama. Sources, read on 19 December 2026: the model cards of the makers on
# huggingface.co (Qwen: "created by Alibaba Cloud" in the Qwen2.5 card; google/gemma-3, gemma-4; meta-llama; mistralai;
# microsoft/Phi-3.5-mini-instruct, phi-4; deepseek-ai/DeepSeek-R1-0528-Qwen3-8B; openai/gpt-oss-20b;
# ibm-granite/granite-3.3; nomic-ai/nomic-embed-text-v1.5; dphn/Dolphin3.0-Llama3.1-8B: "Curated and trained by Eric
# Hartford, Ben Gitter, BlouseJury and Cognitive Computations", base model meta-llama/Llama-3.1-8B) and the pages of
# ollama.com/library. A name that is not exactly one of these (an import, a changed copy) has no known maker.
_DOLPHIN = "Eric Hartford and Cognitive Computations"
MODELS = (
    Maker(r"qwen3(?:\.5)?", "Qwen", "Alibaba", "Apache License 2.0"),
    Maker(r"(?:code)?qwen[\d.]*(?:-?vl|-coder|-math|-next|-omni)?|qwq|qwen3-coder-next", "Qwen", "Alibaba", None),
    Maker(r"gemma4", "Gemma", "Google", "Apache License 2.0"),
    Maker(r"gemma[23]?", "Gemma", "Google", "Gemma Terms of Use"),
    Maker(r"gemma3n|codegemma|embeddinggemma", "Gemma", "Google", None),
    Maker(r"llama[\d.]*(?:-vision)?|codellama", "Llama", "Meta", "Llama Community License"),
    Maker(r"mistral|mixtral|mistral-nemo", "Mistral", "Mistral AI", "Apache License 2.0"),
    Maker(r"mistral-(?:small|large)[\d.]*|ministral(?:-3)?|codestral|devstral(?:-small)?|magistral", "Mistral", "Mistral AI", None),
    Maker(r"phi3\.5|phi4", "Phi", "Microsoft", "MIT License"),
    Maker(r"phi[34]?|phi4-(?:mini|reasoning)(?:-reasoning)?", "Phi", "Microsoft", None),
    Maker(r"deepseek-r1", "DeepSeek-R1", "DeepSeek", "MIT License"),
    Maker(r"deepseek-(?:v[\d.]+|coder(?:-v2)?|llm|chat|reasoner)", "DeepSeek", "DeepSeek", None),
    Maker(r"dolphin3", "Dolphin 3", _DOLPHIN, "Llama Community License", "Llama (Meta)"),
    Maker(r"dolphin-mistral", "Dolphin", _DOLPHIN, None, "Mistral (Mistral AI)"),
    Maker(r"gpt-oss", "gpt-oss", "OpenAI", "Apache License 2.0"),
    Maker(r"granite3\.3", "Granite", "IBM", "Apache License 2.0"),
    Maker(r"command-r(?:-plus)?|aya", "Command R / Aya", "Cohere", None),
    Maker(r"nomic-embed-text", "Nomic Embed", "Nomic AI", "Apache License 2.0"),
)
_MODELS = [(re.compile(m.pattern), m) for m in MODELS]
# the same models under the names online providers give them ("meta-llama/llama-3.3-70b-instruct", "claude-sonnet-4")
_ONLINE = (
    (re.compile(r"^(?:anthropic/)?claude\b"), "Claude", "Anthropic"),
    (re.compile(r"^(?:openai/)?(?:gpt|chatgpt|o\d)\b"), "GPT", "OpenAI"),
    (re.compile(r"^(?:google/)?gemini\b"), "Gemini", "Google"),
    (re.compile(r"^(?:google/)?gemma"), "Gemma", "Google"),
    (re.compile(r"^(?:qwen/)?(?:qwen|qwq)"), "Qwen", "Alibaba"),
    (re.compile(r"^(?:meta-llama/)?llama"), "Llama", "Meta"),
    (re.compile(r"^(?:mistralai/)?(?:mistral|mixtral|ministral|codestral)"), "Mistral", "Mistral AI"),
    (re.compile(r"^(?:deepseek/|deepseek-ai/)?deepseek"), "DeepSeek", "DeepSeek"),
)
_PROVIDERS = {"openrouter.ai": "OpenRouter", "api.groq.com": "Groq", "api.deepseek.com": "DeepSeek",
              "api.openai.com": "OpenAI"}


class Model(NamedTuple):
    name: str                       # as the user knows it: "qwen3:8b"
    family: Optional[str] = None
    maker: Optional[str] = None     # None: not known to the app
    licence: Optional[str] = None
    base: Optional[str] = None
    provider: Optional[str] = None  # set for a model that does not run on this PC or in the local network

    @property
    def title(self) -> str:
        return f"{self.family} ({self.name})" if self.family else self.name


def provider_name(base_url: str) -> str:
    host = (urlparse(base_url or "https://api.openai.com/v1").hostname or "").lower()
    return _PROVIDERS.get(host, host)


def model_info(name: str, provider: Optional[str] = None, base_url: Optional[str] = None) -> Model:
    """What the app knows about the model that answers."""
    from app.services.llm_service import cloud_host
    shown = re.sub(r"[^\w.:/ +@-]", "", name or "")[:80] or "?"
    n = shown.lower()
    online = provider_name(base_url) if cloud_host(provider or "ollama", base_url) else (
        "Ollama" if netguard.is_cloud_model(name) else None)
    found = next((m for pattern, m in _MODELS if pattern.fullmatch(n.split(":")[0])), None)
    if found:
        return Model(shown, found.family, found.maker, found.licence, found.base, online)
    if online:
        family, maker = next(((f, m) for pattern, f, m in _ONLINE if pattern.search(n)), (None, None))
        return Model(shown, family, maker, provider=online)
    return Model(shown)


def _load() -> Dict[str, dict]:
    folder = Path(__file__).resolve().parent / "about_data"
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}


DATA = _load()


def text(key: str, code: str, **values) -> str:
    return this_computer.named(DATA.get(code, DATA["en"])["texts"][key]).format(**values)


def model_text(model: Model, code: str) -> str:
    if model.provider:
        return text("model_online", code, model=model.name, provider=model.provider)
    if not model.maker:
        return text("model_unknown", code, model=model.name)
    return text("model_based" if model.base else "model_known", code, model=model.title, maker=model.maker,
                base=model.base)


def ready(kind: str, code: str, model: Model, not_name: str = "") -> str:
    """The right answer to a question of this kind, two to four sentences, from the ready texts."""
    if kind in ("person", "person_docs", "contact", "free", "opinion"):
        parts = [text(kind, code)]
    elif kind == "version":
        parts = [text("version", code, version=settings.VERSION)]
    else:
        parts = [model_text(model, code), text("app", code)]
        if kind in ("who", "what"):
            parts.insert(0, text(kind, code))
        elif kind != "model" and not model.provider:
            parts.append(text("more", code))  # "runs on your own PC": not said beside an online model
        if not_name:
            parts.insert(0, text("not_that", code, name=not_name))
    return ("" if code in ("zh", "ja") else " ").join(parts)


def section(model: Model, docs: bool = False) -> str:
    """The facts for the instructions of one turn: only when the question asks about the app (about_question.py)."""
    facts: List[str] = [this_computer.named(f) for f in FACTS] + off_here() + [f"This is {APP} version {settings.VERSION}."]
    if model.provider:
        facts.append(f"The answers of this chat are written by the online model {model.name} of the provider "
                     f"{model.provider}, chosen by the user in the settings"
                     + (f"; the model comes from {model.maker}." if model.maker else "."))
    elif model.maker:
        facts.append(f"The answers are written by a language model (LLM), {model.title}, made by {model.maker}"
                     + (f" on the basis of {model.base}" if model.base else "")
                     + (f", licence: {model.licence}" if model.licence else "") + ".")
    else:
        facts.append(f"The answers are written by a language model (LLM) with the name {model.name}. Who made it is not "
                     "known to the app: say so.")
    about_docs = (f"The documents of the user name a {MAKER} as well: say both, that this is the name of the maker of "
                  f"{APP}, and what the documents say, with the document it stands in.\n" if docs else "")
    return ("\n═══════════════════════════════════════\nABOUT THIS APP\n═══════════════════════════════════════\n"
            "The user asks about you or the app. These facts are kept in the app and are right, whatever you learned "
            "about yourself before:\n" + "\n".join(f"- {f}" for f in facts)
            + "\nAnswer what is asked in 2 to 4 short sentences, from these facts only. Keep the two apart: the maker of "
              f"the app ({MAKER}) and the maker of the language model. Never say that {APP} or {MAKER} made or trained "
              f"the model, or that the maker of the model made {APP}. Add no other facts, plans, awards or numbers of "
              f"users.\n{about_docs}")
