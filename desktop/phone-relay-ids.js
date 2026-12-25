// Relay ids per phone (docs/design/phone-anywhere.md, 5.1). Each pairing gets a relay id and secret of its own, written
// into that pairing's QR code, and the PC keeps one connection to the relay per phone that is allowed away from home.
// When a phone is removed or may no longer come from outside, its connection to the relay closes, and the relay refuses
// that phone before anything reaches this PC. Phones paired before this change share the PC's older id; it stays open
// only while one of them is allowed away from home.
'use strict';
const crypto = require('crypto');

function newRelayId() {
  return { id: crypto.randomBytes(16).toString('base64url'), key: crypto.randomBytes(32).toString('base64url') };
}

const validId = (r) => Boolean(r) && typeof r.id === 'string' && typeof r.key === 'string';

/**
 * The relay ids this PC needs now: [{ id, key, device }], device being the phone's id, or null for the shared id of
 * older pairings. shared: the PC's older id (state.relay) or null; devices: the paired phones.
 */
function wantedIds(shared, devices) {
  const out = [];
  let older = false;
  for (const d of devices) {
    if (!d.away) continue;
    if (validId(d.relay)) out.push({ id: d.relay.id, key: d.relay.key, device: d.id });
    else older = true;
  }
  if (older && validId(shared)) out.push({ id: shared.id, key: shared.key, device: null });
  return out;
}

// Which state the user sees for all connections together: the best one.
const RANK = ['online', 'connecting', 'retrying', 'refused', 'offline', 'off'];

/**
 * One relay client (phone-relay.js) per wanted id. createRelay(opts): makes a client; opts: what every client gets
 * (url, localPort, guard, log); onState(state): the state of all together changed; onDirect(allowed): the relay's switch.
 */
function createRelayPool({ createRelay, opts, onState = () => {}, onDirect = () => {} }) {
  const clients = new Map();   // relay id -> { client, device, state }
  const ports = new Map();     // local port of a relayed connection -> device id or null (shared id)
  let shown = 'off';

  function changed() {
    const states = Array.from(clients.values(), (c) => c.state);
    const best = RANK.find((s) => states.includes(s)) || 'off';
    if (best !== shown) { shown = best; onState(best); }
  }

  function start(w) {
    const entry = { client: null, device: w.device, state: 'off', ports: new Set() };
    entry.client = createRelay({ ...opts, id: w.id, key: w.key,
      onRelayed: (p, on) => {
        if (on) { ports.set(p, entry.device); entry.ports.add(p); } else { ports.delete(p); entry.ports.delete(p); }
      },
      onState: (s) => { entry.state = s; changed(); },
      onDirect });
    clients.set(w.id, entry);
    entry.client.start();
  }

  function end(id) {
    const entry = clients.get(id);
    if (!entry) return;
    clients.delete(id);
    entry.client.stop();
    for (const p of entry.ports) ports.delete(p);
  }

  return {
    // wanted: from wantedIds (an empty list stops everything)
    sync(wanted) {
      const ids = new Set(wanted.map((w) => w.id));
      for (const id of Array.from(clients.keys())) if (!ids.has(id)) end(id);
      for (const w of wanted) if (!clients.has(w.id)) start(w);
      changed();
    },
    stop() { this.sync([]); },
    // undefined: not a relayed connection; null: the shared id (older pairings); else the phone the id belongs to
    deviceOf: (port) => ports.get(port),
    isRelayedPort: (port) => ports.has(port),
    state: () => shown,
    size: () => clients.size,
  };
}

module.exports = { newRelayId, wantedIds, createRelayPool };
