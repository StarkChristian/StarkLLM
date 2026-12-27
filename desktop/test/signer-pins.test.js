// node --test test/  (no Windows needed: the PowerShell call is a fake)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { KEY_PINS, PIN_RE, PIN_SCRIPT, keyPinOf, keyPinOfCertificate, pinnedVerifier } = require('../signer-pins');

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

// A throwaway self-signed certificate (no private key kept) and its pin as OpenSSL computes it (PKCS#1 public key)
const TEST_CERT_B64 =
  'MIIDITCCAgmgAwIBAgIUXMAXD4j3m+otUTKtUk4G7ynZ/MQwDQYJKoZIhvcNAQELBQAwIDEeMBwGA1UEAwwVU3RhcmtMTE0ga2V5' +
  'IHBpbiB0ZXN0MB4XDTI2MTIyNjE5Mjc0NVoXDTM2MTIyMzE5Mjc0NVowIDEeMBwGA1UEAwwVU3RhcmtMTE0ga2V5IHBpbiB0ZXN0' +
  'MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAxBCskCKX8IODz3nMPcd9epAKZv5RbpL5ZVi0fG5wg0RFS3rm14EWiarU' +
  'eKcrkfo5vUD35GjCXaWWdcqJaHa3f8FrjYYefq3qPd+8NeymuRIqZItUsDoe2TGc75zSkC37veJWAjFlWWgoaGl5N/XTv/QMop59' +
  'SdEeVj1AV++aUw0ALfUlheXb4nojoLDHdDSq2+aybqLP3JEZCNsGEMZUFXafZuTDud3xpV5uAeRtyGENh7tk7Cxk+23elZPnErD+' +
  'znwBs5fhYaMBMZJb6bMKZi67bjE0AvXw4O8d5TYVGv1z1R2DWE+hqb8gjUg5ANCWkISaXowYU//9p2r0hJ76MwIDAQABo1MwUTAd' +
  'BgNVHQ4EFgQUvzNKUgfjOTXM0+hFNNNFg8vlmiUwHwYDVR0jBBgwFoAUvzNKUgfjOTXM0+hFNNNFg8vlmiUwDwYDVR0TAQH/BAUw' +
  'AwEB/zANBgkqhkiG9w0BAQsFAAOCAQEAQZqxF9H2YrNeinBeKZo1Q7IUrTNiLbcfacUBwGPc+WlnmQ6IDhHpzvDzjsjt2cjyw37l' +
  'KDAEvtMcovhukhvyStDsFhyWc1uj+d2PqvVQblG1otK5TjuwpvQhWdrbL1sDcBWwF92Vkpel8CbqHEvabjo1SG8BhZk0gFPYGcXf' +
  'bSgKmJgBN/3GfpW4YjuBdi5BmWyDA0aNh9vHncbxcHNsYCj5UP24spFrDX6pPjO+p+75utaCCpjwSTJuGmk+DZsL6hYZTq/ydhcP' +
  '/Nllqsxt6vqs40MKJTqCtnJPWuxCVkkyEIPhgrNzUgjR9y7BsWaYz3SnFSw9cdHuqljcHP84vQ==';
const TEST_CERT_PIN = 'c5640ab7ce36e54360a374e39670b300f5608376d433400c8575d1c50a134721';

test('the pin of a certificate is the SHA-256 of its PKCS#1 public key (as Windows GetPublicKey)', () => {
  assert.strictEqual(keyPinOfCertificate(Buffer.from(TEST_CERT_B64, 'base64')), TEST_CERT_PIN);
});

test('keyPinOf passes the file only through the environment, PowerShell hands over only the certificate', async () => {
  let seen;
  const raw = [...Buffer.from(TEST_CERT_B64, 'base64')];
  const execFile = (cmd, args, opts, cb) => { seen = { cmd, args, opts }; cb(null, `${JSON.stringify({ RawData: raw })}\r\n`); };
  const file = "C:\\Users\\a'b\\AppData\\u $(x).exe";
  assert.strictEqual(await keyPinOf(file, { execFile }), TEST_CERT_PIN);
  assert.match(seen.cmd, /^[A-Z]:\\.+\\System32\\WindowsPowerShell\\v1\.0\\powershell\.exe$/i);
  assert.strictEqual(seen.opts.env.STARKLLM_PIN_FILE, file);
  assert.ok(!('PSModulePath' in seen.opts.env));
  assert.ok(!seen.args.join(' ').includes(file), 'the path must not be part of the command');
  assert.strictEqual(seen.args[seen.args.length - 1], PIN_SCRIPT);
  assert.match(PIN_SCRIPT, /-LiteralPath \$env:STARKLLM_PIN_FILE/);
  // no .NET class from PowerShell (Constrained Language Mode on App Control / AppLocker PCs)
  assert.doesNotMatch(PIN_SCRIPT, /\[[A-Za-z.]+\]::/);
});

test('keyPinOf: no signer is null, unreadable output or a failing PowerShell rejects', async () => {
  assert.strictEqual(await keyPinOf('u.exe', { execFile: (c, a, o, cb) => cb(null, '\r\n') }), null);
  assert.strictEqual(await keyPinOf('u.exe', { execFile: (c, a, o, cb) => cb(null, '{"RawData":null}') }), null);
  await assert.rejects(keyPinOf('u.exe', { execFile: (c, a, o, cb) => cb(null, 'not json') }), /could not be read/);
  await assert.rejects(keyPinOf('u.exe', { execFile: (c, a, o, cb) => cb(new Error('spawn failed')) }), /spawn failed/);
});

test('key pins of a run: a test run adds the key of its own test certificate, a release run never does', () => {
  const { pinsForRun } = require('../build/check-publisher');
  const read = (f) => { assert.strictEqual(f, 'test-sign.cer'); return Buffer.from(TEST_CERT_B64, 'base64'); };
  assert.deepStrictEqual(pinsForRun('test', 'test-sign.cer', read), [...KEY_PINS, TEST_CERT_PIN]);
  assert.strictEqual(pinsForRun('certum', 'test-sign.cer', read), KEY_PINS);
  assert.strictEqual(pinsForRun('test', null, read), KEY_PINS);
});
