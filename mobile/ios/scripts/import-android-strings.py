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
INFOPLIST_CATALOG = ROOT / "mobile/ios/StarkLLM/Resources/InfoPlist.xcstrings"

# iOS language code -> Android values folder
LANGUAGES = {
    "en": "values", "de": "values-de", "es": "values-es", "fr": "values-fr", "it": "values-it", "tr": "values-tr",
    "ar": "values-ar", "fa": "values-fa", "zh-Hans": "values-zh", "ja": "values-ja",
}

KEYS = [
    "queue_failed", "queue_interrupted", "queue_send_again",
    "nav_deadlines", "nav_this_pc", "nav_settings",
    "pair_title", "pair_step1", "pair_step2",
    "cancel", "close", "connected", "scan_button", "scan_hint", "not_a_starkllm_code", "confirm_pair_title",
    "confirm_pair_body", "pair_button", "pairing_progress", "pc_version", "add_pc",
    "error_wrong_pc", "error_code_closed", "error_wrong_code",
    "error_server",
    "refresh", "loading", "not_connected", "connected_away", "connected_away_direct", "greeting_morning", "greeting_day",
    "greeting_evening", "workspaces", "no_workspaces", "workspace_numbered", "my_documents", "chats", "no_chats", "new_chat",
    "delete_chat", "delete_chat_confirm", "delete", "empty_chat_hint", "message_hint", "send", "stop", "thinking",
    "answer_failed", "answer_incomplete", "answer_running", "unverified_quotes", "copy", "copied", "suggestion_1", "suggestion_2",
    "suggestion_3", "model", "model_default", "use_kb", "use_kb_hint", "src_page", "src_photo", "src_part", "src_slide", "src_sheet", "src_section", "src_chapter",
    "src_ocr", "src_vision", "no_deadlines", "state_overdue", "state_today", "state_soon", "state_upcoming", "state_done",
    "deadlines_hint", "deadline_overdue", "deadline_today", "reopen", "mark_done", "add_to_calendar",
    "attach", "attach_camera", "attach_photos", "attach_files", "attach_hint", "uploading", "uploaded", "photo_file_prefix",
    "home_photo", "home_photo_hint", "permission_title", "open_settings", "camera_permission_needed",
    "queue_title", "queue_waiting", "queue_sending", "queue_cancel", "queue_answered",
    "queue_open", "hold_to_talk", "recording", "transcribing",
    "lock_title", "unlock", "app_lock", "confirm_action", "about",
    "widget_name", "widget_description",
    "ai_model", "status_ready", "status_not_ready", "backup", "backup_off", "backup_on", "backup_last", "backup_next",
    "backup_error", "protection", "protection_on", "protection_off", "level_ask", "level_work", "level_manage", "actions",
    "action_backup", "action_offline", "action_offline_go", "action_backup_done", "action_backup_failed", "paired_pcs",
    "recent_documents", "tag_scam", "tag_scam_hint", "tag_check", "tag_check_hint",
    "kind_debt_collection", "kind_reminder", "kind_fine", "kind_tax_notice", "kind_payslip", "kind_termination",
    "kind_statement", "kind_invoice", "kind_job_offer", "kind_contract", "kind_invitation", "kind_medical",
    "kind_price_change", "kind_rent_increase", "kind_payment_notice", "kind_notice", "kind_insurance", "kind_prize",
    "kind_message",
    "reminders", "reminder_public_title", "reminder_public_text",
    "asks_in", "calendar", "calendar_auto", "calendar_gregory", "calendar_hint", "calendar_islamic",
    "calendar_persian", "chats_earlier", "chats_pinned", "chats_today", "chats_yesterday", "connection_busy",
    "pc_engine_down", "dictation_unavailable", "error_no_answer", "home_title", "language", "menu", "new_chat_hint", "recent_chats",
    "search_chats", "try_again", "upload_no_space",
    "nav_privacy", "privacy_intro", "mode_offline", "mode_now",
    "nav_guide", "help_hello", "intro1_title", "intro2_title", "intro2_body", "intro3_title", "intro_next", "intro_start",
    "nav_documents", "documents_none", "documents_unread",
    "photo_check", "src_summary", "chats_unread", "privacy_open_hint",
    "intro_skip", "help_connect_title", "help_ask_title", "help_add_title", "help_dictate_title", "help_dictate",
    "help_deadlines_title", "help_privacy_title", "help_trouble_title",
]

