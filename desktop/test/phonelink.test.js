const test = require('node:test');
const assert = require('node:assert');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const https = require('https');
const { createSelfSigned, fingerprintOf } = require('../selfcert');
const { createPhoneLink, isAllowed, neededLevel, homeAddresses, isCloudModel, bodyLimit, DEVICE_HEADER, LEVELS } = require('../phonelink');
const { createGuard } = require('../netguard');
const { qrMatrix } = require('../qr');

// ---- helpers: a fake engine on 127.0.0.1 and a phone that pins the certificate like the Android app

function fakeEngine(handler) {
  const seen = [];
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      const r = { method: req.method, url: req.url, headers: req.headers, body: Buffer.concat(chunks).toString('utf8') };
      seen.push(r);
      if (handler) return handler(r, res);
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ ok: true, url: req.url }));
    });
  });
  return new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve({ server, seen, url: `http://127.0.0.1:${server.address().port}` })));
}

function request(port, { method = 'GET', path: p = '/', headers = {}, body = null, pin = null } = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false }, (res) => {
      const peer = res.socket.getPeerCertificate(true);
      if (pin && fingerprintOf(peer.raw) !== pin) {
        reject(new Error('certificate does not match the pin'));
        return;
      }
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        let json = null;
        try {
          json = JSON.parse(text);
        } catch {
          // a stream
        }
        resolve({ status: res.statusCode, headers: res.headers, text, json });
      });
    });
    req.on('error', reject);
    if (body !== null) req.end(typeof body === 'string' ? body : JSON.stringify(body));
    else req.end();
  });
}

// the person at the PC allows every pairing at once (the confirm itself: pair-confirm.test.js and the tests below)
const allowAll = () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null });

async function setup(t, opts = {}) {
  const engine = await fakeEngine(opts.engine);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'phonelink-'));
  const guard = createGuard({ dir: null });
  const api = { url: opts.engineUrl || engine.url, token: 'LOCAL-SESSION' };
  const calls = { refresh: 0 };
  const make = () => createPhoneLink({
    dir, guard, getApi: () => api, refreshToken: async () => { calls.refresh += 1; }, version: '2.4.0', pcName: 'GEEKOM',
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }),
    firstPort: 0, listenHost: '127.0.0.1', createConfirm: allowAll, createHome: null, ...opts.link
  });
  const link = make();
  t.after(() => {
    link.stop();
    engine.server.close();
    fs.rmSync(dir, { recursive: true, force: true });
  });
  return { engine, dir, guard, api, calls, link, make };
}

async function paired(t, opts) {
  const s = await setup(t, opts);
  await s.link.setEnabled(true);
  const { uri } = s.link.startPairing();
  const q = new URL(uri).searchParams;
  const port = s.link.status().port;
  const r = await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Galaxy Z Flip5' }, pin: q.get('f') });
  assert.strictEqual(r.status, 200);
  // a new phone starts at "ask"; most tests here use what "work" allows
  if (!(opts && opts.level === 'ask')) s.link.setLevel(r.json.device_id, 'work');
  return { ...s, port, pin: q.get('f'), token: r.json.token, deviceId: r.json.device_id };
}

// ---- the certificate

test('the self-signed certificate is valid X.509 and its fingerprint is what the TLS peer shows', async (t) => {
  const c = createSelfSigned({ name: 'StarkLLM phone link (test)' });
  const x = new crypto.X509Certificate(c.certPem);
  assert.ok(x.verify(x.publicKey));
  assert.ok(x.checkIssued(x));
  assert.match(x.subject, /StarkLLM phone link \(test\)/);
  assert.strictEqual(x.publicKey.asymmetricKeyType, 'ec');
  assert.ok(new Date(x.validTo) > new Date(Date.now() + 19 * 365 * 24 * 3600 * 1000));
  assert.strictEqual(c.fingerprint, fingerprintOf(x.raw));
  assert.strictEqual(c.fingerprint, Buffer.from(x.fingerprint256.replace(/:/g, ''), 'hex').toString('base64url'));
  const server = https.createServer({ key: c.keyPem, cert: c.certPem }, (req, res) => res.end('ok'));
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  t.after(() => server.close());
  const res = await request(server.address().port, { pin: c.fingerprint });
  assert.strictEqual(res.text, 'ok');
});

// ---- off by default

test('the phone link is off until the user turns it on', async (t) => {
  const { link } = await setup(t);
  const s = link.status();
  assert.strictEqual(s.enabled, false);
  assert.strictEqual(s.listening, false);
  assert.deepStrictEqual(link.startPairing(), { error: 'not-on' });
});

