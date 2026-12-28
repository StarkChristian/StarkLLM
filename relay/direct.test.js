// Simulation of a phone away from home on one machine (docs/phone-away.md, "Direct connection"): the PC side
// (desktop/phonelink.js with phone-direct.js and phone-relay.js), a local relay (relay/server.js) and a fake phone that
// follows the Android app's rules (StarkApi.kt): direct first, the relay as the fallback, a quick switch when the direct
// way fails, a new try after a network change. The relay only ever sees encrypted bytes, also of the offer.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const https = require('https');
const net = require('net');
const tls = require('tls');
const { Duplex } = require('stream');
const WebSocket = require('ws');
const { createRelay } = require('./server');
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
const { createDirect, preamble, ACK } = require('../desktop/phone-direct');
const { createGuard } = require('../desktop/netguard');
const { fingerprintOf } = require('../desktop/selfcert');

const until = async (fn, ms = 5000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 50)); }
  return false;
};

// every byte that passes the relay, both ways (the relay's own view)
const seenByRelay = [];
class WatchedWebSocket extends WebSocket {
  send(data, ...rest) {
    if (typeof data !== 'string') seenByRelay.push(Buffer.from(data));
    return super.send(data, ...rest);
  }
}

function overTls(sock, pin, { method = 'GET', path: p = '/', headers = {}, body = null }) {
  return new Promise((resolve, reject) => {
    sock.once('secureConnect', () => {
      if (fingerprintOf(sock.getPeerCertificate(true).raw) !== pin) { sock.destroy(); reject(new Error('not the paired PC')); return; }
      const req = http.request({ method, path: p, headers, createConnection: () => sock }, (res) => {
        let text = '';
        res.on('data', (c) => { text += c; });
        res.on('end', () => resolve({ status: res.statusCode, json: text ? JSON.parse(text) : null }));
      });
      req.on('error', reject);
      req.end(body ? JSON.stringify(body) : undefined);
    });
    sock.once('error', reject);
  });
}

// the phone through the relay: a WebSocket, the pinned TLS inside it
function viaRelay(relayPort, id, pin, opts) {
  return new Promise((resolve, reject) => {
    const ws = new WatchedWebSocket(`ws://127.0.0.1:${relayPort}/v1/phone?id=${id}`);
    ws.on('unexpected-response', (_req, res) => reject(Object.assign(new Error(`relay ${res.statusCode}`), { status: res.statusCode })));
    ws.on('error', reject);
    ws.on('message', (data, binary) => {
      if (binary || JSON.parse(String(data)).type !== 'ready') return;
      const duplex = new Duplex({ read() {}, write(chunk, _enc, cb) { ws.send(chunk, { binary: true }, cb); } });
      ws.on('message', (d, bin) => { if (bin) duplex.push(d); });
      ws.on('close', () => duplex.push(null));
      overTls(tls.connect({ socket: duplex, rejectUnauthorized: false, servername: 'starkllm-relay' }), pin, opts)
        .then((r) => { ws.close(); resolve(r); }, reject);
    });
  });
}

// the phone directly: 68 bytes with its key, the PC's one byte, then the same pinned TLS
function viaDirect(plan, pin, opts, connectMs = 1500) {
  return new Promise((resolve, reject) => {
    const raw = net.connect({ host: plan.host, port: plan.port });
    const timer = setTimeout(() => { raw.destroy(); reject(Object.assign(new Error('direct: no connection in time'), { code: 'ETIMEDOUT' })); }, connectMs);
    raw.once('connect', () => raw.write(preamble(Buffer.from(plan.keyId, 'base64url'), Buffer.from(plan.key, 'base64url'))));
    raw.once('error', (e) => { clearTimeout(timer); reject(e); });
    raw.once('close', () => { clearTimeout(timer); reject(Object.assign(new Error('direct: closed'), { code: 'NO_ACK' })); });
    raw.once('data', (b) => {
      clearTimeout(timer);
      raw.removeAllListeners('close');
      if (b[0] !== ACK) { raw.destroy(); reject(new Error('direct: refused')); return; }
      overTls(tls.connect({ socket: raw, rejectUnauthorized: false, servername: 'starkllm-direct' }), pin, opts).then(resolve, reject);
    });
  });
}

