// The Electron fuses of the release build (package.json "electronFuses", build/check-fuses.js) and the code that must
// work with them: nothing in the app starts its own program as Node.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const fuses = require('../build/check-fuses');

const DESKTOP = path.join(__dirname, '..');
const pkg = require('../package.json');

const RELEASE = {
  runAsNode: false,
  enableCookieEncryption: true,
  enableNodeOptionsEnvironmentVariable: false,
  enableNodeCliInspectArguments: false,
  enableEmbeddedAsarIntegrityValidation: true,
  onlyLoadAppFromAsar: true,
  grantFileProtocolExtraPrivileges: true,
};

// a program file with a fuse wire in it (one byte per fuse: '0' off, '1' on)
function binary(wire, version = 1) {
  return Buffer.concat([Buffer.from('some program bytes'), fuses.SENTINEL, Buffer.from([version, wire.length]), Buffer.from(wire), Buffer.from('more')]);
}

test('the release build sets the fuses', () => {
  assert.deepEqual(pkg.build.electronFuses, RELEASE);
  assert.deepEqual(fuses.wantedFuses(), RELEASE);
});

test('the Mac test build has the release fuses, only the main process may be inspected', () => {
  const config = require('../build/mac/test-config');
  assert.deepEqual(fuses.wantedFuses({ testBuild: true }), { ...RELEASE, enableNodeCliInspectArguments: true });
  // set in afterPack before the ad-hoc signature, not again by electron-builder after it
  assert.ok(!('electronFuses' in config));
  // electron-builder refuses keys it does not know: the test build has only keys of the release configuration, and
  // extraMetadata (an electron-builder key: the test build is called "StarkLLM Dev", app-name.js)
  assert.deepEqual(Object.keys(config).filter((k) => !(k in pkg.build) && k !== 'extraMetadata'), []);
  assert.match(fs.readFileSync(path.join(DESKTOP, 'build', 'mac', 'test-config.js'), 'utf8'), /addElectronFuses[\s\S]*adhocSign/);
});

test('the fuse wire is read like @electron/fuses writes it', () => {
  const found = fuses.readFuses(binary('01001101'));
  assert.equal(found.version, 1);
  assert.deepEqual(found.fuses, {
    runAsNode: false, enableCookieEncryption: true, enableNodeOptionsEnvironmentVariable: false, enableNodeCliInspectArguments: false,
    enableEmbeddedAsarIntegrityValidation: true, onlyLoadAppFromAsar: true, loadBrowserProcessSpecificV8Snapshot: false, grantFileProtocolExtraPrivileges: true,
  });
  assert.deepEqual(fuses.problems(found, RELEASE), []);
  assert.throws(() => fuses.readFuses(Buffer.from('no wire here')), /no Electron fuse wire/);
});

test('a fuse that differs stops the build', () => {
  const found = fuses.readFuses(binary('11111101'));
  assert.deepEqual(fuses.problems(found, RELEASE), [
    'runAsNode: true, should be false',
    'enableNodeOptionsEnvironmentVariable: true, should be false',
    'enableNodeCliInspectArguments: true, should be false',
  ]);
  assert.deepEqual(fuses.problems(fuses.readFuses(binary('0100')), RELEASE).slice(-1), ['grantFileProtocolExtraPrivileges: not in this Electron, should be true']);
  assert.deepEqual(fuses.problems({ version: 2, fuses: {} }, RELEASE), ['fuse wire version 2, this check knows version 1']);
});

test('the fuses of a Mac app are in its Electron framework', () => {
  assert.equal(fuses.fuseFile('dist/mac-arm64/StarkLLM.app'), path.join('dist/mac-arm64/StarkLLM.app', 'Contents', 'Frameworks', 'Electron Framework.framework', 'Electron Framework'));
  assert.equal(fuses.fuseFile('dist/win-unpacked/StarkLLM.exe'), 'dist/win-unpacked/StarkLLM.exe');
});

test('the Electron of this checkout has a fuse wire the check can read', { skip: !electronBinary() && 'Electron is not installed' }, () => {
  const found = fuses.readFuses(fs.readFileSync(fuses.fuseFile(electronBinary())));
  assert.equal(found.version, 1);
  for (const name of Object.keys(RELEASE)) assert.equal(typeof found.fuses[name], 'boolean', name);
});

function electronBinary() {
  try {
    const p = require('electron');
    const app = p.replace(/(\.app)[\\/].*$/, '$1');
    return typeof p === 'string' && fs.existsSync(p) ? app : null;
  } catch { return null; }
}

test('nothing in the app starts a program with ELECTRON_RUN_AS_NODE, except the run from source in runtimes.js', () => {
  const files = [...fs.readdirSync(DESKTOP).filter((f) => /\.(c|m)?js$/.test(f)), ...fs.readdirSync(path.join(DESKTOP, 'connectors')).map((f) => path.join('connectors', f))];
  const users = files.filter((f) => /ELECTRON_RUN_AS_NODE/.test(fs.readFileSync(path.join(DESKTOP, f), 'utf8')));
  assert.deepEqual(users, ['runtimes.js']);
  const src = fs.readFileSync(path.join(DESKTOP, 'runtimes.js'), 'utf8');
  assert.equal(src.match(/ELECTRON_RUN_AS_NODE: '1'/g).length, 1);
  assert.match(src, /if \(packaged\) return null;\s*\r?\n\s*return \{ command: electronPath, env: \{ ELECTRON_RUN_AS_NODE: '1' \} \}/);
});

test('electron-builder accepts the release and the Mac test configuration', async () => {
  const { validateConfiguration } = require('app-builder-lib/out/util/config/config');
  const { DebugLogger } = require('builder-util');
  await validateConfiguration(JSON.parse(JSON.stringify(pkg.build)), new DebugLogger(false));
  await validateConfiguration({ ...require('../build/mac/test-config') }, new DebugLogger(false));
});

// Pages of the app itself (start screen, passphrase page, browser bar) are file:// pages inside app.asar. Only Electron's
// own file handler reads app.asar, and Electron uses it only while grantFileProtocolExtraPrivileges is on; without it
// every such page fails with ERR_FILE_NOT_FOUND (seen in the Mac scenarios: the start screen never came, so the app
// never went on to the engine). Turning the fuse off needs these pages on a scheme of the app's own first.
test('the pages of the app inside app.asar can be loaded with the release fuses', () => {
  const sources = ['main.js', 'webtask.js'].map((f) => fs.readFileSync(path.join(DESKTOP, f), 'utf8')).join('\n');
  const ownPages = sources.match(/loadFile\(\s*(?:path\.join\(__dirname|UNLOCK_PAGE)/g) || [];
  assert.ok(ownPages.length >= 4, 'the start screen, passphrase page and browser bar are loaded with loadFile');
  assert.equal(pkg.build.electronFuses.grantFileProtocolExtraPrivileges, true);
  assert.equal(fuses.wantedFuses({ testBuild: true }).grantFileProtocolExtraPrivileges, true);
});
