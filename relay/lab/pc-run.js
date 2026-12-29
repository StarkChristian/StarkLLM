// The PC stand-in, shared by the NAT lab (lab/nat/pc.js) and the kit for real networks (lab/real/pc.js): the real phone
// link (desktop/phonelink.js) with the relay client and the direct ways, in front of a small stand-in for the engine
// (no documents, no model, nothing of the user). It pairs phone stand-ins on its own loopback (pairing needs the home
// network; the lab and the kit are about the way from outside) and allows them away from home.
'use strict';
const http = require('http');
const https = require('https');
const WebSocket = require('ws');
const { createPhoneLink } = require('../../desktop/phonelink');
const { createRelayClient } = require('../../desktop/phone-relay');
const { createDirect } = require('../../desktop/phone-direct');
const { createGuard } = require('../../desktop/netguard');

const BIG = Buffer.alloc(2 * 1024 * 1024, 'x');
const loopback = (a) => ['127.0.0.1', '::1'].includes(String(a || '').replace(/^::ffff:/, ''));

// as the app does: with "Phones away from home" on, the QR code names a relay id of its own once the relay keeps it
async function pairOne(link, name) {
  const started = await link.preparePairing();
  if (!started.uri) throw new Error(`pairing did not start (${started.error})`);
  const q = new URL(started.uri).searchParams;
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => {
        try {
          const p = JSON.parse(text);
          resolve({ name, device_id: p.device_id, pair: { id: q.get('i'), pin: q.get('f'), token: p.token } });
        } catch { reject(new Error(`pairing failed (${res.statusCode})`)); }
      });
    });
    req.on('error', reject);
    req.end(JSON.stringify({ code: q.get('c'), name }));
  });
}

/**
 * dir: the phone link's folder. relayUrl: ws:// or wss://. stun: [{ host, port }], or null for the app's own list.
 * phones: names of the phone stand-ins to pair. link: more options for createPhoneLink; direct: more for createDirect.
 * Resolves once the PC is online at the relay (or after waitMs) with the pairings and a few controls.
 */
async function startPc({ dir, relayUrl, stun = null, phones = ['Lab phone'], link: linkOpts = {}, direct: directOpts = {}, log = () => {}, waitMs = 15000 }) {
  // the engine: dashboard/home answers 2 MB (to measure the way), everything else a small JSON
  const engine = http.createServer((req, res) => {
    if (req.url.startsWith('/api/v1/dashboard/home')) { res.writeHead(200, { 'content-type': 'application/octet-stream' }); res.end(BIG); return; }
    res.writeHead(200, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ ok: true, url: req.url }));
  });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const link = createPhoneLink({
    dir, guard: createGuard({ dir: null }), version: 'lab', pcName: 'Lab PC',
    getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }),
    remoteAllowed: loopback, relayUrl, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WebSocket }),
    createDirect: (o) => createDirect({ ...o, ...(stun ? { stun } : {}), ...directOpts }),
    // only here, in the lab: no extra home listeners (the stand-in pairs on its own loopback) and, with no window to
    // ask in, pairing is allowed at once
    createHome: null, createConfirm: () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null }),
    log, ...linkOpts
  });
  await link.setEnabled(true);
  link.setAway(true);
  const paired = [];
  for (const name of phones) paired.push(await pairOne(link, name));
  for (const p of paired) link.setDeviceAway(p.device_id, true);
  const end = Date.now() + waitMs;
  while (link.status().relay.state !== 'online' && Date.now() < end) await new Promise((r) => setTimeout(r, 100));

  const find = (name) => {
    const p = paired.find((x) => x.name === name);
    if (!p) throw new Error(`no phone called ${name}`);
    return p;
  };
  return {
    link,
    phones: paired,
    // what a test log may show: states, never keys, tokens or addresses
    status() {
      const s = link.status();
      return { relay: s.relay && s.relay.state, udp: s.direct && s.direct.udp, relay_allows_direct: s.direct && s.direct.relayAllows, away: s.away,
        phones: paired.map((p) => p.name) };
    },
    remove(name) { const p = find(name); link.removeDevice(p.device_id); paired.splice(paired.indexOf(p), 1); },
    deviceAway(name, on) { link.setDeviceAway(find(name).device_id, on); },
    away(on) { link.setAway(on); },
    stop() { link.stop(); engine.close(); }
  };
}

module.exports = { startPc, loopback };