test('a phone\'s session goes to an engine that proved itself only', async (t) => {
  let ours = true;
  const s = await paired(t, { link: { engineReady: async () => ours } });
  const ask = () => request(s.port, { path: '/api/v1/chat/models', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.strictEqual((await ask()).status, 200);
  const before = s.engine.seen.length;
  ours = false;
  const r = await ask();
  assert.strictEqual(r.status, 503);
  assert.strictEqual(r.json.error, 'engine-not-ready');
  assert.strictEqual(s.engine.seen.length, before, 'nothing was sent');
});

test('while the engine does not run, the hello says so instead of "Connected" (engine-watch-core.js)', async (t) => {
  let running = true;
  const s = await paired(t, { link: { engineReady: async () => running } });
  const hello = () => request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.strictEqual((await hello()).status, 200);
  running = false;                                       // ended, or being started again by the watch
  const r = await hello();
  assert.strictEqual(r.status, 503);
  assert.deepStrictEqual(r.json, { error: 'engine-not-ready', pc_name: 'GEEKOM', version: '2.4.0' });   // the phone maps it to NOT_READY
  running = true;
  assert.strictEqual((await hello()).status, 200);
});

// ---- pairing

test('the same phone pairing again replaces its earlier entry (proved by its token) and keeps level and away', async (t) => {
  const s = await paired(t);
  s.link.setDeviceAway(s.deviceId, true);
  const { uri } = s.link.startPairing();
  const q = new URL(uri).searchParams;
  // a wrong token for the earlier entry: a second entry, the earlier one stays
  const other = await request(s.port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Other', replaces: s.deviceId, replaces_token: 'nope' }, pin: q.get('f') });
  assert.strictEqual(other.status, 200);
  assert.strictEqual(s.link.status().devices.length, 2);
  const q2 = new URL(s.link.startPairing().uri).searchParams;
  const again = await request(s.port, { method: 'POST', path: '/phone/v1/pair', body: { code: q2.get('c'), name: 'Galaxy Z Flip5', replaces: s.deviceId, replaces_token: s.token }, pin: q2.get('f') });
  assert.strictEqual(again.status, 200);
  const devices = s.link.status().devices;
  assert.strictEqual(devices.length, 2);
  assert.ok(!devices.some((d) => d.id === s.deviceId));
  const mine = devices.find((d) => d.id === again.json.device_id);
  assert.strictEqual(mine.away, true);
  // the old token no longer works
  const old = await request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.strictEqual(old.status, 401);
});

test('a phone pairs with the one-time code of the QR code, and the code works once', async (t) => {
  const s = await setup(t);
  const st = await s.link.setEnabled(true);
  assert.strictEqual(st.listening, true);
  const p = s.link.startPairing();
  const q = new URL(p.uri).searchParams;
  assert.strictEqual(new URL(p.uri).protocol, 'starkllm:');
  assert.strictEqual(q.get('a'), '192.168.0.47');
  assert.strictEqual(q.get('n'), 'GEEKOM');
  assert.strictEqual(q.get('p'), String(st.port));
  assert.strictEqual(q.get('f'), s.link.status().fingerprint);
  const wrong = await request(st.port, { method: 'POST', path: '/phone/v1/pair', body: { code: 'guess', name: 'x' } });
  assert.strictEqual(wrong.status, 401);
  const ok = await request(st.port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Galaxy\u0007 Z Flip5' }, pin: q.get('f') });
  assert.strictEqual(ok.status, 200);
  assert.strictEqual(ok.json.pc_name, 'GEEKOM');
  assert.ok(ok.json.token.length >= 40);
  const again = await request(st.port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'other' } });
  assert.strictEqual(again.status, 410);
  const devices = s.link.status().devices;
  assert.strictEqual(devices.length, 1);
  assert.strictEqual(devices[0].name, 'Galaxy Z Flip5');
  // only a hash of the token is written down
  const saved = fs.readFileSync(path.join(s.dir, 'phone-link.json'), 'utf8');
  assert.ok(!saved.includes(ok.json.token));
  assert.ok(saved.includes(crypto.createHash('sha256').update(ok.json.token).digest('hex')));
});

test('wrong codes block the address that sent them, not the pairing; the pairing closes after five minutes', async (t) => {
  let clock = Date.now();
  const s = await setup(t, { link: { now: () => clock } });
  await s.link.setEnabled(true);
  const port = s.link.status().port;
  let q = new URL(s.link.startPairing().uri).searchParams;
  for (let i = 0; i < 10; i++) await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: `wrong${i}` } });
  assert.notStrictEqual(s.link.status().pairing, null);
  assert.strictEqual((await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone' } })).status, 200);
  // 20 failures block the address for 10 minutes, also with the right code
  q = new URL(s.link.startPairing().uri).searchParams;
  for (let i = 0; i < 20; i++) await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: `wrong${i}` } });
  assert.strictEqual((await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c') } })).status, 429);
  clock += 5 * 60 * 1000 + 1;
  q = new URL(s.link.startPairing().uri).searchParams;
  clock += 5 * 60 * 1000 + 1;
  assert.strictEqual((await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c') } })).status, 410);
});

// ---- requests of a paired phone

test('a paired phone reaches the allowed engine calls with the local session; the device token stays here', async (t) => {
  const s = await paired(t);
  const hello = await request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.deepStrictEqual(hello.json, { pc_name: 'GEEKOM', version: '2.4.0', device_id: s.deviceId, signed_in: true, level: 'work', away: false, via_relay: false, via: 'home', direct: false, features: ['answer_reports'] });
  const r = await request(s.port, { path: '/api/v1/workspaces/?x=1', headers: { [DEVICE_HEADER]: s.token, accept: 'application/json', cookie: 'a=b', 'x-starkllm-calendar': 'gregory' } });
  assert.strictEqual(r.status, 200);
  const seen = s.engine.seen.at(-1);
  assert.strictEqual(seen.url, '/api/v1/workspaces/?x=1');
  assert.strictEqual(seen.headers.authorization, 'Bearer LOCAL-SESSION');
  assert.strictEqual(seen.headers[DEVICE_HEADER], undefined);
  assert.strictEqual(seen.headers.cookie, undefined);
  assert.strictEqual(seen.headers['x-starkllm-calendar'], 'gregory'); // the calendar chosen on the phone reaches the engine
});

test('without a device token nothing is forwarded', async (t) => {
  const s = await paired(t);
  for (const token of [undefined, 'not-a-token']) {
    const r = await request(s.port, { path: '/api/v1/workspaces/', headers: token ? { [DEVICE_HEADER]: token } : {} });
    assert.strictEqual(r.status, 401);
  }
  assert.strictEqual(s.engine.seen.length, 0);
});

test('calls outside the allow-list are refused, also with tricks in the path', async (t) => {
  const s = await paired(t);
  const refused = [
    ['GET', '/api/v1/system/backup/export'],
    ['POST', '/api/v1/auth/desktop-session'],
    ['POST', '/api/v1/system/protection/unlock'],
    ['DELETE', '/api/v1/workspaces/1'],
    ['GET', '/api/v1/documents/1/../../system/backup/export'],
    ['GET', '/api/v1/documents/1%2F..%2F..%2Fsystem'],
    ['GET', '/v1/models'],
    ['POST', '/mcp'],
    ['POST', '/api/v1/chat/models/pull'],
    ['DELETE', '/api/v1/chat/models/qwen2.5:3b'],
    ['POST', '/api/v1/voice/synthesize'],
  ];
  for (const [method, p] of refused) {
    const r = await request(s.port, { method, path: p, headers: { [DEVICE_HEADER]: s.token } });
    assert.strictEqual(r.status, 404, `${method} ${p}`);
  }
  assert.strictEqual(s.engine.seen.length, 0);
});

test('a chat request cannot choose an online provider, and the answer streams through', async (t) => {
  const s = await paired(t, {
    engine: (r, res) => {
      res.writeHead(200, { 'content-type': 'text/plain', 'x-sources-mode': 'documents' });
      res.write('Hello ');
      setTimeout(() => res.end('world'), 20);
    }
  });
  const body = { workspace_id: 3, message: 'Who is Effi?', provider: 'openai', api_key: 'sk-x', base_url: 'https://example.invalid/v1', use_knowledge_base: true };
  const r = await request(s.port, { method: 'POST', path: '/api/v1/chat/', headers: { [DEVICE_HEADER]: s.token, 'content-type': 'application/json' }, body });
  assert.strictEqual(r.text, 'Hello world');
  assert.strictEqual(r.headers['x-sources-mode'], 'documents');
  const sent = JSON.parse(s.engine.seen.at(-1).body);
  assert.deepStrictEqual(sent, { workspace_id: 3, message: 'Who is Effi?', use_knowledge_base: true });
});

test('a chat request may name the uploads it just showed (fresh_document_ids), in the engine\'s shape only', async (t) => {
  const s = await paired(t);
  const ask = async (ids) => {
    const body = { workspace_id: 3, message: 'What does it say?', fresh_document_ids: ids };
    assert.strictEqual((await sendAs(s.port, s.token, '/api/v1/chat/', body)).status, 200);
    return JSON.parse(s.engine.seen.at(-1).body);
  };
  const twenty = Array.from({ length: 20 }, (_, i) => i + 1);
  for (const ids of [[7], [12, 13], twenty, []]) {
    assert.deepStrictEqual(await ask(ids), { workspace_id: 3, message: 'What does it say?', fresh_document_ids: ids }, JSON.stringify(ids));
  }
  for (const ids of [[...twenty, 21], [0], [-4], [1.5], ['7'], [true], [null], [2 ** 60], 7, '7', { 0: 7 }, null]) {
    assert.deepStrictEqual(await ask(ids), { workspace_id: 3, message: 'What does it say?' }, JSON.stringify(ids));
  }
});

test('a phone never chooses the session; a 401 renews the local one', async (t) => {
  const s = await paired(t, { engine: (r, res) => { res.writeHead(401); res.end('{}'); } });
  const r = await request(s.port, { path: '/api/v1/auth/me', headers: { [DEVICE_HEADER]: s.token, authorization: 'Bearer USER-B' } });
  assert.strictEqual(s.engine.seen.at(-1).headers.authorization, 'Bearer LOCAL-SESSION');
  assert.strictEqual(r.status, 401);
  assert.strictEqual(s.calls.refresh, 1);
});

// what the phone writes on its connection, byte for byte, and what arrives at the engine's socket
async function raw(s, text) {
  const tls = require('node:tls').connect({ host: '127.0.0.1', port: s.port, rejectUnauthorized: false });
  let got = '';
  tls.on('data', (c) => { got += c; });
  tls.on('error', () => {});
  await new Promise((r) => tls.once('secureConnect', r));
  tls.write(text);
  await new Promise((r) => { const end = setTimeout(r, 700); tls.once('close', () => { clearTimeout(end); r(); }); });
  tls.destroy();
  return got;
}

test('one request of a phone is one request at the engine, with its length and nothing of the phone\'s framing', async (t) => {
  const net = require('node:net');
  const wire = [];
  const engine = net.createServer((c) => { let x = ''; wire.push(() => x); c.on('data', (d) => { x += d; if (/\r\n\r\n/.test(x)) setTimeout(() => c.end('HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: 2\r\n\r\n{}'), 100); }); c.on('error', () => {}); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  t.after(() => engine.close());
  const s = await paired(t, { engineUrl: `http://127.0.0.1:${engine.address().port}` });
  const second = 'DELETE /api/v1/settings/all HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer OWN\r\n\r\n';
  const chunk = `${second.length.toString(16)}\r\n${second}\r\n0\r\n\r\n`;
  const head = (m, p, more) => `${m} ${p} HTTP/1.1\r\nHost: x\r\n${DEVICE_HEADER}: ${s.token}\r\n${more}\r\n`;
  for (const text of [
    head('GET', '/api/v1/auth/me', 'Transfer-Encoding: chunked\r\n') + chunk,
    head('GET', '/api/v1/auth/me', `Content-Length: ${second.length}\r\n`) + second,
    head('DELETE', '/api/v1/chat/session/1', 'Transfer-Encoding: chunked\r\n') + chunk,
    head('DELETE', '/api/v1/chat/session/1', `Content-Length: ${second.length}\r\n`) + second,
  ]) {
    wire.length = 0;
    const answer = await raw(s, text);
    assert.ok(!wire.some((x) => x().includes('settings/all')), wire.map((x) => x()).join('|'));
    assert.match(answer, /^HTTP\/1\.1 400/);
    assert.equal(wire.length, 0, 'nothing is sent on');
  }
  for (const text of [head('PUT', '/api/v1/dashboard/deadlines/done', 'Content-Type: application/json\r\nTransfer-Encoding: chunked\r\n') + chunk,
    head('PUT', '/api/v1/dashboard/deadlines/done', `Content-Type: application/json\r\nContent-Length: ${second.length}\r\n`) + second]) {
    wire.length = 0;
    await raw(s, text);
    assert.equal(wire.length, 1);
    const at = wire[0]();
    const [top, ...rest] = at.split('\r\n\r\n');
    assert.match(top, new RegExp(`content-length: ${second.length}(\\r\\n|$)`, 'i'));
    assert.match(top, /connection: close/i);
    assert.ok(!/transfer-encoding/i.test(top) && !/Bearer OWN/.test(top));
    assert.equal(rest.join('\r\n\r\n'), second, 'the body, and nothing after it');
  }
  wire.length = 0;
  assert.match(await raw(s, head('GET', '/api/v1/auth/me', '')), /^HTTP\/1\.1 200/);
  assert.match(await raw(s, head('GET', '/api/v1/auth/me', 'Content-Length: 0\r\n')), /^HTTP\/1\.1 200/);
});

test('an answer that the engine breaks off ends at the phone as well', async (t) => {
  const net = require('node:net');
  let how = '';
  const engine = net.createServer((c) => {
    c.on('error', () => {});
    c.once('data', () => {
      const head = 'HTTP/1.1 200 OK\r\ncontent-type: application/json\r\n';
      if (how === 'chunked') { c.write(head + 'transfer-encoding: chunked\r\n\r\n5\r\nHello\r\n'); setTimeout(() => c.destroy(), 100); }
      if (how === 'half') { c.write(head + 'transfer-encoding: chunked\r\n\r\n5\r\nHello\r\n'); setTimeout(() => c.end(), 100); }
      if (how === 'reset') { c.write(head + 'content-length: 50\r\n\r\n{"models"'); setTimeout(() => (c.resetAndDestroy ? c.resetAndDestroy() : c.destroy()), 100); }
      if (how === 'nothing') setTimeout(() => c.destroy(), 100);
      if (how === 'silent') c.write(head + 'transfer-encoding: chunked\r\n\r\n5\r\nHello\r\n');
      if (how === 'whole') c.end(head + 'transfer-encoding: chunked\r\n\r\n5\r\nHello\r\n0\r\n\r\n');
      if (how === 'length') c.end(head + 'content-length: 2\r\n\r\n{}');
    });
  });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  t.after(() => engine.close());
  const s = await paired(t, { engineUrl: `http://127.0.0.1:${engine.address().port}` });
  const ask = (p, method = 'GET', body = null) => new Promise((resolve) => {
    const t0 = Date.now();
    let text = '';
    const done = (what) => resolve({ what, text, ms: Date.now() - t0 });
    const req = https.request({ host: '127.0.0.1', port: s.port, method, path: p, headers: { [DEVICE_HEADER]: s.token, ...(body ? { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) } : {}) }, rejectUnauthorized: false, agent: false }, (res) => {
      res.on('data', (c) => { text += c; });
      res.on('end', () => done(res.complete ? `whole ${res.statusCode}` : 'broken'));
      res.on('error', () => done('broken'));
      res.on('aborted', () => done('broken'));
    });
    req.on('error', () => done('broken'));
    req.setTimeout(6000, () => { req.destroy(); done('WAITED'); });
    req.end(body || undefined);
  });
  const chat = () => ask('/api/v1/chat/', 'POST', JSON.stringify({ workspace_id: 1, message: 'x' }));
  for (const [h, want, text] of [['chunked', 'broken', 'Hello'], ['half', 'broken', 'Hello'], ['nothing', 'whole 502', ''], ['whole', 'whole 200', 'Hello'], ['length', 'whole 200', '{}']]) {
    how = h;
    for (const call of [chat, () => ask('/api/v1/auth/me')]) {
      const r = await call();
      assert.equal(r.what, want, h);
      if (text) assert.equal(r.text, text, h);
      assert.ok(r.ms < 3000, `${h}: ${r.ms} ms`);
    }
  }
  for (const h of ['reset', 'nothing']) { how = h; assert.equal((await ask('/api/v1/chat/models')).what, 'whole 502', h); }
});

test('an engine that sends nothing any more does not keep the phone waiting for good', async () => {
  const { spawnSync } = require('node:child_process');
  const script = `
    const net = require('net'), https = require('https'), fs = require('fs'), os = require('os'), path = require('path');
    const { createPhoneLink, DEVICE_HEADER } = require('./phonelink'); const { createGuard } = require('./netguard');
    const engine = net.createServer((c) => { c.on('error', () => {}); c.once('data', () => c.write('HTTP/1.1 200 OK\\r\\ntransfer-encoding: chunked\\r\\n\\r\\n5\\r\\nHello\\r\\n')); });
    engine.listen(0, '127.0.0.1', async () => {
      const link = createPhoneLink({ dir: fs.mkdtempSync(path.join(os.tmpdir(), 'pl-')), guard: createGuard({ dir: null }), getApi: () => ({ url: 'http://127.0.0.1:' + engine.address().port, token: 'x' }), refreshToken: async () => {}, version: '1', pcName: 'x', interfaces: () => ({ w: [{ family: 'IPv4', address: '192.168.0.4', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', createConfirm: () => ({ ask: async () => 'allow', cancel() {}, current: () => null }), createHome: null });
      await link.setEnabled(true);
      const q = new URL(link.startPairing().uri).searchParams, port = link.status().port;
      const req = (p, method, headers, body, done) => { const r = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false }, (res) => { let x = ''; res.on('data', (c) => { x += c; }); res.on('end', () => done(x)); res.on('error', () => done('BROKEN ' + x)); }); r.on('error', () => done('BROKEN')); r.end(body); };
      req('/phone/v1/pair', 'POST', {}, JSON.stringify({ code: q.get('c'), name: 'x' }), (x) => {
        const t0 = Date.now();
        req('/api/v1/auth/me', 'GET', { [DEVICE_HEADER]: JSON.parse(x).token }, undefined, (y) => { console.log(y, Date.now() - t0); process.exit(0); });
      });
    });
    setTimeout(() => { console.log('WAITED'); process.exit(0); }, 5000);`;
  const r = spawnSync(process.execPath, ['-e', script], { cwd: path.join(__dirname, '..'), env: { ...process.env, STARKLLM_PHONE_SILENT_MS: '400' }, encoding: 'utf8', timeout: 20000 });
  assert.match(r.stdout, /^BROKEN Hello \d{3,4}\n$/, r.stdout + r.stderr);
});

test('a removed phone is refused at once', async (t) => {
  const s = await paired(t);
  s.link.removeDevice(s.deviceId);
  const r = await request(s.port, { path: '/api/v1/workspaces/', headers: { [DEVICE_HEADER]: s.token } });
  assert.strictEqual(r.status, 401);
  assert.deepStrictEqual(s.link.status().devices, []);
});

test('while StarkLLM is locked on the PC (app lock), a paired phone is refused with "pc-locked" and nothing is forwarded', async (t) => {
  let locked = true;
  const s = await paired(t, { link: { locked: () => locked } });
  const before = s.engine.seen.length;
  for (const p of ['/phone/v1/hello', '/phone/v1/status', '/api/v1/workspaces/']) {
    const r = await request(s.port, { path: p, headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
    assert.strictEqual(r.status, 423, p);
    assert.deepStrictEqual(r.json, { error: 'pc-locked' });
  }
  assert.strictEqual(s.engine.seen.length, before);
  locked = false;
  const r = await request(s.port, { path: '/api/v1/workspaces/', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.strictEqual(r.status, 200);
});

test('paired phones and the switch survive a restart of the app', async (t) => {
  const s = await paired(t);
  s.link.stop();
  const again = s.make();
  t.after(() => again.stop());
  await again.start();
  const st = again.status();
  assert.strictEqual(st.enabled, true);
  assert.strictEqual(st.listening, true);
  assert.strictEqual(st.fingerprint, s.pin);       // the same certificate: the phone's pin still fits
  const r = await request(st.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.strictEqual(r.status, 200);
});

// ---- the network layer

test('fully offline closes the phone link; connections are recorded as phone_link', async (t) => {
  const s = await paired(t);
  await request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token } });
  assert.ok(s.guard.localCounts().phone_link >= 2);   // the pairing and the paired phone (127.0.0.1 here: counted)
  s.guard.setOffline(true);
  await s.link.start();
  const st = s.link.status();
  assert.strictEqual(st.listening, false);
  assert.strictEqual(st.error, 'offline');
  assert.deepStrictEqual(s.link.startPairing(), { error: 'offline' });
  await assert.rejects(request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token } }));
  s.guard.setOffline(false);
  await s.link.start();
  assert.strictEqual(s.link.status().listening, true);
});

test('connections from outside the home network are closed before TLS', async (t) => {
  const s = await setup(t, { link: { remoteAllowed: () => false } });
  await s.link.setEnabled(true);
  await assert.rejects(request(s.link.status().port, { path: '/phone/v1/hello' }));
});

test('a recorded inbound connection from the home network names the phone link', () => {
  const guard = createGuard({ dir: null });
  const e = guard.inbound('phone_link', '::ffff:192.168.0.97', 'A paired phone on the home network (Settings > Phone)');
  assert.strictEqual(e.host, '192.168.0.97');
  assert.strictEqual(e.zone, 'lan');
  assert.strictEqual(e.method, 'IN');
  assert.strictEqual(e.feature, 'phone_link');
  guard.setOffline(true);
  assert.throws(() => guard.inbound('phone_link', '192.168.0.97'), { code: 'STARKLLM_OFFLINE' });
});

// ---- small parts

test('the allow-list', () => {
  assert.ok(isAllowed('POST', '/api/v1/chat/'));
  assert.ok(isAllowed('POST', '/api/v1/chat'));
  assert.ok(isAllowed('POST', '/api/v1/documents/12/upload'));
  // the quick look at a photo of a letter before it is sent (backend services/photo_quality.py): a small copy, at the level of sending
  assert.strictEqual(neededLevel('POST', '/api/v1/photo-quality/check'), 'work');
  assert.strictEqual(bodyLimit('/api/v1/photo-quality/check'), 1024 * 1024);
  assert.ok(!isAllowed('GET', '/api/v1/photo-quality/check') && !isAllowed('POST', '/api/v1/photo-quality/check/x'));
  assert.ok(isAllowed('GET', '/api/v1/dashboard/deadlines'));
  assert.ok(!isAllowed('GET', '/api/v1/chat/'));
  assert.ok(!isAllowed('POST', '/api/v1/documents/12/ingest-url'));     // makes the engine go online
  assert.ok(!isAllowed('GET', '/api/v1/dashboard/market-prices'));
  assert.ok(!isAllowed('PUT', '/api/v1/auth/instructions'));
});

test('the phone may report an answer and take the report back (level ask), nothing more of a message', () => {
  for (const m of ['PUT', 'DELETE']) assert.strictEqual(neededLevel(m, '/api/v1/chat/message/42/report'), 'ask', m);
  for (const m of ['GET', 'POST', 'PATCH']) assert.strictEqual(neededLevel(m, '/api/v1/chat/message/42/report'), null, m);
  for (const p of ['/api/v1/chat/message/42/report/', '/api/v1/chat/message/x/report', '/api/v1/chat/message/42/content',
    '/api/v1/chat/message/42/feedback', '/api/v1/chat/messages/42/report', `/api/v1/chat/message/${'9'.repeat(13)}/report`])
    assert.strictEqual(neededLevel('PUT', p), null, p);
  assert.strictEqual(neededLevel('PUT', `/api/v1/chat/message/${'9'.repeat(12)}/report`), 'ask');
  assert.strictEqual(bodyLimit('/api/v1/chat/message/42/report'), 1024 * 1024);
});

test('home addresses: private IPv4 only, home ranges first', () => {
  const list = homeAddresses({
    a: [{ family: 'IPv4', address: '172.20.0.1', internal: false }, { family: 'IPv6', address: 'fe80::1', internal: false }],
    b: [{ family: 'IPv4', address: '192.168.0.47', internal: false }, { family: 'IPv4', address: '127.0.0.1', internal: true }],
    c: [{ family: 'IPv4', address: '169.254.3.4', internal: false }, { family: 'IPv4', address: '85.1.2.3', internal: false }]
  });
  assert.deepStrictEqual(list, ['192.168.0.47', '172.20.0.1']);
});

test('home addresses leave out containers, virtual machines and VPNs, and are at most four', () => {
  const v4 = (address) => [{ family: 'IPv4', address, internal: false }];
  const list = homeAddresses({
    'docker0': v4('172.17.0.1'), 'br-1a2b3c': v4('192.168.112.1'), 'vEthernet (WSL)': v4('172.29.0.1'),
    'VirtualBox Host-Only Network': v4('192.168.56.1'), 'tailscale0': v4('100.64.0.1'),
    'WLAN': v4('192.168.0.47'), 'Ethernet': v4('10.0.0.5'), 'eth1': v4('10.0.1.5'), 'eth2': v4('10.0.2.5'), 'eth3': v4('10.0.3.5')
  });
  assert.deepStrictEqual(list, ['192.168.0.47', '10.0.0.5', '10.0.1.5', '10.0.2.5']);
});

test('the QR code of a pairing address is a square of a valid size', () => {
  const uri = 'starkllm://pair?v=1&n=GEEKOM&a=192.168.0.47%2C10.0.0.5&p=47615&f=' + 'A'.repeat(43) + '&c=' + 'B'.repeat(22);
  const m = qrMatrix(uri);
  assert.ok(m.length >= 21 && (m.length - 17) % 4 === 0);
  assert.ok(m.every((row) => row.length === m.length));
  // the three finder patterns
  for (const [r, c] of [[0, 0], [0, m.length - 7], [m.length - 7, 0]]) assert.strictEqual(m[r][c] && m[r + 6][c + 6] && !m[r + 1][c + 1], true);
});

// ---- what a phone may do (levels set in Settings > Phone)

test('a new phone may only "ask"; set to "work" it sends documents and marks deadlines done; not run actions on the PC', async (t) => {
  const s = await paired(t, { level: 'ask' });
  assert.strictEqual(s.link.status().devices[0].level, 'ask');
  s.link.setLevel(s.deviceId, 'work');
  const hello = await request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token } });
  assert.strictEqual(hello.json.level, 'work');
  for (const [method, p] of [['GET', '/api/v1/chat/models'], ['PUT', '/api/v1/dashboard/deadlines/done'], ['POST', '/api/v1/documents/1/upload'],
    ['GET', '/api/v1/dashboard/system-status'], ['POST', '/api/v1/voice/transcribe']]) {
    const r = await request(s.port, { method, path: p, headers: { [DEVICE_HEADER]: s.token, 'content-type': 'application/json' }, body: method === 'GET' ? null : '{}' });
    assert.strictEqual(r.status, 200, `${method} ${p}`);
  }
  const action = await request(s.port, { method: 'POST', path: '/phone/v1/actions/backup-now', headers: { [DEVICE_HEADER]: s.token } });
  assert.strictEqual(action.status, 403);
  assert.deepStrictEqual(action.json, { error: 'not-allowed', needs: 'manage', level: 'work' });
});

