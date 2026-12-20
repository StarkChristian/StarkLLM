// The look of the browser window: the address, the colours, the sizes webtask.js and the page must share.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { addressParts } = require('../webtask-look');
const { HEIGHTS } = require('../browser-core');
const frame = require('../webtask-frame');

const html = fs.readFileSync(path.join(__dirname, '..', 'webtask-bar.html'), 'utf8');

test('the address: the true host stands out, never what only looks like one', () => {
  assert.deepEqual(addressParts('https://www.bank.example/a?b=1#c'), { scheme: '', host: 'www.bank.example', rest: '/a?b=1#c' });
  assert.deepEqual(addressParts('https://bank.example/'), { scheme: '', host: 'bank.example', rest: '' });
  assert.equal(addressParts('http://bank.example/').scheme, 'http://', 'a page without encryption is named');
  assert.equal(addressParts('http://127.0.0.1:5678/').host, '127.0.0.1:5678');
  // a name before the @ is not a host
  const at = addressParts('https://bank.example@evil.example/login');
  assert.equal(at.host, 'evil.example');
  assert.equal(at.rest, '/login');
  assert.equal(addressParts('https://b\u0430nk.example/').host, 'xn--bnk-6cd.example', 'a Cyrillic letter in it shows');
  for (const u of ['', 'about:blank', 'file:///c:/x', 'javascript:1', null]) assert.equal(addressParts(u), null);
  // a host too long for the field is cut at its start
  assert.match(html, /#shown b \{[^}]*justify-content:flex-end[^}]*overflow:hidden/);
});

test('the heights of the bars are the same in the page and in webtask.js', () => {
  for (const [name, rule] of [['tabs', '.tabs'], ['toolbar', '.bar'], ['favourites', '.favs'], ['find', '.find'], ['local', '.local-strip']]) {
    const css = html.match(new RegExp(`\\n  \\${rule} \\{[^}]*height:(\\d+)px`));
    assert.equal(Number(css[1]), HEIGHTS[name], name);
  }
});

test('the panel lies beside the page, on the side where a line ends; in a narrow window it covers it', () => {
  assert.equal(frame.panelWidth(1180), 384);
  assert.equal(frame.panelWidth(899), 0);
  const size = { width: 1180, height: 940, top: 92, side: 384 };
  assert.deepEqual(frame.pageBounds({ ...size, space: false }), { x: 0, y: 92, width: 796, height: 848 });
  assert.deepEqual(frame.pageBounds({ ...size, space: false, rtl: true }), { x: 384, y: 92, width: 796, height: 848 });
  assert.deepEqual(frame.pageBounds({ ...size, space: true, rtl: true }), { x: 392, y: 148, width: 780, height: 784 });
});

test('the colours are readable, light and dark (AA)', () => {
  const sets = [...html.matchAll(/:root \{([^}]+)\}/g)].map((m) => Object.fromEntries([...m[1].matchAll(/--([\w-]+):\s*(#[0-9a-f]{3,6})\b/gi)].map((x) => [x[1], x[2]])));
  assert.equal(sets.length, 2);
  const lum = (hex) => {
    const h = hex.length === 4 ? hex.slice(1).split('').map((c) => c + c).join('') : hex.slice(1);
    const [r, g, b] = [0, 2, 4].map((k) => parseInt(h.slice(k, k + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  for (const c of [sets[0], { ...sets[0], ...sets[1] }]) {
    for (const ink of ['ink', 'muted', 'accent', 'danger']) for (const bg of ['bg', 'strip', 'field', 'card', 'tile']) {
      assert.ok(ratio(c[ink], c[bg]) >= 4.5, `${ink} on ${bg}: ${ratio(c[ink], c[bg]).toFixed(2)}`);
    }
  }
});
