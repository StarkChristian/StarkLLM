// What answers at the engine's port has to prove that it is this installation's engine before it gets anything.
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const { prove, appRequest, createEngineTrust, localFetch, EngineTrustError } = require('../engine-trust');
const { deliverKey, lockEngine } = require('../data-key');
const { deliverPasswords, forgetPasswords } = require('../mail-secrets');
const { setEngineOffline } = require('../engine-offline');
const { serveEngine, fakeEngine, mac } = require('../testdata/fake-engine');

const SECRET = 'a'.repeat(64);
const code = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n');

// another program: answers everything and keeps what it got
async function listener(answer = () => ({})) {
  const got = [];
  const server = http.createServer((q, r) => {
    let body = '';
    q.on('data', (c) => { body += c; });
    q.on('end', async () => {
      got.push({ url: q.url, headers: q.headers, body });
      const out = await answer(q, body);
      r.setHeader('content-type', 'application/json');
      r.end(JSON.stringify(out));
    });
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  return { got, base: `http://127.0.0.1:${server.address().port}`, close: () => { server.closeAllConnections(); server.close(); } };
}

test('the same values as in the engine', () => {
  // backend/tests/test_app_auth.py asserts the same
  assert.equal(mac('test-secret', 'starkllm-engine-proof-v1', '1'.repeat(64), '2'.repeat(96), '5173').toString('hex'),
    'f3e2a3b788d6ba6ab6c1e1f7273041a81283bcfa80f6a7005b0fdbd11ac59b4c');
});

test('our engine proves itself; another key, an older engine, rubbish or nothing does not', async () => {
  const e = await serveEngine({ secret: SECRET });
  const other = await serveEngine({ secret: 'b'.repeat(64) });
  const old = await listener(() => ({ detail: 'Not Found' }));
  const fake = await listener(() => ({ v: 1, nonce: '0'.repeat(96), proof: '0'.repeat(64) }));
  const odd = await listener(() => ({ v: 1, nonce: '0'.repeat(96), proof: true }));
  try {
    const p = await prove({ base: e.base, secret: SECRET });
    assert.match(p.challenge, /^[0-9a-f]{64}$/);
    for (const x of [other, old, fake, odd]) {
      await assert.rejects(() => prove({ base: x.base, secret: SECRET }), (err) => err instanceof EngineTrustError && err.code === 'engine-not-ours');
    }
    assert.ok(!JSON.stringify(old.got).includes(SECRET));
    await assert.rejects(() => prove({ base: 'http://127.0.0.1:9', secret: SECRET }), (err) => err.code === 'engine-unreachable');
    await assert.rejects(() => prove({ base: e.base, secret: '' }), (err) => err.code === 'engine-not-ours');
  } finally {
    [e, other, old, fake, odd].forEach((x) => x.close());
  }
});

test('keys, passwords, sessions and the offline switch go to our engine only', async () => {
  const other = await listener();
  const key = Buffer.alloc(32, 7);
  const password = 'p4ss-word-of-the-mailbox';
  try {
    assert.equal((await deliverKey({ apiUrl: other.base, secret: SECRET, key })).ok, false);
    assert.equal((await deliverPasswords({ apiUrl: other.base, secret: SECRET, passwords: { 1: password } })).ok, false);
    assert.equal((await lockEngine({ apiUrl: other.base, secret: SECRET })).ok, false);
    assert.equal((await forgetPasswords({ apiUrl: other.base, secret: SECRET })).ok, false);
    assert.equal((await setEngineOffline({ fetchFn: localFetch, apiUrl: other.base, secret: SECRET, on: true })).ok, false);
    await assert.rejects(() => appRequest({ apiUrl: other.base, secret: SECRET, path: '/api/v1/auth/desktop-session' }));
    assert.ok(other.got.length >= 6);
    assert.ok(other.got.every((g) => g.url === '/api/v1/engine/proof'), 'only challenges were sent');
    const all = JSON.stringify(other.got);
    for (const text of [key.toString('base64'), password, SECRET]) assert.ok(!all.includes(text));
  } finally {
    other.close();
  }
});

test('our engine gets them, encrypted on the way, each request good for one time', async () => {
  const e = await serveEngine({ secret: SECRET, answer: ({ path: p }) => ({ status: 200, body: p.includes('passwords') ? { known: [1], unknown: [] } : { offline: true } }) });
  const key = crypto.randomBytes(32);
  try {
    assert.deepEqual(await deliverKey({ apiUrl: e.base, secret: SECRET, key }), { ok: true });
    assert.deepEqual(await deliverPasswords({ apiUrl: e.base, secret: SECRET, passwords: { 1: 'hidden-password' } }), { ok: true, known: [1], unknown: [] });
    assert.deepEqual(await setEngineOffline({ fetchFn: localFetch, apiUrl: e.base, secret: SECRET, on: true }), { ok: true, offline: true });
    assert.deepEqual(e.seen.map((s) => [s.method, s.path, s.value]), [
      ['POST', '/api/v1/system/protection/unlock', { key: key.toString('base64') }],
      ['POST', '/api/v1/mail/internal/passwords', { passwords: { 1: 'hidden-password' } }],
      ['PUT', '/api/v1/privacy/offline/desktop', { enabled: true }]
    ]);
    const sent = JSON.stringify(e.seen.map((s) => [s.body, s.headers]));
    assert.ok(!sent.includes(key.toString('base64')) && !sent.includes('hidden-password') && !sent.includes(SECRET));
    // the same request a second time
    const again = await localFetch(`${e.base}/api/v1/privacy/offline/desktop`, { method: 'PUT', headers: { 'X-StarkLLM-App': e.seen[2].headers['x-starkllm-app'] }, body: e.seen[2].body });
    assert.equal(again.status, 403);
  } finally {
    e.close();
  }
});

test('a name with a half-space reaches the engine as it is', async () => {
  const name = '\u0639\u0644\u06cc\u200c\u0631\u0636\u0627';
  const e = await serveEngine({ secret: SECRET });
  try {
    const body = JSON.parse(JSON.stringify({ username: name, password: 'x' })); // through the bridge of the window
    assert.equal((await appRequest({ apiUrl: e.base, secret: SECRET, path: '/api/v1/auth/register', body })).status, 200);
    assert.equal(e.seen[0].value.username, name);
  } finally {
    e.close();
  }
});

test('trust lasts while the engine the app started runs, else a short time', async () => {
  const eng = fakeEngine({ secret: SECRET });
  let own = { pid: 1 };
  let time = 0;
  const t = createEngineTrust({ secret: () => SECRET, ownEngine: () => own, fetchImpl: eng.fetchImpl, now: () => time, trustMs: 1000 });
  const base = 'http://127.0.0.1:5173';
  assert.equal(await t.current(base), true);
  time = 1e6;
  assert.equal(await t.current(base), true);
  assert.equal(eng.urls.length, 1, 'not asked again while it runs');
  own = { pid: 2 }; // another process: ask
  assert.equal(await t.current(base), true);
  assert.equal(eng.urls.length, 2);
  own = null;
  time += 2000;
  assert.equal(await t.current(base), true);
  time += 500;
  assert.equal(await t.current(base), true);
  assert.equal(eng.urls.length, 3);
  time += 1000;
  await t.current(base);
  assert.equal(eng.urls.length, 4);
  await t.check(base); // a page is loaded only after asking now
  assert.equal(eng.urls.length, 5);
  const bad = createEngineTrust({ secret: () => 'x'.repeat(64), fetchImpl: eng.fetchImpl });
  assert.equal(await bad.current(base), false);
  assert.equal((await bad.check(base)).code, 'engine-not-ours');
});

test('requests for the engine go to 127.0.0.1 only and follow no redirect', async () => {
  await assert.rejects(() => localFetch('http://localhost:1/'), /not an address of this PC/);
  await assert.rejects(() => localFetch('http://192.168.1.5/'), /not an address of this PC/);
  const s = http.createServer((q, r) => { r.writeHead(302, { location: 'http://127.0.0.1:9/x' }); r.end(); });
  await new Promise((r) => s.listen(0, '127.0.0.1', r));
  assert.equal((await localFetch(`http://127.0.0.1:${s.address().port}/`)).status, 302);
  s.closeAllConnections();
  s.close();
});

// the window's requests as Electron asks about them, through the real guard, gate and trust, to a real server
function windowOf({ engineBase, secret = SECRET, ownEngine, pauseMs = 5, ownMs = 2000 }) {
  const { createGuard } = require('../netguard');
  const { createEngineGate } = require('../engine-trust');
  const port = new URL(engineBase).port;
  const trust = createEngineTrust({ secret: () => secret, ownEngine, pauseMs, ownMs, trustMs: 0 });
  const g = createGuard(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-gate-')));
  let hook = null;
  const session = { webRequest: { onBeforeRequest: (_f, h) => { hook = h; }, onCompleted() {}, onErrorOccurred() {} } };
  g.attachSession(session, { gate: createEngineGate({ appUrl: `http://localhost:${port}`, apiUrl: () => engineBase, trust }) });
  return { trust, ask: (url, resourceType = 'xhr') => new Promise((resolve) => hook({ id: 1, url, method: 'GET', resourceType }, (r) => resolve(!r.cancel))), port };
}

test('the window reaches only an engine that proved itself', async () => {
  const mine = await serveEngine({ secret: SECRET });
  const other = await listener();
  try {
    const w = windowOf({ engineBase: mine.base });
    for (const host of ['localhost', '127.0.0.1', '[::1]']) {
      assert.equal(await w.ask(`http://${host}:${w.port}/`, 'mainFrame'), true, host);
      assert.equal(await w.ask(`http://${host}:${w.port}/api/v1/x`), true, host);
    }
    const o = windowOf({ engineBase: other.base });
    for (const host of ['localhost', '127.0.0.1', '[::1]']) {
      assert.equal(await o.ask(`http://${host}:${o.port}/`, 'mainFrame'), false, host);
      assert.equal(await o.ask(`http://${host}:${o.port}/api/v1/x`), false, host);
    }
    assert.ok(other.got.every((g) => g.url === '/api/v1/engine/proof'));
    // other addresses are not the engine's: the gate says nothing about them
    assert.equal(await o.ask('http://localhost:9999/'), true);
    assert.equal(await o.ask('https://example.com/'), true);
    // another installation's engine
    assert.equal(await windowOf({ engineBase: mine.base, secret: 'b'.repeat(64) }).ask(`${mine.base}/`, 'mainFrame'), false);
  } finally {
    mine.close();
    other.close();
  }
  // a gate that fails is a no
  const { createGuard } = require('../netguard');
  const g = createGuard(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-gate-')));
  let hook = null;
  g.attachSession({ webRequest: { onBeforeRequest: (_f, h) => { hook = h; }, onCompleted() {}, onErrorOccurred() {} } }, { gate: () => Promise.reject(new Error('x')) });
  assert.deepEqual(await new Promise((resolve) => hook({ id: 1, url: 'http://localhost:5173/', method: 'GET' }, resolve)), { cancel: true });
});

test('the engine goes away and something else answers at its port: the window stops', async () => {
  const mine = await serveEngine({ secret: SECRET });
  const w = windowOf({ engineBase: mine.base });
  assert.equal(await w.ask(`${mine.base}/`, 'mainFrame'), true);
  await new Promise((r) => { mine.server.closeAllConnections(); mine.server.close(r); });
  assert.equal(await w.ask(`${mine.base}/`, 'mainFrame'), false);
  const other = http.createServer((q, r) => r.end('{}'));
  await new Promise((r) => other.listen(Number(w.port), '127.0.0.1', r));
  assert.equal(await w.ask(`${mine.base}/`, 'mainFrame'), false);
  assert.equal(await w.ask(`${mine.base}/api`), false);
  other.closeAllConnections();
  other.close();
});

test('a busy engine: an answer after 9 seconds is in time for a page', async () => {
  const slow = await serveEngine({ secret: SECRET, delayMs: 9000 });
  try {
    const w = windowOf({ engineBase: slow.base });
    const t0 = Date.now();
    assert.deepEqual(await Promise.all([w.ask(`${slow.base}/`, 'mainFrame'), w.trust.ours(slow.base)]), [true, true]);
    assert.ok(Date.now() - t0 >= 8900);
  } finally {
    slow.close();
  }
});

test('an engine that does not answer is asked again while it is our own running process, and only then', async () => {
  let up = false;
  const eng = fakeEngine({ secret: SECRET });
  const fetchImpl = async (...a) => { if (!up) throw new Error('no answer in time'); return eng.fetchImpl(...a); };
  let own = { pid: 1 };
  const make = (o = {}) => createEngineTrust({ secret: () => SECRET, ownEngine: () => own, fetchImpl, pauseMs: 5, ownMs: 3000, ...o });
  setTimeout(() => { up = true; }, 200);
  assert.deepEqual(await make().check('http://127.0.0.1:5173'), { ok: true });
  up = false;
  own = null; // not our process: at once
  let t0 = Date.now();
  assert.equal((await make().check('http://127.0.0.1:5173')).code, 'engine-unreachable');
  assert.ok(Date.now() - t0 < 1000);
  own = { pid: 1 }; // our process ends while it is asked
  setTimeout(() => { own = null; }, 100);
  assert.equal((await make().check('http://127.0.0.1:5173')).code, 'engine-unreachable');
  own = { pid: 1 }; // never longer than ownMs
  t0 = Date.now();
  assert.equal((await make({ ownMs: 100 }).check('http://127.0.0.1:5173')).code, 'engine-unreachable');
  assert.ok(Date.now() - t0 < 2000);
  // a wrong answer is never asked again
  up = true;
  let asked = 0;
  const wrong = createEngineTrust({ secret: () => 'b'.repeat(64), ownEngine: () => ({}), pauseMs: 5, fetchImpl: async (...a) => { asked += 1; return eng.fetchImpl(...a); } });
  assert.equal((await wrong.check('http://127.0.0.1:5173')).code, 'engine-not-ours');
  assert.equal(asked, 1);
});

test('an engine in Docker that proved itself and is slow now is asked again; one that is gone, forgotten or never proved itself is not', async () => {
  const eng = fakeEngine({ secret: SECRET });
  let how = 'up';
  const slow = () => Object.assign(new Error('The operation was aborted due to timeout'), { name: 'TimeoutError' });
  const fetchImpl = async (...a) => {
    if (how === 'slow') throw slow();
    if (how === 'gone') throw new Error('connect ECONNREFUSED 127.0.0.1:5173');
    if (how === 'busy') return { ok: false, status: 503, json: async () => ({}) };
    if (how === 'other') return { ok: true, status: 200, json: async () => ({ nonce: 'f'.repeat(96), proof: 'f'.repeat(64) }) };
    return eng.fetchImpl(...a);
  };
  const make = () => createEngineTrust({ secret: () => SECRET, fetchImpl, pauseMs: 5, ownMs: 3000, trustMs: 0 });
  const base = 'http://127.0.0.1:5173';
  const first = make();
  how = 'slow'; // it never proved itself: at once
  let t0 = Date.now();
  assert.equal(await first.current(base), false);
  assert.ok(Date.now() - t0 < 1000);
  for (const state of ['slow', 'busy']) {
    how = 'up';
    const t = make();
    assert.equal(await t.current(base), true);
    how = state;
    setTimeout(() => { how = 'up'; }, 200);
    assert.equal(await t.current(base), true, `${state}: the request waits`);
  }
  // another program took the port, or nothing is there
  for (const state of ['gone', 'other']) {
    how = 'up';
    const t = make();
    assert.equal(await t.current(base), true);
    how = state;
    t0 = Date.now();
    assert.equal(await t.current(base), false, state);
    assert.ok(Date.now() - t0 < 1000);
    how = 'slow';
    assert.equal(await t.current(base), false, 'it has to prove itself anew');
  }
  // slow and then another program
  how = 'up';
  const t = make();
  assert.equal(await t.current(base), true);
  how = 'slow';
  setTimeout(() => { how = 'other'; }, 100);
  assert.equal(await t.current(base), false);
  // forgotten while it is asked
  how = 'up';
  const f = make();
  assert.equal(await f.current(base), true);
  how = 'slow';
  setTimeout(() => f.forget(), 50);
  t0 = Date.now();
  assert.equal(await f.current(base), false);
  assert.ok(Date.now() - t0 < 1500);
});

test('a proof counts for the process that ran when it was asked', async () => {
  const eng = fakeEngine({ secret: SECRET });
  let own = { pid: 1 };
  let asked = 0;
  // the engine answers, and while the answer is on its way another process is started in its place
  const fetchImpl = async (...a) => { asked += 1; const r = await eng.fetchImpl(...a); if (asked === 1) own = { pid: 2 }; return r; };
  const t = createEngineTrust({ secret: () => SECRET, ownEngine: () => own, fetchImpl, pauseMs: 5 });
  assert.deepEqual(await t.check('http://127.0.0.1:5173'), { ok: true });
  assert.equal(asked, 2, 'the new process was asked too');
  assert.equal(await t.current('http://127.0.0.1:5173'), true);
  assert.equal(asked, 2);
  own = null; // it ended: what it proved is over at once
  await t.current('http://127.0.0.1:5173');
  assert.equal(asked, 3);
  // another process each time: not trusted
  const restless = createEngineTrust({ secret: () => SECRET, ownEngine: () => ({}), fetchImpl: eng.fetchImpl, pauseMs: 5 });
  assert.equal((await restless.check('http://127.0.0.1:5173')).ok, false);
});

test('what was forgotten while the question was open stays forgotten', async () => {
  const eng = fakeEngine({ secret: SECRET });
  let asked = 0;
  let t = null;
  let mine = true;
  // the connection breaks while the answer is on its way; afterwards something else answers
  const fetchImpl = async (...a) => {
    asked += 1;
    const r = mine ? await eng.fetchImpl(...a) : { ok: true, status: 200, json: async () => ({}) };
    if (asked === 1) { t.forget(); mine = false; }
    return r;
  };
  t = createEngineTrust({ secret: () => SECRET, fetchImpl, pauseMs: 5 });
  assert.equal((await t.check('http://127.0.0.1:5173')).code, 'engine-not-ours');
  assert.equal(asked, 2);
  assert.equal(await t.current('http://127.0.0.1:5173'), false);
  // a question after forget() does not take over the answer of one from before
  let release = null;
  let n = 0;
  mine = true;
  const u = createEngineTrust({ secret: () => SECRET, pauseMs: 5, fetchImpl: async (...a) => { n += 1; if (n === 1) await new Promise((r) => { release = r; }); return mine ? eng.fetchImpl(...a) : { ok: false, status: 404, json: async () => ({}) }; } });
  const old = u.check('http://127.0.0.1:5173');
  await new Promise((r) => setTimeout(r, 5));
  u.forget();
  mine = false;
  assert.equal((await u.check('http://127.0.0.1:5173')).ok, false);
  release();
  assert.equal((await old).ok, false);
});

test('a 503 of our own starting process is "busy"; of another program it is not ours', async () => {
  const eng = fakeEngine({ secret: SECRET });
  let left = 3;
  const fetchImpl = async (...a) => (left-- > 0 ? { ok: false, status: 503, json: async () => ({}) } : eng.fetchImpl(...a));
  const own = {};
  assert.deepEqual(await createEngineTrust({ secret: () => SECRET, ownEngine: () => own, fetchImpl, pauseMs: 5 }).check('http://127.0.0.1:5173'), { ok: true });
  left = 1;
  assert.equal((await createEngineTrust({ secret: () => SECRET, fetchImpl, pauseMs: 5 }).check('http://127.0.0.1:5173')).code, 'engine-not-ours');
  left = 1000;
  assert.equal((await createEngineTrust({ secret: () => SECRET, ownEngine: () => own, fetchImpl, pauseMs: 5, ownMs: 60 }).check('http://127.0.0.1:5173')).code, 'engine-unreachable');
});

test('a certain key mismatch has a reason; anything else has none', async () => {
  const mine = await serveEngine({ secret: SECRET });
  const example = http.createServer((q, r) => { r.writeHead(403, { 'content-type': 'application/json' }); r.end(JSON.stringify({ detail: 'This engine runs with a published example key. Set a SECRET_KEY of its own (docs/docker.md).' })); });
  await new Promise((r) => example.listen(0, '127.0.0.1', r));
  const other = await listener();
  const t = createEngineTrust({ secret: () => 'b'.repeat(64) });
  try {
    assert.equal(await t.reason(mine.base), 'other-key');
    assert.equal(await t.reason(`http://127.0.0.1:${example.address().port}`), 'example-key');
    assert.equal(await t.reason(other.base), '');
    assert.equal(await t.reason('http://127.0.0.1:9'), '');
    assert.equal(await createEngineTrust({ secret: () => SECRET }).reason(mine.base), '');
  } finally {
    mine.close();
    other.close();
    example.closeAllConnections();
    example.close();
  }
});

test('the main process uses the gate, and no key, password or session is used before the proof', () => {
  const main = code('main.js');
  assert.match(main, /const engineGate = createEngineGate\(\{ appUrl: APP_URL, apiUrl, trust \}\);/);
  assert.match(main, /attachSession\(session\.defaultSession, \{\n    gate: engineGate,/);
  assert.match(main, /failed: \(d\) => \{ if \(.*trust\.forget\(\); \}/);
  const show = main.slice(main.indexOf('async function showApp()'));
  assert.ok(show.indexOf('await ours(APP_URL)') > 0);
  assert.ok(show.indexOf('await ours(APP_URL)') < show.indexOf('lockEngine('));
  assert.ok(show.indexOf('await ours(APP_URL)') < show.indexOf('unlockEngine()'));
  assert.equal((main.match(/loadURL\(APP_URL\)/g) || []).length, 1, 'the app is loaded in one place');
  assert.match(main.slice(main.indexOf('async function loadApp()')), /^async function loadApp\(\) \{\n  if \(!\(await ours\(APP_URL\)\)\)/);
});

test('every reuse of an engine that runs already asks for its proof', () => {
  const e = code('engine.js');
  for (const m of e.matchAll(/engineIsCurrent\((running|await engineHealth\(\)), \w+\)/g)) {
    const line = e.slice(e.lastIndexOf('\n', m.index), e.indexOf('\n', e.indexOf('\n', m.index) + 1)); // and the line after it
    assert.match(line, /proven|ours\(appUrl\)/, line.trim());
  }
  assert.match(e, /if \(proven && skipFailedUpdate\(/);
  assert.match(e, /answers: async \(\) => \(await isStarkLLM\(appUrl\)\) && \(await ours\(appUrl\)\)/);
});

test('the automatic backup and the phone link ask for the proof before they use a session', async () => {
  const { BackupScheduler } = require('../backup-schedule');
  const { createMemoryKeyStore } = require('../data-key');
  const sent = [];
  const s = new BackupScheduler({ dir: fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-backup-')), keyStore: createMemoryKeyStore(), getApi: async () => null, fetchImpl: async (u) => { sent.push(u); return { ok: true }; } });
  await assert.rejects(() => s.engine('/api/v1/x'), (e) => e.code === 'engine-not-ready');
  assert.deepEqual(sent, []);
  const main = code('main.js');
  // one function gives the session to the backup and the deadline notice: only with the proof
  assert.match(main, /async function engineApi\(\) \{[^\n]*\n\s+const token = local\.current\(\);\n\s+return token && \(await trust\.current\(apiUrl\(\)\)\) \?/);
  assert.match(main, /new BackupScheduler\(\{[^}]*getApi: engineApi,/);
  assert.match(main, /require\('\.\/deadline-notice'\)\.register\([^\n]*getApi: engineApi,/);
  assert.match(main, /engineReady: \(\) => trust\.current\(apiUrl\(\)\)/);
});
