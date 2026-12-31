'use strict';

// The phone link's certificate renewed without pairing again (desktop/pin-rollover.js), and the shared cases the phone
// apps follow (fixtures/pin-rollover.json).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createCertKeeper, lifetime, schedule, CERT_YEARS, NOTICE_DAYS, MARGIN_DAYS, READY_HEADER } = require('../pin-rollover');
const { createSelfSigned } = require('../selfcert');

const DAY = 24 * 60 * 60 * 1000;
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'pin-rollover.json'), 'utf8'));
const seal = (text) => `SEALED:${Buffer.from(text).toString('base64')}`;
const unseal = (data) => { if (!data.startsWith('SEALED:')) throw new Error('not sealed here'); return Buffer.from(data.slice(7), 'base64').toString('utf8'); };
const tmp = (t) => { const d = fs.mkdtempSync(path.join(os.tmpdir(), 'pin-rollover-')); t.after(() => fs.rmSync(d, { recursive: true, force: true })); return d; };

// ---- the phone's side, as the apps do it: the reference for the shared cases

const PIN = /^[A-Za-z0-9_-]{43}$/;
function phoneHello(link, via, hello) {
  if (via !== 'pin') return link;                                   // only a hello over the current pin names the next
  if (!('next_pin' in hello)) return { ...link, nextPin: null };
  const n = hello.next_pin;
  return PIN.test(n) && n !== link.pin ? { ...link, nextPin: n } : link;
}
function phoneConnect(link, certificate, answer) {
  const accepted = certificate === link.pin || (link.nextPin !== null && certificate === link.nextPin);
  if (accepted && certificate === link.nextPin && answer === '200') return { accepted, after: { ...link, pin: link.nextPin, nextPin: null } };
  return { accepted, after: link };
}
const phoneReadyHeader = (link) => link.nextPin;

// the person at the PC allows every pairing at once (the confirm itself: pair-confirm.test.js)
const allowAll = () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null });

test('the shared cases: 12 rules, 9 hello, 7 connect and 2 ready cases, every fingerprint well formed', () => {
  assert.strictEqual(fixture.rules.length, 12);
  assert.deepStrictEqual([fixture.hello.length, fixture.connect.length, fixture.ready.length], [9, 7, 2]);
  const pins = new Set();
  for (const c of [...fixture.hello, ...fixture.connect, ...fixture.ready]) {
    for (const l of [c.link, c.then].filter(Boolean)) {
      assert.match(l.pin, PIN, c.name);
      if (l.nextPin !== null) assert.match(l.nextPin, PIN, c.name);
      assert.strictEqual(l.id, 'link-1', `${c.name}: the link id never changes`);
      pins.add(l.pin);
    }
  }
  assert.ok(pins.size >= 2);
});

for (const c of fixture.hello) {
  test(`hello: ${c.name}`, () => assert.deepStrictEqual(phoneHello(c.link, c.via, c.hello), c.then));
}
for (const c of fixture.connect) {
  test(`connect: ${c.name}`, () => {
    const r = phoneConnect(c.link, c.certificate, c.answer);
    assert.strictEqual(r.accepted, c.accepted);
    assert.deepStrictEqual(r.after, c.then);
    if (!c.accepted) assert.strictEqual(c.answer, null, 'nothing is sent to a refused certificate');
  });
}
for (const c of fixture.ready) {
  test(`ready mark: ${c.name}`, () => assert.strictEqual(phoneReadyHeader(c.link), c.header));
}

// ---- the computer's side

function keeper(t, dir, clock, opts = {}) {
  const switched = [];
  const k = createCertKeeper({ dir, seal, unseal, now: () => clock.now, devices: () => (clock.devices || []).map((d) => (d.lastSeen ? d : { ...d, lastSeen: new Date(clock.now).toISOString() })), onSwitch: async () => switched.push((await k.current()).fingerprint), switchDelayMs: 0, ...opts });
  t.after(() => k.close());
  return { k, switched };
}
const ask = (k, device, mark) => k.hello(device, { headers: mark ? { [READY_HEADER]: mark } : {} });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
// onSwitch reads the new certificate a moment after check() is done
const settle = () => new Promise((r) => setImmediate(r));
// a phone in use (seen now, whatever the clock says), or one last seen at `lastSeen`
const phone = (id, lastSeen = null) => (lastSeen === null ? { id } : { id, created: new Date(lastSeen).toISOString(), lastSeen: new Date(lastSeen).toISOString() });

