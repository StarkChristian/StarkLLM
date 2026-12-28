'use strict';

// A new phone is paired only after the person at the computer allows it; both screens show the same code.

const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const https = require('https');
const { createPhoneLink } = require('../phonelink');
const { createGuard } = require('../netguard');
const { createPairConfirm, matchCode, validNonce } = require('../pair-confirm');

const cases = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'pair-match.json'), 'utf8')).cases;

test('the match code is the same as in the shared cases the phone apps use', () => {
  assert.ok(cases.length >= 3);
  for (const c of cases) assert.strictEqual(matchCode(c.c, c.f, c.nonce), c.code, JSON.stringify(c));
});

test('a nonce is 16 to 64 URL-safe base64 characters', () => {
  assert.ok(validNonce('bm9uY2Utb25lLTE2Ynl0ZQ'));
  for (const bad of [undefined, 3, '', 'short', 'x'.repeat(65), 'has space and more chars', 'a+b/c=ddddddddddddd']) assert.ok(!validNonce(bad), String(bad));
});

// ---- through the phone link

function post(port, body, { onRequest } = {}) {
  return new Promise((resolve) => {
    const data = JSON.stringify(body);
    const req = https.request({ host: '127.0.0.1', port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false, agent: false,
      headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(data) } }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => resolve({ status: res.statusCode, json: text ? JSON.parse(text) : null }));
    });
    req.on('error', (e) => resolve({ status: 0, error: e.message }));
    req.end(data);
    if (onRequest) onRequest(req);
  });
}

async function linkWith(t, confirmOpts = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pair-confirm-'));
  const link = createPhoneLink({
    dir, guard: createGuard({ dir: null }), getApi: () => ({ url: 'http://127.0.0.1:9', token: 'x' }), refreshToken: async () => {},
    version: '2.9.0', pcName: 'Test-PC', interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }),
    firstPort: 0, listenHost: '127.0.0.1', createConfirm: (o) => createPairConfirm({ ...o, ...confirmOpts }), createHome: null
  });
  t.after(() => { link.stop(); fs.rmSync(dir, { recursive: true, force: true }); });
  await link.setEnabled(true);
  const q = new URL(link.startPairing().uri).searchParams;
  return { link, port: link.status().port, code: q.get('c'), fingerprint: q.get('f') };
}

const until = async (fn) => {
  for (let i = 0; i < 200; i++) {
    const v = fn();
    if (v) return v;
    await new Promise((r) => setTimeout(r, 10));
  }
  throw new Error('waited in vain');
};

test('the phone waits until the person at the computer allows it; both show the same code; a new phone may only ask', async (t) => {
  const s = await linkWith(t);
  const nonce = 'bm9uY2Utb25lLTE2Ynl0ZQ';
  const answer = post(s.port, { code: s.code, name: 'Galaxy Z Flip5', nonce });
  const shown = await until(() => s.link.status().pairRequest);
  assert.strictEqual(shown.name, 'Galaxy Z Flip5');
  assert.strictEqual(shown.match, matchCode(s.code, s.fingerprint, nonce));
  assert.strictEqual(s.link.status().devices.length, 0, 'nothing is stored before the click');
  assert.ok(s.link.answerPairing(shown.id, true).devices);
  const r = await answer;
  assert.strictEqual(r.status, 200);
  assert.strictEqual(r.json.level, 'ask');
  assert.ok(r.json.token);
  assert.deepStrictEqual(s.link.status().devices.map((d) => [d.name, d.level]), [['Galaxy Z Flip5', 'ask']]);
  assert.strictEqual(s.link.status().pairRequest, null);
  assert.strictEqual(s.link.status().pairing, null, 'the code worked once');
});

test('"Do not allow" refuses the phone and closes the code', async (t) => {
  const s = await linkWith(t);
  const answer = post(s.port, { code: s.code, name: 'Unknown', nonce: 'AAAAAAAAAAAAAAAAAAAAAA' });
  const shown = await until(() => s.link.status().pairRequest);
  s.link.answerPairing(shown.id, false);
  assert.deepStrictEqual(await answer, { status: 403, json: { error: 'pairing-refused' } });
  assert.strictEqual(s.link.status().devices.length, 0);
  assert.strictEqual((await post(s.port, { code: s.code, name: 'Again' })).status, 410);
});

test('nobody answers in time: the phone hears "pairing-timeout" (not 408) and the code is closed', async (t) => {
  const s = await linkWith(t, { waitMs: 150 });
  const r = await post(s.port, { code: s.code, name: 'Slow', nonce: 'AAAAAAAAAAAAAAAAAAAAAA' });
  assert.deepStrictEqual(r, { status: 410, json: { error: 'pairing-timeout' } });
  assert.strictEqual(s.link.status().devices.length, 0);
  assert.strictEqual(s.link.status().pairRequest, null);
});

test('a second phone while one waits hears "pairing-busy"; the first can still be allowed', async (t) => {
  const s = await linkWith(t);
  const first = post(s.port, { code: s.code, name: 'First', nonce: 'AAAAAAAAAAAAAAAAAAAAAA' });
  const shown = await until(() => s.link.status().pairRequest);
  assert.deepStrictEqual(await post(s.port, { code: s.code, name: 'Second', nonce: 'BBBBBBBBBBBBBBBBBBBBBB' }), { status: 409, json: { error: 'pairing-busy' } });
  assert.strictEqual(s.link.status().pairRequest.name, 'First');
  s.link.answerPairing(shown.id, true);
  assert.strictEqual((await first).status, 200);
});

test('the phone leaves while waiting: the question goes away, nothing is stored, the code stays for a new try', async (t) => {
  const s = await linkWith(t);
  let req;
  const gone = post(s.port, { code: s.code, name: 'Leaving', nonce: 'AAAAAAAAAAAAAAAAAAAAAA' }, { onRequest: (r) => { req = r; } });
  await until(() => s.link.status().pairRequest);
  req.destroy();
  await gone;
  await until(() => s.link.status().pairRequest === null);
  assert.strictEqual(s.link.status().devices.length, 0);
  assert.ok(s.link.status().pairing, 'the code is still open');
  const again = post(s.port, { code: s.code, name: 'Back', nonce: 'BBBBBBBBBBBBBBBBBBBBBB' });
  const shown = await until(() => s.link.status().pairRequest);
  s.link.answerPairing(shown.id, true);
  assert.strictEqual((await again).status, 200);
  assert.deepStrictEqual(s.link.status().devices.map((d) => d.name), ['Back']);
});

test('an older phone app without a nonce is asked about too, without a code', async (t) => {
  const s = await linkWith(t);
  const answer = post(s.port, { code: s.code, name: 'Old app' });
  const shown = await until(() => s.link.status().pairRequest);
  assert.strictEqual(shown.match, '');
  s.link.answerPairing(shown.id, true);
  assert.strictEqual((await answer).status, 200);
});

test('a wrong answer id changes nothing; cancelling the pairing on the computer refuses the waiting phone', async (t) => {
  const s = await linkWith(t);
  const answer = post(s.port, { code: s.code, name: 'Phone', nonce: 'AAAAAAAAAAAAAAAAAAAAAA' });
  await until(() => s.link.status().pairRequest);
  assert.deepStrictEqual(s.link.answerPairing('not-this-one', true), { error: 'pairing-closed' });
  s.link.cancelPairing();
  assert.strictEqual((await answer).status, 403);
  assert.strictEqual(s.link.status().devices.length, 0);
});
