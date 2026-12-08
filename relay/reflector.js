// The reflector of the StarkLLM relay (docs/phone-away.md, "Direct over UDP"): it answers a STUN binding request
// (RFC 8489) with the address and port it came from, and nothing else. A phone and a PC learn from it how the internet
// sees them, so that they can try to reach each other directly; the addresses they then swap go inside their own
// end-to-end encryption through the relay, never through this reflector.
//
//  * Only binding requests of at least 36 bytes are answered (StarkLLM's request carries a SOFTWARE attribute); the
//    answer is 32 bytes, so the reflector never sends more than it got (no amplification for forged senders).
//  * At most 20 answers per second per address and 2000 per second in all; everything else is dropped silently.
//  * It keeps nothing: no log of addresses, no state beyond the per-second counters.
'use strict';
const dgram = require('dgram');

const COOKIE = 0x2112a442;
const MIN_REQUEST = 36;
const PER_ADDRESS = 20;
const IN_ALL = 2000;

function bindingRequest(b) {
  if (b.length < MIN_REQUEST || b.length > 548) return null;
  if (b.readUInt16BE(0) !== 0x0001 || b.readUInt32BE(4) !== COOKIE) return null;
  if (b.readUInt16BE(2) !== b.length - 20 || b.readUInt16BE(2) % 4 !== 0) return null;
  return b.subarray(8, 20);
}

/** the binding success answer with XOR-MAPPED-ADDRESS (IPv4 only): 32 bytes */
function bindingAnswer(tid, address, port) {
  const b = Buffer.alloc(32);
  b.writeUInt16BE(0x0101, 0);
  b.writeUInt16BE(12, 2);
  b.writeUInt32BE(COOKIE, 4);
  Buffer.from(tid).copy(b, 8);
  b.writeUInt16BE(0x0020, 20);
  b.writeUInt16BE(8, 22);
  b[25] = 0x01;
  b.writeUInt16BE(port ^ (COOKIE >>> 16), 26);
  const [w, x, y, z] = address.split('.').map(Number);
  b.writeUInt32BE((((w << 24) | (x << 16) | (y << 8) | z) ^ COOKIE) >>> 0, 28);
  return b;
}

function createReflector({ now = () => Date.now(), perAddress = PER_ADDRESS, inAll = IN_ALL, createSocket = () => dgram.createSocket('udp4') } = {}) {
  const socket = createSocket();
  let second = 0;
  let total = 0;
  const counts = new Map();
  const stats = { answered: 0, dropped: 0 };
  socket.on('message', (b, rinfo) => {
    const s = Math.floor(now() / 1000);
    if (s !== second) { second = s; total = 0; counts.clear(); }
    const address = String(rinfo.address).replace(/^::ffff:/, '');
    const tid = rinfo.family === 'IPv4' || /^\d+\.\d+\.\d+\.\d+$/.test(address) ? bindingRequest(b) : null;
    const n = (counts.get(address) || 0) + 1;
    if (!tid || n > perAddress || total >= inAll) { stats.dropped += 1; return; }
    counts.set(address, n);
    total += 1;
    stats.answered += 1;
    socket.send(bindingAnswer(tid, address, rinfo.port), rinfo.port, rinfo.address, () => {});
  });
  socket.on('error', () => {});
  return {
    socket,
    stats,
    listen: (port, host = '0.0.0.0') => new Promise((resolve, reject) => {
      socket.once('error', reject);
      socket.bind(port, host, () => { socket.removeListener('error', reject); resolve(socket.address().port); });
    }),
    close: () => new Promise((resolve) => socket.close(resolve))
  };
}

module.exports = { createReflector, bindingRequest, bindingAnswer, MIN_REQUEST };
