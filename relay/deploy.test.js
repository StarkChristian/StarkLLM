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

test('Caddy speaks HTTP/1.1 and HTTP/2 only, so the firewall opens no UDP port for it', () => {
  const caddy = lines(read('Caddyfile'));
  assert.ok(caddy.includes('protocols h1 h2'));
});

test('the firewall lets in TCP 22, 80, 443 and a limited UDP 3478 only, logs nothing and forwards nothing', () => {
  const nft = lines(read('nftables.conf'));
  const input = nft.slice(nft.indexOf('chain input {'), nft.indexOf('chain forward {'));
  assert.ok(input.includes('type filter hook input priority filter; policy drop;'));
  assert.ok(nft.includes('type filter hook forward priority filter; policy drop;'));
  assert.ok(!nft.some((l) => /\blog\b/.test(l)), 'no log rule');
  const udp = input.filter((l) => /\budp\b/.test(l));
  assert.ok(udp.every((l) => l.startsWith('udp dport 3478 ')), 'no UDP port but STUN');
  assert.deepStrictEqual(udp.map((l) => l.split(' ').pop()), ['drop', 'drop', 'drop', 'drop', 'accept'], 'the limits come before the accept');
  assert.ok(udp.includes('udp dport 3478 udp sport < 1024 drop'), 'no answer to low source ports');
  assert.ok(udp.some((l) => /add @stun_v4 \{ ip saddr limit rate over \d+\/second/.test(l)), 'per IPv4 address');
  assert.ok(udp.some((l) => /add @stun_v6 \{ ip6 saddr limit rate over \d+\/second/.test(l)), 'per IPv6 address');
  assert.ok(udp.some((l) => /^udp dport 3478 limit rate over \d+\/second drop$/.test(l)), 'and in all');
  assert.ok(nft.includes('udp dport 3478 notrack') && nft.includes('udp sport 3478 notrack'),
    'STUN is not tracked, so a repeated request never counts as an established connection that skips the limits');
  assert.ok(input.indexOf('ct state established,related accept') < input.indexOf('udp dport 3478 accept'));
  const opened = new Set();
  for (const l of input.filter((x) => /\baccept$/.test(x) && /tcp dport/.test(x))) {
    for (const p of /tcp dport (?:\{ ([^}]+) \}|(\d+))/.exec(l).slice(1).filter(Boolean)[0].split(',')) opened.add(Number(p));
  }
  assert.deepStrictEqual([...opened].sort((a, b) => a - b), [22, 80, 443]);
  for (const set of ['ssh_v4', 'ssh_v6', 'stun_v4', 'stun_v6']) assert.ok(nft.includes(`set ${set} {`), set);
  assert.strictEqual(nft.filter((l) => l === 'timeout 1m').length, 4, 'each counted address is forgotten after a minute');
  assert.ok(lines(read('install.sh')).some((l) => l.includes('nft -c -f')), 'install.sh checks the rules before loading them');
});

test('the journal starts a new file each day, so 7 days are kept and not more', () => {
  assert.ok(lines(read('journald-starkllm-relay.conf')).includes('MaxFileSec=1day'));
});

test('the health check, the update and install.sh agree with the service and Caddy on names, ports and paths', () => {
  const { env, keys } = unit();
  const health = read('health-check.sh');
  const update = read('update.sh');
  const install = read('install.sh');
  const caddy = lines(read('Caddyfile'));
  assert.ok(health.includes(`PORT="\${RELAY_PORT:-${env.PORT}}"`), 'the health check asks the port the relay listens on');
  const site = caddy.find((l) => /^[a-z0-9-]+(\.[a-z0-9-]+)+ \{$/.test(l)).split(' ')[0];
  assert.ok(health.includes(`NAME="\${RELAY_NAME:-${site}}"`), 'and the name Caddy has the certificate for');
  assert.ok(update.includes(`HEALTH_URL="\${RELAY_HEALTH_URL:-http://127.0.0.1:${env.PORT}/health}"`));
  const prefix = /PREFIX="\$\{RELAY_PREFIX:-([^}]+)\}"/.exec(update)[1];
  assert.strictEqual(keys.WorkingDirectory, `${prefix}/current`, 'the service runs the release update.sh points to');
  const healthUnit = lines(read('starkllm-relay-health.service'));
  const exec = healthUnit.find((l) => l.startsWith('ExecStart=')).slice('ExecStart='.length).split(' ')[0];
  assert.ok(install.includes(`"$here/health-check.sh" ${exec}`), 'install.sh puts the health check where its unit starts it');
  assert.ok(install.includes('"$here/update.sh" /usr/local/sbin/starkllm-relay-update'));
  for (const f of ['starkllm-relay.service', 'starkllm-relay-health.service', 'starkllm-relay-health.timer', 'Caddyfile', 'nftables.conf', 'journald-starkllm-relay.conf', 'stun-server.js', 'starkllm-stun.service', 'starkllm-relay-stun.conf']) {
    assert.ok(install.includes(`"$here/${f}"`), `install.sh installs ${f}`);
  }
  assert.ok(lines(read('starkllm-relay-health.timer')).includes('OnUnitActiveSec=1min'));
  assert.ok(!/systemctl\S* restart caddy|restart "\$CADDY/.test(health), 'the health check never restarts Caddy');
});

const linux = process.platform === 'linux';

test('the shell scripts parse', { skip: !linux && 'bash scripts are checked on Linux' }, () => {
  const { spawnSync } = require('child_process');
  for (const f of ['update.sh', 'health-check.sh', 'install.sh']) {
    const r = spawnSync('bash', ['-n', path.join(__dirname, 'deploy', f)], { encoding: 'utf8' });
    assert.strictEqual(r.status, 0, `${f}: ${r.stderr}`);
  }
});

// update.sh asks the health check with curl, as on the server (install.sh checks that it is there)
const hasCurl = linux && require('child_process').spawnSync('sh', ['-c', 'command -v curl']).status === 0;
test('update.sh switches to a new release, goes back when it does not answer, and keeps three',
  { skip: (!linux && 'needs Linux') || (!hasCurl && 'needs curl, as on the server') }, async (t) => {
  const os = require('os');
  const http = require('http');
  const { spawn } = require('child_process');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-update-'));
  let answer = 'ok';
  const server = http.createServer((req, res) => res.end(answer));
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  t.after(() => { server.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const bin = path.join(dir, 'bin');
  fs.mkdirSync(bin);
  const calls = path.join(dir, 'calls');
  fs.writeFileSync(path.join(bin, 'systemctl'), `#!/bin/sh\necho "$@" >> ${calls}\n`, { mode: 0o755 });
  fs.writeFileSync(path.join(bin, 'npm'), '#!/bin/sh\nmkdir -p node_modules\n', { mode: 0o755 });
  const prefix = path.join(dir, 'opt');
  const env = {
    ...process.env, PATH: `${bin}:${process.env.PATH}`, RELAY_PREFIX: prefix, RELAY_WAIT: '2', NODE: process.execPath,
    RELAY_HEALTH_URL: `http://127.0.0.1:${server.address().port}/health`,
  };
  const run = (...args) => new Promise((resolve) => {
    const p = spawn('bash', [path.join(__dirname, 'deploy', 'update.sh'), ...args], { env });
    let out = '';
    p.stdout.on('data', (d) => { out += d; });
    p.stderr.on('data', (d) => { out += d; });
    p.on('close', (code) => resolve({ code, out }));
  });
  const current = () => path.basename(fs.realpathSync(path.join(prefix, 'current')));
  const releases = () => fs.readdirSync(path.join(prefix, 'releases')).sort();
  const pause = () => new Promise((r) => setTimeout(r, 1100));

  const first = await run(__dirname);
  assert.strictEqual(first.code, 0, first.out);
  const one = current();
  assert.match(one, /^local-\d{8}-\d{6}-\d+$/);
  for (const f of ['server.js', 'package.json', 'package-lock.json', 'relay-direct']) assert.ok(fs.existsSync(path.join(prefix, 'current', f)), f);
  assert.ok(fs.statSync(path.join(prefix, 'current', 'relay-direct')).mode & 0o111, 'relay-direct can be run');
  assert.deepStrictEqual(fs.readFileSync(calls, 'utf8').trim().split('\n'), ['restart starkllm-relay']);

  await pause();
  answer = 'not yet';   // the new release does not answer: back to the one before
  const bad = await run(__dirname);
  assert.notStrictEqual(bad.code, 0);
  assert.match(bad.out, /back to local-/);
  assert.strictEqual(current(), one);
  assert.strictEqual(fs.readFileSync(calls, 'utf8').trim().split('\n').length, 3, 'restarted on the new one and on the old one');

  answer = 'ok';
  for (let i = 0; i < 3; i += 1) { await pause(); assert.strictEqual((await run(__dirname)).code, 0); }
  assert.strictEqual(releases().length, 3, releases().join(' '));
  assert.ok(releases().includes(current()));

  const odd = await run('v1.2.3;true');
  assert.notStrictEqual(odd.code, 0, 'neither a release name nor a folder');
  const empty = fs.mkdtempSync(path.join(dir, 'empty-'));
  const missing = await run(empty);
  assert.match(missing.out, /server\.js is missing/);
  assert.ok(releases().includes(current()), 'a refused update changes nothing');
});

test('the STUN service runs the responder install.sh puts in place, on the port the firewall opens, in the sandbox', () => {
  const keys = {};
  const env = {};
  for (const l of lines(read('starkllm-stun.service'))) {
    const m = /^([A-Za-z]+)=(.*)$/.exec(l);
    if (!m) continue;
    if (m[1] === 'Environment') { const [k, ...v] = m[2].split('='); env[k] = v.join('='); } else keys[m[1]] = m[2];
  }
  const target = keys.ExecStart.split(' ')[1];
  assert.ok(read('install.sh').includes(`"$here/stun-server.js" ${target}`));
  assert.strictEqual(env.STUN_PORT, '3478');
  for (const [k, v] of Object.entries({ DynamicUser: 'yes', NoNewPrivileges: 'yes', ProtectSystem: 'strict', CapabilityBoundingSet: '', PrivateTmp: 'yes' })) {
    assert.strictEqual(keys[k], v, k);
  }
  assert.strictEqual(keys.StateDirectory, undefined, 'it stores nothing');
});

test('the STUN responder answers the apps\' own binding request with their address, and limits per address', async (t) => {
  const dgram = require('dgram');
  const { createStun, answer, keyOf } = require('./deploy/stun-server');
  const { stunRequest, stunParse } = require('../desktop/udp-direct');
  let now = 1_000_000;
  const stun = createStun({ port: 0, hosts: ['127.0.0.1'], now: () => now });
  await stun.ready;
  const client = dgram.createSocket('udp4');
  await new Promise((r) => client.bind(0, '127.0.0.1', r));
  t.after(() => { stun.close(); client.close(); });
  const port = stun.ports()[0];
  const ask = (req, wait = 300) => new Promise((resolve) => {
    const timer = setTimeout(() => { client.off('message', on); resolve(null); }, wait);
    const on = (b) => { clearTimeout(timer); client.off('message', on); resolve(b); };
    client.on('message', on);
    client.send(req, port, '127.0.0.1');
  });

  const tid = Buffer.alloc(12, 7);
  const reply = await ask(stunRequest(tid));
  assert.deepStrictEqual(stunParse(reply, tid), { address: '127.0.0.1', port: client.address().port }, 'the desktop app reads it');
  assert.ok(reply.length <= 44);
  assert.strictEqual(await ask(Buffer.from('not stun at all, but long enough!')), null, 'other datagrams get no answer');
  const odd = stunRequest(tid); odd.writeUInt16BE(0x0003, 0);
  assert.strictEqual(await ask(odd), null, 'only binding requests');

  let answered = 1;
  for (let i = 0; i < 30; i += 1) if (await ask(stunRequest(), 100)) answered += 1;
  assert.strictEqual(answered, 20, 'a burst of 20, then nothing more in the same instant');
  now += 1000;
  assert.ok(await ask(stunRequest()), 'more after a second');
  assert.ok(stun.counts.dropped >= 10);

  assert.strictEqual(answer(stunRequest(), '192.0.2.1', 1023 + 1).length, 32);
  const v6 = answer(stunRequest(tid), '2001:db8::1', 50000);
  assert.strictEqual(v6.length, 44);
  assert.strictEqual(v6[25], 0x02, 'IPv6 family');
  assert.strictEqual(keyOf('2001:db8:1:2:3:4:5:6'), keyOf('2001:db8:1:2::9'), 'one limit per IPv6 /64');
  assert.strictEqual(keyOf('::ffff:192.0.2.1'), '192.0.2.1');
});

test('the STUN responder never answers a low source port', () => {
  const { createStun } = require('./deploy/stun-server');
  const { stunRequest } = require('../desktop/udp-direct');
  const stun = createStun({ port: 0, hosts: [] });
  for (const port of [0, 19, 53, 123, 1000, 1023]) {
    assert.strictEqual(stun.reply(stunRequest(), { address: '192.0.2.1', port }), null, `port ${port}`);
  }
  assert.ok(stun.reply(stunRequest(), { address: '192.0.2.1', port: 1024 }));
  stun.close();
});

test('with --stun the relay names the port the STUN service answers on, and only then', () => {
  const env = {};
  for (const l of lines(read('starkllm-relay-stun.conf'))) {
    const m = /^Environment=([A-Z_]+)=(.*)$/.exec(l);
    if (m) env[m[1]] = m[2];
  }
  assert.ok(lines(read('starkllm-relay-stun.conf')).includes('[Service]'));
  const stunUnit = lines(read('starkllm-stun.service')).find((l) => l.startsWith('Environment=STUN_PORT='));
  assert.strictEqual(env.RELAY_STUN_PORT, stunUnit.split('=').pop(), 'the same port as the responder');
  assert.ok(lines(read('nftables.conf')).includes(`udp dport ${env.RELAY_STUN_PORT} accept`), 'the port the firewall opens');
  const install = lines(read('install.sh'));
  const dropin = '/etc/systemd/system/starkllm-relay.service.d/stun.conf';
  assert.ok(install.includes(`dropin=${dropin}`));
  const on = install.indexOf('if [ "$stun" = 1 ]; then');
  const off = install.indexOf('else', on);
  const end = install.indexOf('fi', install.indexOf('fi', off) + 1) + 1;
  const onPart = install.slice(on, off);
  const offPart = install.slice(off, end + 1);
  assert.ok(onPart.includes('put 0644 "$here/starkllm-relay-stun.conf" "$dropin"'));
  assert.ok(onPart.indexOf('systemctl restart starkllm-stun') < onPart.indexOf('systemctl restart starkllm-relay'),
    'the responder runs before the relay names it');
  assert.ok(offPart.includes('rm -f "$dropin"'));
  assert.ok(offPart.indexOf('systemctl restart starkllm-relay') < offPart.indexOf('systemctl disable --now starkllm-stun > /dev/null 2>&1 || true'),
    'the relay stops naming it before the responder stops');
});
