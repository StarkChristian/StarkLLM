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
    } catch (e) {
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
      } catch (e) {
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
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1',
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WatchedWebSocket }),
    createDirect, portMapper, directListenHost: '127.0.0.1'
  });
  t.after(() => { link.stop(); relayServer.close(); engine.close(); fs.rmSync(dir, { recursive: true, force: true }); });

  await link.setEnabled(true);
  const q = new URL(link.startPairing().uri).searchParams;
  const paired = await new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
      let text = ''; res.on('data', (c) => { text += c; }); res.on('end', () => resolve(JSON.parse(text)));
    });
    req.on('error', reject);
    req.end(JSON.stringify({ code: q.get('c'), name: 'Phone A' }));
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