// what StarkApi.kt does: the direct way when there is one, else the relay; after an answer through the relay, it asks
// the PC for a direct way (through the relay) and tries it once; a failed direct way falls back at once
function fakePhone({ relayPort, id, pin, token }) {
  const phone = { direct: null, tried: false, ways: [] };
  const headers = { [DEVICE_HEADER]: token };
  async function upgrade() {
    phone.tried = true;
    const offer = await viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/offer', headers });
    if (offer.status !== 200 || !offer.json.mapped) return false;
    const plan = { host: offer.json.mapped.host, port: offer.json.mapped.port, keyId: offer.json.key_id, key: offer.json.key };
    try {
      const hello = await viaDirect(plan, pin, { path: '/phone/v1/hello', headers });
      if (hello.status === 200 && hello.json.via === 'direct') { phone.direct = plan; return true; }
    } catch {
      // stays on the relay
    }
    return false;
  }
  phone.ask = async (p) => {
    if (phone.direct) {
      try {
        const r = await viaDirect(phone.direct, pin, { path: p, headers });
        phone.ways.push('direct');
        return r;
      } catch {
        phone.direct = null;           // dead: the relay at once, a new try later
      }
    }
    const r = await viaRelay(relayPort, id, pin, { path: p, headers });
    phone.ways.push('relay');
    if (!phone.tried) await upgrade();
    return r;
  };
  // Wi-Fi <-> mobile data: forget the direct way and try again
  phone.networkChanged = () => { phone.direct = null; phone.tried = false; };
  return phone;
}

