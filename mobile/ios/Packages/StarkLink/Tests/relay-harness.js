// The PC side for StarkLink's relay test (Tests/StarkLinkTests/RelayTests.swift): relay/server.js, desktop/phonelink.js
// with desktop/phone-relay.js and a stand-in engine, all on 127.0.0.1, as relay/e2e.test.js sets them up.
// Prints one JSON line with what the phone needs, then answers on a small control server:
//   POST /away/<device id>   allows that phone away from home and waits until the PC is online at the relay
//   POST /code               a new pairing code (the answer is the code)
//   POST /expire             eleven minutes pass on the PC
//   POST /remove/<device id> that phone is removed on the PC
//   POST /engine/<on|off>    the engine is ready, or still starting
//   POST /account/<in|out>   somebody is signed in on the PC, or nobody
//   POST /offline            the PC goes fully offline
// It stops when its standard input closes (the test ended).
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');

const root = path.resolve(__dirname, '../../../../..');
const WebSocket = require(path.join(root, 'relay/node_modules/ws'));
const { createRelay } = require(path.join(root, 'relay/server'));
const { createPhoneLink } = require(path.join(root, 'desktop/phonelink'));
const { createRelayClient } = require(path.join(root, 'desktop/phone-relay'));
const { createGuard } = require(path.join(root, 'desktop/netguard'));

const until = async (fn, ms = 10000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 50)); }
  return false;
};
const listen = (server) => new Promise((r) => server.listen(0, '127.0.0.1', r));

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starklink-relay-'));
  let ready = true;
  let signedIn = true;
  let later = 0;
  const guard = createGuard({ dir: null });
  const engine = http.createServer((req, res) => {
    // like the real engine: an upload is answered after it was read
    req.resume();
    req.on('end', () => {
      if (!req.headers.authorization) { res.writeHead(401); res.end('{}'); return; }
      if (req.method === 'POST' && req.url === '/api/v1/chat/') {
        res.writeHead(200, { 'content-type': 'text/plain', 'x-chat-id': '42' });
        let n = 0;
        const next = () => { if (n++ < 10) { res.write('The answer is 52 euros. '.repeat(40)); setTimeout(next, 2); } else res.end(); };
        return next();
      }
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify(req.url.startsWith('/api/v1/workspaces') ? [{ id: 1, name: 'Briefe' }] : { ok: true, url: req.url }));
    });
  });
  await listen(engine);
  const { server: relayServer } = createRelay({ dataDir: path.join(dir, 'relay') });
  await listen(relayServer);
  const relayPort = relayServer.address().port;
  const link = createPhoneLink({
    dir: path.join(dir, 'pc'), guard,
    getApi: () => ({ url: ready ? `http://127.0.0.1:${engine.address().port}` : null, token: signedIn ? 'LOCAL' : null }),
    now: () => Date.now() + later,
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }),
    firstPort: 0, listenHost: '127.0.0.1',
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, WebSocketImpl: WebSocket }),
  });
  await link.setEnabled(true);
  const q = new URL(link.startPairing().uri).searchParams;

  const control = http.createServer(async (req, res) => {
    const done = (text = '') => { res.writeHead(200); res.end(text); };
    const [, verb, what] = req.url.split('/').map(decodeURIComponent);
    if (verb === 'code') return done(new URL(link.startPairing().uri).searchParams.get('c'));
    if (verb === 'expire') { later += 11 * 60 * 1000; return done(); }
    if (verb === 'remove') { link.removeDevice(what); return done(); }
    if (verb === 'engine') { ready = what === 'on'; return done(); }
    if (verb === 'account') { signedIn = what === 'in'; return done(); }
    if (verb === 'offline') { guard.setOffline(true); await link.start(); return done(); }
    const m = /^\/away\/([^/]+)$/.exec(req.url);
    if (req.method !== 'POST' || !m) { res.writeHead(404); res.end(); return; }
    link.setAway(true);
    link.setDeviceAway(decodeURIComponent(m[1]), true);
    const online = await until(() => link.status().relay.state === 'online');
    res.writeHead(online ? 200 : 504);
    res.end();
  });
  await listen(control);

  const stop = () => {
    link.stop(); relayServer.close(); engine.close(); control.close();
    fs.rmSync(dir, { recursive: true, force: true });
    process.exit(0);
  };
  process.stdin.on('end', stop);
  process.stdin.on('close', stop);
  process.stdin.resume();

  console.log(JSON.stringify({
    homePort: link.status().port, relayURL: `ws://127.0.0.1:${relayPort}`, relayID: q.get('i'),
    fingerprint: q.get('f'), code: q.get('c'), controlPort: control.address().port,
  }));
})().catch((e) => { console.error(e); process.exit(1); });
