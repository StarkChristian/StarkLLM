// The StarkLLM mark is clearly visible on every theme (a light edge on dark themes, a dark edge on light ones) AND
// its edge is smooth. The edge was once made with stacked CSS drop-shadows without blur: on a real Windows screen
// (100 % scaling) that gave a staircase edge in all 13 themes and a coarse 40 px mark in the sidebar. The edge is now
// part of the drawing (scripts/logo-variants.mjs); these tests keep it there.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { build, VARIANTS, LIGHT_EDGE, DARK_EDGE, bandHalfWidth, centreLine } from '../scripts/logo-variants.mjs';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (...p) => fs.readFileSync(path.join(root, ...p), 'utf8');
const files = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(path.join(dir, e.name)) : [path.join(dir, e.name)]));
const LIGHT_THEMES = ['light', 'doodle', 'flowers'];
const ALL_THEMES = ['dark', 'pink', 'black', 'glass', 'emerald', 'amber', 'nord', 'light', 'doodle', 'doodle-night', 'flowers', 'matrix', 'stars'];

// relative luminance and contrast as in WCAG 2.1
const lum = (hex) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const contrast = (a, b) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);

test('the outlined marks in public/ are what scripts/logo-variants.mjs makes from logo-f.svg', () => {
  for (const [name, text] of Object.entries(build())) {
    assert.equal(read('public', name), text, `${name} is out of date: run node scripts/logo-variants.mjs`);
  }
});

