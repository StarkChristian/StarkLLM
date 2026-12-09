// The phone of the NAT lab (run.sh), following the Android app (StarkApi.kt, Udp.kt): the first answer through the
// relay; then the offer, its own candidates from the STUN server, the session through the relay, probes; on success the
// 68 bytes and the same pinned TLS over the UDP stream, else the relay at once. Prints one JSON line with the results.
'use strict';
const fs = require('fs');
const http = require('http');
const tls = require('tls');
const crypto = require('crypto');
const { Duplex } = require('stream');
const WebSocket = require('/repo/relay/node_modules/ws');
const { createUdpEndpoint } = require('/repo/desktop/udp-direct');
const { preamble, ACK } = require('/repo/desktop/phone-direct');
const { fingerprintOf } = require('/repo/desktop/selfcert');

const RELAY = process.env.LAB_RELAY;
const [stunHost, stunPort] = process.env.LAB_STUN.split(':');
const stun = [{ host: stunHost, port: Number(stunPort) }];
const pair = JSON.parse(fs.readFileSync('/out/pair.json', 'utf8'));
const headers = { 'x-starkllm-device': pair.token };

function overTls(sock, opts) {
  return new Promise((resolve, reject) => {
    sock.once('secureConnect', () => {
      if (fingerprintOf(sock.getPeerCertificate(true).raw) !== pair.pin) { sock.destroy(); reject(new Error('not the paired PC')); return; }
      const req = http.request({ method: opts.method || 'GET', path: opts.path, headers, createConnection: () => sock }, (res) => {
        const parts = [];
        res.on('data', (c) => parts.push(c));
        res.on('end', () => {
          const body = Buffer.concat(parts);
          let json = null;
          try { json = JSON.parse(body); } catch (e) { /* binary */ }
          resolve({ status: res.statusCode, json, bytes: body.length });
        });
      });
      req.on('error', reject);
      req.end(opts.body ? JSON.stringify(opts.body) : undefined);
    });
    sock.once('error', reject);
  });
}

function viaRelay(opts) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(`${RELAY}/v1/phone?id=${pair.id}`);
    ws.on('error', reject);
    ws.on('message', (data, binary) => {
      if (binary || JSON.parse(String(data)).type !== 'ready') return;
      const duplex = new Duplex({ read() {}, write(chunk, _e, cb) { ws.send(chunk, { binary: true }, cb); } });
      ws.on('message', (d, bin) => { if (bin) duplex.push(d); });
      ws.on('close', () => duplex.push(null));
      overTls(tls.connect({ socket: duplex, rejectUnauthorized: false, servername: 'starkllm-relay' }), opts).then((r) => { ws.close(); resolve(r); }, reject);
    });
  });
}

let stage = { scenario: process.env.LAB_SCENARIO };   // what was reached when something fails
(async () => {
  const out = { scenario: process.env.LAB_SCENARIO };
  stage = out;
  let t = Date.now();
  const first = await viaRelay({ path: '/phone/v1/hello' });
  out.first = { via: first.json.via, ms: Date.now() - t };

  const offered = await viaRelay({ method: 'POST', path: '/phone/v1/direct/offer' });
  if (offered.status !== 200) {
    // the PC offers no direct way (the relay's switch is off): the app stays on the relay
    out.offer = `${offered.status} ${offered.json && offered.json.error}`;
    t = Date.now();
    const back = await viaRelay({ path: '/phone/v1/hello' });
    out.result = back.json.via;
    out.hello_direct = back.json.direct;
    out.fallback_ms = Date.now() - t;
    const big = await viaRelay({ path: '/api/v1/dashboard/home' });
    out.relay_2mb_ok = big.bytes === 2 * 1024 * 1024;
    console.log(`RESULT ${JSON.stringify(out)}`);
    process.exit(0);
  }
  const offer = offered.json;
  out.offer_udp = offer.udp;


  const ep = createUdpEndpoint({ role: 'phone', stun, idleMs: 60000 });
  t = Date.now();
  const mine = await ep.candidates();
  out.phone_candidates = mine.length;

  const session = crypto.randomBytes(8).toString('hex');
  const answer = await viaRelay({ method: 'POST', path: '/phone/v1/direct/udp', body: { key_id: offer.key_id, session, candidates: mine } });
  out.pc_candidates = answer.json && answer.json.candidates ? answer.json.candidates.length : 0;

  const stream = answer.status === 200 ? await ep.connect(session, { key: Buffer.from(offer.key, 'base64url'), candidates: answer.json.candidates }) : null;
  out.punch_ms = Date.now() - t;

  if (stream) {
    stream.write(preamble(Buffer.from(offer.key_id, 'base64url'), Buffer.from(offer.key, 'base64url')));
    const ack = await new Promise((resolve) => { stream.once('data', (b) => resolve(b[0])); stream.once('close', () => resolve(-1)); });
    if (ack !== ACK) throw new Error('the PC did not accept the key');
    const sock = tls.connect({ socket: stream, rejectUnauthorized: false, servername: 'starkllm-direct' });
    const hello = await overTls(sock, { path: '/phone/v1/hello' });
    out.result = hello.json.via;     // "direct"
    // 2 MB from the engine over the direct way, on a second TLS connection over a new stream (as OkHttp would reconnect)
    const session2 = crypto.randomBytes(8).toString('hex');
    const a2 = await viaRelay({ method: 'POST', path: '/phone/v1/direct/udp', body: { key_id: offer.key_id, session: session2, candidates: mine } });
    const s2 = await ep.connect(session2, { key: Buffer.from(offer.key, 'base64url'), candidates: a2.json.candidates });
    s2.write(preamble(Buffer.from(offer.key_id, 'base64url'), Buffer.from(offer.key, 'base64url')));
    await new Promise((resolve) => s2.once('data', resolve));
    t = Date.now();
    const bigOne = await overTls(tls.connect({ socket: s2, rejectUnauthorized: false, servername: 'starkllm-direct' }), { path: '/api/v1/dashboard/home' });
    out.direct_2mb_ms = Date.now() - t;
    out.direct_2mb_ok = bigOne.bytes === 2 * 1024 * 1024;
  } else {
    // what the app does: the same request through the relay, at once
    const back = await viaRelay({ path: '/phone/v1/hello' });
    out.result = back.json.via;      // "relay"
    out.fallback_ms = Date.now() - t;
  }
  t = Date.now();
  const relayBig = await viaRelay({ path: '/api/v1/dashboard/home' });
  out.relay_2mb_ms = Date.now() - t;

  out.relay_2mb_ok = relayBig.bytes === 2 * 1024 * 1024;

  ep.stop();
  console.log(`RESULT ${JSON.stringify(out)}`);
  process.exit(0);
})().catch((e) => { console.log(`RESULT ${JSON.stringify({ ...stage, error: e.message })}`); process.exit(1); });