test('simulation: direct on localhost first, the relay when the direct way is blocked, direct again after a network change', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'direct-sim-'));
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ ok: true, url: req.url })); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const { server: relayServer } = createRelay({ dataDir: path.join(dir, 'relay') });
  await new Promise((r) => relayServer.listen(0, '127.0.0.1', r));
  const relayPort = relayServer.address().port;
  // the home router of the simulation forwards its port on 127.0.0.1 (in real life: the router's public address)
  const router = { blocked: false, mapped: 0, removed: 0 };
  const portMapper = {
    map: async (p) => { router.mapped += 1; return router.blocked ? { error: 'unavailable' } : { protocol: 'test', externalHost: '127.0.0.1', externalPort: p }; },
    unmap: async () => { router.removed += 1; }
  };
  const link = createPhoneLink({
    dir: path.join(dir, 'pc'), guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }),
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', createHome: null,
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WatchedWebSocket }),
    createDirect, portMapper, directListenHost: '127.0.0.1'
  });
  t.after(() => { link.stop(); relayServer.close(); engine.close(); fs.rmSync(dir, { recursive: true, force: true }); });

  await link.setEnabled(true);
  link.setAway(true);   // the QR code names a relay id only with this on (registered before it is shown)
  const q = new URL((await link.preparePairing()).uri).searchParams;
  const paired = await new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
      let text = ''; res.on('data', (c) => { text += c; }); res.on('end', () => resolve(JSON.parse(text)));
    });
    req.on('error', reject);
    req.end(JSON.stringify({ code: q.get('c'), name: 'Phone A' })); allowWhenAsked(link).catch(reject);
  });
  link.setAway(true);
  link.setDeviceAway(paired.device_id, true);
  await link.setPortMap(true);
  assert.ok(await until(() => link.status().relay.state === 'online'), 'the PC is online at the relay');
  assert.strictEqual(link.status().direct.portMap.state, 'mapped');

  const phone = fakePhone({ relayPort, id: q.get('i'), pin: q.get('f'), token: paired.token });

  // 1. the first answer comes through the relay; then the phone gets the direct way through it and uses it
  const first = await phone.ask('/phone/v1/hello');
  assert.strictEqual(first.json.via, 'relay');
  assert.ok(phone.direct, 'a direct way was found');
  const second = await phone.ask('/phone/v1/hello');
  assert.strictEqual(second.json.via, 'direct');
  const ws = await phone.ask('/api/v1/workspaces/');
  assert.strictEqual(ws.json.url, '/api/v1/workspaces/');
  assert.deepStrictEqual(phone.ways, ['relay', 'direct', 'direct']);

  // 2. the direct way is blocked on the way (a network that drops it): the relay answers within the connect limit
  phone.direct = { ...phone.direct, host: '10.255.255.1' };
  let t0 = Date.now();
  const blocked = await phone.ask('/phone/v1/hello');
  const switchMs = Date.now() - t0;
  assert.strictEqual(blocked.json.via, 'relay');
  assert.ok(switchMs < 4000, `fell back to the relay in ${switchMs} ms`);
  t.diagnostic(`direct way blocked: the relay answered after ${switchMs} ms`);

  // 3. a network change: the phone tries the direct way again and gets it
  phone.networkChanged();
  assert.strictEqual((await phone.ask('/phone/v1/hello')).json.via, 'relay');
  assert.strictEqual((await phone.ask('/phone/v1/hello')).json.via, 'direct');

  // 4. the router port goes away (setting off): refused at once, the relay answers, no new direct way is offered
  await link.setPortMap(false);
  assert.strictEqual(router.removed, 1);
  t0 = Date.now();
  assert.strictEqual((await phone.ask('/phone/v1/hello')).json.via, 'relay');
  assert.ok(Date.now() - t0 < 4000);
  phone.networkChanged();
  assert.strictEqual((await phone.ask('/phone/v1/hello')).json.via, 'relay');
  assert.strictEqual(phone.direct, null);

  // 5. a router without UPnP: the same
  router.blocked = true;
  await link.setPortMap(true);
  assert.strictEqual(link.status().direct.portMap.state, 'unavailable');
  phone.networkChanged();
  assert.strictEqual((await phone.ask('/phone/v1/hello')).json.via, 'relay');
  assert.strictEqual(phone.direct, null);

  // the relay saw only encrypted bytes: no device token, no key, no address of the direct way, no question
  const all = Buffer.concat(seenByRelay);
  assert.ok(all.length > 1000, 'bytes passed the relay');
  for (const secret of [paired.token, 'direct/offer', '"mapped"', 'key_id', 'workspaces', DEVICE_HEADER]) {
    assert.strictEqual(all.indexOf(Buffer.from(secret)), -1, `the relay saw "${secret}"`);
  }
});

// ---------- IPv4 through NAT over UDP (desktop/udp-direct.js) ----------
const crypto = require('crypto');
const { createUdpEndpoint } = require('../desktop/udp-direct');
const { createFakeStun } = require('./lab/nat/fake-stun');

const loopback = (h) => h === '127.0.0.1';

// the phone's UDP way (Udp.kt / StarkApi.kt): its candidates from the STUN server, the session through the relay, probes,
// then the 68 bytes and the same pinned TLS over the stream; null when nothing came through in time
async function viaUdp({ relayPort, id, pin, headers, stun, offer, rewrite = (c) => c, punchMs = 2000 }) {
  const ep = createUdpEndpoint({ role: 'phone', stun, peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), punchMs, idleMs: 60000 });
  const session = crypto.randomBytes(8).toString('hex');
  const candidates = rewrite(await ep.candidates());
  const r = await viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/udp', headers, body: { key_id: offer.key_id, session, candidates } });
  if (r.status !== 200) { ep.stop(); return { ep, stream: null, answer: r }; }
  const stream = await ep.connect(session, { key: Buffer.from(offer.key, 'base64url'), candidates: rewrite(r.json.candidates) });
  if (!stream) { ep.stop(); return { ep, stream: null, answer: r }; }
  stream.write(preamble(Buffer.from(offer.key_id, 'base64url'), Buffer.from(offer.key, 'base64url')));
  const ack = await new Promise((resolve) => { stream.once('data', (b) => resolve(b[0])); stream.once('close', () => resolve(-1)); });
  if (ack !== ACK) { ep.stop(); return { ep, stream: null, answer: r }; }
  return { ep, stream, answer: r };
}

