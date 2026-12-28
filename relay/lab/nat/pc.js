// The PC of the NAT lab (run.sh): the real phone link (desktop/phonelink.js) with the relay client and the direct ways,
// in front of a small stand-in for the engine. It pairs one phone on its own loopback (pairing needs the home network;
// the lab is about the way from outside) and writes what the phone app would have scanned to /out/pair.json.
'use strict';
const fs = require('fs');
const http = require('http');
const https = require('https');
const path = require('path');
const desktop = '/repo/desktop';
const WebSocket = require('/repo/relay/node_modules/ws');
const { createPhoneLink } = require(path.join(desktop, 'phonelink'));
const { createRelayClient } = require(path.join(desktop, 'phone-relay'));
const { createDirect } = require(path.join(desktop, 'phone-direct'));
const { createGuard } = require(path.join(desktop, 'netguard'));

const RELAY = process.env.LAB_RELAY;          // ws://11.11.0.10:8787
const STUN = process.env.LAB_STUN;            // 11.11.0.10:3478
const big = Buffer.alloc(2 * 1024 * 1024, 'x');

(async () => {
  // the engine: dashboard/home answers 2 MB (to measure the way), everything else a small JSON
  const engine = http.createServer((req, res) => {
    if (req.url.startsWith('/api/v1/dashboard/home')) { res.writeHead(200, { 'content-type': 'application/octet-stream' }); res.end(big); return; }
    res.writeHead(200, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ ok: true, url: req.url }));
  });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  const [host, port] = STUN.split(':');
  const link = createPhoneLink({
    dir: '/tmp/pc', guard: createGuard({ dir: null }), version: 'lab', pcName: 'NAT lab PC',
    getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }),
    interfaces: () => ({ eth0: [{ family: 'IPv4', address: '10.31.1.10', internal: false }] }), firstPort: 47615, listenHost: '0.0.0.0',
    // the lab listens on every address already (no extra home listeners), and its PC has no window: pairing is allowed at once
    createHome: null, createConfirm: () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null }),
    remoteAllowed: (a) => ['127.0.0.1', '::1'].includes(String(a || '').replace(/^::ffff:/, '')),
    relayUrl: RELAY, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WebSocket }),
    createDirect: (o) => createDirect({ ...o, stun: [{ host, port: Number(port) }] }),
    log: (l) => console.log(new Date().toISOString(), l)
  });
  await link.setEnabled(true);
  const q = new URL(link.startPairing().uri).searchParams;
  const paired = await new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: link.status().port, method: 'POST', path: '/phone/v1/pair', rejectUnauthorized: false }, (res) => {
      let text = ''; res.on('data', (c) => { text += c; }); res.on('end', () => resolve(JSON.parse(text)));
    });
    req.on('error', reject);
    req.end(JSON.stringify({ code: q.get('c'), name: 'Lab phone' }));
  });
  link.setAway(true);
  link.setDeviceAway(paired.device_id, true);
  const end = Date.now() + 15000;
  while (link.status().relay.state !== 'online' && Date.now() < end) await new Promise((r) => setTimeout(r, 100));
  console.log('relay', link.status().relay.state, 'udp', link.status().direct.udp);
  fs.writeFileSync('/out/pair.json.tmp', JSON.stringify({ id: q.get('i'), pin: q.get('f'), token: paired.token }));
  fs.renameSync('/out/pair.json.tmp', '/out/pair.json');
})().catch((e) => { console.error(e); process.exit(1); });
