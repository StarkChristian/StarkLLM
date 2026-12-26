// IPv4 through NAT over UDP (udp-direct.js; docs/phone-away.md, "Direct over UDP"): the STUN answer, the packets
// (the same bytes as UdpTest.kt on Android), the reliable stream over a link that loses and reorders packets, punching
// on loopback, and that nothing without the key gets an answer.
const test = require('node:test');
const assert = require('node:assert');
const crypto = require('crypto');
const dgram = require('dgram');
const path = require('path');
const u = require('../udp-direct');
const { createFakeStun, bindingAnswer, isBindingRequest } = require(path.join(__dirname, '..', '..', 'relay', 'lab', 'nat', 'fake-stun'));

// the bytes shared with Android (UdpTest.kt) and iOS (UdpWireTests.swift)
const WIRE = require('./fixtures/udp-wire.json');

const loopback = (h) => h === '127.0.0.1';
const KEY = Buffer.from(WIRE.key, 'hex');
const SESSION = Buffer.from(WIRE.session, 'hex');

test('STUN: a plain binding request; only the XOR-MAPPED-ADDRESS of our own transaction is taken', () => {
  const tid = Buffer.from(WIRE.stun.tid, 'hex');
  const req = u.stunRequest(tid);
  assert.strictEqual(req.toString('hex'), STUN_REQ_HEX, 'the same bytes as UdpTest.kt: 20 bytes, no attribute, no app name');
  assert.ok(isBindingRequest(req));
  const ans = Buffer.from(STUN_ANS_HEX, 'hex');
  assert.deepStrictEqual(u.stunParse(ans, tid), { address: WIRE.stun.address, port: WIRE.stun.port });
  assert.strictEqual(u.stunParse(ans, Buffer.alloc(12, 8)), null, 'another transaction');
  // a lying MAPPED-ADDRESS next to it is ignored; an answer with MAPPED-ADDRESS only gives nothing
  assert.deepStrictEqual(u.stunParse(bindingAnswer(tid, '198.51.7.9', 50000, { decoy: true }), tid), { address: '198.51.7.9', port: 50000 });
  const mappedOnly = Buffer.from(WIRE.stun.mappedOnly, 'hex');
  assert.strictEqual(u.stunParse(mappedOnly, tid), null);
  assert.strictEqual(u.stunParse(req, tid), null, 'a request is no answer');
});

