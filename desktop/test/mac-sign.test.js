// The release signature of the Mac app (build/mac/sign.js) and its check (build/check-signed-mac.js), without a Mac:
// codesign is replaced by a recorder, its answers by texts as macOS prints them.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const sign = require('../build/mac/sign');
const { parseInfo, problemsOf, check } = require('../build/check-signed-mac');
const pkg = require('../package.json');

const DESKTOP = path.join(__dirname, '..');

function fakeApp() {
  const app = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-app-')), 'StarkLLM.app');
  const put = (rel, program = true) => {
    const f = path.join(app, ...rel.split('/'));
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f, program ? Buffer.from('cffaedfe00', 'hex') : 'text');
  };
  put('Contents/MacOS/StarkLLM');
  put('Contents/Info.plist', false);
  put('Contents/Frameworks/Electron Framework.framework/Versions/A/Electron Framework');
  put('Contents/Frameworks/StarkLLM Helper.app/Contents/MacOS/StarkLLM Helper');
  put('Contents/Resources/engine-native/runtime/bin/python3.11');
  put('Contents/Resources/runtime/node/bin/node');
  return app;
}

const DEV_ID = 'Developer ID Application: Christian Stark (ABCDE12345)';
const info = ({ adhoc = false, runtime = true, signer = DEV_ID, team = 'ABCDE12345', timestamp = true } = {}) => [
  'Executable=/x', 'Identifier=com.starkllm.desktop', 'Format=app bundle with Mach-O thin (arm64)',
  `CodeDirectory v=20500 size=1 flags=${runtime ? '0x10000(runtime)' : '0x0(none)'} hashes=1+7 location=embedded`,
  ...(adhoc ? ['Signature=adhoc'] : ['Signature size=9000', `Authority=${signer}`, 'Authority=Developer ID Certification Authority', 'Authority=Apple Root CA']),
  ...(timestamp && !adhoc ? ['Timestamp=8 Dec 2026 at 18:00:00'] : []),
  `TeamIdentifier=${adhoc ? 'not set' : team}`, 'Sealed Resources version=2 rules=13 files=10',
].join('\n');
const plist = (keys) => `<?xml version="1.0"?><plist version="1.0"><dict>${keys.map((k) => `<key>${k}</key><true/>`).join('')}</dict></plist>`;
const APP_KEYS = ['com.apple.security.cs.allow-jit', 'com.apple.security.device.audio-input'];

test('a release is signed with the given identity, a secure timestamp and the release entitlements', () => {
  const calls = [];
  sign.signBundle(fakeApp(), { identity: 'AB12', keychain: '/k/test.keychain-db', log: () => {}, run: (cmd, args) => calls.push([cmd, ...args]) });
  const signed = calls.slice(0, -1);
  assert.ok(signed.length >= 5);
  for (const c of signed) {
    assert.equal(c[0], '/usr/bin/codesign');
    assert.ok(c.join(' ').includes('--force --sign AB12 --keychain /k/test.keychain-db --timestamp --options runtime --entitlements '), c.join(' '));
    const ent = fs.readFileSync(c[c.indexOf('--entitlements') + 1], 'utf8');
    assert.doesNotMatch(ent, /disable-library-validation|get-task-allow/);
  }
  assert.deepEqual(calls.at(-1).slice(1, 4), ['--verify', '--deep', '--strict']);
  assert.throws(() => sign.signBundle(fakeApp(), { identity: '', run: () => {} }), /no signing identity/);
});

test('electron-builder hands over the identity of CSC_LINK and its keychain', async () => {
  // sign.js takes codesign from child_process when it is loaded: load it afresh with a recorder in its place
  const cp = require('child_process');
  const real = cp.execFileSync;
  const seen = [];
  const app = fakeApp();
  cp.execFileSync = (cmd, args) => seen.push(args.join(' '));
  try {
    delete require.cache[require.resolve('../build/mac/sign')];
    const hook = require('../build/mac/sign');
    await hook({ app, identity: { hash: 'C0FFEE', name: 'Developer ID Application: X' }, keychain: '/tmp/eb.keychain' });
    await assert.rejects(hook({ app, identity: null }), /no signing identity/);
  } finally {
    cp.execFileSync = real;
    delete require.cache[require.resolve('../build/mac/sign')];
  }
  assert.ok(seen.length > 3 && seen.slice(0, -1).every((a) => a.startsWith('--force --sign C0FFEE --keychain /tmp/eb.keychain --timestamp ')), seen[0]);
});

test('codesign\'s answer is read: signer, Team ID, hardened runtime, timestamp, ad-hoc', () => {
  assert.deepEqual(parseInfo(info()), { signed: true, adhoc: false, runtime: true, signer: DEV_ID, team: 'ABCDE12345', timestamp: true });
  assert.deepEqual(parseInfo(info({ adhoc: true })), { signed: true, adhoc: true, runtime: true, signer: 'adhoc', team: 'not set', timestamp: false });
  assert.equal(parseInfo('/x: code object is not signed at all').signed, false);
  assert.equal(parseInfo(info({ runtime: false })).runtime, false);
});

