// Signs the finished Mac app ad-hoc, for tests on a runner or on the Mac that built it (electron-builder "afterPack" of
// test-config.js). The same inside-out signing as a release (sign.js), with the hardened runtime and the entitlements a
// release gets; a release is signed with a Developer ID instead.
//
// One entitlement is only for these tests: disable-library-validation. The hardened runtime loads only libraries of the
// same Team ID, and an ad-hoc signature has none, so not even Electron's own framework would load. A release has one
// Team ID for everything and does not get it.
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { signingPlan, releaseEntitlements, signBundle } = require('./sign');

// the entitlements file of a release plus the one for ad-hoc tests
function testEntitlements(name, dir) {
  const text = fs.readFileSync(releaseEntitlements()[name], 'utf8');
  const file = path.join(dir, `${name}.plist`);
  fs.writeFileSync(file, text.replace('</dict>', '  <key>com.apple.security.cs.disable-library-validation</key>\n  <true/>\n</dict>'));
  return file;
}

function signApp(app, { run = execFileSync, log = console.log } = {}) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-sign-'));
  const entitlements = Object.fromEntries(['app', 'node', 'none'].map((n) => [n, testEntitlements(n, tmp)]));
  const plan = signBundle(app, { identity: '-', timestamp: false, entitlements, run, log: () => {} });
  log(`signed ad-hoc (tests only): ${plan.length} program files and bundles`);
}

// electron-builder hook
async function afterPack({ appOutDir, packager }) {
  signApp(path.join(appOutDir, `${packager.appInfo.productFilename}.app`));
}

module.exports = afterPack;
Object.assign(module.exports, { default: afterPack, signingPlan, testEntitlements, signApp });
