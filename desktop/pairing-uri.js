'use strict';

// The content of the pairing QR code (docs/android-companion.md): the PC's name, its home addresses, the port, the
// certificate's fingerprint and the one-time code; with "Phones away from home", the relay and an id it already keeps
// for this PC (phone-relay-ids.js, registerNow).
function pairingUri({ pcName, addresses, port, fingerprint, code, relay = null }) {
  const q = new URLSearchParams({ v: '1', n: pcName, a: addresses.join(','), p: String(port), f: fingerprint, c: code });
  if (relay && relay.url && relay.id) { q.set('r', relay.url); q.set('i', relay.id); }
  return `starkllm://pair?${q.toString()}`;
}

module.exports = { pairingUri };
