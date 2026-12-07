// Colour study (branch study/themes-2026-12): the rules every candidate theme keeps (src/utils/themesStudy.js).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { STUDY_THEMES } from '../src/utils/themesStudy.js';
import { MARK_FILES, css } from '../scripts/study-themes.mjs';
import { DARK_EDGE, LIGHT_EDGE } from '../scripts/logo-variants.mjs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const parse = (c) => {
  if (/^#[0-9a-f]{6}$/i.test(c)) return [...hexRgb(c), 1];
  const [r, g, b, a = 1] = c.match(/rgba?\(([^)]+)\)/)[1].split(',').map(Number);
  return [r, g, b, a];
};
const over = (top, ground) => [0, 1, 2].map((i) => top[i] * top[3] + ground[i] * (1 - top[3]));
const lum = ([r, g, b]) => 0.2126 * lin(r / 255) + 0.7152 * lin(g / 255) + 0.0722 * lin(b / 255);
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
function lch([r, g, b]) {
  const [R, G, B] = [r, g, b].map((v) => lin(v / 255));
  const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s; const bb = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return { L: 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, C: Math.hypot(a, bb), h: ((Math.atan2(bb, a) * 180) / Math.PI + 360) % 360 };
}
const hueDiff = (x, y) => { const d = Math.abs(x - y) % 360; return d > 180 ? 360 - d : d; };
const markColours = (f) => [...new Set([...read(`../public${f}`).matchAll(/#[0-9a-f]{6}\b/gi)].map((m) => m[0].toLowerCase()))].map(hexRgb);
const EDGE = { violet: DARK_EDGE, 'violet-dark': LIGHT_EDGE };
const face = (f) => { const c = markColours(f).sort((a, b) => lum(a) - lum(b)); return c[Math.floor(c.length * 0.6)]; };

function grounds(th) {
  const v = th.vars; const page = parse(v['bg-primary']);
  return {
    page, card: over(parse(v['bg-card']), page), sidebar: over(parse(v['sidebar-bg']), page),
    tertiary: over(parse(v['bg-tertiary']), page), hero: over(parse(v['hero-glow']), page),
  };
}

test('twelve study themes, each with its own id, a scheme and a mark', () => {
  assert.equal(STUDY_THEMES.length, 12);
  assert.equal(new Set(STUDY_THEMES.map((th) => th.id)).size, 12);
  for (const th of STUDY_THEMES) {
    assert.ok(['dark', 'light'].includes(th.scheme), th.id);
    assert.ok(MARK_FILES[th.mark], th.id);
    assert.ok(th.nameFa && th.nameEn && th.noteFa, th.id);
  }
  assert.ok(STUDY_THEMES.some((th) => th.scheme === 'light') && STUDY_THEMES.some((th) => th.scheme === 'dark'));
});

test('text: body and muted text 4.5:1 on page, cards, sidebar and table heads; accent text and buttons 4.5:1', () => {
  for (const th of STUDY_THEMES) {
    const g = grounds(th); const v = th.vars;
    for (const [where, ground] of Object.entries(g)) {
      if (where === 'hero') continue;
      for (const k of ['text-primary', 'text-secondary', 'text-muted']) {
        assert.ok(contrast(parse(v[k]), ground) >= 4.5, `${th.id} ${k} on ${where}: ${contrast(parse(v[k]), ground).toFixed(2)}`);
      }
    }
    for (const where of ['page', 'card']) {
      assert.ok(contrast(parse(v['accent-bright']), g[where]) >= 4.5, `${th.id} accent text on ${where}`);
      assert.ok(contrast(parse(v['danger-text']), g[where]) >= 4.5, `${th.id} danger text on ${where}`);
      assert.ok(contrast(parse(v.warning), g[where]) >= 3, `${th.id} warning on ${where}`);
      assert.ok(contrast(parse(v['focus-ring']), g[where]) >= 3, `${th.id} focus ring on ${where}`);
    }
    const stops = [...v['grad-accent'].matchAll(/#[0-9a-f]{6}\b/gi)].map((m) => hexRgb(m[0]));
    for (const s of stops) assert.ok(contrast(parse(v['on-accent']), s) >= 4.5, `${th.id} button text`);
  }
});

test('the mark: 3:1 on every ground, never the hue of its ground, its glow or the accent; the glow is weak', () => {
  for (const th of STUDY_THEMES) {
    const g = grounds(th); const [file] = MARK_FILES[th.mark];
    for (const [where, ground] of Object.entries(g)) {
      if (where === 'tertiary') continue;
      const worst = EDGE[th.mark] ? contrast(hexRgb(EDGE[th.mark]), ground) : Math.min(...markColours(file).map((c) => contrast(c, ground)));
      assert.ok(worst >= 3, `${th.id} mark on ${where}: ${worst.toFixed(2)}`);
    }
    const mark = lch(face(file)); const glow = parse(th.vars['hero-glow']);
    assert.ok(glow[3] <= 0.16, `${th.id}: glow too strong`);
    if (mark.C < 0.035) continue;   // a grey mark (silver, white, ink) has no hue to clash with
    const glowL = lch(glow); const acc = lch(parse(th.vars.accent)); const page = lch(g.page);
    if (glow[3] > 0.01 && glowL.C >= 0.035) assert.ok(hueDiff(mark.h, glowL.h) >= 60, `${th.id}: glow hue = mark hue`);
    if (acc.C >= 0.035) assert.ok(hueDiff(mark.h, acc.h) >= 40, `${th.id}: accent hue = mark hue`);
    if (page.C >= 0.012) assert.ok(hueDiff(mark.h, page.h) >= 45, `${th.id}: ground hue = mark hue`);
  }
});

test('src/themes-study.css is what scripts/study-themes.mjs makes', () => {
  assert.equal(read('../src/themes-study.css'), css());
});