test('a phone set to "ask" can read and ask, but not change anything', async (t) => {
  const s = await paired(t);
  s.link.setLevel(s.deviceId, 'ask');
  const seenBefore = s.engine.seen.length;
  for (const [method, p] of [['POST', '/api/v1/documents/1/upload'], ['DELETE', '/api/v1/chat/session/4'], ['PUT', '/api/v1/dashboard/deadlines/done'], ['POST', '/api/v1/chat/save-partial']]) {
    const r = await request(s.port, { method, path: p, headers: { [DEVICE_HEADER]: s.token }, body: method === 'DELETE' ? null : '{}' });
    assert.strictEqual(r.status, 403, `${method} ${p}`);
    assert.strictEqual(r.json.needs, 'work');
  }
  assert.strictEqual(s.engine.seen.length, seenBefore);
  const ok = await request(s.port, { method: 'POST', path: '/api/v1/chat/', headers: { [DEVICE_HEADER]: s.token, 'content-type': 'application/json' }, body: { workspace_id: 1, message: 'x' } });
  assert.strictEqual(ok.status, 200);
});

test('the next 30 days reach a paired phone over the link only, and nothing once it is removed or the link is off', async (t) => {
  const s = await paired(t);
  s.link.setLevel(s.deviceId, 'ask');
  const ahead = (token) => request(s.port, { path: '/api/v1/brief/ahead?days=30', headers: token ? { [DEVICE_HEADER]: token } : {} });
  assert.strictEqual((await ahead(s.token)).status, 200);
  assert.strictEqual(s.engine.seen.at(-1).url, '/api/v1/brief/ahead?days=30');
  assert.strictEqual(s.engine.seen.at(-1).headers.authorization, 'Bearer LOCAL-SESSION');
  const seen = s.engine.seen.length;
  assert.strictEqual((await ahead(null)).status, 401); // no pairing, no list
  s.link.removeDevice(s.deviceId);
  assert.strictEqual((await ahead(s.token)).status, 401);
  await s.link.setEnabled(false);
  await assert.rejects(ahead(s.token)); // the link off: the port is closed
  assert.strictEqual(s.engine.seen.length, seen);
});

