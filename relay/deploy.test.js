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
