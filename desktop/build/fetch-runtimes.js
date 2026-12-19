// Puts the runtimes for Settings › Connections into the installer (docs/connections.md): uv for Python servers and
// Node.js (with npm) for Node servers, so that the user installs nothing. On Windows also the Python of those servers:
// the one of the Python Software Foundation (its NuGet package), whose program files are signed. The Python uv downloads
// is not, and Smart App Control blocked it (_ssl.pyd ...): Git, Excel, Word and Blender did not start (2.8.2, 19 Dec 2026).
// Pinned versions; each download is checked
// against the SHA-256 written here before it is unpacked. Run by "npm run dist" (predist) on the build PC, not on the
// user's PC. Output: build/runtime/uv/uv.exe and build/runtime/node/{node.exe, node_modules/npm} (package.json
// extraResources -> resources/runtime).
// macOS (arm64, run on a Mac): build/runtime/uv/uv and build/runtime/node/{bin/node, lib/node_modules/npm}.
//   node build/fetch-runtimes.js           Windows x64 (the release); on a Mac the macOS arm64 runtimes
//   node build/fetch-runtimes.js --check   only verify what is already there
//   node build/fetch-runtimes.js --force   download and unpack again
//   node build/fetch-runtimes.js --check-app <app>/resources
//                                          the built app carries the runtimes (fails the release build if not:
//                                          2.7.0 rc1 shipped without them, every uv/npm connection said "runtime missing")
const crypto = require('crypto');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { readZip, safeRelative } = require('../mcpb');

const RUNTIMES = [
  {
    name: 'uv',
    version: '0.13.10',
    url: 'https://github.com/astral-sh/uv/releases/download/0.13.10/uv-x86_64-pc-windows-msvc.zip',
    sha256: '297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683',
    dir: 'uv',
    strip: '', // uv.exe, uvx.exe, uvw.exe at the top of the archive
    keep: ['uv.exe', 'LICENSE-APACHE', 'LICENSE-MIT'], // only uv itself: one program less to sign
    check: 'uv.exe',
  },
  {
    name: 'node',
    version: '24.22.3',
    url: 'https://nodejs.org/dist/v24.22.3/node-v24.22.3-win-x64.zip',
    sha256: 'e612af99f626ab415ea225af6bce5c971feb448cb5cae250bb1c3fa50c5f7d9f',
    dir: 'node',
    strip: 'node-v24.22.3-win-x64',
    keep: ['node.exe', 'LICENSE', 'node_modules/npm/'], // node and npm; not corepack, npx.cmd and the other launchers
    check: 'node.exe',
  },
  ...[
    ['3.12', '3.12.10', '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8'],
    ['3.14', '3.14.11', '8a4fa1ea5416120d30b6488ac4757cd0ccca3f132e3b7da22d696ccad30090ae'],
  ].map(([minor, version, sha256]) => ({
    name: `python${minor}`,
    version,
    url: `https://api.nuget.org/v3-flatcontainer/python/${version}/python.${version}.nupkg`,
    sha256,
    dir: `python${minor}`,
    strip: 'tools',
    keep: ['python.exe', 'pythonw.exe', 'python3.dll', `python${minor.replace('.', '')}.dll`, 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt', 'DLLs/', 'Lib/'],
    // pip and setuptools (uv installs the packages; their launchers are not signed), the window toolkit and the tests;
    // ensurepip stays: the setup of DaVinci Resolve's helper makes a virtual environment with it
    drop: ['Lib/site-packages/', 'Lib/idlelib/', 'Lib/turtledemo/', 'Lib/tkinter/', 'Lib/test/', 'DLLs/_tkinter.pyd', 'DLLs/tcl86t.dll', 'DLLs/tk86t.dll'],
    check: 'python.exe',
  })),
];

// the same versions for Apple Silicon
const MAC_RUNTIMES = [
  {
    name: 'uv',
    version: '0.13.10',
    url: 'https://github.com/astral-sh/uv/releases/download/0.13.10/uv-aarch64-apple-darwin.tar.gz',
    sha256: 'e419bf07533bdbf48795fc793601c834dd79db57a8c49ce8e25cfe3a8639958d',
    dir: 'uv',
    strip: 'uv-aarch64-apple-darwin',
    keep: ['uv'],
    check: 'uv',
  },
  {
    name: 'node',
    version: '24.22.3',
    url: 'https://nodejs.org/dist/v24.22.3/node-v24.22.3-darwin-arm64.tar.gz',
    sha256: 'ff6e17d4874b76d272212b908cc020d6e815fba5a6c7eaaa06add725840307fd',
    dir: 'node',
    strip: 'node-v24.22.3-darwin-arm64',
    keep: ['bin/node', 'LICENSE', 'lib/node_modules/npm'],
    check: 'bin/node',
  },
];
const runtimesFor = (platform = process.platform) => (platform === 'darwin' ? MAC_RUNTIMES : RUNTIMES);

const OUT = path.join(__dirname, 'runtime');

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

async function download(url, file) {
  const res = await fetch(url, { redirect: 'follow' });
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  fs.writeFileSync(file, Buffer.from(await res.arrayBuffer()));
}

function stampOf(rt) {
  return path.join(OUT, rt.dir, '.starkllm-runtime.json');
}

function upToDate(rt) {
  try {
    const s = JSON.parse(fs.readFileSync(stampOf(rt), 'utf8'));
    return s.version === rt.version && s.sha256 === rt.sha256 && fs.existsSync(path.join(OUT, rt.dir, rt.check));
  } catch {
    return false;
  }
}

async function fetchOne(rt) {
  if (upToDate(rt) && !process.argv.includes('--force')) {
    console.log(`${rt.name} ${rt.version}: already there`);
    return;
  }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), `starkllm-${rt.name}-`));
  try {
    const zip = path.join(tmp, path.basename(new URL(rt.url).pathname));
    console.log(`${rt.name} ${rt.version}: downloading ${rt.url}`);
    await download(rt.url, zip);
    const got = sha256(zip);
    if (got !== rt.sha256) throw new Error(`${rt.name}: SHA-256 ${got} is not the pinned ${rt.sha256}`);
    const unpack = path.join(tmp, 'x');
    fs.mkdirSync(unpack);
    if (zip.endsWith('.tar.gz')) unpackTar(zip, unpack, rt);
    else unpackZip(zip, unpack, rt);
    const src = rt.strip ? path.join(unpack, rt.strip) : unpack;
    const dest = path.join(OUT, rt.dir);
    fs.rmSync(dest, { recursive: true, force: true });
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.cpSync(src, dest, { recursive: true, verbatimSymlinks: true });
    if (!fs.existsSync(path.join(dest, rt.check))) throw new Error(`${rt.name}: ${rt.check} missing after unpacking`);
    fs.writeFileSync(stampOf(rt), JSON.stringify({ version: rt.version, sha256: rt.sha256, url: rt.url }, null, 1));
    console.log(`${rt.name} ${rt.version}: ok`);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
}