test('a phone set to "manage" runs the actions of the desktop app; the level survives a restart', async (t) => {
  const done = [];
  const s = await paired(t, { link: {
    pcStatus: () => ({ backup: { enabled: true, lastSuccess: 1700000000000 }, protection: { hasKey: true } }),
    actions: { 'backup-now': async () => { done.push('backup'); return { ok: true, file: 'x.starkbackup' }; }, 'go-offline': async () => { done.push('offline'); } }
  } });
  assert.deepStrictEqual(s.link.setLevel(s.deviceId, 'owner'), { error: 'bad-request' });
  s.link.setLevel(s.deviceId, 'manage');
  const st = await request(s.port, { path: '/phone/v1/status', headers: { [DEVICE_HEADER]: s.token } });
  assert.deepStrictEqual(st.json.actions, ['backup-now', 'go-offline']);
  assert.strictEqual(st.json.backup.enabled, true);
  assert.strictEqual(st.json.level, 'manage');
  const backup = await request(s.port, { method: 'POST', path: '/phone/v1/actions/backup-now', headers: { [DEVICE_HEADER]: s.token } });
  assert.deepStrictEqual(backup.json, { ok: true, action: 'backup-now', result: { ok: true, file: 'x.starkbackup' } });
  const unknown = await request(s.port, { method: 'POST', path: '/phone/v1/actions/format-disk', headers: { [DEVICE_HEADER]: s.token } });
  assert.strictEqual(unknown.status, 404);
  const offline = await request(s.port, { method: 'POST', path: '/phone/v1/actions/go-offline', headers: { [DEVICE_HEADER]: s.token } });
  assert.strictEqual(offline.status, 202);                  // answered first: going offline closes this link
  await new Promise((r) => setTimeout(r, 400));
  assert.deepStrictEqual(done, ['backup', 'offline']);
  s.link.stop();
  const again = s.make();
  t.after(() => again.stop());
  assert.strictEqual(again.status().devices[0].level, 'manage');
});