# Texts that say "phone" on Android have a key of their own here (..._ios, "device"; iPhone and iPad) and are not imported.

# texts with a number (Android <plurals>): the catalog's plural variations
PLURALS = ["deadline_in_days", "widget_locked"]

# Info.plist texts (InfoPlist.xcstrings): iOS key -> Android name
INFOPLIST_KEYS = {
    "NSCameraUsageDescription": "camera_permission_needed",
}


def ios_text(android: str) -> str:
    s = android
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    s = s.replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"').replace("\\@", "@").replace("\\?", "?")
    s = re.sub(r"%(\d+)\$s", r"%\1$@", s)
    s = re.sub(r"%(\d+)\$d", r"%\1$lld", s)
    return s.replace("%s", "%@")


RTL = {"ar", "fa"}
RLM = "\u200f"


def rtl_start(text: str) -> str:
    """A right-to-left text that starts with a Latin word ("StarkLLM ...") would be laid out left to right, because
    iOS takes a paragraph's direction from its first letter. A right-to-left mark in front fixes the direction."""
    # a name and its number stay together, left to right (iOS isolates the inserted number on its own)
    text = re.sub(r"(StarkLLM %1\$@)", "\u2066\\1\u2069", text)
    # menu paths: Android draws the arrow "←" itself, the iPhone's own texts use ">", which iOS mirrors
    text = text.replace(" ← ", " > ")
    return text if text.startswith(RLM) else RLM + text.replace("\n", "\n" + RLM)


def read(folder: str) -> dict:
    path = RES / folder / "strings.xml"
    if not path.exists():
        # a renamed folder must not pass for "nothing is translated": that would put English over the whole language
        sys.exit(f"{path.relative_to(ROOT)} is missing: correct LANGUAGES, nothing was written")
    out = {}
    for el in ET.parse(path).getroot().iter("string"):
        out[el.get("name")] = ios_text("".join(el.itertext()))
    return out


def keep_others(entry: dict, localizations: dict) -> dict:
    """The imported languages, and the catalog's languages that Android does not have (Portuguese, Russian, Hindi and
    Indonesian, translated on iOS only for now), so a run does not delete them."""
    others = {lang: value for lang, value in entry.get("localizations", {}).items() if lang not in LANGUAGES}
    return {**localizations, **others}


def import_into(path: Path, keys: dict, texts: dict, missing: list) -> None:
    catalog = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "sourceLanguage": "en", "strings": {}, "version": "1.0"}
    for key, android in keys.items():
        if android not in texts["en"]:
            missing.append(f"en:{android}")
            continue
        localizations = {}
        for lang in LANGUAGES:
            value = texts[lang].get(android)
            if value is None:
                # listed, not translated yet: iOS shows the English text until a translation arrives
                missing.append(f"{lang}:{android}")
                value, state = texts["en"][android], "new"
            else:
                state = "translated"
                if lang in RTL:
                    value = rtl_start(value)
            localizations[lang] = {"stringUnit": {"state": state, "value": value}}
        entry = catalog["strings"].get(key, {})
        entry["extractionState"] = "manual"
        entry["localizations"] = keep_others(entry, localizations)
        catalog["strings"][key] = entry
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_plurals(folder: str) -> dict:
    path = RES / folder / "strings.xml"
    if not path.exists():
        return {}
    return {el.get("name"): {i.get("quantity"): ios_text("".join(i.itertext())).replace("%d", "%lld") for i in el}
            for el in ET.parse(path).getroot().iter("plurals")}


def import_plurals(missing: list) -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    for key in PLURALS:
        localizations = {}
        for lang, folder in LANGUAGES.items():
            forms = read_plurals(folder).get(key)
            if not forms:
                missing.append(f"{lang}:{key}")
                continue
            localizations[lang] = {"variations": {"plural": {
                quantity: {"stringUnit": {"state": "translated", "value": rtl_start(text) if lang in RTL else text}}
                for quantity, text in forms.items()}}}
        catalog["strings"][key] = {"extractionState": "manual",
                                   "localizations": keep_others(catalog["strings"].get(key, {}), localizations)}
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    texts = {lang: read(folder) for lang, folder in LANGUAGES.items()}
    missing: list = []
    import_into(CATALOG, {k: k for k in KEYS}, texts, missing)
    import_plurals(missing)
    import_into(INFOPLIST_CATALOG, INFOPLIST_KEYS, texts, missing)
    if missing:
        print("not translated yet:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
