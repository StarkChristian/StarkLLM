'use strict';

// The phone link listens on the computer's home addresses only (never on all addresses), and not on adapters of a
// network that Windows marks as Public.

const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const { createHomeListeners } = require('../home-listen');
const { parseProfiles, publicInterfaces } = require('../net-profile');
const { homeAddresses } = require('../home-network');
const { createPhoneLink } = require('../phonelink');
const { createGuard } = require('../netguard');

// a fake net.createServer: records where it listens; 127.0.0.1 stands in for the home address
function fakeServers() {
  const made = [];
  const createServer = (onConnection) => {
    const s = net.createServer(onConnection);
    const listen = s.listen.bind(s);
    s.listen = (port, host, cb) => { made.push({ host, port, s }); return listen(port, '127.0.0.1', cb); };
    return s;
  };
  return { made, createServer };
}

test('Windows network profiles: the adapters of Public networks, one profile or several', () => {
  assert.deepStrictEqual([...parseProfiles('{"InterfaceAlias":"WLAN","NetworkCategory":0}')], ['WLAN']);
  assert.deepStrictEqual([...parseProfiles('[{"InterfaceAlias":"Ethernet","NetworkCategory":1},{"InterfaceAlias":"WLAN","NetworkCategory":"Public"},{"InterfaceAlias":"Work","NetworkCategory":2}]')], ['WLAN']);
  assert.deepStrictEqual([...parseProfiles('')], []);
  assert.strictEqual(parseProfiles('not json'), null);
});

test('only Windows has network profiles; an error means "not known"', async () => {
  assert.strictEqual(await publicInterfaces({ platform: 'darwin' }), null);
  const run = (cmd, args, opts, cb) => cb(null, '{"InterfaceAlias":"WLAN","NetworkCategory":0}');
  assert.deepStrictEqual([...await publicInterfaces({ platform: 'win32', run })], ['WLAN']);
  assert.strictEqual(await publicInterfaces({ platform: 'win32', run: (c, a, o, cb) => cb(new Error('no')) }), null);
});

test('home addresses leave out the adapters of a Public network', () => {
  const ifs = { Ethernet: [{ family: 'IPv4', address: '192.168.0.47', internal: false }], WLAN: [{ family: 'IPv4', address: '10.0.0.5', internal: false }] };
  assert.deepStrictEqual(homeAddresses(ifs), ['192.168.0.47', '10.0.0.5']);
  assert.deepStrictEqual(homeAddresses(ifs, new Set(['WLAN'])), ['192.168.0.47']);
});

test('one listener per home address, closed when the network becomes Public or goes away', async (t) => {
  let ifs = { Ethernet: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] };
  let publicSet = null;
  const f = fakeServers();
  let changes = 0;
  const home = createHomeListeners({ interfaces: () => ifs, publicNets: async () => publicSet, createServer: f.createServer, onChange: () => { changes += 1; }, syncMs: 60000 });
  t.after(() => home.stop());
  const target = net.createServer();
  const raw = new Set();
  assert.deepStrictEqual(await home.start(target, 0, raw), ['192.168.0.47']);
  assert.deepStrictEqual(f.made.map((m) => m.host), ['192.168.0.47'], 'never 0.0.0.0');
  assert.strictEqual(home.problem(), null);
  // a connection that came in on that address
  const fakeRaw = { localAddress: '192.168.0.47', destroyed: false, destroy() { this.destroyed = true; } };
  const relayed = { localAddress: '127.0.0.1', destroyed: false, destroy() { this.destroyed = true; } };
  raw.add(fakeRaw); raw.add(relayed);
  publicSet = new Set(['Ethernet']);
  assert.deepStrictEqual(await home.sync(), []);
  assert.strictEqual(home.problem(), 'public-network');
  assert.ok(fakeRaw.destroyed, 'the connection on the Public network ends');
  assert.ok(!relayed.destroyed, 'the relay and the direct way come in locally and stay');
  publicSet = new Set();
  ifs = { WLAN: [{ family: 'IPv4', address: '192.168.1.20', internal: false }] };
  assert.deepStrictEqual(await home.sync(), ['192.168.1.20']);
  assert.ok(changes >= 3);
  home.stop();
  assert.deepStrictEqual(home.addresses(), []);
});

test('a connection on a home listener reaches the phone link\'s own server', async (t) => {
  const f = fakeServers();
  const home = createHomeListeners({ interfaces: () => ({ Ethernet: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), publicNets: async () => null, createServer: f.createServer });
  t.after(() => home.stop());
  const target = net.createServer();
  const got = new Promise((resolve) => target.on('connection', (c) => { resolve(true); c.destroy(); }));
  // the fake listens on 127.0.0.1 with port 0: find its port
  await home.start(target, 0, new Set());
  const port = f.made[0].s.address().port;
  const c = net.connect(port, '127.0.0.1');
  c.on('error', () => {});
  assert.strictEqual(await got, true);
  c.destroy();
});

test('the phone link: its TLS server stays on 127.0.0.1; status and the QR code name the listened addresses', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'home-listen-'));
  const seen = [];
  const link = createPhoneLink({
    dir, guard: createGuard({ dir: null }), getApi: () => ({ url: 'http://127.0.0.1:9', token: 'x' }), refreshToken: async () => {},
    pcName: 'Test-PC', interfaces: () => ({ WLAN: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0,
    createHome: (o) => {
      const h = createHomeListeners({ ...o, publicNets: async () => new Set(['WLAN']), createServer: fakeServers().createServer });
      seen.push(h);
      return h;
    }
  });
  t.after(() => { link.stop(); fs.rmSync(dir, { recursive: true, force: true }); });
  await link.setEnabled(true);
  const s = link.status();
  assert.strictEqual(s.listening, true);
  assert.deepStrictEqual(s.addresses, []);
  assert.strictEqual(s.error, 'public-network');
  assert.deepStrictEqual(link.startPairing(), { error: 'public-network' });
});
