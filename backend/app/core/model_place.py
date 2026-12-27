"""Where a model of Ollama's list runs, for the mark "Cloud" next to its name in the app (the model lists of Settings,
the Model Hub, the chat and the system status). The rule is the one of netguard.model_host, which decides before a model
is used; here it is read from the list itself, so nothing is asked."""
from typing import Dict

from app.core import netguard

PLACES = ("local", "cloud", "unknown")


def place(entry) -> str:
    """Where a model of Ollama's list (an entry of /api/tags) runs: "local" (the Ollama the app talks to runs it itself,
    also an Ollama in Docker or on another computer at home), "cloud" (a server on the internet: Ollama's cloud models)
    or "unknown" (the list does not say, or it names a computer that is neither). A cloud model under another name
    (ollama cp) is "cloud" too."""
    if not isinstance(entry, dict):
        return "unknown"
    name = str(entry.get("name") or entry.get("model") or "").strip()
    if not name:
        return "unknown"
    if netguard.is_cloud_model(name):
        return "cloud"
    host = netguard._remote_of(entry)
    if not host:
        return "local"
    return "cloud" if netguard.classify(host) == "internet" else "unknown"


def places(entries) -> Dict[str, str]:
    """place of each entry of Ollama's list, by the name the list gives it."""
    return {str(m.get("name") or m.get("model")): place(m) for m in entries or []
            if isinstance(m, dict) and (m.get("name") or m.get("model"))}