// Stop from a phone: POST chat/stop with the id the phone gave its question
const STOP_PATH = '/api/v1/chat/stop';
const sendAs = (port, token, p, body) => request(port, { method: 'POST', path: p, headers: { ...(token ? { [DEVICE_HEADER]: token } : {}), 'content-type': 'application/json' }, body });
async function secondPhone(s, name) {
  const q = new URL(s.link.startPairing().uri).searchParams;
  const r = await request(s.port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name } });
  return { token: r.json.token, deviceId: r.json.device_id };
}

test('a phone stops its own answer: the gate puts the device in front of the id, in the question and in the stop', async (t) => {
  const s = await paired(t);
  s.link.setLevel(s.deviceId, 'ask');
  const id = crypto.randomUUID();
  assert.strictEqual((await sendAs(s.port, s.token, '/api/v1/chat/', { workspace_id: 1, message: 'x', request_id: id })).status, 200);
  const asked = JSON.parse(s.engine.seen.at(-1).body);
  assert.deepStrictEqual(asked, { workspace_id: 1, message: 'x', request_id: `phone:${s.deviceId}:${id}` });
  assert.ok(asked.request_id.length <= 80, 'the engine takes at most 80 characters');
  // nothing but the id goes on to the engine
  assert.strictEqual((await sendAs(s.port, s.token, STOP_PATH, { request_id: id, chat_id: 7, user_id: 1 })).status, 200);
  assert.strictEqual(s.engine.seen.at(-1).url, STOP_PATH);
  assert.deepStrictEqual(JSON.parse(s.engine.seen.at(-1).body), { request_id: asked.request_id });
});

