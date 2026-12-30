"""Every language of the app has every text English has (AGENTS.md, rule 1), in each place texts are kept.

English is the key in the JSON files (frontend/src/i18n, desktop/locales), so there is no English file: the texts
English has there are all keys any language has. A text that only one language lacks is shown in English to its users
(a mail-import text was missing in Portuguese this way). This fails when
- a file of frontend/src/i18n/<code>.json or desktop/locales/<code>.json lacks a key another of them has;
- an entry of frontend/src/i18n/mac/texts.json or desktop/locales-mac.json lacks one of the UI languages;
- an Android values-<code>[-sw600dp]/strings.xml lacks a text of values[-sw600dp]/strings.xml (not app_name and not
  translatable="false");
- a help article of frontend/help/en has no file in a language, or another number of lines (help/mac.json replaces
  lines by their number, so the languages go line for line with English).
- a text of frontend/src/i18n or desktop/locales stayed English in a language with its own script (Arabic, Persian,
  Chinese, Japanese, Hindi, Russian, Ukrainian): the translation is the English key itself and the key is not a name,
  a shortcut or a file type of KEEP_ENGLISH.
- a translation uses another word for the user's computer than the approved one (AGENTS.md; docs/adding-a-language.md):
  WRONG_COMPUTER_WORD.

    python3 scripts/check-locale-keys.py      (from the repository root; exit 1 and the places when something is found)
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ANDROID_RES = ROOT / "mobile" / "android" / "app" / "src" / "main" / "res"
ANDROID_TEXT = re.compile(r'<(string|plurals|string-array) name="([^"]+)"([^>]*)>')
NOT_TRANSLATED = {"app_name"}


def json_gaps(folder):
    """[(file, key)] for each key a language file lacks that another language file of the folder has."""
    files = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}
    english = set().union(*(set(d) for d in files.values())) if files else set()
    return [(f"{folder.relative_to(ROOT).as_posix()}/{code}.json", f"lacks {key}")
            for code, texts in files.items() for key in sorted(english - set(texts))]


OWN_SCRIPT = {"ar", "fa", "zh", "ja", "hi", "ru", "uk"}
# texts that stay as they are in every language: names, addresses, shortcuts, file types, units
KEEP_ENGLISH = {
    "+ Web URL", "3D", "52070 Aachen", "Apache License 2.0", "BIC / SWIFT", "BSB", "Christian Stark", "Ctrl+F",
    "Ctrl+Shift+Space", "Cursor: ~/.cursor/mcp.json", "Esc", "GitHub", "Mac", "Maxstr. 14", "OK", "PDF", "PDF (.pdf)",
    "StarkLLM Studio", "Telegram", "VS Code: .vscode/mcp.json", "Web", "Windows", "Word", "YouTube",
    "info@starkllm.com", "{count} tok", "{label}: {reason}", "{speed} tok/s", "\U0001f4c4 Markdown (.md)",
    "\U0001f4d5 PDF (.pdf)",
}


def english_left_gaps(folder):
    """[(file, what)] for each text a language with its own script kept in English (the key as its translation)."""
    gaps = []
    for path in sorted(folder.glob("*.json")):
        if path.stem not in OWN_SCRIPT:
            continue
        rel = path.relative_to(ROOT).as_posix()
        texts = json.loads(path.read_text(encoding="utf-8"))
        gaps += [(rel, f"still English: {key}") for key, value in texts.items() if value == key and key not in KEEP_ENGLISH]
    return gaps


# the approved word for "computer" in ar, zh and ja (kambiyutar, diannao, pasokon) is the only one; "computer voice" and
# "computer program" may keep コンピューター in Japanese, and so may "it is a computer" (コンピューターだ)
WRONG_COMPUTER_WORD = {
    "ar": re.compile("\u062d\u0627\u0633\u0648\u0628"),
    "zh": re.compile("\u8ba1\u7b97\u673a"),
    "ja": re.compile("\u30b3\u30f3\u30d4\u30e5\u30fc\u30bf(?!\u30fc?(?:\u97f3\u58f0|\u30d7\u30ed\u30b0\u30e9\u30e0|\u306e\u97f3\u58f0|\u3060))"),
}


def computer_word_gaps(folder):
    """[(file, what)] for each text that names the computer with another word than the approved one."""
    gaps = []
    for path in sorted(folder.glob("*.json")):
        wrong = WRONG_COMPUTER_WORD.get(path.stem)
        if not wrong:
            continue
        rel = path.relative_to(ROOT).as_posix()
        gaps += [(rel, f"other word for computer: {key}")
                 for key, value in json.loads(path.read_text(encoding="utf-8")).items() if wrong.search(value)]
    return gaps


def help_computer_word_gaps(help_root):
    """[(file, what)] for each help line that names the computer with another word than the approved one."""
    gaps = []
    for lang, wrong in WRONG_COMPUTER_WORD.items():
        for path in sorted((help_root / lang).glob("*.md")):
            rel = path.relative_to(ROOT).as_posix()
            gaps += [(rel, f"other word for computer in line {n}")
                     for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if wrong.search(line)]
    return gaps


def per_text_gaps(path, languages):
    """[(file, key)] for each entry of a {key: {language: text}} file without one of the languages."""
    if not path.is_file():
        return []
    rel = path.relative_to(ROOT).as_posix()
    return [(rel, f"lacks {key} [{code}]") for key, texts in json.loads(path.read_text(encoding="utf-8")).items()
            for code in sorted(set(languages) - set(texts))]


def android_names(path):
    names = set()
    for _kind, name, attrs in ANDROID_TEXT.findall(path.read_text(encoding="utf-8")):
        if 'translatable="false"' not in attrs and name not in NOT_TRANSLATED:
            names.add(name)
    return names


def android_gaps(res):
    """[(file, name)] for each text of English a language folder lacks, for the phone and the tablet (-sw600dp)."""
    gaps = []
    for size in ("", "-sw600dp"):
        english = res / f"values{size}" / "strings.xml"
        if not english.is_file():
            continue
        wanted = android_names(english)
        # A region folder (values-pt-rPT) holds only what differs and falls back to its language folder.
        pattern = re.compile(rf"^values-([a-z]{{2,3}}){re.escape(size)}$")
        for folder in sorted(res.iterdir()):
            m = pattern.match(folder.name)
            if not m or not (folder / "strings.xml").is_file() or (not size and folder.name.endswith("-sw600dp")):
                continue
            rel = (folder / "strings.xml").relative_to(ROOT).as_posix()
            gaps += [(rel, f"lacks {name}") for name in sorted(wanted - android_names(folder / "strings.xml"))]
    return gaps


def help_gaps(help_root):
    """[(file, what)] for a help article of English that a language lacks or that has another number of lines."""
    english = help_root / "en"
    if not english.is_dir():
        return []
    gaps = []
    for lang in sorted(p for p in help_root.iterdir() if p.is_dir() and p.name != "en"):
        for article in sorted(english.glob("*.md")):
            own = lang / article.name
            rel = own.relative_to(ROOT).as_posix()
            if not own.is_file():
                gaps.append((rel, "missing (English has it)"))
                continue
            lines, en_lines = len(own.read_text(encoding="utf-8").splitlines()), len(article.read_text(encoding="utf-8").splitlines())
            if lines != en_lines:
                gaps.append((rel, f"{lines} lines, English has {en_lines}"))
    return gaps


def all_gaps():
    i18n = ROOT / "frontend" / "src" / "i18n"
    languages = ["en"] + [p.stem for p in i18n.glob("*.json")]
    return (json_gaps(i18n) + json_gaps(ROOT / "desktop" / "locales")
            + english_left_gaps(i18n) + english_left_gaps(ROOT / "desktop" / "locales")
            + computer_word_gaps(i18n) + computer_word_gaps(ROOT / "desktop" / "locales")
            + help_computer_word_gaps(ROOT / "frontend" / "help")
            + per_text_gaps(i18n / "mac" / "texts.json", languages)
            + per_text_gaps(ROOT / "desktop" / "locales-mac.json", languages)
            + android_gaps(ANDROID_RES) + help_gaps(ROOT / "frontend" / "help"))


def main():
    gaps = all_gaps()
    for where, what in gaps:
        print(f"{where}: {what}")
    print(f"{len(gaps)} texts missing in a language" if gaps else "every language has every text")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
