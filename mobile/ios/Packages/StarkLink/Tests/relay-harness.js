// The PC side for StarkLink's relay test (Tests/StarkLinkTests/RelayTests.swift): relay/server.js, desktop/phonelink.js
// with desktop/phone-relay.js and a stand-in engine, all on 127.0.0.1, as relay/e2e.test.js sets them up.
// Prints one JSON line with what the phone needs, then answers on a small control server:
//   POST /away/<device id>   allows that phone away from home and to send documents, and waits until the PC is online at
//                            the relay
//   POST /code               a new pairing code (the answer is the code)
//   POST /pairing/<allow|refuse|wait>   what the person at the PC does with a pairing request (allow at first)
//   POST /asked              waits for a pairing request and answers the code the PC shows, or nothing after 10 s
//   POST /no-request         waits until no pairing request is shown
//   POST /expire             eleven minutes pass on the PC
//   POST /remove/<device id> that phone is removed on the PC
//   POST /engine/<on|off>    the engine is ready, or still starting
//   POST /account/<in|out>   somebody is signed in on the PC, or nobody
//   POST /offline            the PC goes fully offline
//   POST /direct-off, /direct-on   the relay's switch for direct connections (relay/relay-direct); answers when the PC
//                            heard it
// With --direct the PC offers the direct UDP way as in relay/direct.test.js: a STUN stand-in on 127.0.0.1 (its port is
// in the line it prints) and probes to 127.0.0.1 allowed. Without it the PC offers no direct way.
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
const { createDirect } = require(path.join(root, 'desktop/phone-direct'));
const { createFakeStun } = require(path.join(root, 'relay/lab/nat/fake-stun'));
const withDirect = process.argv.includes('--direct');

const until = async (fn, ms = 10000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 50)); }
  return false;
};
const listen = (server) => new Promise((r) => server.listen(0, '127.0.0.1', r));
// what happened on the PC side, with times, in the log of the test (standard error): a failed run can be read
const t0 = Date.now();
const log = (m) => console.error(`[relay-harness ${((Date.now() - t0) / 1000).toFixed(2)} s] ${m}`);
class LoggedWebSocket extends WebSocket {
  constructor(url, ...rest) {
    super(url, ...rest);
    const what = new URL(url).pathname;
    this.on('open', () => log(`pc: ${what} open`));
    this.on('close', (code) => log(`pc: ${what} closed (${code})`));
    this.on('error', (e) => log(`pc: ${what} error: ${e.message}`));
  }
}

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starklink-relay-'));
  let ready = true;
  let signedIn = true;
  let later = 0;
  let person = 'allow';
  const guard = createGuard({ dir: null });
  const engine = http.createServer((req, res) => {
    // like the real engine: an upload is answered after it was read
    log(`engine: ${req.method} ${req.url} (${req.headers['content-length'] || 'no'} bytes)`);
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
  const { server: relayServer } = createRelay({ dataDir: path.join(dir, 'relay'), log: (m) => log(`relay: ${m}`), directCheckMs: 100 });
  relayServer.on('upgrade', (req, socket) => {
    const what = String(req.url).split('?')[0];
    log(`relay: asked for ${what}`);
    socket.once('close', () => log(`relay: ${what} closed`));
  });
  await listen(relayServer);
  const relayPort = relayServer.address().port;
  const stunServer = withDirect ? createFakeStun() : null;
  const stun = stunServer ? [{ host: '127.0.0.1', port: await stunServer.listen(0, '127.0.0.1') }] : [];
  const loopback = (h) => h === '127.0.0.1';
  const link = createPhoneLink({
    dir: path.join(dir, 'pc'), guard,
    getApi: () => ({ url: ready ? `http://127.0.0.1:${engine.address().port}` : null, token: signedIn ? 'LOCAL' : null }),
    now: () => Date.now() + later,
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }),
    firstPort: 0, listenHost: '127.0.0.1', log, createHome: null,   // no home listener: the address above is made up
    relayUrl: `ws://127.0.0.1:${relayPort}`, createRelay: (o) => createRelayClient({ ...o, log, WebSocketImpl: LoggedWebSocket }),
    // a new phone waits for "Allow" on the computer (desktop/pair-confirm.js): here the test answers at once
    onChange: () => setImmediate(() => {
      const asked = link.status().pairRequest;
      if (asked && person !== 'wait') { log(`pc: ${person} for ${asked.name}`); link.answerPairing(asked.id, person === 'allow'); }
    }),
    ...(withDirect ? { createDirect: (o) => createDirect({ ...o, stun, udpPeerAllowed: loopback, interfaces: () => ({}) }) } : {}),
  });
  await link.setEnabled(true);
  link.setAway(true);   // the QR code names a relay id only with this on (registered before it is shown)
  const q = new URL((await link.preparePairing()).uri).searchParams;

  const control = http.createServer(async (req, res) => {
    const done = (text = '') => { res.writeHead(200); res.end(text); };
    const [, verb, what] = req.url.split('/').map(decodeURIComponent);
    if (verb === 'code') return done(new URL(link.startPairing().uri).searchParams.get('c'));
    if (verb === 'pairing') { person = what; return done(); }
    if (verb === 'asked') { await until(() => link.status().pairRequest); return done((link.status().pairRequest || {}).match); }
    if (verb === 'no-request') { const none = await until(() => !link.status().pairRequest); res.writeHead(none ? 200 : 504); return res.end(); }
    if (verb === 'expire') { later += 11 * 60 * 1000; return done(); }
    if (verb === 'remove') { link.removeDevice(what); return done(); }
    if (verb === 'engine') { ready = what === 'on'; return done(); }
    if (verb === 'account') { signedIn = what === 'in'; return done(); }
    if (verb === 'offline') { guard.setOffline(true); await link.start(); return done(); }
    if (verb === 'direct-off' || verb === 'direct-on') {
      const off = verb === 'direct-off';
      const file = path.join(dir, 'relay', 'direct-off');
      if (off) fs.writeFileSync(file, ''); else fs.rmSync(file, { force: true });
      const heard = await until(() => link.status().direct && link.status().direct.relayAllows === !off);
      res.writeHead(heard ? 200 : 504);
      return res.end();
    }
    const m = /^\/away\/([^/]+)$/.exec(req.url);
    if (req.method !== 'POST' || !m) { res.writeHead(404); res.end(); return; }
    link.setAway(true);
    link.setDeviceAway(decodeURIComponent(m[1]), true);
    link.setLevel(decodeURIComponent(m[1]), 'work');   // a new phone may only ask; these tests also send documents
    const online = await until(() => link.status().relay.state === 'online');
    res.writeHead(online ? 200 : 504);
    res.end();
  });
  await listen(control);

  const stop = () => {
    link.stop(); relayServer.close(); engine.close(); control.close();
    if (stunServer) stunServer.close();
    fs.rmSync(dir, { recursive: true, force: true });
    process.exit(0);
  };
  process.stdin.on('end', stop);
  process.stdin.on('close', stop);
  process.stdin.resume();

  console.log(JSON.stringify({
    homePort: link.status().port, relayURL: `ws://127.0.0.1:${relayPort}`, relayID: q.get('i'),
    fingerprint: q.get('f'), code: q.get('c'), controlPort: control.address().port, stunPort: stun.length ? stun[0].port : 0,
  }));
})().catch((e) => { console.error(e); process.exit(1); });
