// The colour rules for every theme of the list (2.8, owner's colour review): the older themes of index.css and the
// ones of src/utils/themesExtra.js, measured with the colours the browser really gets (tests/themeColours.mjs).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { THEME_IDS, LIGHT_IDS, schemeOf } from '../src/utils/themeIds.js';
import { EXTRA_THEMES } from '../src/utils/themesExtra.js';
import { css as extraCss } from '../scripts/themes-extra.mjs';
import { themeColours, declared, parse, value, contrast, markContrast, lch, hueDiff, deltaE, simulate } from './themeColours.mjs';

const T = Object.fromEntries(THEME_IDS.map((id) => [id, themeColours(id)]));
const f = (n) => n.toFixed(2);

test('the list: 23 themes, light ones marked light; Liquid Glass and Daylight are not in it', () => {
  assert.equal(THEME_IDS.length, 23);
  assert.equal(new Set(THEME_IDS).size, 23);
  assert.ok(!THEME_IDS.includes('glass') && !THEME_IDS.includes('daylight'));
  for (const id of THEME_IDS) {
    const light = contrast(T[id].page, [255, 255, 255]) < contrast(T[id].page, [0, 0, 0]);
    assert.equal(schemeOf(id), light ? 'light' : 'dark', id);
  }
  assert.deepEqual(LIGHT_IDS.filter((id) => !THEME_IDS.includes(id)), []);
});

test('text: body, secondary and muted text 4.5:1 on the page, cards, sidebar and table heads', () => {
  for (const id of THEME_IDS) {
    const t = T[id];
    for (const [where, ground] of Object.entries({ page: t.page, card: t.card, sidebar: t.sidebar, tertiary: t.tertiary })) {
      for (const [k, c] of t.text) assert.ok(contrast(c, ground) >= 4.5, `${id}: ${k} on ${where} ${f(contrast(c, ground))}`);
    }
  }
});

test('accent text, links, red warnings and the main button text: 4.5:1', () => {
  for (const id of THEME_IDS) {
    const t = T[id];
    for (const [where, ground] of Object.entries({ page: t.page, card: t.card })) {
      assert.ok(contrast(t.accentText, ground) >= 4.5, `${id}: accent text on ${where} ${f(contrast(t.accentText, ground))}`);
      assert.ok(contrast(t.dangerText, ground) >= 4.5, `${id}: red text on ${where} ${f(contrast(t.dangerText, ground))}`);
    }
    assert.ok(contrast(t.dangerText, t.badge) >= 4.5, `${id}: red text on the red badge ${f(contrast(t.dangerText, t.badge))}`);
    assert.ok(contrast(t.onAccent, t.accent) >= 4.5, `${id}: text on the accent ${f(contrast(t.onAccent, t.accent))}`);
    assert.ok(t.buttonStops.length >= 1, `${id}: button gradient`);
    for (const s of t.buttonStops) assert.ok(contrast(t.onAccent, s) >= 4.5, `${id}: button text ${f(contrast(t.onAccent, s))}`);
  }
});

test('the red buttons (delete for good): their text has 4.5:1 on the tint, on cards and in dialogs', () => {
  const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
  const [, tint, text] = /\.btn-danger \{[^}]*background: rgba\(239,68,68,([\d.]+)\);\s*color: var\(--([\w-]+)\)/.exec(css);
  for (const id of THEME_IDS) {
    const t = T[id]; const red = parse(value(declared(id), text));
    for (const [where, ground] of Object.entries({ card: t.card, dialog: t.sidebar })) {
      const under = [239, 68, 68].map((c, i) => c * tint + ground[i] * (1 - tint));
      assert.ok(contrast(red, under) >= 4.5, `${id}: red button on ${where} ${f(contrast(red, under))}`);
    }
  }
});

// what scripts/theme-contrast.mjs found in the drawn app (29 Dec 2026), as rules of the colours themselves
const tone = (id, name, fallback) => { const v = declared(id); return parse(v[name] ? value(v, name) : fallback); };
const over = (top, ground) => [0, 1, 2].map((i) => top[i] * top[3] + ground[i] * (1 - top[3]));

