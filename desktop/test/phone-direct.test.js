// Phones away from home, the direct way (phone-direct.js, port-map.js and their part in phonelink.js;
// docs/phone-away.md). The whole way with the relay as the fallback is simulated in relay/direct.test.js.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const tls = require('tls');
const http = require('http');
const https = require('https');
const { EventEmitter } = require('events');
const { createDirect, preamble, isGlobalV6, isPublicV4, globalV6Addresses, PREAMBLE, ACK } = require('../phone-direct');
const { createPortMapper, controlOf, gatewayGuesses, request: routerRequest } = require('../port-map');
const { createPhoneLink, DEVICE_HEADER } = require('../phonelink');
const { createGuard } = require('../netguard');
const { fingerprintOf } = require('../selfcert');

const until = async (fn, ms = 5000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 25)); }
  return false;
};

// the phone's side of a direct connection: the 68 bytes, the PC's one byte, then TLS with the pinned certificate
function directConnect(host, port, { keyId, key, pin, bytes = null, extra = null }) {
  return new Promise((resolve, reject) => {
    const raw = net.connect({ host, port });
    let acked = false;
    raw.once('connect', () => {
      raw.write(bytes || preamble(Buffer.from(keyId, 'base64url'), Buffer.from(key, 'base64url')));
      if (extra) raw.write(extra);
    });
    raw.on('error', (e) => { if (!acked) reject(e); });
    raw.on('close', () => { if (!acked) reject(Object.assign(new Error('closed without an answer'), { code: 'NO_ACK' })); });
    raw.once('data', (b) => {
      if (b[0] !== ACK || b.length !== 1) { raw.destroy(); reject(new Error('unexpected answer')); return; }
      acked = true;
      const sock = tls.connect({ socket: raw, rejectUnauthorized: false, servername: 'starkllm-direct' });
      sock.once('secureConnect', () => {
        if (fingerprintOf(sock.getPeerCertificate(true).raw) !== pin) { sock.destroy(); reject(new Error('not the paired PC')); return; }
        resolve(sock);
      });
      sock.once('error', reject);
    });
  });
}

function overSocket(sock, { method = 'GET', path: p = '/', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const req = http.request({ method, path: p, headers, createConnection: () => sock }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => { let json = null; try { json = JSON.parse(text); } catch { /* not json */ } resolve({ status: res.statusCode, json }); });
    });
    req.on('error', reject);
    req.end(body ? JSON.stringify(body) : undefined);
  });
}

function homeRequest(port, { method = 'GET', path: p = '/', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => { let json = null; try { json = JSON.parse(text); } catch { /* not json */ } resolve({ status: res.statusCode, json }); });
    });
    req.on('error', reject);
    req.end(body ? JSON.stringify(body) : undefined);
  });
}

// ---- the 68 bytes

test('the phone and the PC build the same 68 bytes (the vector is also in the Android tests)', () => {
  const keyId = Buffer.from([1, 2, 3, 4, 5, 6, 7, 8]);
  const key = Buffer.from([...Array(32).keys()]);
  const b = preamble(keyId, key, 1764000000000, Buffer.alloc(16, 0xaa));
  assert.strictEqual(b.length, PREAMBLE);
  assert.strictEqual(b.toString('hex'), '534c443101020304050607080000019ab697e800aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6b2a268ac92061ba1b7f82139e75651b1f06eee8f5a8d46fa6078e0d8ed8672f');
});

