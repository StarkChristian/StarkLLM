#!/usr/bin/env python3
"""Copies texts from the Android app (res/values*/strings.xml) into the iOS string catalog.

The iOS keys are the Android names, so a text translated once serves both apps. Only the keys listed in KEYS are
copied; a key that is new on iOS is added to the catalog by hand (or added to KEYS once Android has it).

    python3 mobile/ios/scripts/import-android-strings.py

The catalog is written with sorted keys, two-space indentation and the languages in the order of LANGUAGES, so a run
without changes in Android leaves it as it is.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RES = ROOT / "mobile/android/app/src/main/res"
CATALOG = ROOT / "mobile/ios/StarkLLM/Resources/Localizable.xcstrings"

# iOS language code -> Android values folder
LANGUAGES = {
    "en": "values", "de": "values-de", "es": "values-es", "fr": "values-fr", "it": "values-it", "tr": "values-tr",
    "ar": "values-ar", "fa": "values-fa", "zh-Hans": "values-zh-rCN", "ja": "values-ja",
}

KEYS = [
    "nav_home", "nav_deadlines", "nav_this_pc", "nav_settings",
    "pair_title", "pair_subtitle", "pair_step1", "pair_step2", "pair_step3",
]


def ios_text(android: str) -> str:
    s = android
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    s = s.replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"').replace("\\@", "@").replace("\\?", "?")
    s = re.sub(r"%(\d+)\$s", r"%\1$@", s)
    return s.replace("%s", "%@")


RTL = {"ar", "fa"}
RLM = "\u200f"


def rtl_start(text: str) -> str:
    """A right-to-left text that starts with a Latin word ("StarkLLM ...") would be laid out left to right, because
    iOS takes a paragraph's direction from its first letter. A right-to-left mark in front fixes the direction."""
    return text if text.startswith(RLM) else RLM + text.replace("\n", "\n" + RLM)


def read(folder: str) -> dict:
    path = RES / folder / "strings.xml"
    if not path.exists():
        return {}
    out = {}
    for el in ET.parse(path).getroot().iter("string"):
        out[el.get("name")] = ios_text("".join(el.itertext()))
    return out


def main() -> int:
    texts = {lang: read(folder) for lang, folder in LANGUAGES.items()}
    catalog = json.loads(CATALOG.read_text(encoding="utf-8")) if CATALOG.exists() else {
        "sourceLanguage": "en", "strings": {}, "version": "1.0"}
    missing = []
    for key in KEYS:
        if key not in texts["en"]:
            missing.append(f"en:{key}")
            continue
        localizations = {}
        for lang in LANGUAGES:
            value = texts[lang].get(key)
            if value is None:
                # listed, not translated yet: iOS shows the English text until a translation arrives
                missing.append(f"{lang}:{key}")
                value, state = texts["en"][key], "new"
            else:
                state = "translated"
                if lang in RTL:
                    value = rtl_start(value)
            localizations[lang] = {"stringUnit": {"state": state, "value": value}}
        entry = catalog["strings"].get(key, {})
        entry["extractionState"] = "manual"
        entry["localizations"] = localizations
        catalog["strings"][key] = entry
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if missing:
        print("not translated yet:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