test(`a new certificate is planned for ${CERT_YEARS} years; an older, longer one counts from when it was made`, () => {
  const at = Date.UTC(2026, 11, 26);
  const two = lifetime(createSelfSigned({ years: CERT_YEARS, now: new Date(at) }).certPem);
  const twenty = lifetime(createSelfSigned({ years: 20, now: new Date(at) }).certPem);
  assert.ok(Math.abs(two.notAfter - (at + 730 * DAY)) < 2 * DAY);
  assert.ok(Math.abs(twenty.plannedEnd - two.plannedEnd) < 2 * DAY, 'the 20-year certificate is renewed like a 2-year one');
  assert.ok(twenty.notAfter > at + 19 * 365 * DAY);
});

test(`the next certificate is announced ${NOTICE_DAYS + MARGIN_DAYS} days before the planned end; the fixed date comes ${NOTICE_DAYS} days later, before the end`, () => {
  const at = Date.UTC(2027, 0, 1);
  const cert = createSelfSigned({ years: CERT_YEARS, now: new Date(at) }).certPem;
  const { plannedEnd, notAfter } = lifetime(cert);
  const s = schedule(cert, plannedEnd - 104 * DAY);
  assert.strictEqual(s.announceAt, plannedEnd - 104 * DAY);
  assert.strictEqual(s.switchBy, s.announceAt + NOTICE_DAYS * DAY);
  assert.ok(s.switchBy < notAfter);
  // a computer that was off and gives the notice late: never after the certificate ends
  assert.strictEqual(schedule(cert, notAfter - 10 * DAY).switchBy, notAfter - DAY);
});

test('before the notice: hello names no next certificate and nothing else is made', async (t) => {
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1) };
  const { k } = keeper(t, dir, clock);
  const cur = await k.current();
  assert.deepStrictEqual(ask(k, phone('a')), {});
  assert.strictEqual(k.next(), null);
  assert.deepStrictEqual(fs.readdirSync(dir).sort(), ['phone-link-cert.pem', 'phone-link-key.sealed']);
  assert.ok(Math.abs(lifetime(cur.certPem).notAfter - (clock.now + 730 * DAY)) < 2 * DAY);
});

test('at the notice: the next certificate is made with its key sealed, and hello names it with the fixed date', async (t) => {
  const dir = tmp(t);
  const start = Date.UTC(2027, 0, 1);
  const clock = { now: start, devices: [phone('a')] };
  const { k } = keeper(t, dir, clock);
  const cur = await k.current();
  clock.now = schedule(cur.certPem).announceAt;
  await k.check();
  const n = k.next();
  assert.ok(n && n.fingerprint !== cur.fingerprint);
  assert.ok(fs.existsSync(path.join(dir, 'phone-link-1-key.sealed')));
  assert.ok(!fs.existsSync(path.join(dir, 'phone-link-1-key.pem')));
  const h = ask(k, clock.devices[0]);
  assert.strictEqual(h.next_pin, n.fingerprint);
  assert.strictEqual(h.pin_switch, new Date(clock.now + NOTICE_DAYS * DAY).toISOString().slice(0, 10));
  assert.strictEqual((await k.current()).fingerprint, cur.fingerprint, 'still the current one until the switch');
});

test('it switches once every phone in use is ready; a phone not used for half a year does not hold it up', async (t) => {
  const dir = tmp(t);
  const start = Date.UTC(2027, 0, 1);
  const clock = { now: start, devices: [phone('a'), phone('b'), phone('old', start - 400 * DAY)] };
  const { k, switched } = keeper(t, dir, clock);
  const cur = await k.current();
  clock.now = schedule(cur.certPem).announceAt;
  await k.check();
  const n = k.next();
  ask(k, clock.devices[0], n.fingerprint);
  ask(k, clock.devices[1], 'not-a-pin');
  ask(k, clock.devices[1], cur.fingerprint);       // an old app, or one that missed it: not ready
  await wait(10);
  assert.deepStrictEqual(switched, []);
  ask(k, clock.devices[1], n.fingerprint);
  await wait(10);
  assert.deepStrictEqual(switched, [n.fingerprint]);
  assert.strictEqual(k.next(), null);
  assert.ok(!k.behind(clock.devices[0]) && !k.behind(clock.devices[1]));
  assert.deepStrictEqual(ask(k, clock.devices[0], n.fingerprint), {}, 'after the switch hello names no next one');
  const all = ['phone-link-1-cert.pem', 'phone-link-1-key.sealed', 'phone-link-rollover.json'];
  assert.deepStrictEqual(fs.readdirSync(dir).sort(), ['phone-link-cert.pem', 'phone-link-key.sealed', ...all].sort(), 'the old files stay until the next start');
  assert.strictEqual((await keeper(t, dir, clock).k.current()).fingerprint, n.fingerprint);
  assert.deepStrictEqual(fs.readdirSync(dir).sort(), all, 'removed once the plan read back');
});

