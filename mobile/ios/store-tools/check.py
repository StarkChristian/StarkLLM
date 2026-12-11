"""Check the App Store texts against Apple's limits.

Run:  python3 -I mobile/ios/store-tools/check.py
Looks at every locale folder in mobile/ios/store/ and mobile/ios/store-extra/.
Exit code 0 when everything passes, 1 otherwise.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOTS = [os.path.join(os.path.dirname(HERE), "store"), os.path.join(os.path.dirname(HERE), "store-extra")]

FILES = ("name", "subtitle", "promotional_text", "description", "keywords")
LIMITS = {"name": 30, "subtitle": 30, "promotional_text": 170, "description": 4000, "keywords": 100}

# Persian "computer" must stay plain: no ezafe hamza, no "-ye" with ZWNJ or ye, no heh-with-hamza.
PERSIAN_BAD = ("رایانهٔ", "رایانه‌ی", "رایانه‌ٔ", "رایانۀ", "رایانه ی", "رایانهٔ")

EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def check_locale(folder):
    errors, sizes = [], {}
    texts = {}
    for key in FILES:
        path = os.path.join(folder, key + ".txt")
        if not os.path.isfile(path):
            errors.append(f"{key}.txt missing")
            continue
        text = read(path)
        texts[key] = text
        sizes[key] = len(text)
        if not text:
            errors.append(f"{key} is empty")
        if len(text) > LIMITS[key]:
            errors.append(f"{key} is {len(text)} characters (limit {LIMITS[key]})")
        if key != "description" and "\n" in text:
            errors.append(f"{key} has a line break")
        if EMOJI.search(text):
            errors.append(f"{key} contains an emoji")
        for bad in PERSIAN_BAD:
            if bad in text:
                errors.append(f"{key} contains {bad!r}; write رایانه plain")

    kw = texts.get("keywords", "")
    if kw:
        parts = kw.split(",")
        if any(p != p.strip() for p in parts):
            errors.append("keywords: space next to a comma")
        if any(not p.strip() for p in parts):
            errors.append("keywords: empty entry")
        lower = [p.strip().casefold() for p in parts]
        if len(set(lower)) != len(lower):
            errors.append("keywords: an entry is repeated")
        name_words = {w.casefold() for w in re.split(r"\W+", texts.get("name", "")) if w}
        kw_words = {w.casefold() for p in parts for w in re.split(r"\W+", p) if w}
        repeated = name_words & kw_words
        if repeated:
            errors.append(f"keywords repeat words from the name: {sorted(repeated)}")
    return errors, sizes


def main():
    failed = False
    found = 0
    for root in ROOTS:
        if not os.path.isdir(root):
            continue
        for loc in sorted(os.listdir(root)):
            folder = os.path.join(root, loc)
            if not os.path.isdir(folder) or loc.startswith((".", "_")):
                continue
            found += 1
            errors, s = check_locale(folder)
            where = os.path.relpath(folder, os.path.dirname(HERE))
            summary = " ".join(f"{k[:5]}={s.get(k, '-')}" for k in FILES)
            print(f"{'FAIL' if errors else 'ok  '} {where:22} {summary}")
            for e in errors:
                print(f"       - {e}")
            failed |= bool(errors)
    if not found:
        print("no locale folders found")
        return 1
    print(f"{found} locales checked: {'FAILED' if failed else 'all within limits'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
