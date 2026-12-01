// "Home network only": which network is a home, and what is open there. node --test
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createHomeNetworks, routes, identify, subnetOf, inSubnets, WINDOWS_SCRIPT } = require('../home-network');
const { createGuard, OfflineError } = require('../netguard');
const { setEngineHome, HOME_PATH } = require('../engine-offline');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-home-'));
const HOME = { gateway: '192.168.1.1', mac: 'AA-BB-CC-00-11-22', address: '192.168.1.20', prefix: 24, alias: 'WLAN', name: 'FRITZ!Box 7590', category: 'Private' };

test('ranges: only private ones of a home size', () => {
  assert.strictEqual(subnetOf('192.168.1.20', 24), '192.168.1.0/24');
  assert.strictEqual(subnetOf('10.20.30.40', 16), '10.20.0.0/16');
  assert.strictEqual(subnetOf('172.31.255.9', 30), '172.31.255.8/30');
  for (const [a, p] of [['8.8.8.8', 24], ['10.0.0.1', 8], ['172.32.0.1', 24], ['192.168.1.300', 24], ['fritz.box', 24], ['192.168.1.1', 0], ['192.168.1.1', 32], [null, null]]) assert.strictEqual(subnetOf(a, p), null, `${a}/${p}`);
  const at = ['192.168.1.0/24'];
  for (const h of ['192.168.1.1', '192.168.1.255', '::ffff:192.168.1.7']) assert.ok(inSubnets(h, at), h);
  for (const h of ['192.168.2.1', '192.168.1.7.example.org', 'nas.local', '', null, '192.168.1.007x', 'fd00::1']) assert.ok(!inSubnets(h, at), String(h));
  for (const bad of ['0.0.0.0/0', '8.8.8.0/24', '192.168.1.5/24', 'x']) assert.ok(!inSubnets('192.168.1.5', [bad]) && !inSubnets('8.8.8.8', [bad]), bad);
});

test('a network is known by its router; another router with the same addresses is another network', () => {
  const a = identify(HOME);
  assert.deepStrictEqual([a.name, a.subnet], ['FRITZ!Box 7590', '192.168.1.0/24']);
  assert.strictEqual(identify({ ...HOME, mac: 'aa:bb:cc:0:11:22', name: 'renamed' }).id, a.id, 'the same router, written differently');
  assert.notStrictEqual(identify({ ...HOME, mac: 'AA-BB-CC-00-11-23' }).id, a.id);
  assert.notStrictEqual(identify({ ...HOME, prefix: 23 }).id, a.id);
  for (const bad of [{ mac: '' }, { mac: '00-00-00-00-00-00' }, { alias: 'wg0' }, { alias: 'vEthernet (WSL)' }, { alias: 'Company VPN' }, { address: '8.8.8.8' }, { gateway: '10.0.0.1' }, { gateway: '0.0.0.0' }]) {
    assert.strictEqual(identify({ ...HOME, ...bad }), null, JSON.stringify(bad));
  }
  assert.ok(!identify({ ...HOME, name: 'a\u0000b' }).name.includes('\u0000'));
});

test('the system is asked, on each system in its way; anything unexpected is no network', async () => {
  assert.ok(!WINDOWS_SCRIPT.includes('"'));
  assert.deepStrictEqual(await routes({ platform: 'win32', powershell: async () => JSON.stringify([HOME]) }), [HOME]);
  assert.deepStrictEqual(await routes({ platform: 'win32', powershell: async () => JSON.stringify(HOME) }), [HOME], 'PowerShell unwraps a list of one');
  assert.deepStrictEqual(await routes({ platform: 'win32', powershell: async () => { throw new Error('blocked'); } }), []);
  const interfaces = () => ({ en0: [{ family: 'IPv4', address: '192.168.1.20', cidr: '192.168.1.20/24', internal: false }] });
  const mac = await routes({ platform: 'darwin', interfaces, run: async (f) => (f.endsWith('route') ? '  gateway: 192.168.1.1\n interface: en0\n' : '? (192.168.1.1) at aa:bb:cc:0:11:22 on en0') });
  assert.strictEqual(identify(mac[0]).id, identify(HOME).id);
  const linux = await routes({ platform: 'linux', interfaces: () => ({ wlan0: interfaces().en0 }), run: async (f, a) => JSON.stringify(a.includes('route') ? [{ gateway: '192.168.1.1', dev: 'wlan0' }] : [{ lladdr: 'aa:bb:cc:00:11:22' }]) });
  assert.strictEqual(identify(linux[0]).id, identify(HOME).id);
  assert.deepStrictEqual(await routes({ platform: 'linux', run: async () => 'not json' }), []);
});

function place(dir = tmp(), platform = 'win32') {
  const s = { now: [HOME], seen: [], ifs: 1 };
  s.make = () => createHomeNetworks({ dir, platform, look: async () => s.now, onChange: (x) => s.seen.push(x), interfaces: () => s.ifs });
  s.h = s.make();
  return s;
}

