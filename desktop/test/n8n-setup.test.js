// The checklist of the first steps with n8n (n8n-setup.js, n8n.js setupState/setupOpen; owner, 19 Dec 2026: a beginner
// got lost between n8n's pages and two pages of Settings). Against the stand-in for n8n. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');
const steps = require('../n8n-setup');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-setup-'));
const opened = [];
const allowedOrigins = new Set();
const added = [];
let offline = false;
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') {
    return {
      app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, getLocale: () => 'en', on() {} }, ipcMain: { handle() {} },
      shell: { openPath: async () => '', openExternal: async (url) => { opened.push(url); } },
    };
  }
  // the list of local tools is only read: any other use of webtask.js would show here
  if (name === './webtask') return new Proxy({ localFor: (u) => { const o = new URL(u).origin; return allowedOrigins.has(o) ? o : ''; } }, { get: (o, k) => { if (k !== 'localFor') added.push(String(k)); return o[k]; } });
  return load.call(this, name, ...rest);
};
const n8n = require('../n8n');
const h = {};
const kept = {};
const store = { get: async (k) => kept[k] || null, set: async (k, v) => { kept[k] = v; }, remove: async (k) => { delete kept[k]; } };
const realTimeout = global.setTimeout;
global.setTimeout = (fn, ms, ...a) => (ms === 6000 ? 0 : realTimeout(fn, ms, ...a));
n8n.register({ handle: (k, fn) => { h[k] = fn; } }, { fromApp: () => true, offline: () => offline, ports: () => [8000], secretStore: () => store });
global.setTimeout = realTimeout;
const ipc = (name, ...args) => h[name]({ sender: {} }, ...args);

let fake;
let base;
test.before(async () => { fake = createFakeN8n({ token: 'static-SECRET' }); base = await fake.listen(); });
test.after(async () => { Module._load = load; await fake.close(); fs.rmSync(userData, { recursive: true, force: true }); });

test('each step is seen as n8n has it: no account, MCP off, MCP on, connected, the address allowed', async () => {
  const look = () => ipc('n8n:setup', { url: base });
  fake.faults.noAccount = true;
  fake.faults.mcpOff = true;
  assert.deepStrictEqual(await look(), { origin: base, running: true, account: false, mcp: false, connected: false, local: 'no' });
  fake.faults.noAccount = false;
  assert.deepStrictEqual(await look(), { origin: base, running: true, account: true, mcp: false, connected: false, local: 'no' });
  fake.faults.mcpOff = false;
  assert.deepStrictEqual(await look(), { origin: base, running: true, account: true, mcp: true, connected: false, local: 'no' });
  assert.strictEqual((await ipc('n8n:save', { url: base, token: 'static-SECRET' })).connected, true);
  assert.strictEqual((await look()).connected, true);
  assert.strictEqual((await look()).local, 'no');
  allowedOrigins.add(base);
  assert.strictEqual((await look()).local, 'yes');
  assert.deepStrictEqual(added, [], 'the list of local tools is only read');
  // another address in the field is not the connected one
  const other = createFakeN8n({ token: 'x' });
  const url = await other.listen();
  try { assert.strictEqual((await ipc('n8n:setup', { url })).connected, false); } finally { await other.close(); }
});

test('looking sends no token, also while one is saved', async () => {
  const before = fake.auth.length;
  await ipc('n8n:setup', { url: base });
  const sent = fake.auth.slice(before);
  assert.ok(sent.length >= 2);
  assert.ok(sent.every((a) => a === ''), JSON.stringify(sent.map(Boolean)));
});

test('an n8n that does not answer, is starting, or does not say: nothing is claimed', async () => {
  const closed = createFakeN8n({});
  const url = await closed.listen();
  await closed.close();
  const r = await ipc('n8n:setup', { url });
  assert.deepStrictEqual([r.running, r.account, r.mcp, r.connected], [false, null, null, false]);
  const answers = (settings, head) => async (u, o) => { const a = o.method === 'HEAD' ? head : settings; return { status: a[0], ok: a[0] < 300, text: async () => a[1] || '' }; };
  const at = { base: 'http://127.0.0.1:1', endpoint: 'http://127.0.0.1:1/mcp-server/http' };
  assert.deepStrictEqual(await steps.look({ ...at, fetchFn: answers([503], [503]) }), { running: false, account: null, mcp: null });
  assert.deepStrictEqual(await steps.look({ ...at, fetchFn: answers([200, '<html>'], [405]) }), { running: true, account: null, mcp: null });
  assert.deepStrictEqual(await steps.look({ ...at, fetchFn: answers([404], [401]) }), { running: true, account: null, mcp: true });
});

test('only the two pages of this n8n open; a wrong or foreign address and fully offline open and ask nothing', async () => {
  assert.deepStrictEqual(await ipc('n8n:setup-open', 'account', { url: base }), { ok: true });
  assert.deepStrictEqual(await ipc('n8n:setup-open', 'mcp', { url: base }), { ok: true });
  assert.deepStrictEqual(opened, [`${base}/setup`, `${base}/settings/mcp`]);
  for (const step of ['', 'signin', 'local', 'constructor', '//evil.example']) assert.strictEqual((await ipc('n8n:setup-open', step, { url: base })).error, 'invalid', step);
  for (const url of ['https://evil.example', 'file:///C:/x', 'http://127.0.0.1:8000']) {
    assert.ok((await ipc('n8n:setup', { url })).error, url);
    assert.ok((await ipc('n8n:setup-open', 'mcp', { url })).error, url);
  }
  offline = true;
  const before = fake.auth.length;
  assert.strictEqual((await ipc('n8n:setup', { url: base })).error, 'offline');
  assert.strictEqual((await ipc('n8n:setup-open', 'mcp', { url: base })).error, 'offline');
  offline = false;
  assert.strictEqual(fake.auth.length, before);
  assert.strictEqual(opened.length, 2);
});

test('the step for the local address is only for an n8n on this PC, and n8n.js never writes the list', async () => {
  const r = await ipc('n8n:setup', { url: 'http://localhost:1' });
  assert.strictEqual(r.local, 'no');
  const src = fs.readFileSync(path.join(__dirname, '..', 'n8n.js'), 'utf8');
  assert.match(src, /addr\.zone !== 'this_pc' \|\| [^\n]* \? '' :/);
  assert.doesNotMatch(src, /local-origin|writeLocalList|addLocalTool/);
});
