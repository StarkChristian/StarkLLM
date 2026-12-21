// Reads the Electron fuses of a built app and compares them with the configuration (package.json "electronFuses";
// with --test-build the Mac test build's, build/mac/test-config.js). Read-only; stops the CI job when one differs.
//   node build/check-fuses.js dist/win-unpacked/StarkLLM.exe
//   node build/check-fuses.js dist/mac-arm64/StarkLLM.app [--test-build]
// The fuse wire follows @electron/fuses: a sentinel, then the wire version, its length and one byte per fuse.
const fs = require('fs');
const path = require('path');

const SENTINEL = Buffer.from('dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX');
// fuse wire version 1, in this order (@electron/fuses FuseV1Options); the key is electron-builder's name
const FUSES = [
  'runAsNode',
  'enableCookieEncryption',
  'enableNodeOptionsEnvironmentVariable',
  'enableNodeCliInspectArguments',
  'enableEmbeddedAsarIntegrityValidation',
  'onlyLoadAppFromAsar',
  'loadBrowserProcessSpecificV8Snapshot',
  'grantFileProtocolExtraPrivileges',
  'wasmTrapHandlers',
];
const STATE = { 0x30: false, 0x31: true, 0x72: 'removed', 0x90: 'inherit' };

// { version, fuses: { runAsNode: true|false|'removed'|'inherit', ... } } of a program file's bytes
function readFuses(bytes) {
  const at = bytes.indexOf(SENTINEL);
  if (at < 0) throw new Error('no Electron fuse wire in this file');
  const start = at + SENTINEL.length;
  const version = bytes[start];
  const length = bytes[start + 1];
  const fuses = {};
  for (let i = 0; i < length; i++) {
    const name = FUSES[i] || `fuse${i}`;
    const code = bytes[start + 2 + i];
    fuses[name] = code in STATE ? STATE[code] : `0x${code.toString(16)}`;
  }
  return { version, fuses };
}

// the file that holds the fuses: the program on Windows and Linux, Electron's framework in a Mac app
function fuseFile(app) {
  if (!/\.app[\\/]?$/.test(app)) return app;
  return path.join(app, 'Contents', 'Frameworks', 'Electron Framework.framework', 'Electron Framework');
}

// what differs from the configuration: ["runAsNode: true, should be false", ...]
function problems(found, wanted) {
  if (found.version !== 1) return [`fuse wire version ${found.version}, this check knows version 1`];
  return Object.entries(wanted).filter(([name, value]) => found.fuses[name] !== value)
    .map(([name, value]) => `${name}: ${found.fuses[name] === undefined ? 'not in this Electron' : found.fuses[name]}, should be ${value}`);
}

function wantedFuses({ testBuild = false } = {}) {
  const fuses = testBuild ? require('./mac/test-config').fuses : require('../package.json').build.electronFuses;
  return Object.fromEntries(Object.entries(fuses).filter(([name]) => FUSES.includes(name)));
}

function check(app, opts = {}) {
  const found = readFuses(fs.readFileSync(fuseFile(app)));
  const bad = problems(found, wantedFuses(opts));
  if (bad.length) throw new Error(`The Electron fuses of ${app}:\n  ${bad.join('\n  ')}`);
  return found;
}

module.exports = { SENTINEL, FUSES, readFuses, fuseFile, problems, wantedFuses, check };

if (require.main === module) {
  const args = process.argv.slice(2);
  const app = args.find((a) => !a.startsWith('--'));
  try {
    if (!app) throw new Error('usage: node build/check-fuses.js <program or .app> [--test-build]');
    const found = check(app, { testBuild: args.includes('--test-build') });
    for (const [name, value] of Object.entries(found.fuses)) console.log(`  ${name}: ${value}`);
    console.log('  - the Electron fuses are as configured');
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
}
