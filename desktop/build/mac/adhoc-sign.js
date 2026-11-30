// Signs the finished Mac app ad-hoc, for tests on a runner or on the Mac that built it (electron-builder "afterPack" of
// test-config.js). Inside-out, with the hardened runtime and the entitlements a release gets (docs/macos-port-plan.md):
// first every program file, then helpers and frameworks, then the app. A release is signed with a Developer ID instead.
//
// One entitlement is only for these tests: disable-library-validation. The hardened runtime loads only libraries of the
// same Team ID, and an ad-hoc signature has none, so not even Electron's own framework would load. A release has one
// Team ID for everything and does not get it.
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const MAGIC = new Set(['cffaedfe', 'cafebabe', 'cafebabf']);

function isProgramFile(file) {
  const fd = fs.openSync(file, 'r');
  try {
    const head = Buffer.alloc(4);
    return fs.readSync(fd, head, 0, 4, 0) === 4 && MAGIC.has(head.toString('hex'));
  } finally {
    fs.closeSync(fd);
  }
}

// What to sign, in order: { path, entitlements }. Links are not followed: what they point at is signed itself.
function signingPlan(app) {
  const files = [];
  const bundles = [];
  const walk = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name);
      // macOS takes these names for metadata: they get lost when the app is copied, and with them the signature
      if (/^\._|^\.DS_Store$/.test(e.name)) throw new Error(`a macOS metadata file is in the app: ${path.relative(app, p)}`);
      if (e.isSymbolicLink()) continue;
      if (e.isDirectory()) {
        if (/\.(app|framework)$/.test(e.name)) bundles.push(p);
        walk(p);
      } else if (e.isFile() && isProgramFile(p)) files.push(p);
    }
  };
  walk(app);
  bundles.push(app);
  const mainOf = (b) => path.basename(b).replace(/\.(app|framework)$/, '');
  // the main program of a bundle is signed with the bundle
  const main = new Set(bundles.flatMap((b) => [path.join(b, 'Contents', 'MacOS', mainOf(b)), path.join(b, 'Versions', 'A', mainOf(b))]));
  const rel = (p) => path.relative(app, p).split(path.sep).join('/');
  const entitlements = (p) => (rel(p) === 'Contents/Resources/runtime/node/bin/node' ? 'node' : 'none');
  const depth = (p) => p.split(path.sep).length;
  return [
    ...files.filter((f) => !main.has(f)).sort((a, b) => depth(b) - depth(a) || (a < b ? -1 : 1)).map((f) => ({ path: f, entitlements: entitlements(f) })),
    ...bundles.sort((a, b) => depth(b) - depth(a) || (a < b ? -1 : 1)).map((b) => ({ path: b, entitlements: b.endsWith('.app') ? 'app' : 'none' })),
  ];
}

// the entitlements file of a release plus the one for ad-hoc tests
function testEntitlements(name, dir) {
  const text = fs.readFileSync(path.join(__dirname, `entitlements.${name}.plist`), 'utf8');
  const file = path.join(dir, `${name}.plist`);
  fs.writeFileSync(file, text.replace('</dict>', '  <key>com.apple.security.cs.disable-library-validation</key>\n  <true/>\n</dict>'));
  return file;
}

function signApp(app, { run = execFileSync, log = console.log } = {}) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-sign-'));
  const plist = Object.fromEntries(['app', 'node', 'none'].map((n) => [n, testEntitlements(n, tmp)]));
  const plan = signingPlan(app);
  for (const s of plan) {
    run('/usr/bin/codesign', ['--force', '--sign', '-', '--timestamp=none', '--options', 'runtime', '--entitlements', plist[s.entitlements], s.path], { stdio: ['ignore', 'ignore', 'pipe'] });
  }
  run('/usr/bin/codesign', ['--verify', '--deep', '--strict', app], { stdio: ['ignore', 'ignore', 'pipe'] });
  log(`signed ad-hoc (tests only): ${plan.length} program files and bundles`);
}

// electron-builder hook
async function afterPack({ appOutDir, packager }) {
  signApp(path.join(appOutDir, `${packager.appInfo.productFilename}.app`));
}

module.exports = afterPack;
Object.assign(module.exports, { default: afterPack, signingPlan, testEntitlements, signApp });
