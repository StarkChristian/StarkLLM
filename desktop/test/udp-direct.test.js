// IPv4 through NAT over UDP (udp-direct.js; docs/phone-away.md, "Direct over UDP"): the reflector's answer, the packets
// (the same bytes as UdpTest.kt on Android), the reliable stream over a link that loses and reorders packets, punching
// on loopback, and that nothing without the key gets an answer.
const test = require('node:test');
const assert = require('node:assert');
const crypto = require('crypto');
const dgram = require('dgram');
const path = require('path');
const u = require('../udp-direct');
const { createReflector, bindingAnswer, bindingRequest } = require(path.join(__dirname, '..', '..', 'relay', 'reflector'));

const loopback = (h) => h === '127.0.0.1';
const KEY = Buffer.alloc(32, 7);
const SESSION = Buffer.from('0102030405060708', 'hex');

test('the reflector answers StarkLLM binding requests with the sender address, never more bytes than it got', async () => {
  const req = u.stunRequest(Buffer.alloc(12, 9));
  assert.strictEqual(req.length, 36);
  assert.ok(bindingRequest(req));
  const ans = bindingAnswer(Buffer.alloc(12, 9), '203.0.113.7', 40001);
  assert.ok(ans.length <= req.length, 'no amplification');
  assert.deepStrictEqual(u.stunParse(ans, Buffer.alloc(12, 9)), { address: '203.0.113.7', port: 40001 });
  assert.strictEqual(u.stunParse(ans, Buffer.alloc(12, 8)), null, 'another transaction');
  // a plain 20-byte request (other STUN clients) is too small to be answered
  const plain = Buffer.alloc(20); plain.writeUInt16BE(1, 0); plain.writeUInt32BE(0x2112a442, 4);
  assert.strictEqual(bindingRequest(plain), null);

  const r = createReflector();
  const port = await r.listen(0, '127.0.0.1');
  const ep = u.createUdpEndpoint({ role: 'phone', stun: [{ host: '127.0.0.1', port }], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try {
    const own = await ep.ensure();
    assert.deepStrictEqual(await ep.reflexive(), { host: '127.0.0.1', port: own });
    assert.deepStrictEqual(await ep.candidates(), [{ host: '127.0.0.1', port: own }]);
  } finally {
    ep.stop();
    await r.close();
  }
});

test('the reflector drops floods per address', async () => {
  let t = 1000;
  const sent = [];
  const fake = { on(ev, fn) { if (ev === 'message') this.msg = fn; }, send: (b) => sent.push(b), bind() {}, close: (cb) => cb && cb() };
  const r = createReflector({ now: () => t, createSocket: () => fake });
  for (let i = 0; i < 50; i += 1) fake.msg(u.stunRequest(), { address: '198.18.0.1', port: 1, family: 'IPv4' });
  assert.strictEqual(sent.length, 20);
  t += 1000;
  fake.msg(u.stunRequest(), { address: '198.18.0.1', port: 1, family: 'IPv4' });
  assert.strictEqual(sent.length, 21);
  fake.msg(Buffer.from('hello there, this is not stun at all!!'), { address: '198.18.0.2', port: 1, family: 'IPv4' });
  assert.strictEqual(sent.length, 21);
});

test('packets: the same bytes as on Android (UdpTest.kt)', () => {
  const probe = u.packet(u.T.PROBE, SESSION, KEY, u.probeBody(u.ROLE.phone, Buffer.alloc(8, 0xaa)));
  assert.strictEqual(probe.toString('hex'), PROBE_HEX);
  const skey = u.sessionKey(KEY, SESSION);
  assert.strictEqual(skey.toString('hex'), SKEY_HEX);
  const data = u.packet(u.T.DATA, SESSION, skey, u.dataBody(5, 3, Buffer.from('hi'), false));
  assert.strictEqual(data.toString('hex'), DATA_HEX);
  assert.deepStrictEqual(u.peek(data), { type: u.T.DATA, session: '0102030405060708' });
  assert.ok(u.open(data, skey));
  const bad = Buffer.from(data); bad[14] ^= 1;
  assert.strictEqual(u.open(bad, skey), null, 'a changed byte');
  assert.strictEqual(u.open(data, KEY), null, 'another key');
});

test('candidates: literal public IPv4 addresses only, ports from 1024, at most four, no names', () => {
  const c = u.cleanCandidates([
    { host: '8.8.4.4', port: 5000 }, { host: '192.168.1.2', port: 5000 }, { host: '100.64.1.1', port: 4000 }, { host: 'evil.example', port: 4000 },
    { host: '8.8.4.4', port: 5000 }, { host: '1.1.1.1', port: 0 }, { host: '1.1.1.1', port: 70000 }, { host: '1.1.1.1', port: 53 },
    { host: '1.1.1.1', port: 1023 }, { host: '9.9.9.9', port: 1024 },
    { host: '9.9.9.10', port: 2000 }, { host: '9.9.9.11', port: 3000 }, { host: '9.9.9.12', port: 4000 }, null, 'x'
  ]);
  assert.deepStrictEqual(c, [{ host: '8.8.4.4', port: 5000 }, { host: '9.9.9.9', port: 1024 }, { host: '9.9.9.10', port: 2000 }, { host: '9.9.9.11', port: 3000 }]);
  assert.deepStrictEqual(u.hostCandidates(7, { eth0: [{ family: 'IPv4', address: '81.2.3.4', internal: false }, { family: 'IPv4', address: '10.0.0.2', internal: false }] }), [{ host: '81.2.3.4', port: 7 }]);
  assert.deepStrictEqual(u.parseStun('stun.starkllm.com:3478, 10.0.0.1:99,bad,x:0'), [{ host: 'stun.starkllm.com', port: 3478 }, { host: '10.0.0.1', port: 99 }]);
});

// two streams joined by a link that loses, duplicates and reorders packets
function lossyPair({ loss = 0.1, seed = 1 } = {}) {
  let s = seed;
  const rnd = () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; };
  const deliver = (from, to) => (buf) => {
    if (rnd() < loss) return;
    const copies = rnd() < 0.05 ? 2 : 1;
    for (let i = 0; i < copies; i += 1) {
      setTimeout(() => {
        const p = u.peek(buf);
        const body = u.open(buf, to.skey);
        if (!p || !body) return;
        // a closed side still acknowledges the last packets for a while (the endpoint's "lingering" sessions)
        if (to.destroyed) { if (p.type === u.T.DATA && !from.destroyed) from.receive(u.T.ACK, u.ackBody(to.expected)); return; }
        to.receive(p.type, body);
      }, 2 + Math.floor(rnd() * 15));
    }
  };
  const a = new u.UdpStream({ session: SESSION, key: KEY, send: (b) => deliver(a, b2)(b) });
  const b2 = new u.UdpStream({ session: SESSION, key: KEY, send: (b) => deliver(b2, a)(b) });
  return [a, b2];
}

const collect = (s) => new Promise((resolve, reject) => { const parts = []; s.on('data', (c) => parts.push(c)); s.on('end', () => resolve(Buffer.concat(parts))); s.on('error', reject); });

test('the stream delivers everything in order over a link that loses 10 % and reorders, both ways, and closes cleanly', async () => {
  const [a, b] = lossyPair({ loss: 0.1, seed: 42 });
  const one = crypto.randomBytes(600 * 1024);
  const two = crypto.randomBytes(150 * 1024 + 17);
  const gotB = collect(b);
  const gotA = collect(a);
  const closed = Promise.all([new Promise((r) => a.once('close', r)), new Promise((r) => b.once('close', r))]);
  a.end(one);
  b.end(two);
  const [x, y] = await Promise.all([gotB, gotA]);
  assert.ok(x.equals(one), 'a -> b');
  assert.ok(y.equals(two), 'b -> a');
  await closed;
  assert.ok(!a.errored && !b.errored, 'closed without an error');
});

test('a stream whose other side is gone ends with an error instead of hanging', async () => {
  let t = 0;
  const s = new u.UdpStream({ session: SESSION, key: KEY, send: () => {}, now: () => t, setTimer: () => null, clearTimer: () => {} });
  const err = new Promise((resolve) => s.once('error', resolve));
  s.write(Buffer.from('question'));
  for (let i = 0; i < 40; i += 1) { t += 4000; s.tick(); }
  assert.strictEqual((await err).code, 'ETIMEDOUT');
});

test('punching on loopback: both sides find each other, the stream carries data; the PC listens to nothing else', async () => {
  const r = createReflector();
  const rport = await r.listen(0, '127.0.0.1');
  const stun = [{ host: '127.0.0.1', port: rport }];
  const streams = [];
  const pc = u.createUdpEndpoint({ role: 'pc', stun, peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), onStream: (s, info) => streams.push({ s, info }) });
  const phone = u.createUdpEndpoint({ role: 'phone', stun, peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try {
    const session = crypto.randomBytes(8).toString('hex');
    const pcC = await pc.candidates();
    const phoneC = await phone.candidates();
    const pcSide = pc.expect(session, { key: KEY, candidates: phoneC, info: { deviceId: 'd1' } });
    const ps = await phone.connect(session, { key: KEY, candidates: pcC });
    assert.ok(ps, 'the phone got a stream');
    await pcSide;
    assert.strictEqual(streams.length, 1);
    assert.deepStrictEqual(streams[0].info, { deviceId: 'd1' });
    const got = new Promise((resolve) => streams[0].s.once('data', resolve));
    ps.write('ping');
    assert.strictEqual(String(await got), 'ping');
    const back = new Promise((resolve) => ps.once('data', resolve));
    streams[0].s.write('pong');
    assert.strictEqual(String(await back), 'pong');

    // a scanner (no key, random session, or garbage) gets no byte back
    const scanner = dgram.createSocket('udp4');
    await new Promise((res) => scanner.bind(0, '127.0.0.1', res));
    let answered = 0;
    scanner.on('message', () => { answered += 1; });
    const port = pc.port();
    for (const b of [Buffer.from('hello'), u.packet(u.T.PROBE, crypto.randomBytes(8), KEY, u.probeBody(0)),
      u.packet(u.T.PROBE, Buffer.from(session, 'hex'), crypto.randomBytes(32), u.probeBody(0)), u.stunRequest()]) {
      scanner.send(b, port, '127.0.0.1');
    }
    await new Promise((res) => setTimeout(res, 300));
    assert.strictEqual(answered, 0);
    scanner.close();
    ps.destroy();
    streams[0].s.destroy();
  } finally {
    pc.stop();
    phone.stop();
    await r.close();
  }
});

test('a session id is used once: a second attempt with it is refused and cannot drop the first one', async () => {
  const pc = u.createUdpEndpoint({ role: 'pc', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  const phone = u.createUdpEndpoint({ role: 'phone', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try {
    const pcC = [{ host: '127.0.0.1', port: await pc.ensure() }];
    const phoneC = [{ host: '127.0.0.1', port: await phone.ensure() }];
    const session = crypto.randomBytes(8).toString('hex');
    const pcSide = pc.expect(session, { key: KEY, candidates: phoneC });
    assert.ok(pc.taken(session));
    // the same id again (a phone that repeats it, or someone who saw it): refused at once, the first attempt stays
    assert.strictEqual(await pc.expect(session, { key: KEY, candidates: phoneC }), null);
    assert.strictEqual(pc.sessions(), 1);
    const ps = await phone.connect(session, { key: KEY, candidates: pcC });
    const ours = await pcSide;
    assert.ok(ps && ours, 'the first attempt still connects');
    const got = new Promise((resolve) => ours.once('data', resolve));
    ps.write('still here');
    assert.strictEqual(String(await got), 'still here');
    // after the stream closed, the id stays refused while the closed session lingers
    const closed = new Promise((resolve) => ours.once('close', resolve));
    ours.destroy();
    await closed;
    assert.strictEqual(pc.sessions(), 0);
    assert.ok(pc.taken(session));
    assert.strictEqual(await pc.expect(session, { key: KEY, candidates: phoneC }), null);
    ps.destroy();
  } finally {
    pc.stop();
    phone.stop();
  }
});

test('once a probe came through, the session is bound to that address and port; a second port of the same host gets nothing', async () => {
  const pc = u.createUdpEndpoint({ role: 'pc', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  const phone = u.createUdpEndpoint({ role: 'phone', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  const other = dgram.createSocket('udp4');
  try {
    await new Promise((res) => other.bind(0, '127.0.0.1', res));
    const pcPort = await pc.ensure();
    const session = crypto.randomBytes(8).toString('hex');
    const pcSide = pc.expect(session, { key: KEY, candidates: [{ host: '127.0.0.1', port: await phone.ensure() }] });
    const ps = await phone.connect(session, { key: KEY, candidates: [{ host: '127.0.0.1', port: pcPort }] });
    const ours = await pcSide;
    assert.ok(ps && ours);
    let answered = 0;
    other.on('message', () => { answered += 1; });
    // a correct probe (right key and session) from another port of the same host: not answered, not followed
    other.send(u.packet(u.T.PROBE, Buffer.from(session, 'hex'), KEY, u.probeBody(u.ROLE.phone)), pcPort, '127.0.0.1');
    await new Promise((res) => setTimeout(res, 200));
    assert.strictEqual(answered, 0);
    assert.strictEqual(ours.remotePort, phone.port());
    ps.destroy();
    ours.destroy();
  } finally {
    other.close();
    pc.stop();
    phone.stop();
  }
});

test('a reader that does not read: the stream stops acknowledging instead of buffering without end, and resumes', async () => {
  // two streams joined directly (no loss); the receiving side is not read for a while
  const deliver = (to) => (buf) => setImmediate(() => { const p = u.peek(buf); const body = u.open(buf, to.skey); if (p && body && !to.destroyed) to.receive(p.type, body); });
  const a = new u.UdpStream({ session: SESSION, key: KEY, send: (b) => deliver(b2)(b) });
  const b2 = new u.UdpStream({ session: SESSION, key: KEY, send: (b) => deliver(a)(b) });
  try {
    const data = crypto.randomBytes(3 * 1024 * 1024);
    a.write(data);
    a.end();
    await new Promise((res) => setTimeout(res, 400));
    assert.ok(b2.paused, 'the receiver paused');
    assert.ok(b2.readableLength <= 1024 * 1024 + u.MSS, `at most about 1 MB waits unread (${b2.readableLength})`);
    assert.ok(a.inflight.size + a.queue.length > 0, 'the sender holds the rest');
    const got = await collect(b2);
    assert.ok(got.equals(data), 'everything arrives once the reader reads');
  } finally {
    a.destroy();
    b2.destroy();
  }
});

test('punching gives up after its time when the other side never answers (a symmetric NAT or carrier NAT)', async () => {
  const blackhole = dgram.createSocket('udp4');
  await new Promise((res) => blackhole.bind(0, '127.0.0.1', res));
  const phone = u.createUdpEndpoint({ role: 'phone', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), punchMs: 600 });
  try {
    await phone.ensure();
    const t0 = Date.now();
    const s = await phone.connect(crypto.randomBytes(8).toString('hex'), { key: KEY, candidates: [{ host: '127.0.0.1', port: blackhole.address().port }] });
    assert.strictEqual(s, null);
    assert.ok(Date.now() - t0 < 1500);
    assert.strictEqual(phone.sessions(), 0);
    // no candidate the phone may send to: no probe at all
    assert.strictEqual(await phone.connect(crypto.randomBytes(8).toString('hex'), { key: KEY, candidates: [{ host: '10.0.0.1', port: 9 }] }), null);
  } finally {
    phone.stop();
    blackhole.close();
  }
});

const PROBE_HEX = '534c5501010203040506070800aaaaaaaaaaaaaaaa58f71dc5874a4625edc15f3fb506907b';
const SKEY_HEX = 'c03b1ab1bb9f1aa9f62444e7a586db0e0b8afb027eefb83ae9a3bcebcd5679bb';
const DATA_HEX = '534c55100102030405060708000000000500000003686951d30077f9f2c40d53bb3af08259bb1c';