test('a key belongs to one phone; a replay, an old time, a wrong key or an expired key is refused', () => {
  let t = 1764000000000;
  const d = createDirect({ guard: createGuard({ dir: null }), now: () => t, onSocket: () => {} });
  const a = d.issue('phone-a');
  const id = Buffer.from(a.key_id, 'base64url');
  const key = Buffer.from(a.key, 'base64url');
  assert.strictEqual(id.length, 8);
  assert.strictEqual(key.length, 32);
  const one = preamble(id, key, t);
  assert.strictEqual(d.verify(one), 'phone-a');
  assert.strictEqual(d.verify(one), null, 'the same bytes a second time');
  assert.strictEqual(d.verify(preamble(id, key, t - 3 * 60 * 1000)), null, 'three minutes old');
  assert.strictEqual(d.verify(preamble(id, Buffer.alloc(32, 7), t)), null, 'another key');
  assert.strictEqual(d.verify(preamble(Buffer.alloc(8, 9), key, t)), null, 'an unknown key id');
  const broken = preamble(id, key, t);
  broken[40] ^= 1;
  assert.strictEqual(d.verify(broken), null, 'a changed byte');
  assert.strictEqual(d.verify(Buffer.alloc(PREAMBLE)), null);
  // two keys per phone at most: a third offer drops the oldest
  const b = d.issue('phone-a');
  d.issue('phone-a');
  assert.strictEqual(d.verify(preamble(id, key, t)), null, 'the oldest key is gone');
  assert.strictEqual(d.verify(preamble(Buffer.from(b.key_id, 'base64url'), Buffer.from(b.key, 'base64url'), t)), 'phone-a');
  // 15 minutes later every key has expired; revoke() drops them at once
  const c = d.issue('phone-b');
  d.revoke('phone-b');
  assert.strictEqual(d.verify(preamble(Buffer.from(c.key_id, 'base64url'), Buffer.from(c.key, 'base64url'), t)), null, 'revoked');
  const e = d.issue('phone-c');
  t += 16 * 60 * 1000;
  assert.strictEqual(d.verify(preamble(Buffer.from(e.key_id, 'base64url'), Buffer.from(e.key, 'base64url'), t)), null, 'expired');
});

test('only global IPv6 addresses for the IPv6 way, only public IPv4 addresses for a router port', () => {
  for (const a of ['2a02:810d:4b40:1234::5', '2001:4860:4860::8888', '2600:1f18::1']) assert.ok(isGlobalV6(a), a);
  for (const a of ['::1', 'fe80::1', 'fd00::5', 'fc00::1', 'ff02::1', '2001:db8::1', '2002:c000:0204::1', '2001:0:4136:e378::1', '::ffff:1.2.3.4', '192.168.0.2', 'x', '']) assert.ok(!isGlobalV6(a), a);
  for (const a of ['84.130.12.7', '203.0.113.7']) assert.ok(isPublicV4(a), a);
  for (const a of ['10.0.0.1', '192.168.1.1', '172.20.0.1', '100.64.3.4', '100.127.0.1', '127.0.0.1', '169.254.1.1', '0.0.0.0', '224.0.0.1', '2a02::1']) assert.ok(!isPublicV4(a), a);
  assert.deepStrictEqual(globalV6Addresses({
    Ethernet: [{ family: 'IPv6', address: 'fe80::1', internal: false }, { family: 'IPv6', address: '2a02:810d::7', internal: false }, { family: 'IPv4', address: '192.168.0.4', internal: false }],
    'vEthernet (WSL)': [{ family: 'IPv6', address: '2a02:810d::99', internal: false }],
    Loopback: [{ family: 'IPv6', address: '::1', internal: true }]
  }), ['2a02:810d::7']);
});

// ---- the gate before TLS

