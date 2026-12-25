// The calls of the settings page for permissions (permissions.js): only the app's own page, a loosening only after the
// yes in the app's dialog, tightening at once, another account signed in meanwhile cancels, the site card of the chat
// counts as the user's yes. Electron is a stand-in.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-perm-ipc-'));
const electron = { app: { getPath: () => userData } };
const load = Module._load;
Module._load = function (name, ...rest) { return name === 'electron' ? electron : load.call(this, name, ...rest); };
const perms = require('../permissions');
Module._load = load;

function setup({ answer = true } = {}) {
  const handlers = {};
  const asked = [];
  const ipcMain = { handle: (name, fn) => { handlers[name] = fn; } };
  const allowed = (fn) => async (event, ...args) => (event && event.fromApp ? fn(event, ...args) : { error: 'not-allowed' });
  const confirm = { loosenPermission: async (q) => { asked.push(q); return typeof answer === 'function' ? answer(q) : answer; } };
  const legacy = { 'old.example': 'block' };
  perms.setAccount('anna');
  perms.register(ipcMain, { allowed, confirm, legacy: () => legacy, mirror: (h, r) => { if (r) legacy[h] = r; else delete legacy[h]; } });
  const call = (name, ...args) => handlers[name]({ fromApp: true }, ...args);
  return { handlers, asked, call, legacy };
}

test('only the app\'s own page may call', async () => {
  const { handlers } = setup();
  assert.deepEqual(await handlers['permissions:set']({ fromApp: false }, { kind: 'site', host: 'x.org' }, 'read', 'never'), { error: 'not-allowed' });
  assert.deepEqual(await handlers['permissions:list']({}), { error: 'not-allowed' });
});

test('tightening needs no question; loosening asks, and a no changes nothing', async () => {
  const s = setup({ answer: false });
  const shop = { kind: 'site', host: 'shop.example' };
  const r = await s.call('permissions:set', shop, 'prepare', 'never');
  assert.equal(r.ok, true);
  assert.equal(s.asked.length, 0);
  assert.deepEqual(await s.call('permissions:set', shop, 'prepare', 'allow'), { error: 'cancelled' });
  assert.deepEqual(s.asked, [{ where: 'shop.example', cls: 'prepare', level: 'allow' }]);
  assert.equal(perms.levels().decide({ subject: shop, cls: 'prepare' }).level, 'never');
  assert.deepEqual(await s.call('permissions:set', shop, 'outward', 'allow'), { error: 'fixed' });
  assert.deepEqual(await s.call('permissions:set', shop, 'read', 42), { error: 'invalid' });
});

test('a yes in the dialog loosens; another account signed in meanwhile cancels', async () => {
  const s = setup({ answer: true });
  const files = { kind: 'connection', id: 'files' };
  const r = await s.call('permissions:set', files, 'read', 'allow');
  assert.equal(r.ok, true);
  assert.equal(r.rows.find((x) => x.key === 'connection:files').levels.read, 'allow');
  const t = setup({ answer: () => { perms.setAccount('ben'); return true; } });
  assert.deepEqual(await t.call('permissions:set', { kind: 'connection', id: 'mail' }, 'read', 'allow'), { error: 'cancelled' });
  perms.setAccount('anna');
});

test('the site card of the chat is the user\'s yes; removing a "never" in Settings asks', async () => {
  const s = setup({ answer: false });
  assert.equal(perms.levels().siteRule('old.example'), 'block', 'the older rules are taken over');
  perms.fromCard('bank.example', 'allow');
  assert.equal(perms.levels().siteRule('bank.example'), 'allow');
  assert.equal(s.legacy['bank.example'], 'allow', 'kept for an older version');
  assert.deepEqual(await perms.siteRule({ loosenPermission: async () => false }, 'old.example', null), { error: 'cancelled' });
  assert.equal(perms.levels().siteRule('old.example'), 'block');
  const ok = await perms.siteRule({ loosenPermission: async () => true }, 'old.example', null);
  assert.equal(ok.ok, true);
  assert.equal(ok.rules['old.example'], undefined);
  assert.equal(s.legacy['old.example'], undefined);
  // making a site "never" from Settings is tightening: no question
  const never = await perms.siteRule(null, 'ads.example', 'block');
  assert.equal(never.rules['ads.example'], 'block');
});

test('levels of places not set, and back to the defaults with one question', async () => {
  const s = setup({ answer: false });
  const r = await s.call('permissions:levels', [{ kind: 'connection', id: 'files2' }, { kind: 'nope' }]);
  assert.deepEqual(r.levels[0], { key: 'connection:files2', levels: { read: 'ask', prepare: 'ask', outward: 'ask' } });
  assert.deepEqual(r.levels[1], { key: '', levels: null });
  const shop = { kind: 'site', host: 'reset.example' };
  await s.call('permissions:set', shop, 'outward', 'never');
  assert.deepEqual(await s.call('permissions:reset', shop), { error: 'cancelled' });
  assert.equal(s.asked.length, 1);
  const t = setup({ answer: true });
  const ok = await t.call('permissions:reset', shop);
  assert.equal(ok.ok, true);
  assert.equal(ok.rows.some((x) => x.key === 'site:reset.example'), false);
});
