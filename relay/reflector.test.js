// The reflector (reflector.js): a STUN binding answer with the sender's address and port, nothing for anything else.
const test = require('node:test');
const assert = require('node:assert');
const dgram = require('dgram');
const { createReflector, bindingAnswer } = require('./reflector');

function request(tid) {
  const b = Buffer.alloc(36);
  b.writeUInt16BE(0x0001, 0); b.writeUInt16BE(16, 2); b.writeUInt32BE(0x2112a442, 4); tid.copy(b, 8);
  b.writeUInt16BE(0x8022, 20); b.writeUInt16BE(12, 22); Buffer.from('StarkLLM 1.0').copy(b, 24);
  return b;
}

test('a binding request gets the address and port it came from; other packets get nothing', async () => {
  const r = createReflector();
  const port = await r.listen(0, '127.0.0.1');
  const c = dgram.createSocket('udp4');
  await new Promise((res) => c.bind(0, '127.0.0.1', res));
  const got = [];
  c.on('message', (b) => got.push(b));
  const tid = Buffer.alloc(12, 3);
  c.send(request(tid), port, '127.0.0.1');
  c.send(Buffer.alloc(36), port, '127.0.0.1');
  c.send(request(tid).subarray(0, 20), port, '127.0.0.1');
  await new Promise((res) => setTimeout(res, 200));
  assert.strictEqual(got.length, 1);
  assert.ok(got[0].equals(bindingAnswer(tid, '127.0.0.1', c.address().port)));
  assert.deepStrictEqual(r.stats, { answered: 1, dropped: 2 });
  c.close();
  await r.close();
});
