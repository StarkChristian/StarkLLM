// The installer must carry the runtimes for Settings › Connections (resources/runtime): 2.7.0 rc1 had none, because the
// release workflow calls electron-builder directly and "predist" (build/fetch-runtimes.js) never ran.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { RUNTIMES, MAC_RUNTIMES, runtimesFor, missingInApp } = require('../build/fetch-runtimes');

const root = path.join(__dirname, '..', '..');
const pkg = require('../package.json');

test('package.json copies build/runtime to resources/runtime', () => {
  const e = pkg.build.extraResources.find((r) => r.from === 'build/runtime');
  assert.ok(e, 'extraResources has no build/runtime entry');
  assert.strictEqual(e.to, 'runtime');
});

test('the release workflow fetches the runtimes before the first build and checks the built app', () => {
  // a Windows checkout has CRLF line ends
  const wf = fs.readFileSync(path.join(root, '.github', 'workflows', 'desktop-release.yml'), 'utf8').replace(/\r\n/g, '\n');
  const fetchAt = wf.indexOf('node build/fetch-runtimes.js\n');
  const buildAt = wf.indexOf('npx electron-builder --win --x64');
  assert.ok(fetchAt > 0, 'desktop-release.yml does not run build/fetch-runtimes.js');
  assert.ok(buildAt > fetchAt, 'build/fetch-runtimes.js must run before electron-builder');
  assert.match(wf, /fetch-runtimes\.js --check-app "\$app\/resources"/);
});

test('--check-app names what is missing and passes on a complete app', () => {
  const res = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-res-'));
  try {
    assert.deepStrictEqual(missingInApp(res, 'win32').map((f) => f.replace(/\\/g, '/')), [
      'runtime/uv/uv.exe',
      'runtime/node/node.exe',
      'runtime/node/node_modules/npm/bin/npm-cli.js',
      'runtime/python3.12/python.exe',
      'runtime/python3.14/python.exe',
    ]);
    for (const f of ['runtime/uv/uv.exe', 'runtime/node/node.exe', 'runtime/node/node_modules/npm/bin/npm-cli.js', 'runtime/python3.12/python.exe', 'runtime/python3.14/python.exe']) {
      fs.mkdirSync(path.dirname(path.join(res, f)), { recursive: true });
      fs.writeFileSync(path.join(res, f), '');
    }
    assert.deepStrictEqual(missingInApp(res, 'win32'), []);
  } finally {
    fs.rmSync(res, { recursive: true, force: true });
  }
});

test('the signature check knows the bundled runtimes', () => {
  const allow = require('../build/unsigned-allowlist.json');
  // uv.exe carries its publisher's signature (OpenAI OpCo, LLC; 2.7.0 rc2 signing, 29 Nov 2026): it keeps it
  assert.ok(!allow.unsignedAllowed.some((e) => e.pattern.includes('runtime/uv/')));
  assert.ok(allow.foreignSignatureAllowed.some((e) => e.pattern === 'resources/runtime/uv/uv.exe'));
  assert.ok(allow.foreignSignatureAllowed.some((e) => e.pattern === 'resources/runtime/node/node.exe'));
});

test('the Mac gets the same versions, pinned, where the app looks for them', () => {
  assert.strictEqual(runtimesFor('win32'), RUNTIMES);
  assert.strictEqual(runtimesFor('darwin'), MAC_RUNTIMES);
  assert.deepStrictEqual(MAC_RUNTIMES.map((r) => [r.name, r.version]), RUNTIMES.filter((r) => !r.name.startsWith('python')).map((r) => [r.name, r.version]));
  for (const r of MAC_RUNTIMES) {
    assert.match(r.sha256, /^[0-9a-f]{64}$/);
    assert.match(r.url, /^https:\/\/(github\.com\/astral-sh\/uv\/|nodejs\.org\/dist\/).*(aarch64-apple-darwin|darwin-arm64)\.tar\.gz$/);
    assert.ok(r.url.includes(r.version));
  }
  const res = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-res-'));
  try {
    assert.deepStrictEqual(missingInApp(res, 'darwin').map((f) => f.replace(/\\/g, '/')), ['runtime/uv/uv', 'runtime/node/bin/node', 'runtime/node/lib/node_modules/npm/bin/npm-cli.js']);
  } finally {
    fs.rmSync(res, { recursive: true, force: true });
  }
});

test('the Mac app needs macOS 15, and everything in it is built and checked for 15', () => {
  assert.strictEqual(pkg.build.mac.minimumSystemVersion, '15.0');
  const read = (...p) => fs.readFileSync(path.join(root, ...p), 'utf8');
  assert.match(read('packaging', 'macos', 'build-tesseract.sh'), /^MIN_MACOS=15\.0$/m);
  assert.match(read('packaging', 'macos', 'check_macho.py'), /^MIN_MACOS = \(15, 0\)$/m);
  assert.deepStrictEqual(read('packaging', 'macos', 'build-engine.sh').match(/--platform macosx_\S+/g), ['--platform macosx_15_0_arm64']);
  assert.match(read('.github', 'workflows', 'desktop-mac.yml'), /LSMinimumSystemVersion raw "\$plist"\)" = 15\.0 \]/);
});

test('the Mac build is for tests only: no release workflow builds or uploads it', () => {
  assert.match(pkg.scripts['dist:mac-test'], /--publish never/);
  const dir = path.join(root, '.github', 'workflows');
  for (const f of ['desktop-mac.yml', 'engine-package-mac.yml']) {
    const wf = fs.readFileSync(path.join(dir, f), 'utf8');
    assert.doesNotMatch(wf, /gh release|contents: write|secrets\.|\n {2}release:/, f);
  }
  const release = fs.readFileSync(path.join(dir, 'desktop-release.yml'), 'utf8');
  assert.doesNotMatch(release, /--mac|desktop-mac|engine-package-mac/);
});

test('the catalog asks only for Pythons the Windows installer brings', () => {
  const { runtimePaths } = require('../runtimes');
  const p = runtimePaths({ resourcesPath: 'C:\\r', userData: 'C:\\u', platform: 'win32' });
  const bundled = RUNTIMES.filter((r) => r.name.startsWith('python')).map((r) => r.name.slice(6));
  assert.deepStrictEqual(Object.keys(p.python), bundled);
  const text = fs.readFileSync(path.join(root, 'desktop', 'connections', 'catalog.json'), 'utf8');
  for (const m of text.matchAll(/"python": "([\d.]+)"/g)) assert.ok(bundled.includes(m[1]), m[1]);
});
