// relay-direct off|on|status (the switch for direct connections) and what the relay tells PCs about it
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const WebSocket = require('ws');
const { createRelay } = require('./server');

const script = path.join(__dirname, 'relay-direct');
const run = (dataDir, arg) => execFileSync('sh', [script, arg], { env: { ...process.env, RELAY_DATA: dataDir } }).toString().trim();

test('relay-direct off|on: the relay says so in the hello and, when it changes, in a config message to every PC', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-direct-'));
  const { server } = createRelay({ dataDir: dir, directCheckMs: 30 });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  t.after(() => { server.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  assert.strictEqual(run(dir, 'status'), 'direct connections: on');

  const messages = [];
  const ws = new WebSocket(`ws://127.0.0.1:${server.address().port}/v1/pc?id=pcdirect0001pcdirect0001`);
  ws.on('open', () => ws.send(JSON.stringify({ type: 'auth', key: 'k'.repeat(43) })));
  ws.on('message', (d) => messages.push(JSON.parse(String(d))));
  const until = async (fn) => { for (let i = 0; i < 100 && !fn(); i += 1) await new Promise((r) => setTimeout(r, 20)); return fn(); };
  assert.ok(await until(() => messages.length >= 1), 'hello');
  assert.deepStrictEqual(messages[0], { type: 'hello', direct: true, pong: true });

  assert.match(run(dir, 'off'), /^direct connections: off/);
  assert.strictEqual(run(dir, 'status'), 'direct connections: off');
  assert.ok(await until(() => messages.length >= 2), 'config after off');
  assert.deepStrictEqual(messages[1], { type: 'config', direct: false });
  assert.strictEqual(ws.readyState, WebSocket.OPEN, 'the PC stays connected');

  // a PC that connects while it is off hears it in the hello
  const late = [];
  const ws2 = new WebSocket(`ws://127.0.0.1:${server.address().port}/v1/pc?id=pcdirect0002pcdirect0002`);
  ws2.on('open', () => ws2.send(JSON.stringify({ type: 'auth', key: 'm'.repeat(43) })));
  ws2.on('message', (d) => late.push(JSON.parse(String(d))));
  assert.ok(await until(() => late.length >= 1));
  assert.deepStrictEqual(late[0], { type: 'hello', direct: false, pong: true });

  assert.strictEqual(run(dir, 'on'), 'direct connections: on');
  assert.ok(await until(() => messages.length >= 3), 'config after on');
  assert.deepStrictEqual(messages[2], { type: 'config', direct: true });
  ws.close();
  ws2.close();
});
