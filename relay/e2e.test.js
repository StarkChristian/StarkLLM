// A phone away from home reaches its PC through the relay (docs/phone-away.md), end to end:
// relay/server.js + desktop/phone-relay.js + desktop/phonelink.js + a phone that pins the PC's certificate.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const tls = require('tls');
const { Duplex } = require('stream');
const WebSocket = require('ws');
const { createRelay, LIMITS } = require('./server');
const { createPhoneLink, DEVICE_HEADER } = require('../desktop/phonelink');

// pairing waits for "Allow" on the computer (desktop/pair-confirm.js): here the test allows it
async function allowWhenAsked(link) {
  for (let i = 0; i < 500; i++) {
    const r = link.status().pairRequest;
    if (r) return link.answerPairing(r.id, true);
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  throw new Error('no pairing request');
}
const { createRelayClient } = require('../desktop/phone-relay');
const { createGuard } = require('../desktop/netguard');
const { fingerprintOf } = require('../desktop/selfcert');

const until = async (fn, ms = 5000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 50)); }
  return false;
};

// the phone: a WebSocket to the relay, TLS inside it with the pinned certificate, one HTTP request
function phoneRequest(relayPort, id, pin, { method = 'GET', path: p = '/', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(`ws://127.0.0.1:${relayPort}/v1/phone?id=${id}`);
    ws.on('unexpected-response', (_req, res) => reject(Object.assign(new Error(`relay ${res.statusCode}`), { status: res.statusCode })));
    ws.on('error', reject);
    ws.on('close', (code) => reject(Object.assign(new Error(`closed ${code}`), { code })));
    ws.on('message', (data, binary) => {
      if (binary || JSON.parse(String(data)).type !== 'ready') return;
      const duplex = new Duplex({
        read() {},
        write(chunk, _enc, cb) { ws.send(chunk, { binary: true }, cb); },
      });
      ws.on('message', (d, bin) => { if (bin) duplex.push(d); });
      ws.on('close', () => duplex.push(null));
      const sock = tls.connect({ socket: duplex, rejectUnauthorized: false, servername: 'starkllm-relay' });
      sock.on('secureConnect', () => {
        if (fingerprintOf(sock.getPeerCertificate(true).raw) !== pin) { reject(new Error('pin')); sock.destroy(); return; }
        const req = http.request({ method, path: p, headers, createConnection: () => sock }, (res) => {
          let text = '';
          res.on('data', (c) => { text += c; });
          res.on('end', () => { resolve({ status: res.statusCode, json: text ? JSON.parse(text) : null }); ws.close(); });
        });
        req.on('error', reject);
        req.end(body ? JSON.stringify(body) : undefined);
      });
      sock.on('error', reject);
    });
  });
}

test('a phone allowed away from home reaches its PC through the relay; others do not', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ ok: true, url: req.url, auth: req.headers.authorization || '' })); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const { server: relayServer } = createRelay({ dataDir: path.join(dir, 'relay') });
  await new Promise((r) => relayServer.listen(0, '127.0.0.1', r));
  const relayPort = relayServer.address().port;
  const guard = createGuard({ dir: null });
  const link = createPhoneLink({
    dir: path.join(dir, 'pc'), guard, getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }),
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', createHome: null,
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WebSocket }),
  });
  t.after(() => { link.stop(); relayServer.close(); engine.close(); fs.rmSync(dir, { recursive: true, force: true }); });

  await link.setEnabled(true);
  // "Phones away from home" off: the QR code names no relay (the PC does not contact it)
  assert.strictEqual(new URL(link.startPairing().uri).searchParams.get('i'), null);
  assert.strictEqual(new URL((await link.preparePairing()).uri).searchParams.get('i'), null);
  // on: the pairing's id is registered at the relay before the QR code names it
  link.setAway(true);
  const q = new URL((await link.preparePairing()).uri).searchParams;
  assert.strictEqual(q.get('r'), `ws://127.0.0.1:${relayPort}`);
  const id = q.get('i');
  assert.match(id, /^[A-Za-z0-9_-]{22}$/);
  // pairing at home (the phone link's own port)
  const https = require('https');
  const paired = await new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
      let text = ''; res.on('data', (c) => { text += c; }); res.on('end', () => resolve(JSON.parse(text)));
    });
    req.on('error', reject);
    req.end(JSON.stringify({ code: q.get('c'), name: 'Phone A' })); allowWhenAsked(link).catch(reject);
  });
  const headers = { [DEVICE_HEADER]: paired.token };

  // this phone is not allowed away from home yet: the PC is not at the relay with its id
  await assert.rejects(phoneRequest(relayPort, id, q.get('f'), { path: '/phone/v1/hello', headers }), (e) => e.status === 404);

  // on for the PC, but not for this phone: the PC does not even connect to the relay
  link.setAway(true);
  link.setDeviceAway(paired.device_id, false);
  assert.strictEqual(link.status().relay.state, 'off');
  link.setDeviceAway(paired.device_id, true);
  assert.ok(await until(() => link.status().relay.state === 'online'), 'the PC is online at the relay');

  const hello = await phoneRequest(relayPort, id, q.get('f'), { path: '/phone/v1/hello', headers });
  assert.strictEqual(hello.status, 200);
  assert.strictEqual(hello.json.via_relay, true);
  assert.strictEqual(hello.json.away, true);
  const ws = await phoneRequest(relayPort, id, q.get('f'), { path: '/api/v1/workspaces/', headers });
  assert.strictEqual(ws.json.url, '/api/v1/workspaces/');

  // pairing never through the relay
  const pair = await phoneRequest(relayPort, id, q.get('f'), { method: 'POST', path: '/phone/v1/pair', body: { code: 'x', name: 'y' } });
  assert.strictEqual(pair.status, 403);

  // the phone is no longer allowed away from home: refused at once
  link.setDeviceAway(paired.device_id, false);
  assert.ok(await until(async () => {
    try { await phoneRequest(relayPort, id, q.get('f'), { path: '/phone/v1/hello', headers }); return false; } catch (e) { return e.status === 404; }
  }, 15000), 'the relay no longer reaches this PC');
});