test('at the fixed date it switches anyway; a phone that was not ready must pair again, until it reaches the new one', async (t) => {
  const dir = tmp(t);
  const start = Date.UTC(2027, 0, 1);
  const clock = { now: start, devices: [phone('a'), phone('b')] };
  const { k, switched } = keeper(t, dir, clock);
  const cur = await k.current();
  clock.now = schedule(cur.certPem).announceAt;
  await k.check();
  const n = k.next();
  ask(k, clock.devices[0], n.fingerprint);
  clock.now = k.next().switchBy - DAY;
  await k.check();
  await settle();
  assert.deepStrictEqual(switched, []);
  clock.now += DAY;
  await k.check();
  await settle();
  assert.deepStrictEqual(switched, [n.fingerprint]);
  assert.strictEqual(k.behind(clock.devices[0]), false);
  assert.strictEqual(k.behind(clock.devices[1]), true);
  ask(k, clock.devices[1]);                          // a hello over the new certificate: it has it after all
  assert.strictEqual(k.behind(clock.devices[1]), false);
});

test('the current certificate and the plan are kept: a new start listens with the one switched to', async (t) => {
  const dir = tmp(t);
  const start = Date.UTC(2027, 0, 1);
  const clock = { now: start, devices: [] };
  const a = keeper(t, dir, clock).k;
  const cur = await a.current();
  clock.now = schedule(cur.certPem).announceAt;
  const b = keeper(t, dir, clock).k;
  const made = await b.current();                    // no phones: nothing to wait for, it switches at once
  assert.notStrictEqual(made.fingerprint, cur.fingerprint);
  const c = keeper(t, dir, clock).k;
  assert.strictEqual((await c.current()).fingerprint, made.fingerprint);
  clock.devices = [phone('a')];
  clock.now = schedule(made.certPem).announceAt;     // two years on: the next one again
  const d = keeper(t, dir, clock).k;
  await d.current();
  assert.ok(d.next());
  assert.ok(fs.existsSync(path.join(dir, 'phone-link-2-cert.pem')));
});

test('only the next fingerprint counts as a ready mark; anything else does not write the plan', async (t) => {
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1), devices: [phone('a'), phone('b')] };
  const { k } = keeper(t, dir, clock);
  clock.now = schedule((await k.current()).certPem).announceAt;
  await k.check();
  const file = path.join(dir, 'phone-link-rollover.json');
  const before = fs.readFileSync(file, 'utf8');
  ask(k, clock.devices[0], 'A'.repeat(43));
  ask(k, clock.devices[0], 'short');
  assert.strictEqual(fs.readFileSync(file, 'utf8'), before);
  ask(k, clock.devices[0], k.next().fingerprint);
  assert.notStrictEqual(fs.readFileSync(file, 'utf8'), before);
});

test('a damaged plan: the newest certificate with complete files, and nothing removed', async (t) => {
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1), devices: [] };
  const first = await keeper(t, dir, clock).k.current();
  clock.now = schedule(first.certPem).announceAt;
  const made = await keeper(t, dir, clock).k.current();     // no phones: switched at once, the old files still there
  fs.writeFileSync(path.join(dir, 'phone-link-rollover.json'), '');   // as after a power cut
  const logged = [];
  const k = keeper(t, dir, clock, { log: (l) => logged.push(l) }).k;
  assert.strictEqual((await k.current()).fingerprint, made.fingerprint);
  assert.ok(fs.existsSync(path.join(dir, 'phone-link-cert.pem')), 'nothing removed while the plan is unreadable');
  assert.ok(logged.some((l) => /unreadable/.test(l)));
  fs.rmSync(path.join(dir, 'phone-link-1-key.sealed'));
  fs.writeFileSync(path.join(dir, 'phone-link-rollover.json'), '{');
  clock.devices = [phone('a')];                       // a phone in use: the old one is not switched away at once
  assert.strictEqual((await keeper(t, dir, clock).k.current()).fingerprint, first.fingerprint, 'files not complete: the one before');
});

