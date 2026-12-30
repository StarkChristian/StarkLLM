"""Every language of the app has every text English has (AGENTS.md, rule 1), in each place texts are kept.

English is the key in the JSON files (frontend/src/i18n, desktop/locales), so there is no English file: the texts
English has there are all keys any language has. A text that only one language lacks is shown in English to its users
(a mail-import text was missing in Portuguese this way). This fails when
- a file of frontend/src/i18n/<code>.json or desktop/locales/<code>.json lacks a key another of them has;
- a feature part, <folder>/parts/<feature>/<code>.json, lacks a key another language of that part has, a language of the
  folder has no file in the part, or a part has a language the folder has not;
- a key is in a part and also in the shared files or in another part (two translations of one text);
- a key appears twice inside one JSON file of frontend/src/i18n or desktop/locales (a JSON reader keeps the last one
  without a word, so the other translation is lost silently), also in the parts and the Mac files;
- an entry of frontend/src/i18n/mac/texts.json or desktop/locales-mac.json lacks one of the UI languages;
- an Android values-<code>[-sw600dp]/strings.xml lacks a text of values[-sw600dp]/strings.xml (not app_name and not
  translatable="false");
- a help article of frontend/help/en has no file in a language, or another number of lines (help/mac.json replaces
  lines by their number, so the languages go line for line with English).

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


def part_gaps(folder):
    """[(file, what)] for the feature parts of a folder (<folder>/parts/<feature>/<code>.json; frontend/src/i18n/parts.js,
    desktop/i18n.js): each part has every language of the folder with the same keys, and no key is kept twice."""
    parts_dir = folder / "parts"
    if not parts_dir.is_dir():
        return []
    shared = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}
    shared_keys = set().union(*(set(d) for d in shared.values())) if shared else set()
    gaps, owner = [], {}
    for part in sorted(p for p in parts_dir.iterdir() if p.is_dir()):
        rel = part.relative_to(ROOT).as_posix()
        files = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(part.glob("*.json"))}
        keys = set().union(*(set(d) for d in files.values())) if files else set()
        for code in sorted(set(shared) | set(files)):
            if code not in shared:
                gaps.append((f"{rel}/{code}.json", f"language without {folder.relative_to(ROOT).as_posix()}/{code}.json"))
                continue
            gaps += [(f"{rel}/{code}.json", f"lacks {key}") for key in sorted(keys - set(files.get(code, {})))]
        for key in sorted(keys):
            if key in shared_keys:
                gaps.append((rel, f"also in the shared files: {key}"))
            elif key in owner:
                gaps.append((rel, f"also in {owner[key]}: {key}"))
            else:
                owner[key] = rel
    return gaps


def duplicate_keys(path):
    """The keys that appear more than once in one object of the JSON file, at any depth, in file order."""
    found = []

    def pairs(items):
        seen = set()
        for key, _value in items:
            if key in seen:
                found.append(key)
            seen.add(key)
        return dict(items)

    json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    return found


def duplicate_gaps(folders):
    """[(file, what)] for each key written twice in one JSON file of the folders, their parts and subfolders."""
    gaps = []
    for folder in folders:
        for path in sorted(folder.rglob("*.json")) if folder.is_dir() else ([folder] if folder.is_file() else []):
            rel = path.relative_to(ROOT).as_posix()
            gaps += [(rel, f"has twice {key}") for key in duplicate_keys(path)]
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
    desktop = ROOT / "desktop" / "locales"
    return (json_gaps(i18n) + json_gaps(desktop) + part_gaps(i18n) + part_gaps(desktop)
            + per_text_gaps(i18n / "mac" / "texts.json", languages)
            + per_text_gaps(ROOT / "desktop" / "locales-mac.json", languages)
            + android_gaps(ANDROID_RES) + help_gaps(ROOT / "frontend" / "help")
            + duplicate_gaps([i18n, desktop, ROOT / "desktop" / "locales-mac.json"]))


def main():
    gaps = all_gaps()
    for where, what in gaps:
        print(f"{where}: {what}")
    print(f"{len(gaps)} translation problems (a text missing in a language, or written twice)" if gaps else "every language has every text")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
