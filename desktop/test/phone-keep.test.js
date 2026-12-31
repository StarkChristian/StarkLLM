'use strict';

// How long what the phone link keeps stays good, and how its certificate's key is kept (desktop/phone-keep.js).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const https = require('https');
const { loadCertificate, idleExpired, sessionDue, TOKEN_IDLE_DAYS, SESSION_RENEW_DAYS } = require('../phone-keep');
const { createPhoneLink } = require('../phonelink');
const { createGuard } = require('../netguard');

const DAY = 24 * 60 * 60 * 1000;
// a stand-in for the key store of the computer: what it seals cannot be read as a key file
const seal = (text) => `SEALED:${Buffer.from(text).toString('base64')}`;
const unseal = (data) => { if (!data.startsWith('SEALED:')) throw new Error('not sealed here'); return Buffer.from(data.slice(7), 'base64').toString('utf8'); };
const tmp = (t) => { const d = fs.mkdtempSync(path.join(os.tmpdir(), 'phone-keep-')); t.after(() => fs.rmSync(d, { recursive: true, force: true })); return d; };
const files = (dir) => fs.readdirSync(dir).sort();

test('with the key store: the key is sealed, never written as a plain file, and the same certificate comes back', async (t) => {
  const dir = tmp(t);
  const a = await loadCertificate({ dir, seal, unseal });
  assert.deepStrictEqual(files(dir), ['phone-link-cert.pem', 'phone-link-key.sealed']);
  assert.ok(!fs.readFileSync(path.join(dir, 'phone-link-key.sealed'), 'utf8').includes('PRIVATE KEY'));
  const b = await loadCertificate({ dir, seal, unseal });
  assert.strictEqual(b.fingerprint, a.fingerprint);
  assert.strictEqual(b.keyPem, a.keyPem);
});

test('a plain key of an older version is sealed and removed at the next start; the phones keep their pin', async (t) => {
  const dir = tmp(t);
  const old = await loadCertificate({ dir });                 // as before: no key store
  assert.deepStrictEqual(files(dir), ['phone-link-cert.pem', 'phone-link-key.pem']);
  const now = await loadCertificate({ dir, seal, unseal });
  assert.strictEqual(now.fingerprint, old.fingerprint);
  assert.deepStrictEqual(files(dir), ['phone-link-cert.pem', 'phone-link-key.sealed']);
  assert.strictEqual((await loadCertificate({ dir, seal, unseal })).fingerprint, old.fingerprint);
});

test('without the key store, or when sealing fails, the key stays a file; a sealed key that cannot be opened gives a new certificate', async (t) => {
  const dir = tmp(t);
  const a = await loadCertificate({ dir, seal: () => { throw new Error('no key store'); }, unseal });
  assert.deepStrictEqual(files(dir), ['phone-link-cert.pem', 'phone-link-key.pem']);
  assert.strictEqual((await loadCertificate({ dir })).fingerprint, a.fingerprint);
  const dir2 = tmp(t);
  const b = await loadCertificate({ dir: dir2, seal, unseal });
  const logged = [];
  const c = await loadCertificate({ dir: dir2, seal, unseal: () => { throw new Error('another user'); }, log: (l) => logged.push(l) });
  assert.notStrictEqual(c.fingerprint, b.fingerprint);
  assert.ok(logged.some((l) => /pair again/.test(l)));
});

test('a phone not used for half a year has expired; a session is renewed after a month or when its age is not known', () => {
  const t0 = Date.parse('2026-01-01T00:00:00Z');
  const at = (days) => new Date(t0 + days * DAY).toISOString();
  assert.strictEqual(TOKEN_IDLE_DAYS, 180);
  assert.strictEqual(idleExpired({ lastSeen: at(0) }, t0 + 179 * DAY), false);
  assert.strictEqual(idleExpired({ lastSeen: at(0) }, t0 + 181 * DAY), true);
  assert.strictEqual(idleExpired({ created: at(0) }, t0 + 181 * DAY), true, 'never used since pairing');
  assert.strictEqual(idleExpired({}, t0), false);
  assert.strictEqual(SESSION_RENEW_DAYS, 30);
  assert.strictEqual(sessionDue({}, t0), false, 'no session of its own');
  assert.strictEqual(sessionDue({ session: 'x', sessionAt: at(0) }, t0 + 29 * DAY), false);
  assert.strictEqual(sessionDue({ session: 'x', sessionAt: at(0) }, t0 + 31 * DAY), true);
  assert.strictEqual(sessionDue({ session: 'x' }, t0), true, 'paired by an older version');
});

