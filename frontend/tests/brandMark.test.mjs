import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mayShine, nextShine } from '../src/utils/brandMark.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const css = read('../src/index.css');
const win = (reduce) => ({ matchMedia: () => ({ matches: reduce }) });
// utils/themes.js imports the interface texts; its colours are read from the file instead
const THEMES = [...read('../src/utils/themes.js').matchAll(/id: '([a-z-]+)',\s+bg: '([^']+)',\s+card: '([^']+)'/g)]
  .map(([, id, bg, card]) => ({ id, bg, card }));

test('the light stays off in a hidden window and with reduced motion', () => {
  assert.equal(mayShine({ hidden: false }, win(false)), true);
  assert.equal(mayShine({ hidden: true }, win(false)), false);
  assert.equal(mayShine({ hidden: false }, win(true)), false);
});

test('the light comes after 9 to 14 seconds', () => {
  assert.equal(nextShine(() => 0), 9000);
  assert.equal(nextShine(() => 1), 14000);
});

const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const lum = (h) => {
  const [r, g, b] = [1, 3, 5].map((i) => lin(parseInt(h.slice(i, i + 2), 16) / 255));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m);
  return (x + 0.05) / (y + 0.05);
};
const colours = (svg) => [...new Set([...svg.matchAll(/#[0-9a-f]{6}/gi)].map((m) => m[0].toLowerCase()))];
const violetRule = css.match(/([^{}\n]+)\{ --brand-mark: url\("\/logo-f\.svg"\);/);
const violetThemes = [...violetRule[1].matchAll(/data-theme="([a-z-]+)"/g)].map((m) => m[1]);

test('all 13 themes are read', () => assert.equal(THEMES.length, 13));

test('every dark theme has the gold mark, and every colour of it keeps 3:1 against the background and the cards', () => {
  assert.match(css, /--brand-mark:\s*url\("\/logo-gold\.svg"\)/);
  const gold = colours(read('../public/logo-gold.svg'));
  assert.ok(gold.length > 50);
  for (const th of THEMES.filter((x) => !violetThemes.includes(x.id))) {
    for (const ground of [th.bg, th.card].filter((c) => c.startsWith('#'))) {
      const worst = Math.min(...gold.map((c) => contrast(c, ground)));
      assert.ok(worst >= 3, `${th.id} ${ground}: ${worst.toFixed(2)}`);
    }
  }
});

test('only the light themes have the violet mark', () => {
  assert.deepEqual([...violetThemes].sort(), THEMES.filter((x) => lum(x.bg) > 0.5).map((x) => x.id).sort());
});

test('the app shows the mark only through BrandMark', () => {
  for (const f of ['App.jsx', 'components/ChatArea.jsx', 'components/Dashboard.jsx', 'components/LoginSignup.jsx', 'components/Sidebar.jsx']) {
    const src = read(`../src/${f}`);
    assert.doesNotMatch(src, /logo-f\.svg/, f);
    assert.match(src, /<BrandMark /, f);
  }
});
