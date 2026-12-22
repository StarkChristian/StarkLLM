"""The in-app help covers every feature in every UI language (2.8.1, "the user never gets lost").

frontend/help/features.json lists every feature and every settings page with the help article (and the anchor in it)
that explains it; the articles are frontend/help/<language>/<article>.md (frontend/src/utils/help.js). This fails when
- a feature or settings page has no article, or the article lacks the anchor, in one of the UI languages;
- a settings page of Settings.jsx is not in features.json;
- a language has an article more or less than English, an article has other anchors than its English original,
  or its front matter (title, summary, keywords) is incomplete;
- a "?" button, a step of the guided tour, a page of the top bar or a help: link points to an article or anchor that
  does not exist;
- the UI languages (frontend/src/i18n/*.json and English) and the languages of the help are not the same.

    python3 scripts/check-help.py      (from the repository root; exit 1 and the places when something is found)
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HELP = ROOT / "frontend" / "help"
SRC = ROOT / "frontend" / "src"
ANCHOR = re.compile(r"^#{2,4}\s+.*\{#([a-z0-9-]+)\}\s*$", re.M)
LINK = re.compile(r"\]\(help:([\w-]+(?:#[a-z0-9-]+)?)\)")


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    meta = {}
    for line in m.group(1).split("\n"):
        kv = re.match(r"(\w+):\s*(.*)$", line)
        if kv:
            meta[kv.group(1)] = kv.group(2).strip()
    return meta


def main() -> int:
    problems = []
    features = json.loads((HELP / "features.json").read_text(encoding="utf-8"))
    languages = features["languages"]

    ui = {"en"} | {p.stem for p in (SRC / "i18n").glob("*.json")}
    if set(languages) != ui:
        problems.append(f"features.json languages {sorted(languages)} are not the UI languages {sorted(ui)}")

    # the articles and their anchors, per language
    articles = {}
    for lang in languages:
        folder = HELP / lang
        articles[lang] = {}
        for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
            raw = path.read_bytes()
            if b"\r" in raw:
                problems.append(f"{path.relative_to(ROOT)}: CR line ends (LF only)")
            text = raw.decode("utf-8")
            meta = front_matter(text)
            if not meta or not all(meta.get(k) for k in ("title", "summary", "keywords")):
                problems.append(f"{path.relative_to(ROOT)}: front matter needs title, summary and keywords")
            articles[lang][path.stem] = {"anchors": ANCHOR.findall(text), "links": LINK.findall(text)}

    english = articles.get("en", {})
    if not english:
        problems.append("frontend/help/en has no article")
    for article in features["order"]:
        if article not in english:
            problems.append(f"features.json order: no English article {article}")
    for article in english:
        if article not in features["order"]:
            problems.append(f"frontend/help/en/{article}.md is not in the order of features.json")
    for lang in languages:
        for article, info in english.items():
            own = articles[lang].get(article)
            if own is None:
                problems.append(f"[{lang}] no article {article}")
            elif own["anchors"] != info["anchors"]:
                problems.append(f"[{lang}] {article}: anchors {own['anchors']} differ from English {info['anchors']}")
        for article in articles[lang]:
            if article not in english:
                problems.append(f"[{lang}] article {article} has no English original")

    def resolves(topic, lang="en"):
        article, _, anchor = topic.partition("#")
        info = articles.get(lang, {}).get(article)
        return info is not None and (not anchor or anchor in info["anchors"])

    # every feature in every language
    for feature in features["features"]:
        for lang in languages:
            if not resolves(feature["help"], lang):
                problems.append(f"[{lang}] feature {feature['id']}: no help {feature['help']}")

    # every settings page of Settings.jsx is a feature
    settings = (SRC / "components" / "Settings.jsx").read_text(encoding="utf-8")
    pages = re.findall(r"\{\s*id:\s*'([\w-]+)',\s*label:\s*t\(", settings)
    listed = {f["id"] for f in features["features"]}
    for page in pages:
        if f"settings.{page}" not in listed:
            problems.append(f"settings page {page} (Settings.jsx) is not in features.json as settings.{page}")
    if not pages:
        problems.append("no settings pages found in Settings.jsx (has the list changed its form?)")

    # the "?" buttons, the tour steps, the pages of the top bar and the links between articles
    for path in SRC.rglob("*.js*"):
        code = path.read_text(encoding="utf-8")
        topics = re.findall(r"<HelpButton\s[^>]*?topic=\"([^\"]+)\"", code)
        if path.name == "tour.js":
            topics += re.findall(r"help:\s*'([^']+)'", code)
        if path.name == "App.jsx":
            topics += re.findall(r":\s*\['([\w-]+(?:#[a-z0-9-]+)?)',\s*t\(", code)
        for topic in topics:
            if not resolves(topic):
                problems.append(f"{path.relative_to(ROOT)}: help topic {topic} does not exist")
    for lang in languages:
        for article, info in articles[lang].items():
            for topic in info["links"]:
                if not resolves(topic, lang):
                    problems.append(f"frontend/help/{lang}/{article}.md: link help:{topic} goes nowhere")

    for p in problems:
        print(p)
    count = sum(len(a) for a in articles.values())
    print(f"{len(problems)} problem(s)" if problems else
          f"help complete: {len(features['features'])} features, {len(english)} articles in {len(languages)} languages ({count} files)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
