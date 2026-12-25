// The kit for real networks (lab/real, docs/design/phone-anywhere.md 5.5) on one machine: its PC and phone stand-ins
// against a local relay and a stand-in STUN server, so the scripts Geek runs on real networks keep working. No network.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const readline = require('readline');
const { spawn } = require('child_process');
const { createRelay } = require('./server');
const { createFakeStun } = require('./lab/nat/fake-stun');
const { startPc, loopback } = require('./lab/pc-run');
const { createPhone } = require('./lab/phone-run');

const until = async (fn, ms = 8000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 50)); }
  return false;
};

async function world(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lab-kit-'));
  const { server } = createRelay({ dataDir: path.join(dir, 'relay'), directCheckMs: 50 });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const stunServer = createFakeStun();
  const stunPort = await stunServer.listen(0, '127.0.0.1');
  t.after(() => { server.close(); stunServer.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  return { dir, relayUrl: `ws://127.0.0.1:${server.address().port}`, stun: [{ host: '127.0.0.1', port: stunPort }], stunText: `127.0.0.1:${stunPort}` };
}

test('the stand-ins: direct over UDP, removing a phone, the relay switch off', async (t) => {
  const w = await world(t);
  const pc = await startPc({ dir: path.join(w.dir, 'pc'), relayUrl: w.relayUrl, stun: w.stun, phones: ['phone-1', 'phone-2'],
    link: { interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1' },
    direct: { udpPeerAllowed: loopback, interfaces: () => ({}) } });
  const udp = { peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}) };
  const [one, two] = pc.phones.map((p) => createPhone({ pair: p.pair, relayUrl: w.relayUrl, stun: w.stun, udp }));
  t.after(() => { one.stop(); two.stop(); pc.stop(); });
  assert.strictEqual(pc.status().relay, 'online');

  // jobs 1 and 2: the first answer through the relay, then the direct way, 2 MB both ways
  const out = await one.check();
  assert.strictEqual(out.first.via, 'relay');
  assert.strictEqual(out.result, 'direct');
  assert.strictEqual(out.direct_2mb_ok, true);
  assert.strictEqual(out.relay_2mb_ok, true);
  assert.ok(!JSON.stringify(out).includes('127.0.0.1'), 'the result names no address');

  // job 5: a removed phone is refused (at the relay once it has an id of its own, else by the PC); the other goes on
  assert.strictEqual((await one.tick()).via, 'relay');
  pc.remove('phone-1');
  assert.ok(await until(async () => Boolean((await one.tick()).refused)), 'the removed phone is refused');
  assert.strictEqual((await two.tick()).via, 'relay');

  // job 4: relay-direct off: the PC hears it, hello says no direct way, the next check stays on the relay
  fs.writeFileSync(path.join(w.dir, 'relay', 'direct-off'), '');
  assert.ok(await until(() => pc.status().relay_allows_direct === false), 'the PC heard "off"');
  const now = await two.tick();
  assert.strictEqual(now.via, 'relay');
  assert.strictEqual(now.direct_offered, false);
  const off = await two.check();
  assert.strictEqual(off.offer, '409 direct-off');
  assert.strictEqual(off.result, 'relay');
});

// a script of the kit as a child process: its lines, and a way to wait for one
function run(t, args) {
  const child = spawn(process.execPath, args, { stdio: ['pipe', 'pipe', 'inherit'] });
  const lines = [];
  const waits = [];
  readline.createInterface({ input: child.stdout }).on('line', (l) => {
    lines.push(l);
    for (const w of waits.slice()) if (w.re.test(l)) { waits.splice(waits.indexOf(w), 1); clearTimeout(w.timer); w.resolve(l); }
  });
  const exited = new Promise((r) => child.on('exit', r));
  t.after(() => { child.kill(); child.stdin.destroy(); });
  return {
    child, lines, exited,
    wait: (re, ms = 20000) => {
      const hit = lines.find((l) => re.test(l));
      if (hit) return Promise.resolve(hit);
      return new Promise((resolve, reject) => {
        const w = { re, resolve, timer: setTimeout(() => reject(new Error(`no line ${re} in:\n${lines.join('\n')}`)), ms) };
        waits.push(w);
      });
    }
  };
}

test('the scripts: pairing files, check, watch while a phone is removed, quit deletes the files; no secret or address in their lines', async (t) => {
  const w = await world(t);
  const out = path.join(w.dir, 'out');
  fs.mkdirSync(out);
  const pc = run(t, [path.join(__dirname, 'lab', 'real', 'pc.js'), '--relay', w.relayUrl, '--stun', w.stunText, '--phones', '2', '--out', out]);
  await pc.wait(/READY phone-1\.json phone-2\.json/);
  await pc.wait(/status .*"relay":"online"/);
  const files = ['phone-1.json', 'phone-2.json'].map((f) => path.join(out, f));
  const secrets = files.flatMap((f) => { const s = JSON.parse(fs.readFileSync(f, 'utf8')); return [s.token, s.pin, s.id]; });

  // check: loopback is no public address, so the direct way is not taken here and the relay answers
  const check = run(t, [path.join(__dirname, 'lab', 'real', 'phone.js'), files[0], 'check']);
  assert.strictEqual(await check.exited, 0, check.lines.join('\n'));
  const result = JSON.parse(check.lines.find((l) => l.includes('"result"'))).result;
  assert.strictEqual(result.first.via, 'relay');
  assert.strictEqual(result.result, 'relay');
  assert.strictEqual(result.relay_2mb_ok, true);

  // watch: answers, then "remove 1" on the PC, then refused
  const watch = run(t, [path.join(__dirname, 'lab', 'real', 'phone.js'), files[0], 'watch', '--seconds', '6']);
  await watch.wait(/"change":"answers via relay/);
  pc.child.stdin.write('remove 1\n');
  await pc.wait(/removed phone-1/);
  await watch.wait(/"change":"refused by the (relay|PC)/, 8000);
  assert.strictEqual(await watch.exited, 0);
  assert.match(watch.lines[watch.lines.length - 1], /"summary":\{"answered":\d+,"refused":\d+,"failed":0\}/);
  pc.child.stdin.write('status\n');
  await pc.wait(/status .*"phones":\["phone-2"\]/);

  pc.child.stdin.write('quit\n');
  await pc.wait(/pairing files deleted/);
  assert.strictEqual(await pc.exited, 0);
  assert.ok(files.every((f) => !fs.existsSync(f)), 'quit deleted the pairing files');

  for (const line of [...pc.lines, ...check.lines, ...watch.lines]) {
    assert.ok(!line.includes('127.0.0.1'), `no address: ${line}`);
    for (const s of secrets) assert.ok(!line.includes(s), `no secret: ${line}`);
  }
});
