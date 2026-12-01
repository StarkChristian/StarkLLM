"""The connection levels of StarkLLM and what each one lets through. The desktop app has the same rules in
desktop/netlevel.js; one table checks both (tests/network-levels.json).

* connected: what the user turned on (as before the levels).
* home: no internet. Only the features that make sense at home, and only to devices of a home network the user
  confirmed (zone "home"). The desktop app says which ranges these are (netguard.set_home); without it there are none.
* confidential: this PC only. This is what "Fully offline" was; a saved "offline": true is read as this level.

Whenever something is not known (a level, a state file that cannot be read), the stricter reading is used.
"""
import json
from typing import Dict, Optional

LEVELS = ("connected", "home", "confidential")   # from open to closed
HOME_FEATURES = frozenset({"cloud_llm", "mcp", "ollama", "phone_link"})


def known(level: Optional[str]) -> str:
    return level if level in LEVELS else "confidential"


def rank(level: Optional[str]) -> int:
    return LEVELS.index(known(level))


def stricter(*levels: str) -> str:
    return max((known(x) for x in levels), key=rank)


def allows(level: str, zone: str, feature: str = "") -> bool:
    """May this feature connect to this zone ("this_pc", "home", "lan", "internet")?"""
    if zone == "this_pc":
        return True
    level = known(level)
    if level == "connected":
        return True
    return level == "home" and zone == "home" and feature in HOME_FEATURES


def read_state(text: Optional[str]) -> Dict:
    """The saved state (privacy.json); None when there is no file yet. Older versions wrote only "offline" (and
    "set_by"). The level is written only when it is home, so an older version that reads it stays closed."""
    if text is None:
        return {"level": "connected"}
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("offline"), bool):
        return {"level": "confidential"}
    if "level" not in data:
        level = "confidential" if data["offline"] else "connected"
    else:
        level = known(data["level"])
        if data["offline"] and level == "connected":
            level = "confidential"
    return {**data, "level": level}


def from_env(env) -> str:
    """STARKLLM_NETWORK names the level. STARKLLM_OFFLINE=1 alone means confidential (older app, administrators)."""
    offline = (env.get("STARKLLM_OFFLINE") or "").strip().lower() in ("1", "true", "yes", "on")
    named = (env.get("STARKLLM_NETWORK") or "").strip().lower()
    if not named:
        return "confidential" if offline else "connected"
    level = known(named)
    return "confidential" if offline and level == "connected" else level
