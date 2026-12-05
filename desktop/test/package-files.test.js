// The app holds no tests, test data or tools: the rules of package.json, the check after packing, and nothing at run time that
// would look for them. A real pack is checked by build/check-package.js itself (electron-builder "afterPack").
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { problems, filesOf } = require('../build/check-package');

const DESKTOP = path.join(__dirname, '..');
const { build } = require('../package.json');
const NEEDED = ['main.js', 'preload.js', 'engine.js', 'package.json', 'splash.html', 'locales/de.json', 'connections/catalog.json', 'connectors/obs-mcp.js'];

test('the rules: everything but tests, test data and tools; every pack is checked', () => {
  assert.deepEqual(build.files, ['**/*', '!test{,/**}', '!testdata{,/**}', '!tools{,/**}']);
  assert.equal(build.afterPack, './build/check-package.js');
  assert.match(fs.readFileSync(path.join(DESKTOP, 'build', 'mac', 'test-config.js'), 'utf8'), /require\('\.\.\/check-package'\)\(context\)/);
});

test('the check finds what must not be there, and what is missing', () => {
  assert.deepEqual(problems(NEEDED), []);
  for (const f of ['test/a.js', 'testdata/fake-engine.js', 'tools/browser-try.js', 'build/sign.js', 'private-tests/x', 'connections/a.test.js', 'dist/x']) {
    assert.deepEqual(problems([...NEEDED, f]), [`must not be in the app: ${f}`]);
  }
  for (const f of ['tool-policy.js', 'latest/x.js', 'connectors/tools.js']) assert.deepEqual(problems([...NEEDED, f]), []);
  assert.deepEqual(problems(NEEDED.slice(1)), ['missing in the app: main.js']);
});

test('the check reads a packed app', async (t) => {
  let asar;
  try { asar = require('@electron/asar'); } catch (e) { t.skip('@electron/asar is not installed'); return; }
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pack-'));
  for (const f of [...NEEDED, 'tools/x.js', 'node_modules/lib/test/a.js']) {
    fs.mkdirSync(path.dirname(path.join(dir, 'app', f)), { recursive: true });
    fs.writeFileSync(path.join(dir, 'app', f), '1');
  }
  fs.mkdirSync(path.join(dir, 'res'));
  await asar.createPackage(path.join(dir, 'app'), path.join(dir, 'res', 'app.asar'));
  assert.deepEqual(problems(filesOf(path.join(dir, 'res'))), ['must not be in the app: tools', 'must not be in the app: tools/x.js']);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('nothing of the app loads from these folders', () => {
  const run = [];
  const walk = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      if (e.isDirectory()) { if (!['node_modules', 'test', 'testdata', 'tools', 'build', 'dist'].includes(e.name)) walk(path.join(d, e.name)); }
      else if (/\.(js|html|json)$/.test(e.name)) run.push(path.join(d, e.name));
    }
  };
  walk(DESKTOP);
  assert.ok(run.length > 60);
  const wrong = [];
  for (const f of run) {
    const text = fs.readFileSync(f, 'utf8');
    for (const m of text.matchAll(/(?:require|import)\(\s*['"`](\.[^'"`]*)['"`]|(?:src|href)=["'](\.?\/?[^"':]+)["']/g)) {
      const to = path.relative(DESKTOP, path.resolve(path.dirname(f), m[1] || m[2])).split(path.sep).join('/');
      if (/^(test|testdata|tools|build)\//.test(to)) wrong.push(`${path.basename(f)} -> ${to}`);
    }
    // a path put together: path.join(__dirname, 'tools', ...)
    for (const m of text.matchAll(/__dirname[^)\n]{0,20}['"`](test|testdata|tools|build)['"`/]/g)) wrong.push(`${path.basename(f)} -> ${m[1]}`);
  }
  assert.deepEqual(wrong, []);
});
