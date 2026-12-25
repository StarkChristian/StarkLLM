// The kit for the relay on a rented server (relay/deploy, docs/design/phone-anywhere.md 5.2): no access log, the
// sandbox of the service, and the caller's address read from Caddy as configured there.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { proxySettings, addressOf } = require('./server');

const read = (f) => fs.readFileSync(path.join(__dirname, 'deploy', f), 'utf8');
// the lines of a file without its comments
const lines = (text) => text.split(/\r?\n/).map((l) => l.replace(/#.*$/, '').trim()).filter(Boolean);

function unit() {
  const env = {};
  const keys = {};
  for (const l of lines(read('starkllm-relay.service'))) {
    const m = /^([A-Za-z]+)=(.*)$/.exec(l);
    if (!m) continue;
    if (m[1] === 'Environment') { const [k, ...v] = m[2].split('='); env[k] = v.join('='); } else keys[m[1]] = m[2];
  }
  return { env, keys };
}

test('Caddy writes no access log and passes only the relay paths to the relay on this server', () => {
  const caddy = lines(read('Caddyfile'));
  assert.ok(!caddy.some((l) => /^log\b/.test(l)), 'no log directive (Caddy then writes no access log)');
  assert.ok(caddy.includes('relay.starkllm.com {'), 'the name stays the one the apps know');
  assert.ok(caddy.includes('reverse_proxy 127.0.0.1:8787'));
  assert.ok(caddy.includes('@relay path /v1/pc /v1/pc-stream /v1/phone /health'));
  assert.ok(caddy.includes('respond 404'), 'everything else: 404');
  assert.ok(caddy.includes('admin off'));
  assert.ok(!caddy.some((l) => /trusted_proxies|header_up\s+X-Forwarded-For/i.test(l)), 'Caddy sets the caller address itself');
});

test('the service is sandboxed, writes only its data folder and connects to nothing', () => {
  const { env, keys } = unit();
  for (const [k, v] of Object.entries({
    DynamicUser: 'yes', StateDirectory: 'starkllm-relay', NoNewPrivileges: 'yes', ProtectSystem: 'strict', ProtectHome: 'yes',
    PrivateTmp: 'yes', PrivateDevices: 'yes', IPAddressAllow: 'localhost', IPAddressDeny: 'any', CapabilityBoundingSet: '',
    RestrictNamespaces: 'yes', UMask: '0077',
  })) assert.strictEqual(keys[k], v, k);
  assert.strictEqual(keys.MemoryDenyWriteExecute, undefined, 'Node needs writable and executable memory');
  assert.strictEqual(env.HOST, '127.0.0.1', 'reachable only through Caddy');
  assert.strictEqual(env.RELAY_DATA, '/var/lib/starkllm-relay', 'the data folder is the state directory');
  assert.ok(Number(keys.LimitNOFILE) > 10000, 'room for the relay\'s own cap of 10,000 connections');
});

test('the relay reads the caller\'s address from Caddy as the service configures it, and from nobody else', () => {
  const settings = proxySettings(unit().env);
  const at = (peer, headers = {}) => addressOf({ socket: { remoteAddress: peer }, headers }, settings);
  assert.strictEqual(at('127.0.0.1', { 'x-forwarded-for': '203.0.113.7' }), '203.0.113.7');
  assert.strictEqual(at('::1', { 'x-forwarded-for': '2001:db8:1:2:3:4:5:6' }), '2001:db8:1:2', 'IPv6: one home is a /64');
  assert.strictEqual(at('127.0.0.1', { 'cf-connecting-ip': '198.51.100.1' }), '127.0.0.1', 'the Cloudflare header counts no more');
  assert.strictEqual(at('192.0.2.50', { 'x-forwarded-for': '203.0.113.7' }), '192.0.2.50', 'not from a caller outside this server');
});

test('the journal keeps a few days only', () => {
  const j = lines(read('journald-starkllm-relay.conf'));
  assert.ok(j.includes('MaxRetentionSec=7day'));
  assert.ok(j.some((l) => /^SystemMaxUse=\d+M$/.test(l)));
});

test('the service and Caddy agree on the port, and Caddy passes exactly the paths the relay serves', () => {
  const { env, keys } = unit();
  const caddy = lines(read('Caddyfile'));
  assert.ok(caddy.includes(`reverse_proxy 127.0.0.1:${env.PORT}`), 'Caddy forwards to the port the service listens on');
  assert.strictEqual(keys.ExecStart, `/usr/bin/node ${keys.WorkingDirectory}/server.js`);
  const source = fs.readFileSync(path.join(__dirname, 'server.js'), 'utf8');
  const served = new Set([...source.matchAll(/(?:pathname|req\.url) === '(\/[a-z0-9/-]+)'/g)].map((m) => m[1]));
  const passed = new Set(caddy.find((l) => l.startsWith('@relay path ')).split(/\s+/).slice(2));
  assert.deepStrictEqual([...passed].sort(), [...served].sort());
});

test('what the relay writes to its log and its data file holds no caller address and no secret', async (t) => {
  const os = require('os');
  const WebSocket = require('ws');
  const { createRelay } = require('./server');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-deploy-'));
  const logged = [];
  const relay = createRelay({ dataDir: dir, log: (m) => logged.push(String(m)), proxy: proxySettings(unit().env) });
  await new Promise((r) => relay.server.listen(0, '127.0.0.1', r));
  t.after(async () => { await new Promise((r) => relay.server.close(r)); fs.rmSync(dir, { recursive: true, force: true }); });
  const port = relay.server.address().port;
  const pcAddress = '203.0.113.77';
  const phoneAddress = '198.51.100.88';
  const id = 'Q'.repeat(10) + 'w'.repeat(12);
  const key = 'k'.repeat(20) + 'K'.repeat(23);
  const open = (p, from) => new WebSocket(`ws://127.0.0.1:${port}${p}`, { headers: { 'x-forwarded-for': from } });
  const closed = (ws) => new Promise((r) => ws.on('close', (code) => r(code)));
  const failed = (ws) => new Promise((r) => { ws.on('error', () => r()); ws.on('close', () => r()); });

  const pc = open(`/v1/pc?id=${id}`, pcAddress);
  pc.on('open', () => pc.send(JSON.stringify({ type: 'auth', key })));
  const hello = await new Promise((r) => pc.once('message', (d) => r(JSON.parse(String(d)))));
  assert.strictEqual(hello.type, 'hello');
  const opened = new Promise((r) => pc.once('message', (d) => r(JSON.parse(String(d)))));
  const phone = open(`/v1/phone?id=${id}`, phoneAddress);
  assert.strictEqual((await opened).type, 'open');
  phone.close();
  await failed(phone);
  const thief = open(`/v1/pc?id=${id}`, phoneAddress);   // the right id with a wrong secret
  thief.on('open', () => thief.send(JSON.stringify({ type: 'auth', key: 'x'.repeat(43) })));
  assert.strictEqual(await closed(thief), 4403);
  pc.close();
  await closed(pc);
  await new Promise((r) => setTimeout(r, 50));
  await relay.flush();

  assert.ok(logged.some((l) => l.startsWith('pc online')) && logged.some((l) => l.startsWith('pc offline')), logged.join('\n'));
  const stored = fs.readdirSync(dir).map((f) => fs.readFileSync(path.join(dir, f), 'utf8')).join('\n');
  assert.ok(stored.length > 0, 'the id was stored');
  for (const [what, text] of [['log', logged.join('\n')], ['data file', stored]]) {
    for (const secret of [pcAddress, phoneAddress, '203.0.113', '198.51.100', key, 'x'.repeat(43)]) {
      assert.ok(!text.includes(secret), `${what} holds ${secret}`);
    }
  }
  assert.ok(!logged.join('\n').includes(id), 'the log shows at most the start of an id');
});