test('every outlined mark has one smooth edge line behind the band, wider than the band', () => {
  const plain = read('public', 'logo-f.svg');
  const half = bandHalfWidth(plain);
  assert.ok(half > 17 && half < 18, `half the band is about 17 units (${half})`);
  for (const [name, v] of Object.entries(VARIANTS)) {
    const svg = read('public', name);
    const edges = [...svg.matchAll(/<path id="edge" d="([^"]+)" stroke="(#[0-9a-f]{6})" stroke-width="([\d.]+)" stroke-linejoin="round" fill="none"\/>/g)];
    assert.equal(edges.length, 1, `${name}: one edge line`);
    const [, d, color, width] = edges[0];
    assert.equal(color, name.endsWith('on-dark.svg') ? LIGHT_EDGE : DARK_EDGE, `${name}: colour of the edge`);
    assert.ok(Math.abs(Number(width) - 2 * (half + v.edge)) < 0.02, `${name}: the edge reaches ${v.edge} units beyond the band`);
    assert.ok(svg.indexOf('<path id="edge"') < svg.indexOf('stroke="url(#vla0q)"'), `${name}: the edge lies behind the band`);
    assert.ok(/^M[-\d. ]+(C[-\d. ]+)+Z$/.test(d), `${name}: the edge is one closed curve`);
    // it stays inside the picture (viewBox -156.32 -178.82 312.64 312.64), so nothing is cut off
    const nums = d.replace(/[MCZ]/g, ' ').trim().split(/\s+/).map(Number);
    const reach = Number(width) / 2;
    for (let i = 0; i < nums.length; i += 2) {
      assert.ok(Math.abs(nums[i]) + reach <= 156.32 && nums[i + 1] - reach >= -178.82 && nums[i + 1] + reach <= 133.82, `${name}: the edge stays inside the picture`);
    }
    // the same picture otherwise: the band pieces are untouched
    assert.equal((svg.match(/<linearGradient /g) || []).length, (plain.match(/<linearGradient /g) || []).length, `${name}: all band pieces`);
    assert.ok(svg.length < plain.length + 8000, `${name}: the edge adds little to the file`);
  }
});

test('the edge is wide enough in real pixels: 0.7 px at 40 px and 1 px at 104 px on dark themes', () => {
  const px = (name, size) => VARIANTS[name].edge * size / 312.64;
  assert.ok(px('logo-f-small-on-dark.svg', 40) >= 0.7);
  assert.ok(px('logo-f-on-dark.svg', 104) >= 1);
  assert.ok(px('logo-f-small-on-light.svg', 40) >= 0.5);
  assert.ok(px('logo-f-on-light.svg', 104) >= 0.75);
});

test('the edge is clearly visible: 3:1 against the dark grounds and against the white grounds', () => {
  for (const ground of ['#000000', '#0b0d12', '#1a1033', '#2a1a4d']) assert.ok(contrast(LIGHT_EDGE, ground) >= 3, `light edge on ${ground}`);
  for (const ground of ['#ffffff', '#f5f3ff', '#e8e2f5']) assert.ok(contrast(DARK_EDGE, ground) >= 3, `dark edge on ${ground}`);
});

test('the small mark has no blurred shadow (0.4 px at 40 px) but a sharp line at each of the three crossings', () => {
  for (const name of ['logo-f-small-on-dark.svg', 'logo-f-small-on-light.svg']) {
    const svg = read('public', name);
    assert.ok(!svg.includes('feGaussianBlur') && !svg.includes('filter='), `${name}: no blur`);
    assert.equal((svg.match(/stroke="#1c0646" stroke-opacity="\.9" stroke-width="44"/g) || []).length, 3, `${name}: three crossings`);
  }
  for (const name of ['logo-f-on-dark.svg', 'logo-f-on-light.svg']) assert.equal((read('public', name).match(/filter="url\(#vlbl\)"/g) || []).length, 3, `${name}: the soft shadows stay`);
});

test('the middle line follows the band (it closes, and starts where the band starts)', () => {
  const d = centreLine(read('public', 'logo-f.svg'));
  assert.ok(d.startsWith('M0 -48C'));
  assert.ok(d.endsWith(' 0 -48Z'));
});

test('no hard drop-shadow outline on the mark any more: neither in the interface nor on the start screen', () => {
  const hard = /drop-shadow\(\s*-?[\d.]+px\s+-?[\d.]+px\s+0(px)?\s/;   // a drop-shadow without blur
  const src = files(path.join(root, 'src')).filter((f) => /\.(css|jsx|js)$/.test(f));
  for (const f of src) {
    const code = fs.readFileSync(f, 'utf8');
    assert.ok(!code.includes('--logo-outline'), `${path.relative(root, f)}: --logo-outline is gone`);
    for (const line of code.split('\n')) if (/logo/i.test(line)) assert.ok(!hard.test(line), `${path.relative(root, f)}: ${line.trim().slice(0, 120)}`);
  }
  for (const [file, cls] of [['Sidebar', 'brandLogo'], ['Dashboard', 'heroLogo'], ['ChatArea', 'welcomeLogo'], ['LoginSignup', 'logo']]) {
    const css = read('src', 'components', `${file}.module.css`);
    const rule = css.slice(css.indexOf(`.${cls} {`), css.indexOf('}', css.indexOf(`.${cls} {`)));
    assert.ok(rule.length > 10, `${file}: .${cls}`);
    assert.ok(!hard.test(rule), `${file}: .${cls} has no hard drop-shadow`);
  }
  const splash = fs.readFileSync(path.join(root, '..', 'desktop', 'splash.html'), 'utf8');
  const markRule = splash.match(/\.mark img \{[^}]*\}/)[0];
  assert.ok(!hard.test(markRule), 'start screen: no hard drop-shadow on the mark');
  // there the edge is a line behind the picture, along the middle line of the sweep
  assert.ok(splash.includes('<svg class="edge" viewBox="-156.32 -178.82 312.64 312.64" aria-hidden="true" focusable="false"><use href="#sw-path"/></svg><img src="assets/logo-f.svg"'));
  assert.ok(/\.edge use \{ fill: none; stroke: #9a3cff; stroke-width: 40\.7; stroke-linejoin: round; \}/.test(splash));
  assert.ok(splash.includes('<path id="sw-path" d="M0 -48L'));
});

test('every place shows the mark through BrandLogo, and the theme picks the drawing', () => {
  for (const f of files(path.join(root, 'src')).filter((x) => x.endsWith('.jsx'))) {
    assert.ok(!/src=["']\/logo-f\.svg/.test(fs.readFileSync(f, 'utf8')), `${path.relative(root, f)} shows the mark without its edge`);
  }
  const uses = { 'App.jsx': 2, 'components/Sidebar.jsx': 1, 'components/Dashboard.jsx': 1, 'components/ChatArea.jsx': 1, 'components/LoginSignup.jsx': 1 };
  for (const [f, n] of Object.entries(uses)) assert.equal((read('src', f).match(/<BrandLogo\b/g) || []).length, n, f);
  assert.ok(read('src', 'components', 'Sidebar.jsx').includes('<BrandLogo small className={styles.brandLogo} />'), 'the sidebar takes the small mark');

  const logo = read('src', 'components', 'BrandLogo.jsx');
  assert.ok(logo.includes('-on-dark.svg`') && logo.includes('logo-on-dark`'));
  assert.ok(logo.includes('-on-light.svg`') && logo.includes('logo-on-light`'));
  for (const name of Object.keys(VARIANTS)) assert.ok(fs.existsSync(path.join(root, 'public', name)), name);

  const css = read('src', 'a11y.css');
  assert.ok(css.includes('.logo-on-light { display: none !important; }'), 'dark themes (the default): only the light-edged mark');
  for (const theme of ALL_THEMES) {
    const light = LIGHT_THEMES.includes(theme);
    assert.equal(css.includes(`[data-theme="${theme}"] .logo-on-dark`), light, `${theme}: hides the light-edged mark only on a light theme`);
    assert.equal(css.includes(`[data-theme="${theme}"] .logo-on-light`), light, `${theme}: shows the dark-edged mark only on a light theme`);
  }
});