test('the check finds what a release must not have', () => {
  const want = { kind: 'app', team: 'ABCDE12345', timestamp: true, adhoc: false, signer: DEV_ID };
  assert.deepEqual(problemsOf('app', parseInfo(info()), APP_KEYS, want), []);
  const bad = (i, keys = APP_KEYS, w = want) => problemsOf('app', parseInfo(i), keys, w).join(' | ');
  assert.match(bad('x: code object is not signed at all'), /not signed/);
  assert.match(bad(info({ adhoc: true })), /signed ad-hoc/);
  assert.match(bad(info({ runtime: false })), /hardened runtime/);
  assert.match(bad(info({ timestamp: false })), /no secure timestamp/);
  assert.match(bad(info({ team: 'ZZZZZ99999' })), /Team ID ZZZZZ99999/);
  assert.match(bad(info({ signer: 'Developer ID Application: Someone Else (ABCDE12345)' })), /signed by Developer ID Application: Someone Else/);
  assert.match(bad(info(), [...APP_KEYS, 'com.apple.security.cs.disable-library-validation']), /disable-library-validation \(never in a release\)/);
  assert.match(bad(info(), [...APP_KEYS, 'com.apple.security.get-task-allow']), /get-task-allow \(never in a release\)/);
  assert.match(bad(info(), ['com.apple.security.cs.allow-jit']), /audio-input is missing/);
  assert.match(bad(info(), APP_KEYS, { ...want, kind: 'none' }), /allow-jit \(not planned\)/);
  // the test build: ad-hoc, its one extra entitlement allowed, no timestamp
  const testBuild = { kind: 'app', adhoc: true, timestamp: false, signer: 'adhoc' };
  assert.deepEqual(problemsOf('app', parseInfo(info({ adhoc: true })), [...APP_KEYS, 'com.apple.security.cs.disable-library-validation'], testBuild), []);
});

test('the whole app is checked, every file against the first signer; a broken seal fails', () => {
  const app = fakeApp();
  const answers = (deepOk, other) => (cmd, args) => {
    const f = args.at(-1);
    if (args[0] === '-dvvv') return { ok: true, out: info({ signer: other && f.endsWith('node') ? other : DEV_ID }), stdout: '' };
    if (args[0] === '-d') return { ok: true, out: '', stdout: plist(f.endsWith('.app') ? APP_KEYS : path.basename(f) === 'node' ? ['com.apple.security.cs.allow-jit'] : []) };
    return { ok: deepOk, out: deepOk ? '' : `${app}: a sealed resource is missing or invalid` };
  };
  const good = check(app, { team: 'ABCDE12345', run: answers(true) });
  assert.deepEqual(good.problems, []);
  assert.equal(good.signer, DEV_ID);
  assert.ok(good.rows.length >= 5);
  assert.match(check(app, { run: answers(false) }).problems.join(' '), /does not hold: .*sealed resource/);
  assert.match(check(app, { run: answers(true, 'StarkLLM Test Signing (not from Apple)') }).problems.join(' '), /node: signed by StarkLLM Test Signing/);
});

test('package.json: a release is signed by sign.js with the hardened runtime, a dmg and a zip, not notarized yet', () => {
  const m = pkg.build.mac;
  assert.equal(m.sign, './build/mac/sign.js');
  assert.equal(m.hardenedRuntime, true);
  assert.equal(m.notarize, false, 'turned on with the secrets (docs/macos-port-plan.md 3.4)');
  assert.ok(!('identity' in m), 'the identity comes from CSC_LINK');
  assert.deepEqual(m.target.map((t) => t.target).sort(), ['dmg', 'zip']);
  for (const f of [m.entitlements, m.entitlementsInherit, m.icon, m.sign]) assert.ok(fs.existsSync(path.join(DESKTOP, f)), f);
  const icns = fs.readFileSync(path.join(DESKTOP, m.icon));
  assert.equal(icns.subarray(0, 4).toString(), 'icns');
  assert.ok(icns.includes('ic10'), 'the 1024 px image (512@2x) that macOS wants');
  for (const f of [m.entitlements, m.entitlementsInherit]) assert.doesNotMatch(fs.readFileSync(path.join(DESKTOP, f), 'utf8'), /disable-library-validation|get-task-allow/);
  const testConfig = require('../build/mac/test-config');
  assert.equal(testConfig.mac.sign, null, 'the test build is signed ad-hoc, not by the release signer');
});

test('the test identity is only made and taken away on a macOS CI runner', { skip: process.platform === 'win32' && 'a bash script' }, () => {
  for (const script of ['make-test-identity.sh', 'remove-test-identity.sh']) {
    const r = spawnSync('bash', [path.join(DESKTOP, 'build', 'mac', script), os.tmpdir()], { env: { PATH: process.env.PATH }, encoding: 'utf8' });
    assert.notEqual(r.status, 0);
    assert.match(r.stderr, /only on a (GitHub-hosted )?macOS CI runner/);
  }
});