test('a phone cannot stop an answer of another phone or of the PC', async (t) => {
  const s = await paired(t);
  const other = await secondPhone(s, 'Phone B');
  assert.notStrictEqual(other.deviceId, s.deviceId);
  const id = 'same-id';   // also an id the PC's own page used
  await sendAs(s.port, s.token, '/api/v1/chat/', { workspace_id: 1, message: 'x', request_id: id });
  const first = JSON.parse(s.engine.seen.at(-1).body).request_id;
  await sendAs(s.port, other.token, STOP_PATH, { request_id: id });
  const theirs = JSON.parse(s.engine.seen.at(-1).body).request_id;
  assert.strictEqual(theirs, `phone:${other.deviceId}:${id}`);
  assert.ok(theirs !== first && theirs !== id);
  // the other phone's id spelled out, with its device in front
  const before = s.engine.seen.length;
  assert.strictEqual((await sendAs(s.port, other.token, STOP_PATH, { request_id: first })).status, 400);
  assert.strictEqual(s.engine.seen.length, before);
});

test('only a short id of letters, digits and dashes; an odd one stops nothing and leaves the question alone', async (t) => {
  const s = await paired(t);
  const before = s.engine.seen.length;
  const odd = ['', 'a'.repeat(37), 'a b', 'a:b', 'a/b', 'a_b', 'a.b', 'abc\n', '\u0661\u0662', 12, true, null, ['abc'], { a: 1 }, undefined];
  for (const id of odd) {
    const r = await sendAs(s.port, s.token, STOP_PATH, { request_id: id });
    assert.strictEqual(r.status, 400, JSON.stringify(id));
  }
  for (const body of ['', 'null', '[]', '"abc"', '{"request_id":']) assert.strictEqual((await sendAs(s.port, s.token, STOP_PATH, body)).status, 400, body);
  // a large body is cut off, as everywhere on the phone link
  await sendAs(s.port, s.token, STOP_PATH, { request_id: 'abc', more: 'x'.repeat(5000) }).then((r) => assert.strictEqual(r.status, 413), () => {});
  assert.strictEqual(s.engine.seen.length, before, 'nothing reached the engine');
  for (const id of odd) {
    assert.strictEqual((await sendAs(s.port, s.token, '/api/v1/chat/', { workspace_id: 1, message: 'x', request_id: id })).status, 200);
    assert.deepStrictEqual(JSON.parse(s.engine.seen.at(-1).body), { workspace_id: 1, message: 'x' });
  }
});