test('the port answers one byte to a valid key and closes everything else without a word', async (t) => {
  const got = [];
  const d = createDirect({ guard: createGuard({ dir: null }), onSocket: (s, info) => { got.push(info); s.end(); }, setTimer: (fn, ms) => setTimeout(fn, Math.min(ms, 300)) });
  const port = await d.listen(0, '127.0.0.1');
  t.after(() => d.stop());
  const k = d.issue('phone-a');
  const id = Buffer.from(k.key_id, 'base64url');
  const key = Buffer.from(k.key, 'base64url');
  const talk = (bytes, extra) => new Promise((resolve) => {
    const s = net.connect({ host: '127.0.0.1', port }, () => { if (bytes) s.write(bytes); if (extra) s.write(extra); });
    const seen = [];
    s.on('data', (b) => seen.push(...b));
    s.on('error', () => {});
    s.on('close', () => resolve(seen));
  });
  assert.deepStrictEqual(await talk(preamble(id, key)), [ACK]);
  assert.deepStrictEqual(got, [{ deviceId: 'phone-a', kind: 'mapped' }]);
  const once = preamble(id, key);
  assert.deepStrictEqual(await talk(once), [ACK]);
  assert.deepStrictEqual(await talk(once), [], 'a replay gets nothing');
  assert.deepStrictEqual(await talk(Buffer.from('GET / HTTP/1.1\r\nHost: x\r\n\r\n'.padEnd(PREAMBLE, ' '))), [], 'a scanner gets nothing');
  assert.deepStrictEqual(await talk(Buffer.concat([preamble(id, key), Buffer.from([0x16, 3, 1])])), [], 'TLS before the answer breaks the protocol');
  assert.deepStrictEqual(await talk(null), [], 'silence is closed after a while');
  assert.strictEqual(got.length, 2);
});

// ---- the IPv6 way: the PC connects to the phone while the phone connects to the PC

function fakeFailing(code) {
  const s = new EventEmitter();
  s.destroy = () => {};
  setTimeout(() => s.emit('error', Object.assign(new Error(code), { code })), 5);
  return s;
}

test('the PC keeps trying the phone for a few seconds and hands the connection to the gate', async (t) => {
  // the "phone": a socket that sends its key as soon as the PC's attempt arrives (as after a simultaneous open)
  const d0 = { keyId: null, key: null };
  const phone = net.createServer((s) => {
    s.write(preamble(d0.keyId, d0.key));
    s.on('data', (b) => { if (b[0] === ACK) s.end(); });
  });
  await new Promise((r) => phone.listen(0, '127.0.0.1', r));
  t.after(() => phone.close());
  const tries = [];
  const got = [];
  const d = createDirect({
    guard: createGuard({ dir: null }),
    onSocket: (s, info) => { got.push(info); s.end(); },
    source: async () => '2a02:810d::7',
    connectImpl: (opts) => {
      tries.push(opts);
      return tries.length < 3 ? fakeFailing('ECONNREFUSED') : net.connect({ host: '127.0.0.1', port: phone.address().port });
    }
  });
  t.after(() => d.stop());
  const k = d.issue('phone-a');
  d0.keyId = Buffer.from(k.key_id, 'base64url');
  d0.key = Buffer.from(k.key, 'base64url');
  const r = await d.punch('phone-a', '2a01:598:b1a2::42', 51234);
  assert.strictEqual(r.host, '2a02:810d::7');
  assert.ok(r.port >= 20000 && r.port < 60000);
  assert.ok(await until(() => got.length === 1), 'the connection reached the gate');
  assert.deepStrictEqual(got[0], { deviceId: 'phone-a', kind: 'ipv6' });
  assert.strictEqual(tries.length, 3);
  for (const o of tries) {
    assert.strictEqual(o.host, '2a01:598:b1a2::42');
    assert.strictEqual(o.port, 51234);
    assert.strictEqual(o.localAddress, '2a02:810d::7');
    assert.strictEqual(o.localPort, r.port, 'always from the port the phone was told');
  }
});