test('nothing is home until the user says so, and it is remembered', async () => {
  const s = place();
  await s.h.refresh();
  assert.deepStrictEqual(s.h.subnets(), []);
  const [n] = s.h.view().here;
  assert.deepStrictEqual([n.known, n.allowed], [false, true]);
  assert.strictEqual(s.h.confirm('something else'), false);
  assert.strictEqual(s.h.confirm(n.id), true);
  assert.deepStrictEqual(s.h.subnets(), ['192.168.1.0/24']);
  assert.deepStrictEqual(s.seen, [['192.168.1.0/24']]);
  const again = s.make();
  assert.deepStrictEqual(again.subnets(), [], 'not before it was looked');
  await again.refresh();
  assert.strictEqual(again.view().atHome, true);
  again.forget(n.id);
  assert.deepStrictEqual(again.subnets(), []);
  await s.make().refresh();
});

test('cafe, office, another router with the same addresses, a public network, a VPN: not at home', async () => {
  const s = place();
  await s.h.refresh();
  s.h.confirm(s.h.view().here[0].id);
  for (const other of [[{ ...HOME, mac: '02-00-00-00-00-01' }], [{ ...HOME, category: 'Public' }], [{ ...HOME, alias: 'tun0' }], [], [{ ...HOME, address: '192.168.2.9', gateway: '192.168.2.1' }]]) {
    s.now = other;
    await s.h.refresh();
    assert.deepStrictEqual(s.h.subnets(), [], JSON.stringify(other));
    s.now = [HOME];
    await s.h.refresh();
    assert.strictEqual(s.h.subnets().length, 1);
  }
  s.now = [HOME, { ...HOME, alias: 'tun0', address: '10.8.0.2', gateway: '10.8.0.1', name: 'VPN' }];
  await s.h.refresh();
  assert.deepStrictEqual(s.h.subnets(), ['192.168.1.0/24'], 'at home with a VPN on: only the home range');
  const pub = place();
  pub.now = [{ ...HOME, category: 'Public' }];
  await pub.h.refresh();
  assert.strictEqual(pub.h.confirm(pub.h.view().here[0].id), false, 'a public network cannot be confirmed');
});

test('a changed address means: not at home until it was looked again', async () => {
  const s = place();
  await s.h.tick();
  s.h.confirm(s.h.view().here[0].id);
  assert.strictEqual(await s.h.tick(), false, 'nothing changed, nothing asked');
  let during = null;
  s.ifs = 2;
  const real = s.h.subnets;
  const p = s.h.tick();
  during = real();
  await p;
  assert.deepStrictEqual(during, []);
  assert.strictEqual(real().length, 1);
  s.h.forgetPlace();
  assert.deepStrictEqual(real(), [], 'after sleep');
});

test('a file that cannot be read means no home', async () => {
  for (const text of ['{', '[1]', '{}', '']) {
    const dir = tmp();
    fs.writeFileSync(path.join(dir, 'home-networks.json'), text);
    const s = place(dir);
    await s.h.refresh();
    assert.deepStrictEqual(s.h.subnets(), [], text);
  }
});

test('the guard: at home only the features for home, only to that range, only by number; nothing at confidential', async () => {
  const g = createGuard({ dir: null });
  g.setHome(['192.168.1.0/24']);
  const may = (feature, url) => !g.refuses(feature, url);
  g.setLevel('home');
  assert.ok(may('phone_link', 'https://192.168.1.50'));
  assert.ok(may('mcp', 'http://192.168.1.60:8123'));
  for (const [f, u] of [['phone_link', 'https://192.168.2.50'], ['phone_relay', 'https://192.168.1.50'], ['phone_direct', 'https://192.168.1.50'], ['update_check', 'https://192.168.1.50'], ['ui', 'http://192.168.1.50'],
    ['web_task', 'http://192.168.1.50'], ['mcp', 'http://homeassistant.local:8123'], ['mcp', 'http://192.168.1.60.example.org'], ['mcp', 'https://example.org']]) assert.ok(!may(f, u), `${f} ${u}`);
  assert.doesNotThrow(() => g.inbound('phone_link', '::ffff:192.168.1.50'));
  assert.throws(() => g.inbound('phone_link', '192.168.2.50'), OfflineError);
  assert.strictEqual(g.closedFor('phone_link'), false);
  assert.strictEqual(g.closedFor('phone_relay'), true);
  const h = g.begin('mcp', 'http://192.168.1.60:8123');
  g.setHome([]);
  assert.strictEqual(h.signal.aborted, true, 'not at home any more: what runs ends');
  assert.strictEqual(g.closedFor('phone_link'), true);
  g.setHome(['192.168.1.0/24']);
  g.setLevel('confidential');
  assert.ok(!may('phone_link', 'https://192.168.1.50') && g.closedFor('phone_link'));
  g.setLevel('connected');
  assert.strictEqual(g.closedFor('phone_link'), false);
});

test('the engine is told with the key of the desktop app', async () => {
  const seen = [];
  await setEngineHome({ fetchFn: async (u, o) => { seen.push([u, o]); return { ok: true }; }, apiUrl: 'http://127.0.0.1:8000', key: 'k', subnets: ['192.168.1.0/24'] });
  assert.strictEqual(seen[0][0], `http://127.0.0.1:8000${HOME_PATH}`);
  assert.strictEqual(seen[0][1].headers['X-Desktop-Key'], 'k');
  assert.deepStrictEqual(JSON.parse(seen[0][1].body), { subnets: ['192.168.1.0/24'] });
});
