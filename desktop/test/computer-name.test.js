// The computer's name on the phones (computer-name.js): the name its user gave the Mac, never "localhost".
const test = require('node:test');
const assert = require('node:assert');
const { computerName } = require('../computer-name');
const { qrMatrix } = require('../qr');

const mac = (name, host = 'localhost') => computerName({ platform: 'darwin', hostname: () => host, macName: () => { if (name === null) throw new Error('not set'); return name; } });

test('a Mac without a host name of its own shows the name from System Settings, not "localhost"', () => {
  assert.strictEqual(mac('MacBook von Anna\n'), 'MacBook von Anna');
  assert.strictEqual(mac('Anna’s MacBook Pro\n', 'annas-mbp.local'), 'Anna’s MacBook Pro');
  // a Persian name with a half-space, written as codes: the repository holds only English and German
  assert.strictEqual(mac('\u0645\u06a9\u200c\u0628\u0648\u06a9 \u0622\u0646\u0627\n'), '\u0645\u06a9\u200c\u0628\u0648\u06a9 \u0622\u0646\u0627');
});

test('without that name a Mac shows its host name, without ".local", else "Mac"', () => {
  assert.strictEqual(mac(null, 'annas-mbp.local'), 'annas-mbp');
  assert.strictEqual(mac('  \n', 'annas-mbp'), 'annas-mbp');
  for (const host of ['localhost', 'localhost.local', 'LOCALHOST.localdomain', '']) assert.strictEqual(mac(null, host), 'Mac');
  assert.strictEqual(mac('localhost\n', 'annas-mbp.local'), 'annas-mbp');
});

test('Windows and Linux keep the host name and never ask scutil', () => {
  const macName = () => { throw new Error('asked'); };
  for (const platform of ['win32', 'linux']) {
    assert.strictEqual(computerName({ platform, hostname: () => 'GEEKOM', macName }), 'GEEKOM');
    assert.strictEqual(computerName({ platform, hostname: () => 'localhost', macName }), 'PC');
    assert.strictEqual(computerName({ platform, hostname: () => { throw new Error('no name'); }, macName }), 'PC');
  }
});

test('control characters go, a long name is cut without breaking a character and still fits a QR code', () => {
  assert.strictEqual(mac('Anna\u0000\u0007\tMac\u009f\n'), 'Anna Mac');
  const name = mac('💻'.repeat(80));
  assert.strictEqual(name, '💻'.repeat(60));
  const link = `starkllm://pair?${new URLSearchParams({ v: '1', n: name, a: Array(4).fill('192.168.100.100').join(','), p: '47615', f: 'f'.repeat(43), c: 'c'.repeat(22), r: 'wss://relay.starkllm.com', i: 'i'.repeat(22) })}`;
  assert.ok(qrMatrix(link).length > 0);
});

test('on this computer: a name, not "localhost"', () => {
  assert.match(computerName(), /\S/);
  assert.doesNotMatch(computerName(), /^localhost/i);
});