test('the IPv6 way: no home-network or loopback targets, no IPv6 on the PC, limits per phone, a deadline', async (t) => {
  let clock = 0;
  const tries = [];
  const timers = [];
  const d = createDirect({
    guard: createGuard({ dir: null }), onSocket: () => {}, now: () => clock,
    source: async (a) => (a === '2a01::99' ? null : '2a02:810d::7'),
    connectImpl: (o) => { tries.push(o); return fakeFailing('ETIMEDOUT'); },
    setTimer: (fn, ms) => { const h = setTimeout(fn, 1); timers.push(ms); return h; }
  });
  t.after(() => d.stop());
  for (const a of ['192.168.0.5', '::1', 'fe80::1', 'fd12::3', 'localhost']) assert.deepStrictEqual(await d.punch('p', a, 40000), { error: 'bad-address' }, a);
  assert.deepStrictEqual(await d.punch('p', '2a01::5', 80), { error: 'bad-address' }, 'a port below 1024');
  assert.deepStrictEqual(await d.punch('p', '2a01::99', 40000), { error: 'no-ipv6' });
  // after the deadline (8 s), no new attempt
  await d.punch('p', '2a01::5', 40000);
  await until(() => tries.length >= 2);
  clock = 9000;
  const n = tries.length;
  await new Promise((r) => setTimeout(r, 50));
  assert.ok(tries.length <= n + 1, 'it stopped after the deadline');
  // at most 4 at once and 30 a minute per phone
  const d2 = createDirect({ guard: createGuard({ dir: null }), onSocket: () => {}, source: async () => '2a02:810d::7',
    connectImpl: () => { const s = new EventEmitter(); s.destroy = () => {}; return s; } });
  t.after(() => d2.stop());
  const results = [];
  for (let i = 0; i < 5; i += 1) results.push(await d2.punch('q', '2a01::5', 40000 + i));
  assert.strictEqual(results.filter((x) => x.port).length, 4);
  assert.deepStrictEqual(results[4], { error: 'busy' });
});

// ---- the router port (UPnP, NAT-PMP)

async function fakeRouter(t, { external = '84.130.12.7', refuse = [] } = {}) {
  const calls = [];
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', () => {
      if (req.url === '/desc.xml') {
        res.end(`<?xml version="1.0"?><root><device><serviceList><service><serviceType>urn:schemas-upnp-org:service:WANIPConnection:1</serviceType>
          <controlURL>/ctl/IPConn</controlURL></service></serviceList></device></root>`);
        return;
      }
      const action = (String(req.headers.soapaction).match(/#(\w+)/) || [])[1];
      calls.push({ action, body });
      if (action === 'GetExternalIPAddress') { res.end(`<s:Envelope><s:Body><u:GetExternalIPAddressResponse><NewExternalIPAddress>${external}</NewExternalIPAddress></u:GetExternalIPAddressResponse></s:Body></s:Envelope>`); return; }
      if (action === 'AddPortMapping') {
        const port = Number((body.match(/<NewExternalPort>(\d+)</) || [])[1]);
        if (refuse.includes(port)) { res.writeHead(500); res.end('<errorCode>718</errorCode>'); return; }
      }
      res.end('<ok/>');
    });
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  t.after(() => server.close());
  return { calls, location: `http://127.0.0.1:${server.address().port}/desc.xml` };
}

test('UPnP: the router forwards a port for an hour and removes it again; all of it is in the network log', async (t) => {
  const router = await fakeRouter(t, { refuse: [47700] });
  const guard = createGuard({ dir: null });
  const m = createPortMapper({ guard, discoverImpl: async () => ({ location: router.location, address: '127.0.0.1' }), natpmpImpl: async () => null });
  const r = await m.map(47700, 47700);
  assert.strictEqual(r.protocol, 'upnp');
  assert.strictEqual(r.externalHost, '84.130.12.7');
  assert.notStrictEqual(r.externalPort, 47700, 'the refused port was not used');
  assert.strictEqual(m.state(), 'mapped');
  const add = router.calls.filter((c) => c.action === 'AddPortMapping');
  assert.strictEqual(add.length, 2);
  assert.match(add[1].body, /<NewProtocol>TCP<\/NewProtocol>/);
  assert.match(add[1].body, /<NewInternalPort>47700<\/NewInternalPort>/);
  assert.match(add[1].body, /<NewInternalClient>127\.0\.0\.1<\/NewInternalClient>/);
  assert.match(add[1].body, /<NewLeaseDuration>3600<\/NewLeaseDuration>/);
  await m.unmap();
  assert.strictEqual(m.state(), 'off');
  const del = router.calls.find((c) => c.action === 'DeletePortMapping');
  assert.ok(del);
  assert.match(del.body, new RegExp(`<NewExternalPort>${r.externalPort}<`));
  assert.strictEqual(m.mapping(), null);
});

