import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { mayShine, nextShine } from '../src/utils/brandMark.js';
import { DARK_EDGE } from '../scripts/logo-variants.mjs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const css = read('../src/index.css');
const win = (reduce) => ({ matchMedia: () => ({ matches: reduce }) });

test('the light stays off in a hidden window and with reduced motion', () => {
  assert.equal(mayShine({ hidden: false }, win(false)), true);
  assert.equal(mayShine({ hidden: true }, win(false)), false);
  assert.equal(mayShine({ hidden: false }, win(true)), false);
});

test('the light comes after 9 to 14 seconds', () => {
  assert.equal(nextShine(() => 0), 9000);
  assert.equal(nextShine(() => 1), 14000);
});

test('the light and the star are hidden with reduced motion; the timer stops with the component', () => {
  const mod = read('../src/components/BrandMark.module.css');
  assert.match(mod, /@media \(prefers-reduced-motion: reduce\) \{ \.light, \.star \{ display: none; \} \}/);
  const jsx = read('../src/components/BrandMark.jsx');
  assert.match(jsx, /if \(mayShine\(document, window\)\) setShining\(true\);/);
  assert.match(jsx, /return \(\) => clearTimeout\(timer\);/);
});

// WCAG 2.1 relative luminance and contrast
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (h) => {
  const [r, g, b] = rgb(h).map((v) => lin(v / 255));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m);
  return (x + 0.05) / (y + 0.05);
};
const hex = (a) => `#${a.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')}`;
const colours = (file) => [...new Set([...read(`../public/${file}`).matchAll(/#[0-9a-f]{6}\b/gi)].map((m) => m[0].toLowerCase()))];

// violet, purple or lilac: a hue between blue and pink with some colour in it
const violetish = (h) => {
  const [r, g, b] = rgb(h).map((v) => v / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
  if (d === 0) return false;
  const l = (max + min) / 2, s = d / (1 - Math.abs(2 * l - 1));
  let hue = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  hue = (hue * 60 + 360) % 360;
  return hue >= 250 && hue <= 320 && s >= 0.15;
};

// Every theme of the app (utils/themes.js imports the interface texts, so its ids are read from the file)
const THEME_IDS = [...read('../src/utils/themes.js').matchAll(/^\s+id: '([a-z-]+)',$/gm)].map((m) => m[1]);
// The mark each theme must show. A new theme fails here until it is added with its mark.
const EXPECTED = {
  dark: 'gold', pink: 'gold', black: 'gold', glass: 'gold', emerald: 'gold', amber: 'gold', nord: 'gold',
  'doodle-night': 'gold', matrix: 'gold', stars: 'gold',
  light: 'violet', doodle: 'violet', flowers: 'violet',
};
const FILE = { gold: ['logo-gold.svg'], violet: ['logo-f-on-light.svg', 'logo-f-small-on-light.svg'] };

// the colours of each theme in index.css (the default theme "dark" is :root)
const root = css.match(/^:root \{([\s\S]*?)^\}/m)[1];
const blocks = { dark: root };
for (const m of css.matchAll(/^\[data-theme="([a-z-]+)"\] \{([\s\S]*?)^\}/gm)) blocks[m[1]] = (blocks[m[1]] || '') + m[2];
const value = (block, name) => (block.match(new RegExp(`--${name}:\\s*([^;]+);`)) || [])[1]?.trim();
const grounds = (id) => {
  const b = blocks[id];
  const primary = value(b, 'bg-primary');
  return [primary, ...['bg-secondary', 'bg-card'].map((name) => {
    const c = value(b, name) ?? value(root, name);
    const m = c.match(/rgba\(([^)]+)\)/);       // a see-through surface lies on the background
    if (!m) return c;
    const [r, g, bl, a] = m[1].split(',').map(Number);
    const p = rgb(primary);
    return hex([r, g, bl].map((x, i) => x * a + p[i] * (1 - a)));
  })];
};
// which mark the theme gets: the default of :root, or a rule that names the theme
const markOf = (id) => {
  let file = value(root, 'brand-mark');
  for (const m of css.matchAll(/^([^{}\n]*\[data-theme="[^{}\n]+)\{([^}]*)\}/gm)) {
    if (m[1].includes(`[data-theme="${id}"]`) && value(m[2], 'brand-mark')) file = value(m[2], 'brand-mark');
  }
  return /logo-gold\.svg/.test(file) ? 'gold' : /logo-f-on-light\.svg/.test(file) ? 'violet' : file;
};
const minContrast = (files, ground) => Math.min(...files.flatMap((f) => colours(f).map((c) => contrast(c, ground))));

test('every theme of the app has a mark here, and its colours in index.css', () => {
  assert.equal(THEME_IDS.length, 13);
  assert.deepEqual([...THEME_IDS].sort(), Object.keys(EXPECTED).sort(), 'a theme was added or removed: give it its mark in EXPECTED');
  for (const id of THEME_IDS) {
    assert.ok(blocks[id], `${id}: no colours in index.css`);
    for (const g of grounds(id)) assert.match(g, /^#[0-9a-f]{6}$/, `${id}: ${g}`);
  }
});

test('every theme shows its mark: dark, violet, purple and lilac grounds the gold one', () => {
  for (const id of THEME_IDS) {
    assert.equal(markOf(id), EXPECTED[id], id);
    if (grounds(id).some((g) => lum(g) < 0.5 || violetish(g))) assert.equal(EXPECTED[id], 'gold', `${id}: dark or violet ground`);
  }
});

test('the gold mark: every colour has at least 3:1 against the background, the sidebar and the cards', () => {
  const gold = colours('logo-gold.svg');
  assert.ok(gold.length > 50);
  for (const id of THEME_IDS.filter((x) => EXPECTED[x] === 'gold')) {
    for (const g of grounds(id)) {
      const worst = minContrast(FILE.gold, g);
      assert.ok(worst >= 3, `${id} ${g}: ${worst.toFixed(2)}`);
    }
  }
});

test('the violet mark only on light grounds, and its dark edge has at least 3:1 there', () => {
  for (const id of THEME_IDS.filter((x) => EXPECTED[x] === 'violet')) {
    for (const g of grounds(id)) {
      assert.ok(lum(g) > 0.5 && !violetish(g), `${id} ${g}: not a light, non-violet ground`);
      assert.ok(contrast(DARK_EDGE, g) >= 3, `${id} ${g}: edge ${contrast(DARK_EDGE, g).toFixed(2)}`);
    }
  }
});

test('every place that shows the mark goes through BrandMark', () => {
  const files = (dir) => readdirSync(new URL(dir, import.meta.url), { withFileTypes: true })
    .flatMap((e) => (e.isDirectory() ? files(`${dir}${e.name}/`) : [`${dir}${e.name}`]));
  const jsx = files('../src/').filter((f) => f.endsWith('.jsx') && !f.endsWith('/BrandMark.jsx'));
  for (const f of jsx) assert.doesNotMatch(read(f), /logo-(f|gold)[\w-]*\.svg|BrandLogo/, f);
  const uses = { 'App.jsx': 2, 'components/Sidebar.jsx': 1, 'components/Dashboard.jsx': 1, 'components/ChatArea.jsx': 1, 'components/LoginSignup.jsx': 1 };
  for (const [f, n] of Object.entries(uses)) assert.equal((read(`../src/${f}`).match(/<BrandMark\b/g) || []).length, n, f);
  const all = jsx.reduce((n, f) => n + (read(f).match(/<BrandMark\b/g) || []).length, 0);
  assert.equal(all, 6, 'six places show the mark');
});

// the table of the pull request: node --test tests/brandMark.test.mjs with BRAND_TABLE=1
if (process.env.BRAND_TABLE) {
  for (const id of THEME_IDS) {
    const files = FILE[EXPECTED[id]];
    const g = grounds(id);
    const edge = EXPECTED[id] === 'violet' ? ` edge ${Math.min(...g.map((x) => contrast(DARK_EDGE, x))).toFixed(2)}` : '';
    console.log(`${id} | ${EXPECTED[id]} | ${g.join(' ')} | ${Math.min(...g.map((x) => minContrast(files, x))).toFixed(2)}${edge}`);
  }
}