test('a plan cut off while it was written (the .tmp is left): nothing is removed at that start', async (t) => {
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1), devices: [] };
  const first = await keeper(t, dir, clock).k.current();
  clock.now = schedule(first.certPem).announceAt;
  await keeper(t, dir, clock).k.current();
  fs.writeFileSync(path.join(dir, 'phone-link-rollover.json.tmp'), '{"gen":');
  await keeper(t, dir, clock).k.current();
  assert.ok(fs.existsSync(path.join(dir, 'phone-link-cert.pem')));
});

test('a switch cut off before its plan was renamed into place: the old certificate is kept, the phones still connect, and the switch is done again', async (t) => {
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1), devices: [phone('a')] };
  const { k } = keeper(t, dir, clock);
  const cur = await k.current();
  clock.now = schedule(cur.certPem).announceAt;
  await k.check();
  const n = k.next();
  const plan = fs.readFileSync(path.join(dir, 'phone-link-rollover.json'), 'utf8');
  // what the switch writes, left as .tmp: the power went off before the rename
  fs.writeFileSync(path.join(dir, 'phone-link-rollover.json.tmp'), JSON.stringify({ gen: 1, next: null, ready: {}, behind: [] }));
  k.close();
  const b = keeper(t, dir, clock).k;
  assert.strictEqual((await b.current()).fingerprint, cur.fingerprint, 'the plan still names the old one, and its files are there');
  assert.strictEqual(b.next().fingerprint, n.fingerprint, 'the notice the phones have is still the same');
  assert.strictEqual(fs.readFileSync(path.join(dir, 'phone-link-rollover.json'), 'utf8'), plan);
  ask(b, clock.devices[0], n.fingerprint);           // the phone is ready: the switch is done again, completely
  await wait(10);
  assert.strictEqual((await b.current()).fingerprint, n.fingerprint);
  assert.ok(!fs.existsSync(path.join(dir, 'phone-link-rollover.json.tmp')));
  assert.ok(fs.existsSync(path.join(dir, 'phone-link-cert.pem')), 'the old files stay until a later start reads the plan back');
  assert.strictEqual((await keeper(t, dir, clock).k.current()).fingerprint, n.fingerprint);
  assert.ok(!fs.existsSync(path.join(dir, 'phone-link-cert.pem')));
});

test('a computer that was off past the notice date gives a short notice and says so', async (t) => {
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1), devices: [phone('a')] };
  const first = await keeper(t, dir, clock).k.current();
  clock.now = lifetime(first.certPem).notAfter - 20 * DAY;
  const logged = [];
  const k = keeper(t, dir, clock, { log: (l) => logged.push(l) }).k;
  await k.current();
  assert.strictEqual(k.next().switchBy, lifetime(first.certPem).notAfter - DAY);
  assert.ok(logged.some((l) => /short notice/.test(l)));
});

test('a next certificate whose key cannot be opened is made again, with a new notice', async (t) => {
  const dir = tmp(t);
  const start = Date.UTC(2027, 0, 1);
  const clock = { now: start, devices: [phone('a')] };
  const a = keeper(t, dir, clock).k;
  const cur = await a.current();
  clock.now = schedule(cur.certPem).announceAt;
  await a.check();
  const first = a.next().fingerprint;
  fs.writeFileSync(path.join(dir, 'phone-link-1-key.sealed'), 'from another computer');
  clock.now += 10 * DAY;
  const b = keeper(t, dir, clock).k;
  assert.strictEqual((await b.current()).fingerprint, cur.fingerprint);
  assert.notStrictEqual(b.next().fingerprint, first);
  assert.strictEqual(b.next().switchBy, clock.now + NOTICE_DAYS * DAY);
});

