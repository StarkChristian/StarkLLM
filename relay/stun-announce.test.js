// The relay names the UDP port of its own STUN responder in hello and config only when RELAY_STUN_PORT holds a port
// (install.sh --stun). Unset or odd, both messages stay as they were, so every PC behaves as before.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const WebSocket = require('ws');
const { createRelay, stunPortOf } = require('./server');

async function helloFrom(options, t, { switchDirect = false } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-stun-'));
  const relay = createRelay({ dataDir: dir, directCheckMs: 20, ...options });
  await new Promise((r) => relay.server.listen(0, '127.0.0.1', r));
  const id = 'S'.repeat(10) + 't'.repeat(12);
  const pc = new WebSocket(`ws://127.0.0.1:${relay.server.address().port}/v1/pc?id=${id}`);
  t.after(async () => { pc.terminate(); await new Promise((r) => relay.server.close(r)); await relay.finish(); fs.rmSync(dir, { recursive: true, force: true }); });
  const next = () => new Promise((r) => pc.once('message', (d) => r(JSON.parse(String(d)))));
  const first = next();
  pc.on('open', () => pc.send(JSON.stringify({ type: 'auth', key: 'k'.repeat(43) })));
  const hello = await first;
  if (!switchDirect) return { hello };
  const changed = next();
  fs.writeFileSync(path.join(dir, 'direct-off'), '');
  return { hello, config: await changed };
}

test('without a STUN port, hello and config carry no stun field', async (t) => {
  const { hello, config } = await helloFrom({ stunPort: null }, t, { switchDirect: true });
  assert.deepStrictEqual(hello, { type: 'hello', direct: true, pong: true });
  assert.deepStrictEqual(config, { type: 'config', direct: false });
});

test('with a STUN port, hello and config name it, as a port only', async (t) => {
  const { hello, config } = await helloFrom({ stunPort: 3478 }, t, { switchDirect: true });
  assert.deepStrictEqual(hello, { type: 'hello', direct: true, stun: 3478, pong: true });
  assert.deepStrictEqual(config, { type: 'config', direct: false, stun: 3478 });
});

test('a value that is not a port is ignored', async (t) => {
  for (const bad of ['', '0', '65536', '-1', '3478.5', 'stun.example.org:3478', ' ', 'abc', undefined, null]) {
    assert.strictEqual(stunPortOf(bad), null, String(bad));
  }
  assert.strictEqual(stunPortOf('3478'), 3478);
  assert.strictEqual(stunPortOf(65535), 65535);
  const { hello } = await helloFrom({ stunPort: 'stun.example.org' }, t);
  assert.strictEqual(hello.stun, undefined);
});

// The phones test their STUN reading on desktop/test/fixtures/udp-wire.json ("stun"). With the relay's own server first
// in their list, that answer must be byte for byte what relay/deploy/stun-server.js sends, so their test covers it.
test('the shared STUN answer the phone apps test against is what the relay\'s own server sends', () => {
  const { answer } = require('./deploy/stun-server');
  const wire = require('../desktop/test/fixtures/udp-wire.json').stun;
  const sent = answer(Buffer.from(wire.request, 'hex'), wire.address, wire.port);
  assert.strictEqual(sent.toString('hex'), wire.answer);
});
