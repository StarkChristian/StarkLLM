# Warm colours for the phone and tablet app

Owner request, 14 December 2026: light mode uses the Paper colour (warm off-white) by default; dark mode is a warm dark
brown instead of black. Samples only: `shared/f-colors.css` is used by `f-drawer.html` and `f-tabs.html`; the dark brown
is chosen with `?pal=d1|d2|d3` (D1 when none is given). Screenshots: `tools/colors.sh`.

**Decision, 14 December 2026:** the owner chose **D1, almost neutral** (background `#1c1814`, cards `#26211b`) as
the dark colours. D2 and D3 stay in the samples for comparison only.

## The colours

| | Light (Paper) | D1 almost neutral (chosen) | D2 warm brown | D3 clearly brown |
|---|---|---|---|---|
| Background | `#f4efe4` | `#1c1814` | `#211a14` | `#261c12` |
| Cards | `#fffdf8` | `#26211b` | `#2c231b` | `#33261a` |
| Fields, source chips | `#f6f1e6` | `#2a241e` | `#30271f` | `#372a1e` |
| Side menu | `#fffdf8` | `#221d18` | `#271f18` | `#2d2117` |
| Text | `#22201b` | `#f3ede4` | `#f5ece0` | `#f7ecdc` |
| Second text | `#4a4538` | `#d8cfc2` | `#dbcfbf` | `#ded0bc` |
| Quiet labels | `#6f6858` | `#ab9f8f` | `#b0a08b` | `#b6a389` |
| Accent (Photograph button) | `#7a10e0` | `#7c12e6` | `#7c12e6` | `#7c12e6` |
| Link / accent text | `#6a0dc4` | `#c9a8ff` | `#cdaeff` | `#d2b4ff` |
| New chat button | `#7a10e0` | `#cdb0ff` | `#d0b4ff` | `#d4b8ff` |
| New chat button text | `#ffffff` | `#1c1226` | `#1c1226` | `#1c1226` |
| Scam box | `#fff1f0` | `#3a1b17` | `#3e1c16` | `#431d14` |
| Scam text | `#7a1212` | `#ffd6d0` | `#ffd6d0` | `#ffd8cf` |
| Scam icon and border | `#c81e1e` | `#ff8a7a` | `#ff8a7a` | `#ff8f7a` |
| Amber (deadline soon) | `#8a5205` | `#f5bd4f` | `#f7c25a` | `#f9c662` |
| Question bubble | `#ebe1f6` | `#33284a` | `#382a48` | `#3d2c45` |

The accent stays F's violet. In dark mode the New chat button is light violet with dark text: the darker violet
stood out too little from the brown background (2.5:1).

## Measured contrast (WCAG 2.1)

Text needs 4.5:1 (AA, body text); icons, borders and buttons against the background need 3:1. Every value passes.

| Pair | Light (Paper) | D1 almost neutral (chosen) | D2 warm brown | D3 clearly brown |
|---|---|---|---|---|
| Body text on background | 14.19 | 15.16 | 14.69 | 14.31 |
| Body text on card | 16.01 | 13.71 | 13.17 | 12.55 |
| Second text on card | 9.39 | 10.35 | 10.04 | 9.67 |
| Quiet labels on card | 5.44 | 6.15 | 6.05 | 5.99 |
| Quiet labels on background | 4.82 | 6.80 | 6.75 | 6.83 |
| Link / accent text on background | 7.42 | 8.85 | 9.07 | 9.32 |
| Link / accent text on card | 8.37 | 8.00 | 8.14 | 8.17 |
| New chat button text | 7.05 | 9.67 | 10.01 | 10.40 |
| Photograph button text | 7.05 | 6.80 | 6.80 | 6.80 |
| Scam warning and tag text | 9.93 | 11.70 | 11.42 | 11.21 |
| Amber deadline date on card | 6.28 | 9.33 | 9.40 | 9.27 |
| Source chip text | 8.48 | 9.95 | 9.54 | 9.16 |
| Question bubble text | 12.89 | 11.69 | 11.27 | 10.94 |
| Drawer text | 16.01 | 14.36 | 13.86 | 13.41 |
| Scam icon and border on warning box (3:1) | 5.22 | 6.80 | 6.63 | 6.64 |
| New chat button against background (3:1) | 6.15 | 9.45 | 9.53 | 9.62 |
| Connection dot on card (3:1) | 4.93 | 7.00 | 6.76 | 6.43 |

Measured with the WCAG relative-luminance formula on the solid colours above (`tools/contrast.py`).

## What this means for the layout choice

Up to now Paper (B) was both a layout and a colour set. With the Paper colours as the default light colours:

- **Colours and layout become two separate settings.** Colours: light (Paper), dark (the chosen brown), or as the system.
  Layout: Standard, Paper, Focus.
- **Standard (F)** keeps its layout and violet accent on the warm colours: this is the default.
- **Focus (C)** also uses the warm colours; it stays the quiet layout (plain answers, icon switches, box in the middle).
- **Paper (B)** keeps what is its own: answers on a sheet with a gold edge, footnote sources, the drawer tabs and the
  gold accent. Its light background is now the same as everyone's, so it differs by layout, not by background.
- In the app, the default light and dark themes in `ui/Themes.kt` (Android) and `AppTheme.swift` (iOS) take these values;
  the picture themes stay as choices. This belongs to PR A6 / I4 of [IMPLEMENTATION.md](IMPLEMENTATION.md).