const askOver = (stream, pin, opts) => overTls(tls.connect({ socket: stream, rejectUnauthorized: false, servername: 'starkllm-direct' }), pin, opts);

test('simulation over UDP: candidates swapped inside the TLS through the relay, a direct stream, the relay when punching fails', async (t) => {
  seenByRelay.length = 0;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'udp-sim-'));
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ ok: true, url: req.url })); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const { server: relayServer } = createRelay({ dataDir: path.join(dir, 'relay'), directCheckMs: 50 });
  await new Promise((r) => relayServer.listen(0, '127.0.0.1', r));
  const relayPort = relayServer.address().port;
  const stunServer = createFakeStun();
  const stun = [{ host: '127.0.0.1', port: await stunServer.listen(0, '127.0.0.1') }];
  const link = createPhoneLink({
    dir: path.join(dir, 'pc'), guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }),
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', createHome: null,
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WatchedWebSocket }),
    createDirect: (o) => createDirect({ ...o, stun, udpPeerAllowed: loopback, interfaces: () => ({}) })
  });
  t.after(() => { link.stop(); relayServer.close(); engine.close(); stunServer.close(); fs.rmSync(dir, { recursive: true, force: true }); });

  await link.setEnabled(true);
  link.setAway(true);   // the QR code names a relay id only with this on (registered before it is shown)
  const q = new URL((await link.preparePairing()).uri).searchParams;
  const paired = await new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
      let text = ''; res.on('data', (c) => { text += c; }); res.on('end', () => resolve(JSON.parse(text)));
    });
    req.on('error', reject);
    req.end(JSON.stringify({ code: q.get('c'), name: 'Phone U' })); allowWhenAsked(link).catch(reject);
  });
  link.setAway(true);
  link.setDeviceAway(paired.device_id, true);
  assert.ok(await until(() => link.status().relay.state === 'online'), 'the PC is online at the relay');
  assert.strictEqual(link.status().direct.udp, true);
  const id = q.get('i');
  const pin = q.get('f');
  const headers = { [DEVICE_HEADER]: paired.token };

  // 1. the offer through the relay names the UDP way; the punch works; hello and an engine call come directly
  const offer = (await viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/offer', headers })).json;
  assert.strictEqual(offer.udp, true);
  const t0 = Date.now();
  const u1 = await viaUdp({ relayPort, id, pin, headers, stun, offer });
  assert.ok(u1.stream, 'a direct stream over UDP');
  t.diagnostic(`udp: candidates swapped and the stream up after ${Date.now() - t0} ms`);
  const hello = await askOver(u1.stream, pin, { path: '/phone/v1/hello', headers });
  assert.strictEqual(hello.status, 200);
  assert.strictEqual(hello.json.via, 'direct');
  u1.ep.stop();
  const u2 = await viaUdp({ relayPort, id, pin, headers, stun, offer });
  const ws = await askOver(u2.stream, pin, { path: '/api/v1/workspaces/', headers });
  assert.strictEqual(ws.json.url, '/api/v1/workspaces/');
  u2.ep.stop();

  // 2. a key of the offer is needed, and only this phone's: a made-up key id is refused before any probe
  const bad = await viaUdp({ relayPort, id, pin, headers, stun, offer: { ...offer, key_id: crypto.randomBytes(8).toString('base64url') } });
  assert.strictEqual(bad.stream, null);
  assert.strictEqual(bad.answer.status, 400);
  assert.strictEqual(bad.answer.json.error, 'bad-key');

  // 2b. a session id counts once, and the PC never takes its own addresses as the phone's
  {
    const ep = createUdpEndpoint({ role: 'phone', stun, peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
    const session = crypto.randomBytes(8).toString('hex');
    const candidates = await ep.candidates();
    const ask = (body) => viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/udp', headers, body: { key_id: offer.key_id, ...body } });
    const first = await ask({ session, candidates });
    assert.strictEqual(first.status, 200);
    const again = await ask({ session, candidates });
    assert.strictEqual(again.status, 400);
    assert.strictEqual(again.json.error, 'bad-session');
    const self = await ask({ session: crypto.randomBytes(8).toString('hex'), candidates: first.json.candidates });
    assert.strictEqual(self.status, 400);
    assert.strictEqual(self.json.error, 'bad-address');
    ep.stop();
  }

  // 3. punching fails (as behind a symmetric or carrier NAT: the probes of both sides go to ports nobody answers):
  //    no stream after the punch time, and the relay answers the same request at once
  const hole = require('dgram').createSocket('udp4');
  await new Promise((r) => hole.bind(0, '127.0.0.1', r));
  const away = (list) => list.map((c) => ({ ...c, port: hole.address().port }));
  const t1 = Date.now();
  const failed = await viaUdp({ relayPort, id, pin, headers, stun, offer, rewrite: away, punchMs: 1500 });
  assert.strictEqual(failed.stream, null);
  const back = await viaRelay(relayPort, id, pin, { path: '/phone/v1/hello', headers });
  const fallbackMs = Date.now() - t1;
  assert.strictEqual(back.json.via, 'relay');
  assert.ok(fallbackMs < 4000, `the relay answered ${fallbackMs} ms after the punch began`);
  t.diagnostic(`udp punching failed: the relay answered after ${fallbackMs} ms`);
  hole.close();

  // 4. the switch on the relay (relay/relay-direct off): no new direct way within its check time, the relay answers,
  //    and a direct stream that is already up keeps working; "on" brings the offer back
  const running = await viaUdp({ relayPort, id, pin, headers, stun, offer });
  assert.ok(running.stream);
  const offFile = path.join(dir, 'relay', 'direct-off');
  fs.writeFileSync(offFile, '');
  assert.ok(await until(() => link.status().direct.relayAllows === false), 'the PC heard "off" from the relay');
  const refused = await viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/offer', headers });
  assert.strictEqual(refused.status, 409);
  assert.strictEqual(refused.json.error, 'direct-off');
  const noUdp = await viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/udp', headers, body: { key_id: offer.key_id, session: crypto.randomBytes(8).toString('hex'), candidates: [{ host: '127.0.0.1', port: 40000 }] } });
  assert.strictEqual(noUdp.status, 409);
  const viaRelayNow = await viaRelay(relayPort, id, pin, { path: '/phone/v1/hello', headers });
  assert.strictEqual(viaRelayNow.json.via, 'relay');
  assert.strictEqual(viaRelayNow.json.direct, false, 'hello tells the phone that no direct way is offered');
  const stillUp = await askOver(running.stream, pin, { path: '/phone/v1/hello', headers });
  assert.strictEqual(stillUp.status, 200, 'the running direct connection was not cut');
  assert.strictEqual(stillUp.json.via, 'direct');
  running.ep.stop();
  fs.rmSync(offFile);
  assert.ok(await until(() => link.status().direct.relayAllows === true), 'the PC heard "on" again');
  const back2 = await viaRelay(relayPort, id, pin, { method: 'POST', path: '/phone/v1/direct/offer', headers });
  assert.strictEqual(back2.status, 200);

  // the relay saw only encrypted bytes: no token, key, session, candidate port or question
  const all = Buffer.concat(seenByRelay);
  for (const secret of [paired.token, offer.key, offer.key_id, 'candidates', 'direct/udp', 'workspaces', String(stun[0].port)]) {
    assert.strictEqual(all.indexOf(Buffer.from(secret)), -1, `the relay saw "${secret}"`);
  }
});
