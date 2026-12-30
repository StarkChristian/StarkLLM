// The PC's side of the StarkLLM relay (relay/server.js, docs/phone-away.md): while phones may be used away from home,
// the desktop app keeps one connection to the relay. For each phone that connects there, it opens a second connection
// and passes its bytes to the phone link's own TLS server on this PC (phonelink.js), unchanged. The TLS connection is
// between the phone and this PC: the relay and this file only see encrypted bytes.
'use strict';
const net = require('net');

const PING_MS = 25000;
const HELLO_MS = 20000;              // a relay that takes the connection and says nothing: given up after this, and tried again
const REFUSED_MS = 15 * 60 * 1000;   // a refused id is tried again after this (an older relay says the same for "too many today")

/**
 * url: the relay ("wss://relay.example"); id, key: this PC's relay id and secret; localPort(): the phone link's port;
 * guard: the network layer (feature "phone_relay"); onRelayed(port, on): a local connection of the relay starts/ends
 * (the phone link tells relayed connections apart by their local port); onDirect(allowed): the relay's switch for direct
 * connections ("direct" in its hello and config messages; an older relay sends none); WebSocketImpl: for tests.
 * stunPort(): the UDP port of the relay's own STUN server ("stun" in the same messages, only when it runs one), else null.
 */
function createRelayClient({ url, id, key, localPort, guard, log = () => {}, onRelayed = () => {}, onState = () => {}, onDirect = () => {},
  WebSocketImpl = globalThis.WebSocket, setTimer = setTimeout, clearTimer = clearTimeout, pingMs = PING_MS, helloMs = HELLO_MS }) {
  let control = null;
  let stopped = true;
  let retry = 1000;
  let retryTimer = null;
  let pingTimer = null;
  let helloTimer = null;
  let state = 'off';
  let stunPort = null;   // from the latest hello or config; a relay restarted without its STUN server sends none
  const streams = new Set();
  const host = (() => { try { return new URL(url).hostname; } catch { return ''; } })();

  function setState(s) {
    if (s !== state) { state = s; onState(s); }
  }

  function wsUrl(path, extra = '') {
    return `${url.replace(/\/+$/, '')}${path}?id=${encodeURIComponent(id)}${extra}`;
  }

  function open(path, extra) {
    const ws = new WebSocketImpl(wsUrl(path, extra));
    ws.binaryType = 'arraybuffer';
    ws.addEventListener('open', () => ws.send(JSON.stringify({ type: 'auth', key })));
    return ws;
  }

  function connect() {
    if (stopped || control) return;
    if (guard && guard.isOffline()) { setState('offline'); return; }
    if (guard) guard.record({ feature: 'phone_relay', host, purpose: 'Phones away from home: the connection to the StarkLLM relay (only encrypted bytes pass)', scheme: 'wss' });
    setState('connecting');
    const ws = open('/v1/pc');
    control = ws;
    // A connection can die without a word (a tunnel, a proxy or a network change in between): the PC would stay "online"
    // for good while the relay has dropped it. So the relay must say hello in time, and a relay whose hello says that
    // it answers pings ("pong", from 1.2.0 on) must answer each one. Nothing more is expected of an older relay.
    let answers = false;
    let waiting = false;
    ws.addEventListener('message', (ev) => {
      if (control !== ws || typeof ev.data !== 'string') return;   // a late word of a connection already given up
      waiting = false;
      let m = null;
      try { m = JSON.parse(ev.data); } catch { return; }
      if (m.type === 'hello') { clearTimeout(helloTimer); answers = m.pong === true; retry = 1000; setState('online'); log('phone relay: online'); }
      if ((m.type === 'hello' || m.type === 'config') && typeof m.direct === 'boolean') {
        onDirect(m.direct);
        stunPort = Number.isInteger(m.stun) && m.stun >= 1 && m.stun <= 65535 ? m.stun : null;
      }
      if (m.type === 'open' && typeof m.sid === 'string' && /^[A-Za-z0-9_-]{8,64}$/.test(m.sid)) stream(m.sid);
    });
    const closed = (ev) => {
      if (control !== ws) return;
      control = null;
      clearInterval(pingTimer);
      clearTimeout(helloTimer);
      if (stopped) return;
      if (ev && ev.code === 4403) {
        setState('refused');
        log('phone relay: the relay refused this PC (another PC has its id); trying again in 15 minutes');
        retryTimer = setTimer(connect, REFUSED_MS);
        return;
      }
      if (ev && ev.code === 4430) log('phone relay: the relay takes no new PC right now; trying again');
      setState('retrying');
      retryTimer = setTimer(connect, retry);
      retry = Math.min(retry * 2, 60000);
    };
    ws.addEventListener('close', closed);
    ws.addEventListener('error', () => { try { ws.close(); } catch { /* closed */ } });
    const giveUp = (why) => {
      if (control !== ws) return;
      log(`phone relay: ${why}; connecting again`);
      closed();                          // not left to the close event: a dead connection may not give one
      try { ws.close(); } catch { /* closed */ }
    };
    clearTimeout(helloTimer);
    helloTimer = setTimeout(() => giveUp('no answer from the relay'), helloMs);
    clearInterval(pingTimer);
    pingTimer = setInterval(() => {
      if (answers && waiting) { giveUp('the connection went silent'); return; }
      try { if (ws.readyState === 1) { ws.send('{"type":"ping"}'); waiting = true; } } catch { /* closed */ }
    }, pingMs);
  }

  // one phone connection: relay <-> the phone link's TLS server on this PC
  function stream(sid) {
    if (guard && guard.isOffline()) return;
    const ws = open('/v1/pc-stream', `&sid=${encodeURIComponent(sid)}`);
    let sock = null;
    const queue = [];
    const end = () => {
      streams.delete(ws);
      if (sock) { onRelayed(sock.localPort, false); sock.destroy(); }
      try { ws.close(); } catch { /* closed */ }
    };
    streams.add(ws);
    ws.addEventListener('open', () => {
      sock = net.connect({ host: '127.0.0.1', port: localPort() });
      sock.on('connect', () => {
        onRelayed(sock.localPort, true);
        for (const b of queue.splice(0)) sock.write(b);
      });
      sock.on('data', (b) => { try { ws.send(b); } catch { end(); } });
      sock.on('close', end);
      sock.on('error', end);
    });
    ws.addEventListener('message', (ev) => {
      if (typeof ev.data === 'string') return;
      const b = Buffer.from(ev.data);
      if (sock && !sock.connecting) sock.write(b);
      else queue.push(b);
    });
    ws.addEventListener('close', end);
    ws.addEventListener('error', end);
  }

  return {
    start() { if (!stopped) return; stopped = false; retry = 1000; connect(); },
    stop() {
      stopped = true;
      clearTimer(retryTimer);
      clearInterval(pingTimer);
      clearTimeout(helloTimer);
      if (control) { try { control.close(); } catch { /* closed */ } control = null; }
      for (const ws of Array.from(streams)) { try { ws.close(); } catch { /* closed */ } }
      streams.clear();
      setState('off');
    },
    state: () => state,
    stunPort: () => stunPort,
  };
}

module.exports = { createRelayClient };