test('no stop without a pairing, after the removal, or with the account signed out', async (t) => {
  const sessions = new Map([['anna', 'ANNA-SESSION']]);
  const s = await setup(t, {
    link: { sessionFor: (u) => sessions.get(u) || null },
    engine: (r, res) => { res.writeHead(r.headers.authorization ? 200 : 401, { 'content-type': 'application/json' }); res.end('{}'); }
  });
  await s.link.setEnabled(true);
  const q = new URL(s.link.startPairing({ user: 'anna' }).uri).searchParams;
  const port = s.link.status().port;
  const { token, device_id: deviceId } = (await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' } })).json;
  assert.strictEqual((await sendAs(port, token, STOP_PATH, { request_id: 'abc' })).status, 200);
  assert.strictEqual(s.engine.seen.at(-1).headers.authorization, 'Bearer ANNA-SESSION');
  // signed out on the PC: another session of this PC is not used for it, the engine refuses
  sessions.delete('anna');
  assert.strictEqual((await sendAs(port, token, STOP_PATH, { request_id: 'abc' })).status, 401);
  assert.strictEqual(s.engine.seen.at(-1).headers.authorization, undefined);
  const before = s.engine.seen.length;
  for (const wrong of [null, 'not-a-token']) assert.strictEqual((await sendAs(port, wrong, STOP_PATH, { request_id: 'abc' })).status, 401);
  s.link.removeDevice(deviceId);
  assert.strictEqual((await sendAs(port, token, STOP_PATH, { request_id: 'abc' }).catch(() => ({ status: 401 }))).status, 401);
  assert.strictEqual(s.engine.seen.length, before);
});

test('levels of the allow-list', () => {
  assert.deepStrictEqual(LEVELS, ['ask', 'work', 'manage']);
  assert.strictEqual(neededLevel('POST', '/api/v1/chat/'), 'ask');
  // 'ask' is the lowest level: a paired phone has at least that one
  assert.strictEqual(neededLevel('POST', '/api/v1/chat/stop'), 'ask');
  for (const p of ['/api/v1/chat/stop/', '/api/v1/chat/stop/1', '/api/v1/chat/session/1/stop']) assert.strictEqual(neededLevel('POST', p), null, p);
  assert.strictEqual(neededLevel('GET', '/api/v1/chat/stop'), null);
  assert.strictEqual(neededLevel('POST', '/api/v1/voice/transcribe'), 'ask');
  assert.strictEqual(neededLevel('POST', '/api/v1/voice/again'), 'ask');
  assert.strictEqual(neededLevel('POST', '/api/v1/voice/done'), 'ask');
  // the languages a user speaks are changed on the PC only
  assert.strictEqual(neededLevel('PUT', '/api/v1/voice/languages'), null);
  assert.strictEqual(neededLevel('DELETE', '/api/v1/voice/languages'), null);
  assert.strictEqual(neededLevel('POST', '/api/v1/documents/3/upload'), 'work');
  assert.strictEqual(neededLevel('POST', '/api/v1/documents/3/upload-pages'), 'work');
  assert.strictEqual(neededLevel('GET', '/api/v1/documents/3/upload-pages'), null);
  assert.strictEqual(neededLevel('POST', '/api/v1/chat/save-partial'), 'work');
  assert.strictEqual(neededLevel('POST', '/api/v1/chat/models/pull'), null);
  assert.strictEqual(neededLevel('GET', '/api/v1/system/backup'), null);
});

test('the phone may read the morning brief and the hints, and change nothing of them', () => {
  assert.strictEqual(neededLevel('GET', '/api/v1/brief'), 'ask');
  assert.strictEqual(neededLevel('GET', '/api/v1/hints'), 'ask');
  assert.strictEqual(neededLevel('GET', '/api/v1/brief/ahead'), 'ask'); // the next 30 days, kept while the computer is off
  for (const p of ['/api/v1/brief/', '/api/v1/brief/1', '/api/v1/hints/', '/api/v1/briefs', '/api/v1/hintsx',
    '/api/v1/brief/ahead/', '/api/v1/brief/aheadx', '/api/v1/hints/ahead', '/api/v1/hints/off']) {
    assert.strictEqual(neededLevel('GET', p), null, p);
  }
  // a hint's choices, the switch and the memory stay on the PC
  assert.strictEqual(neededLevel('PUT', '/api/v1/hints/state'), null);
  assert.strictEqual(neededLevel('PUT', '/api/v1/hints/settings'), null);
  assert.strictEqual(neededLevel('POST', '/api/v1/hints/turn-back-on'), null);
  assert.strictEqual(neededLevel('POST', '/api/v1/brief'), null);
  assert.strictEqual(neededLevel('PUT', '/api/v1/brief/ahead'), null);
  // the two chat reads still pass after they were joined, and nothing next to them
  assert.strictEqual(neededLevel('GET', '/api/v1/chat/sessions/3'), 'ask');
  assert.strictEqual(neededLevel('GET', '/api/v1/chat/session/3'), 'ask');
  for (const p of ['/api/v1/chat/sessionss/3', '/api/v1/chat/session/', '/api/v1/chat/sessions/3/x']) {
    assert.strictEqual(neededLevel('GET', p), null, p);
  }
});

test('a phone paired before levels existed may "work"', async (t) => {
  const s = await paired(t);
  const file = path.join(s.dir, 'phone-link.json');
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  delete saved.devices[0].level;
  fs.writeFileSync(file, JSON.stringify(saved));
  s.link.stop();
  const again = s.make();
  t.after(() => again.stop());
  assert.strictEqual(again.status().devices[0].level, 'work');
});

// ---- a phone question stays on the PC (outside review 2026-11-19)

test('cloud models: the same rule as the engine', () => {
  for (const n of ['gpt-oss:120b-cloud', 'deepseek-v3.1:671b-cloud', 'qwen3-coder:cloud', 'library/kimi-k2:1t-cloud', 'GLM-4.6:CLOUD']) assert.strictEqual(isCloudModel(n), true, n);
  for (const n of ['qwen2.5:7b', 'nomic-embed-text', 'llama3.2:3b', '', null, 'cloudy-model:7b']) assert.strictEqual(isCloudModel(n), false, String(n));
});

test('a phone question cannot use web search or a cloud model, and the phone sees no cloud models', async (t) => {
  const s = await paired(t, {
    engine: (r, res) => {
      res.writeHead(200, { 'content-type': 'application/json' });
      if (r.url === '/api/v1/chat/models') return res.end(JSON.stringify({ models: ['qwen2.5:7b', 'gpt-oss:120b-cloud', 'nomic-embed-text', 'qwen3-coder:cloud'] }));
      return res.end('{"ok":true}');
    }
  });
  const h = { [DEVICE_HEADER]: s.token, 'content-type': 'application/json' };
  await request(s.port, { method: 'POST', path: '/api/v1/chat/', headers: h, body: { workspace_id: 1, message: 'x', use_web_search: true, provider: 'openai', api_key: 'k', base_url: 'https://x.invalid', extra_tools: [{ name: 'x' }], a_field_of_tomorrow: 1, model: 'qwen2.5:7b' } });
  assert.deepStrictEqual(JSON.parse(s.engine.seen.at(-1).body), { workspace_id: 1, message: 'x', model: 'qwen2.5:7b' });
  const before = s.engine.seen.length;
  const cloud = await request(s.port, { method: 'POST', path: '/api/v1/chat/', headers: h, body: { workspace_id: 1, message: 'x', model: 'gpt-oss:120b-cloud' } });
  assert.strictEqual(cloud.status, 403);
  assert.strictEqual(cloud.json.error, 'cloud-model-not-on-phone');
  assert.strictEqual(s.engine.seen.length, before);
  const list = await request(s.port, { path: '/api/v1/chat/models', headers: { [DEVICE_HEADER]: s.token } });
  assert.strictEqual(list.status, 200);
  assert.deepStrictEqual(list.json, { models: ['qwen2.5:7b', 'nomic-embed-text'] });
});

test('the engine is told that a request comes from a phone; the phone cannot take that back', async (t) => {
  const s = await paired(t);
  for (const extra of [{}, { 'x-starkllm-phone': '0' }]) {
    await request(s.port, { path: '/api/v1/workspaces/', headers: { [DEVICE_HEADER]: s.token, ...extra } });
    assert.strictEqual(s.engine.seen.at(-1).headers['x-starkllm-phone'], '1');
    await request(s.port, { method: 'POST', path: '/api/v1/chat/', headers: { [DEVICE_HEADER]: s.token, 'content-type': 'application/json', ...extra }, body: { workspace_id: 1, message: 'x' } });
    assert.strictEqual(s.engine.seen.at(-1).headers['x-starkllm-phone'], '1');
  }
});

test('requests through the phone link have size limits', async (t) => {
  assert.strictEqual(bodyLimit('/api/v1/documents/3/upload'), 110 * 1024 * 1024);
  assert.strictEqual(bodyLimit('/api/v1/documents/3/upload-pages'), 110 * 1024 * 1024);
  assert.strictEqual(bodyLimit('/api/v1/documents/3/upload-pages/x'), 1024 * 1024);
  assert.strictEqual(bodyLimit('/api/v1/voice/transcribe'), 25 * 1024 * 1024);
  assert.strictEqual(bodyLimit('/api/v1/dashboard/deadlines/done'), 1024 * 1024);
  const s = await paired(t);
  // a declared length over the limit is refused before anything reaches the engine
  const big = await new Promise((resolve) => {
    const req = https.request({ host: '127.0.0.1', port: s.port, method: 'POST', path: '/api/v1/voice/transcribe', headers: { [DEVICE_HEADER]: s.token, 'content-length': String(26 * 1024 * 1024) }, rejectUnauthorized: false, agent: false }, (res) => {
      res.resume();
      resolve(res.statusCode);
      req.destroy();
    });
    req.on('error', () => resolve('closed'));
    req.write('x');
  });
  assert.strictEqual(big, 413);
  assert.strictEqual(s.engine.seen.filter((r) => r.url === '/api/v1/voice/transcribe').length, 0);
  // a body without a declared length is counted
  const chunked = await new Promise((resolve) => {
    const req = https.request({ host: '127.0.0.1', port: s.port, method: 'PUT', path: '/api/v1/dashboard/deadlines/done', headers: { [DEVICE_HEADER]: s.token, 'transfer-encoding': 'chunked' }, rejectUnauthorized: false, agent: false }, (res) => {
      res.resume();
      resolve(res.statusCode);
    });
    req.on('error', () => resolve('closed'));
    const piece = Buffer.alloc(64 * 1024, 120);
    let n = 0;
    const more = () => {
      while (n < 40) {
        n += 1;
        if (!req.write(piece)) return req.once('drain', more);
      }
      req.end();
    };
    more();
  });
  assert.ok(chunked === 413 || chunked === 'closed', String(chunked));
  const done = s.engine.seen.filter((r) => r.url === '/api/v1/dashboard/deadlines/done');
  assert.ok(done.every((r) => r.body.length <= 1024 * 1024));
});

test('wrong passwords through the phone link block the address after five', async (t) => {
  const s = await paired(t, {
    engine: (r, res) => {
      res.writeHead(r.url === '/api/v1/auth/login' ? 401 : 200, { 'content-type': 'application/json' });
      res.end('{}');
    }
  });
  const h = { [DEVICE_HEADER]: s.token, 'content-type': 'application/json', authorization: 'Bearer x' };
  for (let i = 0; i < 5; i++) {
    const r = await request(s.port, { method: 'POST', path: '/api/v1/auth/login', headers: h, body: { username: 'anna', password: `guess${i}` } });
    assert.strictEqual(r.status, 401);
  }
  const blocked = await request(s.port, { method: 'POST', path: '/api/v1/auth/login', headers: h, body: { username: 'anna', password: 'guess5' } });
  assert.strictEqual(blocked.status, 429);
});

test('a device without a pairing is listed as refused, once per ten minutes', async (t) => {
  const s = await paired(t);
  const recorded = [];
  const record = s.guard.record;
  s.guard.record = (e) => {
    recorded.push(e);
    return record.call(s.guard, e);
  };
  for (let i = 0; i < 3; i++) await request(s.port, { path: '/api/v1/workspaces/', headers: { [DEVICE_HEADER]: 'not-a-token' } });
  const refused = recorded.filter((e) => e.feature === 'phone_link' && e.outcome === 'blocked');
  assert.strictEqual(refused.length, 1);
  assert.strictEqual(refused[0].error, 'not paired');
});

// ---- several accounts on one PC (owner, 22 Nov 2026)

test('a phone belongs to the account signed in on the PC when it paired, and uses only that session', async (t) => {
  const sessions = new Map([['anna', 'ANNA-SESSION'], ['ben', 'BEN-SESSION']]);
  const expired = [];
  const s = await setup(t, { link: { sessionFor: (u) => sessions.get(u) || null, sessionExpired: (u) => expired.push(u) } });
  s.api.token = null; // several accounts: no local user's session
  await s.link.setEnabled(true);
  const q = new URL(s.link.startPairing({ user: 'anna' }).uri).searchParams;
  const port = s.link.status().port;
  const r = await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' }, pin: q.get('f') });
  assert.strictEqual(r.status, 200);
  assert.strictEqual(s.link.status().devices[0].user, 'anna');
  const headers = { [DEVICE_HEADER]: r.json.token };
  const hello = await request(port, { path: '/phone/v1/hello', headers, pin: q.get('f') });
  assert.strictEqual(hello.json.signed_in, true);
  await request(port, { path: '/api/v1/workspaces/', headers, pin: q.get('f') });
  assert.strictEqual(s.engine.seen.at(-1).headers.authorization, 'Bearer ANNA-SESSION');
  // the account is no longer signed in on the PC: no other account's session is used
  sessions.delete('anna');
  const later = await request(port, { path: '/phone/v1/hello', headers, pin: q.get('f') });
  assert.strictEqual(later.json.signed_in, false);
});

test('an account with a half-space in its name: pairing, its session, a restart and signing out', async (t) => {
  const name = '\u0639\u0644\u06cc\u200c\u0631\u0636\u0627';
  const sessions = new Map([[name, 'ALI-SESSION'], ['\u0639\u0644\u06cc\u0631\u0636\u0627', 'OTHER-SESSION']]);
  const s = await setup(t, { link: { sessionFor: (u) => sessions.get(u) || null } });
  s.api.token = null;
  await s.link.setEnabled(true);
  const uri = s.link.startPairing({ user: name }).uri;
  assert.ok(/^[\x21-\x7e]+$/.test(uri) && !uri.includes('200C') && !uri.includes('%E2%80%8C'), 'the name is not in the QR code');
  const q = new URL(uri).searchParams;
  const port = s.link.status().port;
  const r = await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' }, pin: q.get('f') });
  assert.strictEqual(r.status, 200);
  assert.strictEqual(s.link.status().devices[0].user, name);
  const headers = { [DEVICE_HEADER]: r.json.token };
  await request(port, { path: '/api/v1/workspaces/', headers, pin: q.get('f') });
  const seen = s.engine.seen.at(-1).headers;
  assert.strictEqual(seen.authorization, 'Bearer ALI-SESSION');
  assert.ok(Object.values(seen).every((v) => /^[\x20-\x7e]*$/.test(String(v))), 'the name is in no header');
  s.link.stop();
  const again = s.make();
  t.after(() => again.stop());
  await again.setEnabled(true);
  assert.strictEqual(again.status().devices[0].user, name, 'kept as it is in the file');
  again.removeDevicesOf('\u0639\u0644\u06cc\u0631\u0636\u0627');
  assert.strictEqual(again.status().devices.length, 1);
  again.removeDevicesOf(name);
  assert.strictEqual(again.status().devices.length, 0);
});

test('a phone paired without an account uses the local user, as before', async (t) => {
  const s = await paired(t);
  const hello = await request(s.port, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: s.token }, pin: s.pin });
  assert.strictEqual(hello.json.signed_in, true);
  assert.strictEqual(s.link.status().devices[0].user, '');
});

