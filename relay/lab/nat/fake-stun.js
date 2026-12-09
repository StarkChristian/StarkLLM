// A stand-in for a public STUN server (stun.cloudflare.com) in the tests and in the NAT lab (relay/lab/nat): it answers
// binding requests (RFC 8489) with the sender's address in XOR-MAPPED-ADDRESS. With decoy it also adds a MAPPED-ADDRESS
// that lies and a SOFTWARE attribute (real servers add other attributes); with answerFrom (a bound dgram socket) it
// answers from that other socket, like someone who guessed the transaction. `node fake-stun.js [port] [host]` runs it.
'use strict';
const dgram = require('dgram');

const COOKIE = 0x2112a442;

function isBindingRequest(b) {
  return b.length >= 20 && b.readUInt16BE(0) === 0x0001 && b.readUInt32BE(4) === COOKIE && 20 + b.readUInt16BE(2) === b.length;
}

function attribute(type, value) {
  const pad = (4 - (value.length % 4)) % 4;
  const a = Buffer.alloc(4 + value.length + pad);
  a.writeUInt16BE(type, 0);
  a.writeUInt16BE(value.length, 2);
  value.copy(a, 4);
  return a;
}

function bindingAnswer(tid, address, port, { decoy = false } = {}) {
  const ip = address.split('.').reduce((n, x) => ((n << 8) | Number(x)) >>> 0, 0);
  const xor = Buffer.alloc(8);
  xor[1] = 1;
  xor.writeUInt16BE(port ^ (COOKIE >>> 16), 2);
  xor.writeUInt32BE((ip ^ COOKIE) >>> 0, 4);
  const attrs = [];
  if (decoy) {
    const lie = Buffer.alloc(8);
    lie[1] = 1;
    lie.writeUInt16BE(9, 2);
    lie.writeUInt32BE(0x01020304, 4);
    attrs.push(attribute(0x0001, lie));
  }
  attrs.push(attribute(0x0020, xor));
  if (decoy) attrs.push(attribute(0x8022, Buffer.from('fake stun')));
  const body = Buffer.concat(attrs);
  const head = Buffer.alloc(20);
  head.writeUInt16BE(0x0101, 0);
  head.writeUInt16BE(body.length, 2);
  head.writeUInt32BE(COOKIE, 4);
  Buffer.from(tid).copy(head, 8, 0, 12);
  return Buffer.concat([head, body]);
}

function createFakeStun({ decoy = true, answerFrom = null } = {}) {
  const socket = dgram.createSocket('udp4');
  let requests = 0;
  socket.on('message', (b, rinfo) => {
    if (!isBindingRequest(b)) return;
    requests += 1;
    const ans = bindingAnswer(b.subarray(8, 20), rinfo.address.replace(/^::ffff:/, ''), rinfo.port, { decoy });
    (answerFrom || socket).send(ans, rinfo.port, rinfo.address);
  });
  return {
    listen: (port = 0, host = '127.0.0.1') => new Promise((resolve, reject) => {
      socket.once('error', reject);
      socket.bind(port, host, () => resolve(socket.address().port));
    }),
    close: () => new Promise((resolve) => { try { socket.close(resolve); } catch (e) { resolve(); } }),
    requests: () => requests
  };
}

if (require.main === module) {
  const s = createFakeStun({ decoy: true });
  s.listen(Number(process.argv[2] || 3478), process.argv[3] || '0.0.0.0').then((p) => console.log(`fake STUN server on udp ${p}`));
}

module.exports = { createFakeStun, bindingAnswer, isBindingRequest };