// macOS: its own tar, only the parts that are kept; the archive is the one whose SHA-256 is written here
function unpackTar(file, unpack, rt) {
  execFileSync('/usr/bin/tar', ['-xzf', file, '-C', unpack, ...rt.keep.map((k) => `${rt.strip}/${k}`)], { stdio: 'inherit' });
}

function unpackZip(zip, unpack, rt) {
  // StarkLLM's own ZIP reader (the one for .mcpb bundles): the same on every build PC, nothing outside the folder
  const archive = readZip(fs.readFileSync(zip));
  const prefix = rt.strip ? `${rt.strip}/` : '';
  for (const e of archive.entries.values()) {
    const rel = safeRelative(e.name);
    if (!rel) throw new Error(`${rt.name}: a file of the archive points outside it: ${e.name}`);
    const inner = rel.startsWith(prefix) ? rel.slice(prefix.length) : rel;
    const listed = (names) => names.some((k) => (k.endsWith('/') ? inner.startsWith(k) : inner === k));
    if (!listed(rt.keep) || listed(rt.drop || [])) continue;
    const target = path.join(unpack, rel);
    if (rel.endsWith('/')) { fs.mkdirSync(target, { recursive: true }); continue; }
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, archive.extract(e.name));
  }
}

// the files Settings › Connections needs in <resources>/runtime (desktop/runtimes.js): [] when all are there
function missingInApp(resourcesPath, platform = process.platform === 'darwin' ? 'darwin' : 'win32') {
  const { runtimePaths } = require('../runtimes');
  const p = runtimePaths({ resourcesPath, userData: os.tmpdir(), platform });
  return [p.uv, p.node, p.npmCli, ...Object.values(p.python)].filter((f) => !fs.existsSync(f)).map((f) => path.relative(resourcesPath, f));
}

async function main() {
  const at = process.argv.indexOf('--check-app');
  if (at > 0) {
    const resources = process.argv[at + 1];
    if (!resources || !fs.existsSync(resources)) {
      console.error(`--check-app: no such folder: ${resources || '(none given)'}`);
      process.exit(1);
    }
    const missing = missingInApp(resources);
    if (missing.length) {
      console.error(`the app has no runtimes for connections, missing: ${missing.join(', ')} (did build/fetch-runtimes.js run before electron-builder?)`);
      process.exit(1);
    }
    console.log('runtimes in the app: ok');
    return;
  }
  if (process.argv.includes('--check')) {
    const missing = runtimesFor().filter((rt) => !upToDate(rt)).map((rt) => `${rt.name} ${rt.version}`);
    if (missing.length) {
      console.error(`missing or outdated runtimes: ${missing.join(', ')} (run: npm run fetch-runtimes)`);
      process.exit(1);
    }
    console.log('runtimes ok');
    return;
  }
  for (const rt of runtimesFor()) await fetchOne(rt);
}

if (require.main === module) {
  main().catch((e) => {
    console.error(e.message);
    process.exit(1);
  });
}

module.exports = { RUNTIMES, MAC_RUNTIMES, runtimesFor, missingInApp };
