# In-app help

The one source of StarkLLM's help texts: the help centre in the app (offline, with search) reads these files, and the
manual on the website can be generated from the same files.

- `<language>/<article>.md`: one article per file and language (en, zh, es, ar, fr, de, ja, tr, fa, it). English is
  the original; every language has the same articles with the same anchors.
- `features.json`: every feature and every settings page, with the article (and anchor) that explains it, the
  languages, and the order of the articles.

## Format of an article

```
---
title: Chat
summary: One sentence for the search results.
keywords: ask, question, answer
---

Intro paragraph.

## Ask a question {#ask}
```

- Plain CommonMark: paragraphs, `##`/`###` headings, lists, **bold** for the names of buttons and pages (exactly as
  the interface writes them in that language), `code` for keys, one `>` note. No HTML, tables or images.
- `{#id}` after a heading is its anchor, the same in every language: a "?" button opens `chat#ask`, a website page
  can use it as the fragment. Links between articles: `[text](help:chat#ask)`.

## Checks

`python3 scripts/check-help.py` (CI, *Checks* > languages) fails when a feature or settings page has no article or
anchor in one of the languages, when a language's article has other anchors than the English one, or when a "?"
button, a step of the tour or a link points nowhere. Adding a feature: add it to `features.json` and write its
article (or section) in all languages.

## Generating the website manual

Read `features.json` for the order, then for each language each `<article>.md`: the front matter gives the page
title and description, the body is CommonMark; turn `{#id}` into the heading's id and `help:article#anchor` into a
link to that page and fragment (`frontend/src/utils/help.js` has the parser the app uses).
