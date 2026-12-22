// "Open starkllm.com" from the chat: StarkLLM's own window shows the page in its start tab, or in a new tab so a page
// the user is reading stays; nothing is loaded on a Mac (the window is off there) or for anything but a web address.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { show } = require('../user-page');

const setup = ({ tabs = 0, window = { ok: true } } = {}) => {
  const log = [];
  return { log, parts: { isWeb: (u) => /^https?:/.test(u), hasTabs: () => tabs > 0, openWindow: () => { log.push('window'); return window; }, openPage: async (u, o) => { log.push([u, o.fresh]); } } };
};

test('a window that was closed shows the page in its start tab, an open one in a new tab', async () => {
  const closed = setup();
  assert.deepEqual(await show('https://example.com/', closed.parts), { ok: true });
  assert.deepEqual(closed.log, ['window', ['https://example.com/', false]]);
  const open = setup({ tabs: 2 });
  await show('https://example.com/', open.parts);
  assert.deepEqual(open.log, ['window', ['https://example.com/', true]]);
});

test('no address, no page; a refused window loads nothing; only web addresses', async () => {
  const plain = setup();
  assert.deepEqual(await show('', plain.parts), { ok: true });
  assert.deepEqual(plain.log, ['window']);
  const mac = setup({ window: { error: 'not-on-mac' } });
  assert.deepEqual(await show('https://example.com/', mac.parts), { error: 'not-on-mac' });
  assert.deepEqual(mac.log, ['window']);
  const file = setup();
  assert.deepEqual(await show('file:///c:/x', file.parts), { error: 'address' });
  assert.deepEqual(file.log, []);
});

test('the bridge refuses while offline before anything opens', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(src, /'webtask:open-browser', allowed\(async \(_event, url\) => \(getShared\(\)\.isOffline\(\) \? \{ error: 'offline' \} : require\('\.\/user-page'\)\.show\(url/);
});
