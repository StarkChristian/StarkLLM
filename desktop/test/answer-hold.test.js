// 2.11: the computer stays awake while an answer for a phone is being written (answer-hold.js, phonelink.js forward()),
// and lets go when the answer is done, broken off or the phone goes away, with a safety timer for an answer that never ends.
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('events');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const https = require('https');
const { createAnswerHold, SAFETY_MS } = require('../answer-hold');
const { createPhoneLink, DEVICE_HEADER } = require('../phonelink');
const { createGuard } = require('../netguard');

function fakeBlocker() {
  const calls = []; const started = new Set(); let next = 1;
  return {
    calls, started,
    start: (kind) => { calls.push(['start', kind]); const id = next++; started.add(id); return id; },
    stop: (id) => { calls.push(['stop', id]); started.delete(id); },
    isStarted: (id) => started.has(id),
  };
}

test('one hold for all open answers; each lets go once, on finish or close; the last one releases', () => {
  const b = fakeBlocker();
  const h = createAnswerHold({ blocker: b });
  const one = new EventEmitter(); const two = new EventEmitter();
  h.hold(one); h.hold(two);
  assert.deepEqual(b.calls, [['start', 'prevent-app-suspension']]);
  assert.equal(h.open(), 2);
  one.emit('finish'); one.emit('close');            // both events of one answer count once
  assert.equal(h.open(), 1);
  assert.equal(h.holding(), true);
  two.emit('close');                                 // the phone went away, or the engine broke off
  assert.equal(h.open(), 0);
  assert.equal(h.holding(), false);
  assert.equal(b.started.size, 0);
  assert.equal(SAFETY_MS, 15 * 60 * 1000);
});

test('an answer that never ends is let go by the safety timer', async () => {
  const b = fakeBlocker();
  const h = createAnswerHold({ blocker: b, safetyMs: 30 });
  h.hold(new EventEmitter());
  assert.equal(h.holding(), true);
  await new Promise((r) => setTimeout(r, 80));
  assert.equal(h.holding(), false);
  assert.equal(h.open(), 0);
});

test('a blocker that fails leaves the computer as it is and the answer goes on', () => {
  const h = createAnswerHold({ blocker: { start: () => { throw new Error('no'); }, stop() {}, isStarted: () => false } });
  const res = new EventEmitter();
  h.hold(res);
  assert.equal(h.holding(), false);
  res.emit('finish');
  assert.equal(h.open(), 0);
});

// ---- through the phone link: a paired phone asks, the engine streams the answer

function request(port, { method = 'GET', path: p = '/', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => resolve({ status: res.statusCode, text, json: (() => { try { return JSON.parse(text); } catch { return null; } })() }));
      res.on('aborted', () => resolve({ status: res.statusCode, text, broken: true }));
      res.on('error', () => resolve({ status: res.statusCode, text, broken: true }));
    });
    req.on('error', reject);
    req.end(body === null ? undefined : JSON.stringify(body));
  });
}

async function pairedWithHold(t, engineHandler) {
  const b = fakeBlocker();
  const h = createAnswerHold({ blocker: b });
  const engine = http.createServer((req, res) => { req.resume(); req.on('end', () => engineHandler(req, res, h)); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'answer-hold-'));
  const link = createPhoneLink({
    dir, guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL-SESSION' }),
    answerHold: h.hold, version: '2.11.0', pcName: 'GEEKOM', interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }),
    firstPort: 0, listenHost: '127.0.0.1', createHome: null,
    createConfirm: () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null }),
  });
  t.after(() => { link.stop(); engine.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  await link.setEnabled(true);
  const q = new URL(link.startPairing().uri).searchParams;
  const port = link.status().port;
  const r = await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Galaxy Tab' } });
  assert.equal(r.status, 200);
  const ask = (p, method = 'POST', body = { workspace_id: 1, message: 'x' }) => request(port, { method, path: p, headers: { [DEVICE_HEADER]: r.json.token, 'content-type': 'application/json' }, body: method === 'GET' ? null : body });
  return { b, h, ask };
}

test('a phone\'s question holds the computer awake while the answer streams, and lets go when it is done', async (t) => {
  const seen = [];
  const s = await pairedWithHold(t, (req, res, h) => {
    seen.push([req.url, h.holding()]);
    res.writeHead(200, { 'content-type': 'text/plain' });
    res.write('Hello ');
    setTimeout(() => { seen.push(['streaming', h.holding()]); res.end('world'); }, 30);
  });
  const r = await s.ask('/api/v1/chat/');
  assert.equal(r.text, 'Hello world');
  assert.deepEqual(seen, [['/api/v1/chat/', true], ['streaming', true]]);
  await new Promise((done) => setTimeout(done, 20));
  assert.equal(s.h.holding(), false);
  assert.equal(s.h.open(), 0);
  assert.deepEqual(s.b.calls.map((c) => c[0]), ['start', 'stop']);
  await s.ask('/api/v1/auth/me', 'GET');               // other calls hold nothing
  assert.equal(s.b.calls.length, 2);
});

test('an answer the engine breaks off lets go as well', async (t) => {
  const s = await pairedWithHold(t, (req, res) => {
    res.writeHead(200, { 'content-type': 'text/plain' });
    res.write('Hel');
    setTimeout(() => res.destroy(), 30);
  });
  const r = await s.ask('/api/v1/chat/');
  assert.equal(r.broken, true);
  await new Promise((done) => setTimeout(done, 50));
  assert.equal(s.h.holding(), false);
  assert.equal(s.h.open(), 0);
});

test('the app passes the hold to the phone link', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /answerHold: require\('\.\/answer-hold'\)\.createAnswerHold\(\{ blocker: require\('electron'\)\.powerSaveBlocker, log: logLine \}\)\.hold,/);
});
