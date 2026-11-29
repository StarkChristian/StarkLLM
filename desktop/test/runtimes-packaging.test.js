// The installer must carry the runtimes for Settings › Connections (resources/runtime): 2.7.0 rc1 had none, because the
// release workflow calls electron-builder directly and "predist" (build/fetch-runtimes.js) never ran.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { missingInApp } = require('../build/fetch-runtimes');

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
    assert.deepStrictEqual(missingInApp(res).map((f) => f.replace(/\\/g, '/')), [
      'runtime/uv/uv.exe',
      'runtime/node/node.exe',
      'runtime/node/node_modules/npm/bin/npm-cli.js',
    ]);
    for (const f of ['runtime/uv/uv.exe', 'runtime/node/node.exe', 'runtime/node/node_modules/npm/bin/npm-cli.js']) {
      fs.mkdirSync(path.dirname(path.join(res, f)), { recursive: true });
      fs.writeFileSync(path.join(res, f), '');
    }
    assert.deepStrictEqual(missingInApp(res), []);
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