test('the edge of fields (--field-edge): 3:1 on the page, cards, panels and the sidebar (WCAG 1.4.11)', () => {
  for (const id of THEME_IDS) {
    const t = T[id]; const edge = tone(id, 'field-edge', '#000');
    const secondary = over(tone(id, 'bg-secondary', '#000'), t.page);
    for (const [where, ground] of Object.entries({ page: t.page, card: t.card, tertiary: t.tertiary, secondary, sidebar: t.sidebar })) {
      assert.ok(contrast(edge, ground) >= 3, `${id}: field edge on ${where} ${f(contrast(edge, ground))}`);
    }
  }
});

test('the text on a button of the accent keeps 4.5:1 under the mouse (--accent-hover)', () => {
  for (const id of THEME_IDS) {
    const t = T[id]; const hover = over(tone(id, 'accent-hover', '#000'), t.page);
    assert.ok(contrast(t.onAccent, hover) >= 4.5, `${id}: text on the accent under the mouse ${f(contrast(t.onAccent, hover))}`);
  }
});

test('inline code: 4.5:1 on its tint, on the page and on cards', () => {
  for (const id of THEME_IDS) {
    const t = T[id]; const ink = tone(id, 'code-inline-text', '#f0883e'); const tint = tone(id, 'code-inline-bg', 'rgba(255, 255, 255, 0.08)');
    for (const [where, ground] of Object.entries({ page: t.page, card: t.card })) {
      const under = over(tint, ground);
      assert.ok(contrast(ink, under) >= 4.5, `${id}: inline code on ${where} ${f(contrast(ink, under))}`);
    }
  }
});

test('the mark, the focus ring and amber warnings: 3:1', () => {
  for (const id of THEME_IDS) {
    const t = T[id];
    for (const [where, ground] of Object.entries({ page: t.page, card: t.card, hero: t.hero })) {
      assert.ok(markContrast(t.mark, ground) >= 3, `${id}: mark on ${where} ${f(markContrast(t.mark, ground))}`);
    }
    assert.ok(markContrast(t.markSmall, t.sidebar) >= 3, `${id}: small mark on the sidebar ${f(markContrast(t.markSmall, t.sidebar))}`);
    for (const [where, ground] of Object.entries({ page: t.page, card: t.card })) {
      assert.ok(contrast(t.focus, ground) >= 3, `${id}: focus ring on ${where} ${f(contrast(t.focus, ground))}`);
      assert.ok(contrast(t.warning, ground) >= 3, `${id}: amber on ${where} ${f(contrast(t.warning, ground))}`);
    }
  }
});

test('the mark is never the hue of the glow behind it or of its ground; the glow is weak', () => {
  for (const id of THEME_IDS) {
    const t = T[id];
    assert.ok(t.glow[3] <= 0.16, `${id}: glow ${f(t.glow[3])}`);
    const mk = lch(t.mark.face);
    if (mk.C < 0.035) continue;   // a grey mark (silver, white, ink) has no hue to clash with
    const glow = lch(t.glow); const page = lch(t.page);
    if (t.glow[3] > 0.01 && glow.C >= 0.035) assert.ok(hueDiff(mk.h, glow.h) >= 60, `${id}: mark and glow ${Math.round(hueDiff(mk.h, glow.h))} degrees apart`);
    if (page.C >= 0.012) assert.ok(hueDiff(mk.h, page.h) >= 45, `${id}: mark and ground ${Math.round(hueDiff(mk.h, page.h))} degrees apart`);
  }
});

test('red and amber warnings stay apart for red-green colour blindness', () => {
  for (const id of THEME_IDS) {
    const t = T[id];
    for (const kind of ['protan', 'deutan']) {
      const d = deltaE(simulate(t.dangerText, kind), simulate(t.warning, kind));
      assert.ok(d >= 0.08, `${id}: ${kind} ${f(d)}`);
    }
  }
});

test('src/themes-extra.css is what scripts/themes-extra.mjs makes, and main.jsx loads it after a11y.css', () => {
  assert.equal(readFileSync(new URL('../src/themes-extra.css', import.meta.url), 'utf8').replace(/\r\n/g, '\n'), extraCss());
  const main = readFileSync(new URL('../src/main.jsx', import.meta.url), 'utf8');
  assert.ok(main.indexOf("import './a11y.css'") < main.indexOf("import './themes-extra.css'"));
  assert.equal(EXTRA_THEMES.length, 11);
});
