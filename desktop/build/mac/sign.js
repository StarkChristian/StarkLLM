// Signs the Mac app inside-out with the hardened runtime and the entitlements of docs/macos-port-plan.md: first every
// program file (the engine's python3 and *.so, tesseract, node, uv, Electron's libraries), then helpers and frameworks,
// then the app. Used three ways:
//   - a release: electron-builder's "mac.sign" (package.json) calls the exported function with the Developer ID that it
//     took from CSC_LINK, in the keychain it made for it; every signature gets Apple's secure timestamp
//   - the ad-hoc test build: adhoc-sign.js (identity "-", plus one entitlement that only tests get)
//   - by hand, and the signing dry run with a self-signed certificate:
//       node build/mac/sign.js <StarkLLM.app> --identity <name or SHA-1> [--keychain <file>] [--no-timestamp]
// Notarization is not done here: electron-builder does it after signing, once the secrets exist (package.json
// "notarize", docs/macos-port-plan.md 3.3).
const { execFileSync } = require('child_process');
const fs = require('fs');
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

// the entitlements files of a release, by kind
const releaseEntitlements = () => Object.fromEntries(['app', 'node', 'none'].map((n) => [n, path.join(__dirname, `entitlements.${n}.plist`)]));

// the keys of an entitlements file
const entitlementKeys = (text) => [...String(text).matchAll(/<key>([^<]+)<\/key>/g)].map((m) => m[1]).sort();

function signBundle(app, { identity, keychain, timestamp = true, entitlements = releaseEntitlements(), run = execFileSync, log = console.log } = {}) {
  if (!identity) throw new Error('no signing identity: a release is signed with the Developer ID Application certificate (CSC_LINK)');
  const plan = signingPlan(app);
  const how = ['--force', '--sign', identity, ...(keychain ? ['--keychain', keychain] : []), timestamp ? '--timestamp' : '--timestamp=none', '--options', 'runtime'];
  for (const s of plan) run('/usr/bin/codesign', [...how, '--entitlements', entitlements[s.entitlements], s.path], { stdio: ['ignore', 'ignore', 'pipe'] });
  run('/usr/bin/codesign', ['--verify', '--deep', '--strict', app], { stdio: ['ignore', 'ignore', 'pipe'] });
  log(`signed: ${plan.length} program files and bundles${timestamp ? ', with a secure timestamp' : ''}`);
  return plan;
}

// electron-builder "mac.sign": opts are those of @electron/osx-sign (app, identity, keychain)
async function sign(opts) {
  const identity = typeof opts.identity === 'string' ? opts.identity : opts.identity && (opts.identity.hash || opts.identity.name);
  signBundle(opts.app, { identity, keychain: opts.keychain || undefined });
}

module.exports = sign;
Object.assign(module.exports, { default: sign, isProgramFile, signingPlan, releaseEntitlements, entitlementKeys, signBundle });

if (require.main === module) {
  const args = process.argv.slice(2);
  const value = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
  const app = args.find((a, i) => !a.startsWith('--') && !['--identity', '--keychain'].includes(args[i - 1]));
  try {
    if (!app || !fs.existsSync(app)) throw new Error('usage: node build/mac/sign.js <StarkLLM.app> --identity <name or SHA-1> [--keychain <file>] [--no-timestamp]');
    signBundle(app, { identity: value('--identity'), keychain: value('--keychain'), timestamp: !args.includes('--no-timestamp') });
  } catch (e) {
    console.error(String(e.stderr || '').trim() || e.message);
    process.exit(1);
  }
}
