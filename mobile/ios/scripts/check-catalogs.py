#!/usr/bin/env python3
"""Every text of the iOS string catalogs is there in every language of the catalogs, with the placeholders and plural
forms of the English text. A language that is prepared but not shipped yet (Portuguese, Russian, Hindi, Indonesian and
Ukrainian, see XCSTRINGS_LANGUAGES_TO_COMPILE in project.yml) is checked too, so a new key cannot be forgotten in it.

    python3 mobile/ios/scripts/check-catalogs.py      (exit 1 and the places when something is missing)
"""
import json
import re
import sys
from pathlib import Path

IOS = Path(__file__).resolve().parents[1]
CATALOGS = [IOS / "StarkLLM/Resources/Localizable.xcstrings", IOS / "StarkLLM/Resources/InfoPlist.xcstrings"]
PLACEHOLDER = re.compile(r"%(?:\d+\$)?(?:@|lld|ld|d)")


def texts(entry: dict) -> dict:
    """quantity (or "") -> text of one language's entry"""
    if "stringUnit" in entry:
        return {"": entry["stringUnit"].get("value", "")}
    plural = entry.get("variations", {}).get("plural", {})
    return {quantity: form.get("stringUnit", {}).get("value", "") for quantity, form in plural.items()}


def shipped() -> list:
    match = re.search(r"^\s*XCSTRINGS_LANGUAGES_TO_COMPILE:\s*(.+)$", (IOS / "project.yml").read_text(encoding="utf-8"), re.M)
    return match.group(1).split() if match else []


def check(path: Path, problems: list) -> set:
    strings = json.loads(path.read_text(encoding="utf-8"))["strings"]
    languages = {lang for entry in strings.values() for lang in entry.get("localizations", {})}
    for key, entry in sorted(strings.items()):
        localizations = entry.get("localizations", {})
        english = texts(localizations.get("en", {}))
        for lang in sorted(languages):
            if lang not in localizations:
                problems.append(f"{path.name}: {key}: no {lang}")
                continue
            own = texts(localizations[lang])
            # a plural has the forms of its own language (Arabic six, Japanese one), but always "other"
            if ("" in english) != ("" in own) or ("" not in own and "other" not in own):
                problems.append(f"{path.name}: {key}: {lang} has the forms {sorted(own)}, English {sorted(english)}")
                continue
            for quantity, text in own.items():
                found = sorted(PLACEHOLDER.findall(text))
                wanted = sorted(PLACEHOLDER.findall(english.get(quantity if quantity in ("", "other") else "other", "")))
                # "one", "two" ... may say the number in words ("um dia", Arabic "\u064a\u0648\u0645\u064a\u0646"), so they may leave it out
                if not text.strip():
                    problems.append(f"{path.name}: {key}: {lang} is empty")
                elif found != wanted and (quantity in ("", "other") or not set(found) <= set(wanted)):
                    problems.append(f"{path.name}: {key}: {lang} has other placeholders than English: {text!r}")
    return languages


def main() -> int:
    problems: list = []
    languages = set()
    for path in CATALOGS:
        languages |= check(path, problems)
    for lang in shipped():
        if lang not in languages:
            problems.append(f"project.yml ships {lang}, which the catalogs do not have")
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problems; languages in the catalogs: {', '.join(sorted(languages))}; shipped: {', '.join(shipped())}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
