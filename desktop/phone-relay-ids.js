// Relay ids per phone (docs/design/phone-anywhere.md, 5.1). Each pairing gets a relay id and secret of its own, written
// into that pairing's QR code, and the PC keeps one connection to the relay per phone that is allowed away from home.
// When a phone is removed or may no longer come from outside, its connection to the relay closes, and the relay refuses
// that phone before anything reaches this PC. Phones paired before this change share the PC's older id; it stays open
// only while one of them is allowed away from home. A pairing's id is registered at the relay when pairing (while
// "Phones away from home" is on), or as soon as that switch goes on, even before the phone itself is allowed away.
'use strict';
const crypto = require('crypto');

function newRelayId() {
  return { id: crypto.randomBytes(16).toString('base64url'), key: crypto.randomBytes(32).toString('base64url') };
}

// the same rules as the relay (relay/server.js): an entry that does not fit is never sent to the relay
const ID = /^[A-Za-z0-9_-]{22,64}$/;
const KEY = /^[A-Za-z0-9_-]{32,128}$/;
const validId = (r) => Boolean(r) && typeof r.id === 'string' && typeof r.key === 'string' && ID.test(r.id) && KEY.test(r.key);

/**
 * The relay ids this PC needs now: [{ id, key, device }], device being the phone's id, or null for the shared id of
 * older pairings. shared: the PC's older id (state.relay) or null; devices: the paired phones.
 */
function wantedIds(shared, devices) {
  const out = [];
  const seen = new Set();
  let older = false;
  for (const d of devices) {
    if (!d.away) continue;
    if (!validId(d.relay)) { older = true; continue; }
    if (d.relay.moving) older = true;   // still on the shared id until the phone comes on its own one
    // an id listed twice (a damaged file) stays with its first phone; the other one is refused on it
    if (seen.has(d.relay.id)) continue;
    seen.add(d.relay.id);
    out.push({ id: d.relay.id, key: d.relay.key, device: d.id });
  }
  if (older && validId(shared) && !seen.has(shared.id)) out.push({ id: shared.id, key: shared.key, device: null });
  return out;
}

// Older pairings move to an id of their own without pairing again: the PC gives each one an id ("moving"), registers it,
// and tells the phone in hello (relay_id) once the relay has it. Until the phone comes on that id, the shared id still
// takes it; the first request on its own id ends the move, and the shared id closes when no phone needs it any more.

/** gives every phone without an id of its own a new one that is still moving; true when something changed */
function giveOwnIds(devices) {
  let changed = false;
  for (const d of devices) if (!validId(d.relay)) { d.relay = { ...newRelayId(), moving: true }; changed = true; }
  return changed;
}

/**
 * A request that came through the relay: relayFor is the phone its id belongs to (null: the shared id). 'wrong': not
 * this phone's id; 'moved': the phone came on its own id for the first time (the move is over); null: fine.
 */
function relayCheck(device, relayFor) {
  const own = validId(device.relay);
  if (relayFor === null) return own && !device.relay.moving ? 'wrong' : null;
  if (relayFor !== device.id) return 'wrong';
  if (own && device.relay.moving) { delete device.relay.moving; return 'moved'; }
  return null;
}

/** the id to tell the phone in hello: only while it is moving, and only once the relay has it */
const relayIdToTell = (device) => (validId(device.relay) && device.relay.moving && device.relay.registered ? device.relay.id : undefined);

// Which state the user sees for all connections together: the best one.
const RANK = ['online', 'connecting', 'retrying', 'refused', 'offline', 'off'];
const REGISTER_MS = 30000;   // a registration that gets no answer is given up (tried again at the next sync)

/**
 * One relay client (phone-relay.js) per wanted id. createRelay(opts): makes a client; opts: what every client gets
 * (url, localPort, guard, log); onState(state): the state of all together changed; onDirect(allowed): the relay's switch;
 * onRegistered(id): the relay took this id (a client of the id was online once).
 */
function createRelayPool({ createRelay, opts, onState = () => {}, onDirect = () => {}, onRegistered = () => {},
  setTimer = setTimeout, clearTimer = clearTimeout, registerMs = REGISTER_MS }) {
  const clients = new Map();   // relay id -> { client, device, state }
  const registering = new Map(); // relay id -> { client, timer }: a short connection that only registers the id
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
      // a client that was stopped is no longer listened to, whatever it still reports
      onRelayed: (p, on) => {
        if (clients.get(w.id) !== entry) return;
        if (on) { ports.set(p, entry.device); entry.ports.add(p); } else { ports.delete(p); entry.ports.delete(p); }
      },
      onState: (s) => { if (clients.get(w.id) !== entry) return; entry.state = s; if (s === 'online') onRegistered(w.id); changed(); },
      onDirect });
    clients.set(w.id, entry);
    endRegistering(w.id);
    entry.client.start();
  }

  function endRegistering(id) {
    const r = registering.get(id);
    if (!r) return;
    registering.delete(id);
    clearTimer(r.timer);
    r.client.stop();
  }

  // connects once with this id and its secret, so that the relay keeps it for this PC, then closes again
  function register(w) {
    if (clients.has(w.id) || registering.has(w.id)) return;
    const r = { client: null, timer: null };
    r.client = createRelay({ ...opts, id: w.id, key: w.key, onRelayed: () => {}, onDirect: () => {},
      onState: (s) => {
        if (registering.get(w.id) !== r) return;
        if (s === 'online') { onRegistered(w.id); endRegistering(w.id); } else if (s === 'refused') endRegistering(w.id);
      } });
    registering.set(w.id, r);
    r.timer = setTimer(() => endRegistering(w.id), registerMs);
    if (r.timer && r.timer.unref) r.timer.unref();
    r.client.start();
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
    // the ids to register now ([{ id, key }]); those that already have a connection need none, and a registration
    // whose id is no longer in the list (phone removed, switch off, offline) ends at once
    register(list) {
      const want = list.filter(validId);
      const ids = new Set(want.map((w) => w.id));
      for (const id of Array.from(registering.keys())) if (!ids.has(id)) endRegistering(id);
      for (const w of want) register(w);
    },
    registering: () => registering.size,
    stop() { for (const id of Array.from(registering.keys())) endRegistering(id); this.sync([]); },
    // undefined: not a relayed connection; null: the shared id (older pairings); else the phone the id belongs to
    deviceOf: (port) => ports.get(port),
    isRelayedPort: (port) => ports.has(port),
    state: () => shown,
    size: () => clients.size,
  };
}

module.exports = { newRelayId, wantedIds, createRelayPool, giveOwnIds, relayCheck, relayIdToTell };
