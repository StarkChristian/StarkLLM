// The phone stand-in, shared by the NAT lab (lab/nat/phone.js) and the kit for real networks (lab/real/phone.js). It
// asks the PC as the Android app does (StarkApi.kt, Udp.kt): the first answer through the relay; then the offer, its
// own candidates from the STUN server, the session through the relay, probes; on success the 68 bytes and the same
// pinned TLS over the UDP stream, else the relay at once. Nothing here reads or sends anything of the user: the PC
// side of the lab and of the kit answers with a stand-in for the engine.
'use strict';
const http = require('http');
const tls = require('tls');
const crypto = require('crypto');
const { Duplex } = require('stream');
const WebSocket = require('ws');
const { createUdpEndpoint } = require('../../desktop/udp-direct');
const { preamble, ACK } = require('../../desktop/phone-direct');
const { fingerprintOf } = require('../../desktop/selfcert');

const DEVICE_HEADER = 'x-starkllm-device';
const BIG = 2 * 1024 * 1024;          // what the stand-in engine answers on /api/v1/dashboard/home
const ASK_MS = 20000;                 // one request through the relay, at most

/**
 * pair: { id, pin, token } (what the phone app would have kept from pairing). relayUrl: ws:// or wss://, without a path.
 * stun: [{ host, port }]. udp: more options for the phone's UDP endpoint (the tests use it for loopback addresses).
 */
function createPhone({ pair, relayUrl, stun, udp = {} }) {
  const headers = { [DEVICE_HEADER]: pair.token };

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

  // one request through the relay: a WebSocket of its own, the pinned TLS inside it. A refusal by the relay itself
  // (the id is unknown or closed) rejects with relayStatus.
  function viaRelay(opts) {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(`${relayUrl}/v1/phone?id=${pair.id}`);
      const timer = setTimeout(() => { ws.terminate(); reject(new Error('no answer through the relay')); }, ASK_MS);
      const fail = (e) => { clearTimeout(timer); reject(e); };
      ws.on('unexpected-response', (_req, res) => { ws.terminate(); fail(Object.assign(new Error(`refused by the relay (${res.statusCode})`), { relayStatus: res.statusCode })); });
      ws.on('error', fail);
      ws.on('close', (code) => fail(Object.assign(new Error(`closed by the relay (${code})`), { relayStatus: code })));
      ws.on('message', (data, binary) => {
        if (binary || JSON.parse(String(data)).type !== 'ready') return;
        const duplex = new Duplex({ read() {}, write(chunk, _e, cb) { ws.send(chunk, { binary: true }, cb); } });
        ws.on('message', (d, bin) => { if (bin) duplex.push(d); });
        ws.on('close', () => duplex.push(null));
        overTls(tls.connect({ socket: duplex, rejectUnauthorized: false, servername: 'starkllm-relay' }), opts)
          .then((r) => { clearTimeout(timer); ws.close(); resolve(r); }, fail);
      });
    });
  }

  const endpoint = createUdpEndpoint({ role: 'phone', stun, idleMs: 60000, ...udp });

  // a UDP stream to the PC with the key of the offer, or null when punching fails
  async function udpStream(offer, mine) {
    const session = crypto.randomBytes(8).toString('hex');
    const answer = await viaRelay({ method: 'POST', path: '/phone/v1/direct/udp', body: { key_id: offer.key_id, session, candidates: mine } });
    if (answer.status !== 200) return { answer, stream: null };
    const key = Buffer.from(offer.key, 'base64url');
    const stream = await endpoint.connect(session, { key, candidates: answer.json.candidates });
    if (!stream) return { answer, stream: null };
    stream.write(preamble(Buffer.from(offer.key_id, 'base64url'), key));
    const ack = await new Promise((resolve) => { stream.once('data', (b) => resolve(b[0])); stream.once('close', () => resolve(-1)); });
    if (ack !== ACK) throw new Error('the PC did not accept the key');
    return { answer, stream };
  }

  // the whole way once (jobs 1 and 2 of the list in docs/design/phone-anywhere.md 5.5): one object with what was reached
  async function check(out = {}) {
    let t = Date.now();
    const first = await viaRelay({ path: '/phone/v1/hello' });
    out.first = { status: first.status, via: first.json && first.json.via, ms: Date.now() - t };
    if (first.status !== 200) { out.result = `refused by the PC (${first.status} ${first.json && first.json.error})`; return out; }

    const offered = await viaRelay({ method: 'POST', path: '/phone/v1/direct/offer' });
    if (offered.status !== 200) {
      // the PC offers no direct way (the relay's switch is off): the app stays on the relay
      out.offer = `${offered.status} ${offered.json && offered.json.error}`;
      t = Date.now();
      const back = await viaRelay({ path: '/phone/v1/hello' });
      out.result = back.json.via;
      out.hello_direct = back.json.direct;
      out.fallback_ms = Date.now() - t;
    } else {
      const offer = offered.json;
      out.offer_udp = offer.udp;
      t = Date.now();
      const mine = await endpoint.candidates();
      out.phone_candidates = mine.length;
      const first2 = await udpStream(offer, mine);
      out.pc_candidates = first2.answer.json && first2.answer.json.candidates ? first2.answer.json.candidates.length : 0;
      out.punch_ms = Date.now() - t;
      if (first2.stream) {
        const hello = await overTls(tls.connect({ socket: first2.stream, rejectUnauthorized: false, servername: 'starkllm-direct' }), { path: '/phone/v1/hello' });
        out.result = hello.json.via;     // "direct"
        // 2 MB from the engine over the direct way, on a second TLS connection over a new stream (as OkHttp would reconnect)
        const second = await udpStream(offer, mine);
        if (second.stream) {
          t = Date.now();
          const big = await overTls(tls.connect({ socket: second.stream, rejectUnauthorized: false, servername: 'starkllm-direct' }), { path: '/api/v1/dashboard/home' });
          out.direct_2mb_ms = Date.now() - t;
          out.direct_2mb_ok = big.bytes === BIG;
        } else out.direct_2mb_ok = false;
      } else {
        // what the app does: the same request through the relay, at once
        const back = await viaRelay({ path: '/phone/v1/hello' });
        out.result = back.json.via;      // "relay"
        out.fallback_ms = Date.now() - t;
      }
    }
    t = Date.now();
    const relayBig = await viaRelay({ path: '/api/v1/dashboard/home' });
    out.relay_2mb_ms = Date.now() - t;
    out.relay_2mb_ok = relayBig.bytes === BIG;
    return out;
  }

  // one hello through the relay, for watching what changes (jobs 4 and 5): how it went, never throws
  async function tick() {
    const t = Date.now();
    try {
      const r = await viaRelay({ path: '/phone/v1/hello' });
      if (r.status !== 200) return { ms: Date.now() - t, refused: 'pc', status: r.status, error: r.json && r.json.error };
      return { ms: Date.now() - t, via: r.json.via, direct_offered: r.json.direct };
    } catch (e) {
      return { ms: Date.now() - t, ...(e.relayStatus ? { refused: 'relay', status: e.relayStatus } : {}), error: e.message };
    }
  }

  return { viaRelay, check, tick, stop: () => endpoint.stop() };
}

module.exports = { createPhone, DEVICE_HEADER, BIG };