test('STUN against a stand-in for the public server: the sender address; an answer from another address is ignored', async () => {
  const server = createFakeStun();
  const port = await server.listen(0, '127.0.0.1');
  const recorded = [];
  const ep = u.createUdpEndpoint({ role: 'phone', stun: [{ host: '127.0.0.1', port }], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), record: (w) => recorded.push(w) });
  const liarSocket = dgram.createSocket('udp4');
  await new Promise((res) => liarSocket.bind(0, '127.0.0.1', res));
  const liar = createFakeStun({ answerFrom: liarSocket });
  const liarPort = await liar.listen(0, '127.0.0.1');
  const ep2 = u.createUdpEndpoint({ role: 'phone', stun: [{ host: '127.0.0.1', port: liarPort }], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try {
    const own = await ep.ensure();
    assert.deepStrictEqual(await ep.reflexive(), { host: '127.0.0.1', port: own });
    assert.deepStrictEqual(await ep.candidates(), [{ host: '127.0.0.1', port: own }]);
    assert.deepStrictEqual(recorded[0], { host: '127.0.0.1', port }, 'each request goes through record() (the network list)');
    // the right transaction, but from another port than the server asked: no address; three tries, then nothing
    const t0 = Date.now();
    assert.strictEqual(await ep2.reflexive(), null);
    assert.strictEqual(liar.requests(), 3);
    assert.ok(Date.now() - t0 < 3000);
  } finally {
    ep.stop();
    ep2.stop();
    liarSocket.close();
    await server.close();
    await liar.close();
  }
});

test('packets: the same bytes as on Android (UdpTest.kt)', () => {
  const probe = u.packet(u.T.PROBE, SESSION, KEY, u.probeBody(WIRE.probe.role, Buffer.from(WIRE.probe.nonce, 'hex')));
  assert.strictEqual(probe.toString('hex'), PROBE_HEX);
  const skey = u.sessionKey(KEY, SESSION);
  assert.strictEqual(skey.toString('hex'), SKEY_HEX);
  const data = u.packet(u.T.DATA, SESSION, skey, u.dataBody(WIRE.data.seq, WIRE.data.ack, Buffer.from(WIRE.data.payload, 'hex'), WIRE.data.fin));
  assert.strictEqual(data.toString('hex'), DATA_HEX);
  assert.strictEqual(u.packet(u.T.ACK, SESSION, skey, u.ackBody(WIRE.ack.ack, WIRE.ack.sack)).toString('hex'), WIRE.ack.hex);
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
  assert.deepStrictEqual(u.parseStun('stun.cloudflare.com:3478, 10.0.0.1:99,bad,x:0'), [{ host: 'stun.cloudflare.com', port: 3478 }, { host: '10.0.0.1', port: 99 }]);
  assert.deepStrictEqual(u.DEFAULT_STUN, [{ host: 'stun.cloudflare.com', port: 3478 }]);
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
  const r = createFakeStun();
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

const PROBE_HEX = WIRE.probe.hex;
const SKEY_HEX = WIRE.sessionKey;
const DATA_HEX = WIRE.data.hex;
const STUN_REQ_HEX = WIRE.stun.request;
const STUN_ANS_HEX = WIRE.stun.answer;

test('stopping one side tells the other at once: its streams end with a reset instead of waiting until the path is dead', async () => {
  const pc = u.createUdpEndpoint({ role: 'pc', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  const phone = u.createUdpEndpoint({ role: 'phone', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try {
    const pcC = [{ host: '127.0.0.1', port: await pc.ensure() }];
    const phoneC = [{ host: '127.0.0.1', port: await phone.ensure() }];
    const session = crypto.randomBytes(8).toString('hex');
    const pcSide = pc.expect(session, { key: KEY, candidates: phoneC });
    const ps = await phone.connect(session, { key: KEY, candidates: pcC });
    const ours = await pcSide;
    assert.ok(ps && ours);
    const t0 = Date.now();
    const closed = new Promise((resolve) => { ours.once('error', (e) => resolve(e.code)); ours.once('close', () => resolve('close')); });
    phone.stop();
    const timeout = new Promise((resolve) => setTimeout(() => resolve('no word from the phone'), 2000).unref());
    assert.strictEqual(await Promise.race([closed, timeout]), 'ECONNRESET');
    assert.ok(Date.now() - t0 < 2000);
  } finally {
    pc.stop();
    phone.stop();
  }
});

test('the socket closes only once the packets already handed to it are sent (or after a short while)', async () => {
  const events = require('events');
  const made = [];
  const createSocket = () => {
    const s = new events.EventEmitter();
    s.pending = [];
    s.closed = false;
    s.bind = (port, host, cb) => setImmediate(cb);
    s.address = () => ({ address: '127.0.0.1', port: 50555 });
    s.send = (buf, port, host, cb) => { s.pending.push(cb); };
    s.close = () => { s.closed = true; };
    made.push(s);
    return s;
  };
  const ep = u.createUdpEndpoint({ role: 'phone', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), createSocket });
  await ep.ensure();
  ep.connect(crypto.randomBytes(8).toString('hex'), { key: KEY, candidates: [{ host: '127.0.0.1', port: 40000 }] });
  const sock = made[0];
  assert.ok(sock.pending.length > 0, 'a probe is on its way');
  ep.stop();
  assert.strictEqual(sock.closed, false, 'not closed while a packet is still queued (Windows would drop it)');
  for (const cb of sock.pending.splice(0)) cb(null);
  assert.strictEqual(sock.closed, true, 'closed once it is out');

  // a socket that never confirms is closed anyway, a moment later
  const ep2 = u.createUdpEndpoint({ role: 'phone', stun: [], peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), createSocket });
  await ep2.ensure();
  ep2.connect(crypto.randomBytes(8).toString('hex'), { key: KEY, candidates: [{ host: '127.0.0.1', port: 40000 }] });
  ep2.stop();
  assert.strictEqual(made[1].closed, false);
  await new Promise((r) => setTimeout(r, 1200));
  assert.strictEqual(made[1].closed, true);
});