test('UPnP: a router without a public address (provider NAT) gets no port; nothing is asked while offline', async (t) => {
  const router = await fakeRouter(t, { external: '100.71.4.2' });
  const guard = createGuard({ dir: null });
  const m = createPortMapper({ guard, discoverImpl: async () => ({ location: router.location, address: '127.0.0.1' }), natpmpImpl: async () => null });
  assert.deepStrictEqual(await m.map(47700), { error: 'double-nat' });
  assert.strictEqual(router.calls.filter((c) => c.action === 'AddPortMapping').length, 0);
  guard.setOffline(true);
  let asked = false;
  const m2 = createPortMapper({ guard, discoverImpl: async () => { asked = true; return null; } });
  assert.deepStrictEqual(await m2.map(47700), { error: 'offline' });
  assert.strictEqual(asked, false);
});

test('UPnP: only the router of the home network, and only its own control address', async () => {
  assert.strictEqual(controlOf('<service><serviceType>urn:schemas-upnp-org:service:WANIPConnection:1</serviceType><controlURL>http://203.0.113.9/ctl</controlURL></service>', 'http://192.168.0.1:5000/desc.xml'), null);
  assert.deepStrictEqual(controlOf('<service><serviceType>urn:schemas-upnp-org:service:WANPPPConnection:1</serviceType><controlURL>/ctl</controlURL></service>', 'http://192.168.0.1:5000/desc.xml'),
    { url: 'http://192.168.0.1:5000/ctl', type: 'urn:schemas-upnp-org:service:WANPPPConnection:1' });
  await assert.rejects(routerRequest('http://203.0.113.9/desc.xml'), /home network/);
  assert.deepStrictEqual(gatewayGuesses({ wlan: [{ family: 'IPv4', address: '192.168.178.20', internal: false }], lo: [{ family: 'IPv4', address: '127.0.0.1', internal: true }] }), ['192.168.178.1']);
});

test('NAT-PMP when the router has no UPnP', async () => {
  const sent = [];
  const natpmpImpl = async (gateway, payload) => {
    sent.push([gateway, [...payload]]);
    if (payload.length === 2) return Buffer.from([0, 128, 0, 0, 0, 0, 0, 1, 84, 130, 12, 7]);
    if (payload.readUInt32BE(8) === 0) return Buffer.from([0, 130, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]);
    const r = Buffer.alloc(16);
    r[1] = 130;
    r.writeUInt16BE(payload.readUInt16BE(4), 8);
    r.writeUInt16BE(47701, 10);
    r.writeUInt32BE(3600, 12);
    return r;
  };
  const m = createPortMapper({ guard: createGuard({ dir: null }), discoverImpl: async () => null, natpmpImpl,
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.178.20', internal: false }] }) });
  assert.deepStrictEqual(await m.map(47700), { protocol: 'nat-pmp', externalHost: '84.130.12.7', externalPort: 47701 });
  assert.strictEqual(sent[0][0], '192.168.178.1');
  await m.unmap();
  const last = sent[sent.length - 1][1];
  assert.deepStrictEqual(last.slice(0, 2), [0, 2]);
  assert.deepStrictEqual(last.slice(8), [0, 0, 0, 0], 'lifetime 0 removes the mapping');
});

// ---- the phone link with the direct way

async function directSetup(t, { portMap = true } = {}) {
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ ok: true, url: req.url })); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'direct-'));
  const guard = createGuard({ dir: null });
  const mapper = { mapped: [], unmapped: 0,
    map: async (p) => { mapper.mapped.push(p); return { protocol: 'test', externalHost: '127.0.0.1', externalPort: p }; },
    unmap: async () => { mapper.unmapped += 1; } };
  const link = createPhoneLink({
    dir, guard, getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }), pcName: 'GEEKOM',
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1',
    // the relay is not needed here: phones away from home come in directly
    relayUrl: 'ws://127.0.0.1:9', createRelay: () => ({ start() {}, stop() {}, state: () => 'online' }),
    createDirect, portMapper: portMap ? mapper : null, directListenHost: '127.0.0.1',
    createConfirm: () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null }), createHome: null
  });
  t.after(() => { link.stop(); engine.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  await link.setEnabled(true);
  const pairOne = async (name) => {
    const q = new URL(link.startPairing().uri).searchParams;
    const r = await homeRequest(link.status().port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name } });
    return { pin: q.get('f'), token: r.json.token, id: r.json.device_id };
  };
  const a = await pairOne('Phone A');
  const b = await pairOne('Phone B');
  return { link, guard, mapper, a, b };
}

