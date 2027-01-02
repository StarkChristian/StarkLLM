// electron-builder configuration of the rehearsal of the Mac update test (.github/workflows/update-test-mac.yml): the
// release configuration of package.json with the fuses of a release, signed with the self-signed certificate that
// make-test-identity.sh made on the runner (STARKLLM_TEST_IDENTITY, STARKLLM_TEST_KEYCHAIN). Squirrel.Mac replaces an app
// only with one that fits its signature; two builds with the same certificate do, so the whole update can be rehearsed
// without Apple's secrets. Gatekeeper, notarization and the Team ID need the signed run.
//
// As in the ad-hoc test build, library validation is off: a self-signed certificate has no Team ID, and the hardened
// runtime would not even load Electron's own framework.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { build } = require('../../package.json');
const { signBundle } = require('./sign');
const { testEntitlements } = require('./adhoc-sign');

const config = { ...build };
delete config.electronFuses;

module.exports = {
  ...config,
  mac: { ...build.mac, identity: null, sign: null, hardenedRuntime: false },
  afterPack: async (context) => {
    const { STARKLLM_TEST_IDENTITY: identity, STARKLLM_TEST_KEYCHAIN: keychain } = process.env;
    if (!process.env.GITHUB_ACTIONS || !identity || !keychain) throw new Error('only for a throw-away GitHub machine with a test identity');
    await require('../check-package')(context);
    await context.packager.addElectronFuses(context, await context.packager.generateFuseConfig(build.electronFuses));
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-sign-'));
    const entitlements = Object.fromEntries(['app', 'node', 'none'].map((n) => [n, testEntitlements(n, tmp)]));
    signBundle(path.join(context.appOutDir, `${context.packager.appInfo.productFilename}.app`), { identity, keychain, timestamp: false, entitlements });
  },
};
