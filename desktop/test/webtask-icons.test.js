// The icons of the sites (webtask-icons.js): from the visited page only, and only a small picture comes back.
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('events');
const { createIcons, pickIcon, iconScript, isPicture, SIZE, MAX_SITES } = require('../webtask-icons');
const { isLocalTarget } = require('../netguard');

// the start of a PNG of w x h: enough for the check
function png(w = SIZE, h = SIZE) {
  const b = Buffer.alloc(60);
  Buffer.from([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13]).copy(b);
  b.write('IHDR', 12, 'latin1');
  b.writeUInt32BE(w, 16);
  b.writeUInt32BE(h, 20);
  return `data:image/png;base64,${b.toString('base64')}`;
}

test('only an icon of the page\'s own origin', () => {
  const page = 'https://garden.example/tulips';
  assert.equal(pickIcon(page, ['https://cdn.example/i.png', 'https://garden.example/favicon.ico']), 'https://garden.example/favicon.ico');
  for (const other of ['https://cdn.example/i.png', 'https://img.garden.example/i.png', 'http://garden.example/i.png', 'https://garden.example:8443/i.png',
    'https://user:pw@garden.example/i.png', 'data:image/png;base64,AAAA', 'file:///c:/i.png', 'https://garden.example/i.svg', 'x']) assert.equal(pickIcon(page, [other]), '', other);
  assert.equal(pickIcon('about:blank', ['https://garden.example/i.png']), '');
  assert.equal(pickIcon(page, null), '');
});

test('never from this PC or the home network', () => {
  for (const o of ['http://127.0.0.1:5678', 'http://localhost:5678', 'http://192.168.1.1', 'http://[::1]:80']) assert.equal(pickIcon(`${o}/`, [`${o}/favicon.ico`], isLocalTarget), '', o);
});

test('what the page gives back is checked: a PNG of 32 x 32, nothing else', () => {
  assert.equal(isPicture(png()), true);
  for (const bad of [png(64, 64), png(32, 4000), png().replace('png', 'svg+xml'), `${png()}" onerror="x`, 'data:image/png;base64,AAAA', `data:image/png;base64,${'A'.repeat(20000)}`, 'https://x.example/i.png', '', null, { a: 1 }]) assert.equal(isPicture(bad), false);
});

test('the request: same origin, no cookies, no redirect, with limits', () => {
  const s = iconScript('https://garden.example/a"b.png');
  for (const part of ["mode: 'same-origin'", "credentials: 'omit'", "redirect: 'error'", 'AbortSignal.timeout']) assert.ok(s.includes(part), part);
  assert.ok(s.includes('fetch("https://garden.example/a\\"b.png"'), 'the address is text in the script');
  assert.doesNotMatch(s, /svg/);
});

function tab(url, answer) {
  const wc = Object.assign(new EventEmitter(), { asked: 0, isDestroyed: () => false, getURL: () => wc.url, url,
    executeJavaScriptInIsolatedWorld: async () => { wc.asked += 1; return typeof answer === 'function' ? answer(wc) : answer; } });
  return wc;
}
const named = async (wc, list = [`${new URL(wc.url).origin}/favicon.ico`]) => { wc.emit('page-favicon-updated', {}, list); await new Promise((r) => setImmediate(r)); };

test('one request for an icon in a run; not for a local tool, not while a task works, not when the tab moved on', async () => {
  let news = 0;
  let allowed = true;
  const icons = createIcons({ blocked: isLocalTarget, changed: () => { news += 1; } });
  const a = tab('https://garden.example/a', png());
  icons.watch(a, () => allowed);
  allowed = false;
  await named(a);
  assert.equal(a.asked, 0);
  allowed = true;
  await named(a);
  await named(a);
  assert.deepEqual([a.asked, news, Object.keys(icons.sites())], [1, 1, ['garden.example']]);

  const moved = tab('https://shop.example/', (wc) => { wc.url = 'https://evil.example/'; return png(); });
  icons.watch(moved, () => true);
  await named(moved);
  const bad = tab('https://bad.example/', 'javascript:alert(1)');
  icons.watch(bad, () => true);
  await named(bad);
  assert.deepEqual(Object.keys(icons.sites()), ['garden.example']);

  icons.clear();
  assert.deepEqual(icons.sites(), {});
  const late = tab('https://late.example/', () => { icons.clear(); return png(); });
  icons.watch(late, () => true);
  await named(late);
  assert.deepEqual(icons.sites(), {}, '"Clear history" while an icon is on its way');
});

test('a host found at home meanwhile, and more sites than are kept', async () => {
  const home = new Set();
  const icons = createIcons({ blocked: (h) => home.has(h) });
  const wc = tab('https://router.example/', () => { home.add('router.example'); return png(); });
  icons.watch(wc, () => true);
  await named(wc);
  assert.deepEqual(icons.sites(), {});
  for (let k = 0; k <= MAX_SITES; k++) { const x = tab(`https://s${k}.example/`, png()); icons.watch(x, () => true); await named(x); }
  assert.equal(Object.keys(icons.sites()).length, MAX_SITES);
  assert.equal(icons.sites()['s0.example'], undefined);
});