test('a current key that cannot be opened: a new certificate and no rollover (the phones pair again)', async (t) => {
  const dir = tmp(t);
  const start = Date.UTC(2027, 0, 1);
  const clock = { now: start, devices: [phone('a')] };
  const a = keeper(t, dir, clock).k;
  const cur = await a.current();
  clock.now = schedule(cur.certPem).announceAt;
  await a.check();
  fs.writeFileSync(path.join(dir, 'phone-link-key.sealed'), 'from another computer');
  clock.now = start + DAY;                           // a new certificate, far from its own notice
  const b = keeper(t, dir, clock).k;
  assert.notStrictEqual((await b.current()).fingerprint, cur.fingerprint);
  assert.strictEqual(b.next(), null);
  assert.ok(!fs.existsSync(path.join(dir, 'phone-link-1-cert.pem')));
});

// ---- through the phone link, over TLS, with a phone that pins like the apps (phoneHello / phoneConnect above)

const http = require('http');
const https = require('https');
const { createPhoneLink } = require('../phonelink');
const { createGuard } = require('../netguard');
const { fingerprintOf } = require('../selfcert');

// a phone: refuses a certificate that is neither its pin nor its next one (nothing is sent), as the apps do
function phoneRequest(port, link, { method = 'GET', path: p = '/phone/v1/hello', token = null, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const headers = { ...(token ? { 'x-starkllm-device': token } : {}), ...(link.nextPin ? { [READY_HEADER]: link.nextPin } : {}) };
    const req = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false });
    req.on('socket', (s) => s.once('secureConnect', () => {
      const cert = fingerprintOf(s.getPeerCertificate(true).raw);
      if (cert !== link.pin && cert !== link.nextPin) { req.destroy(); resolve({ refused: true, cert }); return; }
      req.end(body === null ? undefined : JSON.stringify(body));
      req.once('response', (res) => {
        let text = '';
        res.on('data', (c) => { text += c; });
        res.on('end', () => resolve({ status: res.statusCode, json: JSON.parse(text || 'null'), cert }));
      });
    }));
    req.on('error', reject);
  });
}

test('through the phone link: notice in hello, the ready mark, the switch at the fixed date; the ready phone keeps working, the other pairs again', async (t) => {
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end('{}'); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  t.after(() => engine.close());
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1) };
  let link = null;
  const open = async () => {
    if (link) link.stop();
    link = createPhoneLink({ dir, guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }), pcName: 'Test-PC',
      interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', now: () => clock.now, seal, unseal, createConfirm: allowAll, createHome: null });
    await link.setEnabled(true);
    return link.status().port;
  };
  t.after(() => link && link.stop());
  let port = await open();
  const pair = async (name) => {
    const q = new URL(link.startPairing().uri).searchParams;
    const fresh = { id: 'link-1', pin: q.get('f'), nextPin: null };
    const r = await phoneRequest(port, fresh, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name } });
    assert.strictEqual(r.status, 200);
    return { link: fresh, token: r.json.token, id: r.json.device_id };
  };
  const a = await pair('Phone A');
  const b = await pair('Phone B');
  const hello = async (p) => {
    const r = await phoneRequest(port, p.link, { token: p.token });
    if (r.refused) return r;
    const via = r.cert === p.link.pin ? 'pin' : 'next';
    p.link = phoneConnect(p.link, r.cert, String(r.status)).after;
    if (via === 'pin' && r.status === 200) p.link = phoneHello(p.link, via, r.json);
    return r;
  };
  const first = a.link.pin;
  const announceAt = schedule(fs.readFileSync(path.join(dir, 'phone-link-cert.pem'), 'utf8')).announceAt;
  while (clock.now < announceAt) {                    // both phones in use all along
    clock.now = Math.min(clock.now + 150 * DAY, announceAt);
    assert.strictEqual((await hello(a)).status, 200);
    assert.strictEqual((await hello(b)).status, 200);
  }
  assert.strictEqual(a.link.nextPin, null);
  port = await open();                                // the next check: the next certificate is made
  const r1 = await hello(a);
  assert.match(r1.json.next_pin, PIN);
  assert.strictEqual(a.link.nextPin, r1.json.next_pin);
  assert.strictEqual(r1.cert, first, 'still served with the current certificate');
  await hello(a);                                     // now with the ready mark
  clock.now = Date.parse(`${r1.json.pin_switch}T00:00:00Z`) + DAY;
  port = await open();                                // the fixed date has come: switched, B was not ready
  assert.strictEqual(link.status().fingerprint, r1.json.next_pin);
  const r2 = await hello(a);
  assert.strictEqual(r2.status, 200);
  assert.deepStrictEqual(a.link, { id: 'link-1', pin: r1.json.next_pin, nextPin: null }, 'promoted after a 200 with its token');
  assert.ok(!('next_pin' in r2.json));
  assert.strictEqual((await hello(b)).refused, true, 'B never took the next fingerprint: it refuses the new certificate');
  const devices = link.status().devices;
  assert.deepStrictEqual(devices.map((d) => [d.id === a.id ? 'A' : 'B', d.repair]).sort(), [['A', false], ['B', true]]);
  port = await open();                                // the next start removes the old certificate
  assert.ok(!fs.existsSync(path.join(dir, 'phone-link-cert.pem')));
  assert.strictEqual((await hello(a)).status, 200);
});

