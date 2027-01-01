"""Public text of the project (code, comments, documentation, pull requests) is written in English, German, Spanish,
French, Italian and Turkish (docs/RULES.md, R2). Arabic and Persian are interface languages (option 14): their
translations may hold Arabic script, nothing else may. This fails when another tracked text file contains Arabic-script
characters, so the rule is checked by CI instead of by memory.

    python3 scripts/check-languages.py      (from the repository root; exit 1 and the places when something is found)
"""
import re
import subprocess
import sys

ARABIC_SCRIPT = re.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFC]")  # not U+FEFF: the byte-order mark is no Arabic letter


# The translations of the interface into Arabic and Persian, and the tests and per-language tables that check them.
TRANSLATIONS = re.compile(
    r"^(frontend/src/i18n/(ar|fa)\.json"
    r"|frontend/help/(ar|fa)/[\w-]+\.md"  # the in-app help in Arabic and Persian (scripts/check-help.py)
    r"|desktop/locales/(ar|fa)\.json"
    # what a Mac shows instead of texts about Windows: every language in one file
    r"|frontend/src/i18n/mac/texts\.json|frontend/help/mac\.json|desktop/locales-mac\.json"
    r"|desktop/unlock\.html"
    r"|docs/design/ai-notices-wording\.json"  # the AI notices in every UI language (docs/design/ai-notices.md)
    r"|desktop/webtask-risky/(ar|fa)\.json"  # words on a button that mean "the user decides" (webtask-core.js)
    r"|desktop/schedule-words/(ar|fa)\.json"  # currency names and status words of scheduled answers (schedule-values.js)
    r"|desktop/test/fixtures/schedule-values\.json"  # Persian and Arabic answers the tests of schedule-values.js read
    r"|desktop/tools/webtask-site/nordlicht/texts-fa\.js"  # the Persian texts of the test shop of the web-task kit
    r"|desktop/connections/catalog\.json"  # the connections catalog: its texts in every UI language
    r"|mobile/android/app/src/main/res/values-(ar|fa)(-sw600dp)?/strings(_[a-z0-9_]+)?\.xml"  # also the tablet wording (\"device\" for \"phone\") and one file a feature
    r"|mobile/android/app/src/test/java/com/starkllm/app/screens/SiteDemo\.kt"  # made-up letters of the website and store phone pictures
    r"|mobile/ios/StarkLLM/Resources/(Localizable|InfoPlist)\.xcstrings"  # the iOS string catalogs: every language in one file
    r"|mobile/android/play/(ar|fa)/[\w-]+\.txt"  # the Google Play listing texts in Arabic and Persian
    r"|mobile/ios/store/ar-SA/\w+\.txt|mobile/ios/store-extra/fa/\w+\.txt"  # the App Store listing (and Persian, for the website)
    r"|backend/app/services/deadlines_service\.py"
    r"|backend/app/services/action_cards/(cards/)?[\w.-]+\.json"  # the action cards and their words in every UI language
    # the words of Arabic and Persian letters the rules read (locale_rules.py loads them), and the text of the
    # Arabic and Persian letters of the scenario kit the tests read them from (tests/test_intl4_letters.py)
    r"|backend/app/services/locale_data/(ar|fa)\.json"
    r"|backend/tests/fixtures/letter_lines/requests\.json"  # requests for a letter and their look-alikes
    r"|backend/app/services/letter_lines\.json"  # the lines for a letter in every language of the app (letter_lines.py)
    r"|backend/app/services/about_data/(ar|fa)\.json"  # what the app says about itself (about_facts.py)
    r"|backend/tests/fixtures/knows_itself/(ar|fa)\.json"  # questions about the app and their look-alikes
    r"|backend/app/services/persian_words\.json"  # the words for numbers, dates and signs when Persian is read aloud
    r"|backend/tests/fixtures/spoken_fa/answers\.json"  # Persian answers and how they are read aloud (test_persian_voice.py)
    r"|backend/tests/fixtures/intl4/((ar|fa)-[\w-]+\.txt|expected\.json)"
    # the genuine energy bill and the fake reminder of the everyday kit, and its questions (tests/test_fake_reminder_586.py)
    r"|backend/tests/fixtures/fake_reminder/((ar|fa)-[\w-]+\.txt|questions\.json)"
    # the telecom terms and the phishing mail of the everyday kit (tests/test_telecom_terms_587.py)
    r"|backend/tests/fixtures/telecom_terms/((ar|fa)-[\w-]+\.txt|sentences\.json)"
    # the scam test bank: invented Arabic and Persian scams and look-alikes (scripts/measure-scam-bank.py)
    r"|backend/tests/fixtures/scam_bank/(ar|fa|ar_tune|holdout\d?(_ar)?)\.json"
    r"|backend/tests/test_deadlines\.py"
    r"|backend/tests/test_intent_in_my\.py"  # letters and document questions in every app language
    r"|backend/tests/fixtures/context_fa/[\w-]+\.json"  # Persian questions and passages of the context tests (#559-#563)
    r"|backend/tests/fixtures/objection_deadline/((ar|fa)-[\w-]+\.txt|questions\.json)"  # the kit's tax notices (#589)
    r"|backend/tests/fixtures/return_window/((ar|fa)-[\w-]+\.txt|questions\.json)"  # the kit's receipts (#590)
    r"|backend/tests/fixtures/injected_names/kit\.json"  # the kit's file names that speak to an AI (#599)
    r"|backend/tests/fixtures/net_pay/((ar|fa)-[\w-]+\.txt|questions\.json)"  # the kit's payslips (#571)
    r"|frontend/tests/fixtures/help-questions\.json"  # questions for Lucy in every UI language (tests/helpLucy.test.mjs)
    # the Persian page, tasks and answer patterns of an evaluation
    r"|eval/plan-choice/lang/fa\.json"
    # the Persian and Arabic questions of the evaluation kit and the words its scoring reads in answers
    r"|eval/kit/(score\.py|questions/unanswerable\.json)"
    r"|frontend/tests/locales\.test\.mjs"
    r"|eval/memory/cases/(ar|fa)\.json"  # the memory cases in each app language (eval/memory/bank.py)
    r"|eval/long-chat/(?:scenarios|added)/(ar|fa)\.txt"  # the long chats in each app language (eval/long-chat/bank.py)
    r"|backend/tools/voice_samples/((ar|fa)\.txt|fa_nine\.json)"  # the paragraph each voice reads (backend/tools/measure_voices.py)
    r"|eval/retrieval/packs/[a-z]{2}/[\w.-]+"  # the model-compare pack in each app language (eval/retrieval/same_lang.py)
    r"|eval/model-languages/score_cases\.json"  # answers in each app language and the points they must get
    r"|eval/model-languages/texts/(ar|fa)\.json"  # invented prompts and letters (eval/model-languages/run.py)
    # the own-model pilot: the words of invented Persian and Arabic letters, and the letters made from them (generate.py there)
    r"|research/own-model/(words|writing)/(ar|fa)\.json|research/own-model/data/(train|eval)\.jsonl|research/own-model/(letter_tasks\.json|topics_v3\.json|tests/test_eval\.py)"
    r"|eval/model-languages/letters-documents/(?:kit|prompts)\.json"  # letters next to invented documents (make_prompts.py there)
    r"|frontend/tests/sourceLine\.test\.mjs)$"  # Persian and Arabic digits in the lines a source is opened at
)

# The Persian word for "computer" is written in its plain form everywhere (owner's decision): never with the ezafe
# mark (U+0654) or the written -ye suffix (ZWNJ + U+06CC, or U+06C0) after it. Only Persian files can hold it.
COMPUTER_FA = "\u0631\u0627\u06cc\u0627\u0646"
COMPUTER_FA_WRONG = re.compile(COMPUTER_FA + "(\u0647\u0654|\u0647\u200c\u06cc|\u06c0)")


def main() -> int:
    files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout.decode().split("\0")
    found = []
    for path in filter(None, files):
        translation = bool(TRANSLATIONS.match(path))
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if b"\0" in data[:8000]:
            continue  # binary
        text = data.decode("utf-8", errors="ignore")
        for number, line in enumerate(text.splitlines(), 1):
            if translation:
                if COMPUTER_FA_WRONG.search(line):
                    found.append(f"{path}:{number}: the Persian word for computer must be written in its plain form")
            elif ARABIC_SCRIPT.search(line):
                found.append(f"{path}:{number}: {line.strip()[:80]}")
    for place in found:
        print(place)
    print(f"{len(found)} problem(s) found" if found else "no Persian or Arabic script found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
