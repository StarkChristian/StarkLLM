// The Mac release configuration (build/mac/release-config.js): signing, the signed dmg and notarization come on with
// the secrets, and without them there is no release, only the names of what is missing.
const test = require('node:test');
const assert = require('node:assert/strict');
const config = require('../build/mac/release-config');
const notarizeDmgs = require('../build/mac/notarize-dmg');
const pkg = require('../package.json');

const ALL = {
  CSC_LINK: 'MIIK…', CSC_KEY_PASSWORD: 'pw', APPLE_API_KEY: '/tmp/AuthKey_ABC123.p8',
  APPLE_API_KEY_ID: 'ABC123', APPLE_API_ISSUER: '00000000-0000-0000-0000-000000000000', APPLE_TEAM_ID: 'ABCDE12345',
};
const there = () => true;

test('with every secret the release is signed, the dmg too, and notarized', () => {
  const c = config.releaseConfig(ALL, there);
  assert.equal(c.mac.notarize, true);
  assert.equal(c.dmg.sign, true);
  // the rest is package.json's configuration, unchanged
  assert.equal(c.appId, pkg.build.appId);
  assert.equal(c.mac.hardenedRuntime, true);
  assert.equal(c.mac.sign, pkg.build.mac.sign);
  assert.deepEqual(c.mac.target, pkg.build.mac.target);
});

test('package.json alone stays the configuration that neither notarizes nor signs the dmg', () => {
  assert.equal(pkg.build.mac.notarize, false);
  assert.equal(pkg.build.dmg.sign, false);
});

test('without the secrets there is no release, and the error names what is missing (never a value)', () => {
  assert.throws(() => config.releaseConfig({}, there), (e) => {
    for (const name of Object.keys(ALL)) assert.match(e.message, new RegExp(name));
    return /docs\/mac-release-secrets\.md/.test(e.message);
  });
  const { CSC_KEY_PASSWORD: _password, ...noPassword } = ALL;
  assert.throws(() => config.releaseConfig(noPassword, there), (e) => /CSC_KEY_PASSWORD/.test(e.message) && !e.message.includes('MIIK'));
});

test('signing without notarizing is no release either', () => {
  const { APPLE_API_ISSUER: _issuer, ...noIssuer } = ALL;
  const s = config.secrets(noIssuer, there);
  assert.equal(s.sign, true);
  assert.equal(s.notarize, false);
  assert.throws(() => config.releaseConfig(noIssuer, there), /APPLE_API_ISSUER/);
});

test('the API key must be a file, and the Team ID ten letters and digits', () => {
  assert.deepEqual(config.secrets(ALL, () => false).missing, ['APPLE_API_KEY (no file at that path)']);
  assert.deepEqual(config.secrets({ ...ALL, APPLE_TEAM_ID: 'abc' }, there).missing, ['APPLE_TEAM_ID (10 letters and digits)']);
  assert.deepEqual(config.secrets({ ...ALL, CSC_LINK: '  ' }, there).missing, ['CSC_LINK']);
});

test('electron-builder gets a function, so loading the file needs no secrets', () => {
  assert.equal(typeof config, 'function');
  assert.throws(() => config(), /a Mac release needs these secrets/);
});

test('the dmg is notarized and stapled too, the zip is not; a refusal by Apple ends the build', () => {
  const calls = [];
  const apple = (status) => (file, args) => { calls.push([file, ...args]); return args[0] === 'notarytool' ? JSON.stringify({ id: 'x1', status }) : ''; };
  assert.deepEqual(notarizeDmgs(['/d/a.zip', '/d/a.dmg'], ALL, apple('Accepted')), ['/d/a.dmg']);
  assert.deepEqual(calls.map((c) => c.slice(1, 4)), [['notarytool', 'submit', '/d/a.dmg'], ['stapler', 'staple', '/d/a.dmg']]);
  calls.length = 0;
  assert.throws(() => notarizeDmgs(['/d/a.dmg'], ALL, apple('Invalid')), /Invalid \(submission x1\)/);
  assert.equal(calls.length, 1, 'stapled in spite of the refusal');
  assert.equal(typeof config.releaseConfig(ALL, there).afterAllArtifactBuild, 'function');
});