// the phones judge each answer by the certificate of its connection (docs/android-companion.md): this holds only because
// a switch while the link runs closes every open connection, so nothing more is answered over the old certificate
test('a switch while the link runs closes every open connection: a kept-alive client gets nothing more on the old certificate', async (t) => {
  const engine = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'application/json' }); res.end('{}'); });
  await new Promise((r) => engine.listen(0, '127.0.0.1', r));
  t.after(() => engine.close());
  const dir = tmp(t);
  const clock = { now: Date.UTC(2027, 0, 1) };
  let link = null;
  const open = async () => {
    if (link) link.stop();
    link = createPhoneLink({ dir, guard: createGuard({ dir: null }), getApi: () => ({ url: `http://127.0.0.1:${engine.address().port}`, token: 'LOCAL' }), pcName: 'Test-PC',
      interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1', now: () => clock.now, seal, unseal, createConfirm: allowAll, createHome: null });
    await link.setEnabled(true);
    return link.status().port;
  };
  t.after(() => link && link.stop());
  let port = await open();
  const q = new URL(link.startPairing().uri).searchParams;
  const pin = q.get('f');
  const paired = await phoneRequest(port, { pin, nextPin: null }, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' } });
  assert.strictEqual(paired.status, 200);
  const announceAt = schedule(fs.readFileSync(path.join(dir, 'phone-link-cert.pem'), 'utf8')).announceAt;
  while (clock.now < announceAt) {                    // the phone is in use all along
    clock.now = Math.min(clock.now + 150 * DAY, announceAt);
    assert.strictEqual((await phoneRequest(port, { pin, nextPin: null }, { token: paired.json.token })).status, 200);
  }
  port = await open();                                // the next certificate is made

  const agent = new https.Agent({ keepAlive: true, maxSockets: 1 });
  t.after(() => agent.destroy());
  const kept = (headers = {}) => new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port, path: '/phone/v1/hello', agent, rejectUnauthorized: false,
      headers: { 'x-starkllm-device': paired.json.token, ...headers } }, (res) => {
      const socket = res.socket;                      // handed back to the agent once the answer is read
      const cert = fingerprintOf(socket.getPeerCertificate(true).raw);
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => resolve({ status: res.statusCode, json: JSON.parse(text || 'null'), socket, cert }));
    });
    req.on('error', reject);
    req.end();
  });
  const r1 = await kept();
  assert.strictEqual(r1.cert, pin);
  assert.match(r1.json.next_pin, PIN);
  const closed = new Promise((resolve) => r1.socket.once('close', resolve));
  const r2 = await kept({ [READY_HEADER]: r1.json.next_pin });   // the only phone in use is ready: the switch follows
  assert.strictEqual(r2.status, 200);
  assert.strictEqual(r2.socket, r1.socket, 'the client keeps its connection open');
  for (let i = 0; i < 200 && link.status().fingerprint !== r1.json.next_pin; i++) await wait(50);
  assert.strictEqual(link.status().fingerprint, r1.json.next_pin, 'switched while running');
  await Promise.race([closed, wait(2000).then(() => assert.fail('the connection over the old certificate is still open'))]);
  assert.ok(r1.socket.destroyed);
  port = link.status().port;
  const r3 = await kept();                            // a new connection, and only with the new certificate
  assert.notStrictEqual(r3.socket, r1.socket);
  assert.strictEqual(r3.cert, r1.json.next_pin);
  assert.strictEqual(r3.status, 200);
});
