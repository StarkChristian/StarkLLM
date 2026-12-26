// node --test test/  (no Windows needed: the PowerShell call is a fake)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { KEY_PINS, PIN_RE, PIN_SCRIPT, keyPinOf, pinnedVerifier } = require('../signer-pins');

const KNOWN = KEY_PINS[0];
const OTHER = 'a'.repeat(64);

test('every key pin is 64 lower-case hex digits, no duplicates', () => {
  assert.ok(KEY_PINS.length >= 1);
  for (const p of KEY_PINS) assert.match(p, PIN_RE);
  assert.strictEqual(new Set(KEY_PINS).size, KEY_PINS.length);
});

test('install.ps1 knows exactly the same keys as the app', () => {
  const ps1 = fs.readFileSync(path.join(__dirname, '..', '..', 'scripts', 'install', 'install.ps1'), 'utf8');
  const block = ps1.match(/\$KnownKeyPins = @\(([\s\S]*?)\n\s*\)/);
  assert.ok(block, '$KnownKeyPins list not found in install.ps1');
  const pins = [...block[1].matchAll(/'([0-9a-f]{64})'/g)].map((m) => m[1]);
  assert.deepStrictEqual(pins.slice().sort(), KEY_PINS.slice().sort());
});

test('a known key passes once the publisher name passed', async () => {
  const v = pinnedVerifier(async () => null, { readPin: async () => KNOWN });
  assert.strictEqual(await v(['Open Source Developer Christian Stark'], 'u.exe'), null);
});

test('an unknown key is refused even when the publisher name matches', async () => {
  const logs = [];
  const v = pinnedVerifier(async () => null, { readPin: async () => OTHER, log: (m) => logs.push(m) });
  const r = await v(['Open Source Developer Christian Stark'], 'u.exe');
  assert.match(r, /key this version does not know/);
  assert.match(logs.join('\n'), /not one of the known keys/);
});

test('no signer certificate, or a key that cannot be read, is refused', async () => {
  assert.match(await pinnedVerifier(async () => null, { readPin: async () => null })([], 'u.exe'), /does not know \(none\)/);
  assert.match(await pinnedVerifier(async () => null, { readPin: async () => { throw new Error('timeout'); } })([], 'u.exe'), /could not be read: timeout/);
});

test('a refusal of the publisher name check stays, and the key is then not read', async () => {
  let read = 0;
  const v = pinnedVerifier(async () => 'publisher name mismatch', { readPin: async () => { read++; return KNOWN; } });
  assert.strictEqual(await v(['x'], 'u.exe'), 'publisher name mismatch');
  assert.strictEqual(read, 0);
});

test('only extends an existing check', () => {
  assert.throws(() => pinnedVerifier(undefined), /no signature check/);
});

test('keyPinOf passes the file only through the environment and normalises the answer', async () => {
  let seen;
  const execFile = (cmd, args, opts, cb) => { seen = { cmd, args, opts }; cb(null, ` ${KNOWN.toUpperCase()}\r\n`); };
  const file = "C:\\Users\\a'b\\AppData\\u $(x).exe";
  assert.strictEqual(await keyPinOf(file, { execFile }), KNOWN);
  assert.match(seen.cmd, /^[A-Z]:\\.+\\System32\\WindowsPowerShell\\v1\.0\\powershell\.exe$/i);
  assert.strictEqual(seen.opts.env.STARKLLM_PIN_FILE, file);
  assert.ok(!('PSModulePath' in seen.opts.env));
  assert.ok(!seen.args.join(' ').includes(file), 'the path must not be part of the command');
  assert.strictEqual(seen.args[seen.args.length - 1], PIN_SCRIPT);
  assert.match(PIN_SCRIPT, /GetPublicKey\(\)/);
  assert.match(PIN_SCRIPT, /-LiteralPath \$env:STARKLLM_PIN_FILE/);
});

test('keyPinOf: empty answer is null, a failing PowerShell rejects', async () => {
  assert.strictEqual(await keyPinOf('u.exe', { execFile: (c, a, o, cb) => cb(null, '\r\n') }), null);
  await assert.rejects(keyPinOf('u.exe', { execFile: (c, a, o, cb) => cb(new Error('spawn failed')) }), /spawn failed/);
});