test('another PC cannot take an id that is registered', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  const { server } = createRelay({ dataDir: dir });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  t.after(() => { server.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const port = server.address().port;
  const connect = (key) => new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/v1/pc?id=AAAAAAAAAAAAAAAAAAAAAA`);
    ws.on('open', () => ws.send(JSON.stringify({ type: 'auth', key })));
    ws.on('message', (d) => { if (JSON.parse(String(d)).type === 'hello') { resolve('hello'); ws.close(); } });
    ws.on('close', (code) => resolve(code));
  });
  assert.strictEqual(await connect('k'.repeat(43)), 'hello');
  assert.strictEqual(await connect('z'.repeat(43)), 4403);
  assert.strictEqual(await connect('k'.repeat(43)), 'hello');
});

// docs/design/phone-anywhere.md 5.1: every pairing has a relay id of its own; older pairings share the PC's older id
test('relay ids per phone: a removed phone is refused at the relay, an id takes only its own phone', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end('{"ok":true}'); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  // every pairing registers its id before its QR code is shown: more new ids from this one address than a minute allows
  const perAddress = LIMITS.registrationsPerAddress;
  LIMITS.registrationsPerAddress = 20;
  t.after(() => { LIMITS.registrationsPerAddress = perAddress; });
  const { server: relayServer } = createRelay({ dataDir: path.join(dir, 'relay') });
  await new Promise((r) => relayServer.listen(0, '127.0.0.1', r));
  const relayPort = relayServer.address().port;
  const makeLink = () => createPhoneLink({
    dir: path.join(dir, 'pc'), guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }),
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', createHome: null,
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WebSocket }),
  });
  let link = makeLink();
  t.after(() => { link.stop(); relayServer.close(); engine.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  await link.setEnabled(true);
  const https = require('https');
  const pairPhone = async (name) => {
    const q = new URL((await link.preparePairing()).uri).searchParams;
    const paired = await new Promise((resolve, reject) => {
      const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
        let text = ''; res.on('data', (c) => { text += c; }); res.on('end', () => resolve(JSON.parse(text)));
      });
      req.on('error', reject);
      req.end(JSON.stringify({ code: q.get('c'), name })); allowWhenAsked(link).catch(reject);
    });
    return { id: q.get('i'), pin: q.get('f'), device: paired.device_id, headers: { [DEVICE_HEADER]: paired.token } };
  };
  link.setAway(true);
  const a = await pairPhone('Phone A');
  const b = await pairPhone('Phone B');
  assert.notStrictEqual(a.id, b.id, 'each pairing has its own relay id');
  link.setAway(true);
  link.setDeviceAway(a.device, true);
  link.setDeviceAway(b.device, true);
  const hello = (phone, id = phone.id) => phoneRequest(relayPort, id, phone.pin, { path: '/phone/v1/hello', headers: phone.headers });
  const refusedAtRelay = (phone, id) => until(async () => {
    try { await hello(phone, id); return false; } catch (e) { return e.status === 404; }
  }, 15000);
  assert.ok(await until(async () => { try { return (await hello(a)).status === 200 && (await hello(b)).status === 200; } catch { return false; } }));
  assert.strictEqual((await hello(a)).json.via, 'relay');

  // A's id with B's token: refused on the PC, and the connection closed
  const wrong = await hello(b, a.id).then((r) => r.status, (e) => e.message);
  assert.ok(wrong === 403 || /closed|socket|ECONNRESET/.test(String(wrong)), `refused: ${wrong}`);

  // B may no longer come from outside: its id is gone from the relay at once; A keeps working
  link.setDeviceAway(b.device, false);
  assert.ok(await refusedAtRelay(b), 'B is refused at the relay');
  assert.strictEqual((await hello(a)).status, 200);
  // B is removed for good: nothing changes for A
  link.removeDevice(b.device);
  assert.ok(await refusedAtRelay(b));
  assert.strictEqual((await hello(a)).status, 200);

  // a pairing's id is registered at the relay right away (here "away" is on for the PC, but not yet for this phone):
  // no other PC can take it later
  const d = await pairPhone('Phone D');
  const savedOf = () => JSON.parse(fs.readFileSync(path.join(dir, 'pc', 'phone-link.json'), 'utf8')).devices.find((x) => x.id === d.device);
  assert.ok(await until(() => savedOf().relay.registered === true), 'registered when pairing');
  const takeover = await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${relayPort}/v1/pc?id=${d.id}`);
    ws.on('open', () => ws.send(JSON.stringify({ type: 'auth', key: 'z'.repeat(43) })));
    ws.on('message', () => { resolve('hello'); ws.close(); });
    ws.on('close', (code) => resolve(code));
  });
  assert.strictEqual(takeover, 4403, 'the id belongs to this PC');
  await assert.rejects(hello(d), (e) => e.status === 404, 'not reachable before the phone is allowed away from home');
  link.setDeviceAway(d.device, true);
  assert.ok(await until(async () => { try { return (await hello(d)).status === 200; } catch { return false; } }));
  link.removeDevice(d.device);

  // an older pairing (before ids per phone): it uses the PC's shared id, which takes no phone with an id of its own
  const c = await pairPhone('Phone C');
  link.stop();
  const file = path.join(dir, 'pc', 'phone-link.json');
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  const shared = { id: 'SharedOlderPairingId_x', key: 'k'.repeat(43) };
  saved.relay = shared;
  for (const d of saved.devices) if (d.id === c.device) { delete d.relay; d.away = true; }
  fs.writeFileSync(file, JSON.stringify(saved));
  link = makeLink();
  await link.setEnabled(true);
  assert.ok(await until(async () => { try { return (await hello(c, shared.id)).status === 200; } catch { return false; } }), 'the older pairing works on the shared id');
  assert.strictEqual((await hello(a)).status, 200);
  const other = await hello(a, shared.id).then((r) => r.status, (e) => e.message);
  assert.ok(other === 403 || /closed|socket|ECONNRESET/.test(String(other)), `a phone with its own id is refused on the shared id: ${other}`);

  // the older pairing moves to an id of its own without pairing again: hello names it once the relay has it, the shared
  // id takes the phone until it comes on its own id, then the shared id takes it no more and closes
  const savedC = () => JSON.parse(fs.readFileSync(file, 'utf8')).devices.find((x) => x.id === c.device);
  let told;
  assert.ok(await until(async () => { try { told = (await hello(c, shared.id)).json.relay_id; return Boolean(told); } catch { return false; } }), 'hello names its own id');
  assert.strictEqual(told, savedC().relay.id);
  assert.notStrictEqual(told, shared.id);
  assert.strictEqual(savedC().relay.moving, true);
  assert.strictEqual((await hello(a)).json.relay_id, undefined, 'a phone that has its own id is told nothing');
  const onOwn = await hello(c, told);
  assert.strictEqual(onOwn.status, 200);
  assert.strictEqual(onOwn.json.relay_id, undefined, 'moved: nothing more to tell');
  assert.ok(await until(() => savedC().relay.moving === undefined), 'the move is over');
  assert.ok(await refusedAtRelay(c, shared.id), 'no older phone left: the shared id is closed');
  assert.strictEqual((await hello(c, told)).status, 200);
  assert.strictEqual((await hello(a)).status, 200);
  // the phone leaves: its own id closes as for any pairing
  link.setDeviceAway(c.device, false);
  assert.ok(await refusedAtRelay(c, told), 'its own id is closed');
  assert.strictEqual((await hello(a)).status, 200);
});
