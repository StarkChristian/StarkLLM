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
    r"|desktop/locales/(ar|fa)\.json"
    r"|desktop/unlock\.html"
    r"|desktop/webtask-risky/(ar|fa)\.json"  # words on a button that mean "the user decides" (webtask-core.js)
    r"|desktop/tools/webtask-site/nordlicht/texts-fa\.js"  # the Persian texts of the test shop of the web-task kit
    r"|desktop/connections/catalog\.json"  # the connections catalog: its texts in every UI language
    r"|mobile/android/app/src/main/res/values-(ar|fa)/strings\.xml"
    r"|mobile/ios/StarkLLM/Resources/(Localizable|InfoPlist)\.xcstrings"  # the iOS string catalogs: every language in one file
    r"|backend/app/services/deadlines_service\.py"
    # the words of Arabic and Persian letters the rules read (locale_rules.py loads them), and the text of the
    # Arabic and Persian letters of the scenario kit the tests read them from (tests/test_intl4_letters.py)
    r"|backend/app/services/locale_data/(ar|fa)\.json"
    r"|backend/tests/fixtures/intl4/((ar|fa)-[\w-]+\.txt|expected\.json)"
    r"|backend/tests/test_deadlines\.py"
    # the document bank: the names of the kinds of documents in every interface language and the words its fixed
    # rules look for in Persian documents (country packs), and the test that reads such documents
    r"|backend/app/services/docbank_packs/\w+\.json"
    r"|backend/tests/test_document_bank\.py"
    r"|frontend/tests/locales\.test\.mjs"
    r"|frontend/tests/sourceLine\.test\.mjs)$"  # Persian and Arabic digits in the lines a source is opened at
)


def main() -> int:
    files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout.decode().split("\0")
    found = []
    for path in filter(None, files):
        if TRANSLATIONS.match(path):
            continue
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if b"\0" in data[:8000]:
            continue  # binary
        text = data.decode("utf-8", errors="ignore")
        for number, line in enumerate(text.splitlines(), 1):
            if ARABIC_SCRIPT.search(line):
                found.append(f"{path}:{number}: {line.strip()[:80]}")
    for place in found:
        print(place)
    print(f"{len(found)} line(s) with Persian or Arabic script" if found else "no Persian or Arabic script found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