// ---------- the phone link ----------

function request(port, { method = 'GET', path: p = '/', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => resolve({ status: res.statusCode, json: JSON.parse(text || 'null') }));
    });
    req.on('error', reject);
    req.end(body === null ? undefined : JSON.stringify(body));
  });
}
const until = async (fn, ms = 3000) => { const end = Date.now() + ms; while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 10)); } return false; };

async function setup(t) {
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ auth: req.headers.authorization || '' })); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const dir = tmp(t);
  const clock = { now: Date.parse('2026-01-01T00:00:00Z') };
  const renewed = [];
  const link = createPhoneLink({
    dir, guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }), pcName: 'Test-PC',
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1',
    now: () => clock.now, seal, unseal, renewSession: async (old) => { renewed.push(old); return `${old}+`; },
    createConfirm: () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null }), createHome: null
  });
  t.after(() => { link.stop(); engine.close(); });
  await link.setEnabled(true);
  const q = new URL(link.startPairing({ user: 'anna', session: 'ANNA-1' }).uri).searchParams;
  const port = link.status().port;
  const r = await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' } });
  assert.strictEqual(r.status, 200);
  const headers = { 'x-starkllm-device': r.json.token };
  return { link, dir, clock, renewed, port, id: r.json.device_id, ask: (p = '/phone/v1/hello') => request(port, { path: p, headers }) };
}

test('the phone link: its key is sealed; a phone unused for half a year is refused and shown as expired', async (t) => {
  const s = await setup(t);
  assert.ok(files(s.dir).includes('phone-link-key.sealed'));
  assert.ok(!files(s.dir).includes('phone-link-key.pem'));
  assert.strictEqual((await s.ask()).status, 200);
  s.clock.now += 181 * DAY;
  const r = await s.ask();
  assert.deepStrictEqual([r.status, r.json.error], [401, 'pairing-expired']);
  assert.strictEqual(s.link.status().devices.find((d) => d.id === s.id).expired, true);
});

test('the phone link: the phone\'s own session is renewed once it is a month old, and the new one is used', async (t) => {
  const s = await setup(t);
  assert.strictEqual((await s.ask('/api/v1/workspaces/')).json.auth, 'Bearer ANNA-1');
  assert.deepStrictEqual(s.renewed, [], 'young: not renewed');
  s.clock.now += 31 * DAY;
  await s.ask();
  assert.ok(await until(() => s.renewed.length === 1));
  assert.deepStrictEqual(s.renewed, ['ANNA-1']);
  assert.ok(await until(async () => (await s.ask('/api/v1/workspaces/')).json.auth === 'Bearer ANNA-1+'));
  await s.ask();
  assert.strictEqual(s.renewed.length, 1, 'renewed once, not on every request');
  const saved = JSON.parse(fs.readFileSync(path.join(s.dir, 'phone-link.json'), 'utf8')).devices[0];
  assert.strictEqual(unseal(saved.session), 'ANNA-1+');
  assert.strictEqual(saved.sessionAt, new Date(s.clock.now).toISOString());
});

test('a closed key store (a no to the Keychain question of a Mac) keeps the certificate: no new one, nothing removed', async (t) => {
  const dir = tmp(t);
  const a = await loadCertificate({ dir, seal, unseal });
  const before = Object.fromEntries(files(dir).map((f) => [f, fs.readFileSync(path.join(dir, f), 'utf8')]));
  const closed = () => { const e = new Error('StarkLLM was not allowed to use its key'); e.code = 'keychain-refused'; throw e; };
  await assert.rejects(loadCertificate({ dir, seal: closed, unseal: closed }), (e) => e.code === 'keychain-refused');
  assert.deepStrictEqual(Object.fromEntries(files(dir).map((f) => [f, fs.readFileSync(path.join(dir, f), 'utf8')])), before);
  const b = await loadCertificate({ dir, seal, unseal });   // the answer is yes later: the same certificate, phones stay paired
  assert.strictEqual(b.fingerprint, a.fingerprint);
  assert.ok(!b.created);
});