test('a phone allowed away from home connects directly: pinned TLS, its own key, its own token only', async (t) => {
  const { link, guard, mapper, a, b } = await directSetup(t);
  const home = link.status().port;
  const offerOf = (p) => homeRequest(home, { method: 'POST', path: '/phone/v1/direct/offer', headers: { [DEVICE_HEADER]: p.token } });

  // away from home is off: no offer, nothing listens
  assert.strictEqual((await offerOf(a)).status, 403);
  assert.strictEqual(link.status().direct.active, false);
  link.setAway(true);
  link.setDeviceAway(a.id, true);
  assert.strictEqual(link.status().direct.active, true, 'on by default with away from home');
  assert.strictEqual(link.status().direct.portMap.enabled, false, 'the router port is off until the user turns it on');
  assert.strictEqual((await offerOf(b)).status, 403, 'phone B is not allowed away from home');
  let offer = await offerOf(a);
  assert.strictEqual(offer.status, 200);
  assert.strictEqual(offer.json.mapped, null);
  assert.strictEqual(mapper.mapped.length, 0, 'no port without the setting');

  await link.setPortMap(true);
  assert.strictEqual(link.status().direct.portMap.state, 'mapped');
  offer = await offerOf(a);
  const { host, port } = offer.json.mapped;
  assert.strictEqual(host, '127.0.0.1');
  assert.ok(port > 0);

  // one request per connection here (every connection shows a fresh nonce)
  const viaDirect = async (opts) => overSocket(await directConnect(host, port, { keyId: offer.json.key_id, key: offer.json.key, pin: a.pin }), opts);
  const hello = await viaDirect({ path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: a.token } });
  assert.strictEqual(hello.status, 200);
  assert.strictEqual(hello.json.via, 'direct');
  assert.strictEqual(hello.json.via_relay, false);
  const ws = await viaDirect({ path: '/api/v1/workspaces/', headers: { [DEVICE_HEADER]: a.token } });
  assert.strictEqual(ws.json.url, '/api/v1/workspaces/');

  // the network log names the direct connection, not the phone's address
  const entries = guard.list().filter((e) => e.feature === 'phone_direct');
  assert.ok(entries.some((e) => e.method === 'IN' && e.host === 'paired phone (direct)'));

  // pairing is never possible this way; another phone's token on A's key is refused and the connection closed
  const s2 = await directConnect(host, port, { keyId: offer.json.key_id, key: offer.json.key, pin: a.pin });
  assert.strictEqual((await overSocket(s2, { method: 'POST', path: '/phone/v1/pair', body: { code: 'x', name: 'y' } })).status, 403);
  s2.destroy();
  link.setDeviceAway(b.id, true);
  const s3 = await directConnect(host, port, { keyId: offer.json.key_id, key: offer.json.key, pin: a.pin });
  const wrong = await overSocket(s3, { path: '/phone/v1/hello', headers: { [DEVICE_HEADER]: b.token } });
  assert.strictEqual(wrong.status, 403);
  assert.strictEqual(wrong.json.error, 'wrong-device');

  // the same 68 bytes twice: the second connection gets no answer
  const bytes = preamble(Buffer.from(offer.json.key_id, 'base64url'), Buffer.from(offer.json.key, 'base64url'));
  (await directConnect(host, port, { bytes, pin: a.pin })).destroy();
  await assert.rejects(directConnect(host, port, { bytes, pin: a.pin }), (e) => e.code === 'NO_ACK' || e.code === 'ECONNRESET');

  // the phone is no longer allowed away from home: its key is gone at once
  const s4 = await directConnect(host, port, { keyId: offer.json.key_id, key: offer.json.key, pin: a.pin });
  const closed = new Promise((r) => s4.once('close', r));
  await new Promise((r) => setTimeout(r, 100));   // the PC's side of the handshake ends after the phone's (TLS 1.3)
  link.setDeviceAway(a.id, false);
  await closed;
  await assert.rejects(directConnect(host, port, { keyId: offer.json.key_id, key: offer.json.key, pin: a.pin }), (e) => e.code === 'NO_ACK' || e.code === 'ECONNRESET');

  // the router port goes when the setting goes; with direct off, no offer
  await link.setPortMap(false);
  assert.strictEqual(mapper.unmapped, 1);
  await assert.rejects(directConnect(host, port, { keyId: offer.json.key_id, key: offer.json.key, pin: a.pin }));
  link.setDirect(false);
  assert.strictEqual(link.status().direct.active, false);
  assert.strictEqual((await offerOf(b)).status, 409);
});