test('a phone keeps its own sealed session after a restart, and loses its pairing when its account signs out', async (t) => {
  const seal = (x) => Buffer.from(`sealed:${x}`).toString('base64');
  const unseal = (x) => Buffer.from(x, 'base64').toString().replace(/^sealed:/, '');
  const lines = [];
  const s = await setup(t, { link: { seal, unseal, log: (line) => lines.push(line) } });
  s.api.token = null;
  await s.link.setEnabled(true);
  const q = new URL(s.link.startPairing({ user: 'anna', session: 'ANNA-PHONE-SESSION' }).uri).searchParams;
  const port = s.link.status().port;
  const r = await request(port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' }, pin: q.get('f') });
  assert.strictEqual(r.status, 200);
  const saved = fs.readFileSync(path.join(s.dir, 'phone-link.json'), 'utf8');
  assert.ok(!saved.includes('ANNA-PHONE-SESSION'), 'the session is not in the file as plain text');
  assert.ok(lines.some((l) => l.includes('sealed by the key store')) && !lines.some((l) => /Windows/.test(l)), 'the log names no system: this also runs on a Mac');
  s.link.stop();
  const again = s.make();
  t.after(() => again.stop());
  await again.setEnabled(true);
  const port2 = again.status().port;
  const headers = { [DEVICE_HEADER]: r.json.token };
  const hello = await request(port2, { path: '/phone/v1/hello', headers, pin: q.get('f') });
  assert.strictEqual(hello.json.signed_in, true);
  await request(port2, { path: '/api/v1/workspaces/', headers, pin: q.get('f') });
  assert.strictEqual(s.engine.seen.at(-1).headers.authorization, 'Bearer ANNA-PHONE-SESSION');
  again.removeDevicesOf('anna');
  assert.strictEqual(again.status().devices.length, 0);
  const gone = await request(port2, { path: '/phone/v1/hello', headers, pin: q.get('f') });
  assert.strictEqual(gone.status, 401);
});

test("the certificate does not name the computer: with TLS 1.2 it is sent in the clear", async (t) => {
  const s = await setup(t);
  await s.link.setEnabled(true);
  const cert = new crypto.X509Certificate(fs.readFileSync(path.join(s.dir, 'phone-link-cert.pem')));
  assert.strictEqual(cert.subject, 'CN=StarkLLM phone link');
});