test('the router port is removed when StarkLLM quits or goes fully offline', async (t) => {
  const { link, guard, mapper, a } = await directSetup(t);
  link.setAway(true);
  link.setDeviceAway(a.id, true);
  await link.setPortMap(true);
  assert.strictEqual(mapper.mapped.length, 1);
  await link.release();
  assert.strictEqual(mapper.unmapped, 1);
  assert.strictEqual(link.status().direct.portMap.state, 'off');

  await link.start();
  link.setDirect(true);
  await until(() => link.status().direct.portMap.state === 'mapped');
  guard.setOffline(true);
  await link.start();
  await until(() => mapper.unmapped === 2);
  assert.strictEqual(mapper.unmapped, 2);
  assert.strictEqual(link.status().direct.active, false);
});

test('the router port turned off while the router is asked, or during a renewal: nothing stays open', async () => {
  const open = new Set();
  let n = 0;
  let hold = null;
  const natpmpImpl = async (_gw, req) => {
    const out = Buffer.alloc(16);
    if (req.length === 2) { out[1] = 128; Buffer.from([84, 130, 12, 7]).copy(out, 8); return out; }
    if (req.readUInt32BE(8) === 0) { open.clear(); return out; }
    if (hold) await hold;
    n += 1;
    open.add(n);
    out[1] = 130; out.writeUInt16BE(47700, 10);
    return out;
  };
  const timers = [];
  const m = createPortMapper({ guard: createGuard({ dir: null }), discoverImpl: async () => null, natpmpImpl,
    interfaces: () => ({ eth: [{ family: 'IPv4', internal: false, address: '192.168.1.5', netmask: '255.255.255.0' }] }),
    setTimer: (f) => { timers.push(f); return timers.length; }, clearTimer: () => {} });
  let go;
  hold = new Promise((r) => { go = r; });
  const asked = m.map(47700);
  await new Promise((r) => setImmediate(r));
  await m.unmap();
  go(); hold = null;
  assert.deepStrictEqual(await asked, { error: 'off' });
  assert.deepStrictEqual([open.size, m.state(), m.mapping()], [0, 'off', null]);
  assert.strictEqual((await m.map(47700)).protocol, 'nat-pmp');
  hold = new Promise((r) => { go = r; });
  timers.at(-1)(); // the renewal
  await new Promise((r) => setTimeout(r, 5));
  await m.unmap();
  go();
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual([open.size, m.state(), m.mapping()], [0, 'off', null]);
});
