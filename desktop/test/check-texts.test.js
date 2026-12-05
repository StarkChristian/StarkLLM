// A release is not built while a text is still to be decided (build/check-texts.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { pendingTexts, decide } = require('../build/check-texts');

test('a marked place is found, with its file and line', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'texts-'));
  fs.mkdirSync(path.join(dir, 'docs', 'node_modules'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'docs', 'a.md'), 'one\ntwo [[TEXT PENDING: E9]] three\n');
  fs.writeFileSync(path.join(dir, 'docs', 'b.md'), 'x [DRAFT: which releases]');
  fs.writeFileSync(path.join(dir, 'docs', 'c.md'), 'a draft of a letter [[links]]');
  fs.writeFileSync(path.join(dir, 'docs', 'node_modules', 'd.md'), '[[TEXT PENDING]]');
  assert.deepEqual(pendingTexts(dir).sort(), ['docs/a.md:2 [[TEXT PENDING: E9]]', 'docs/b.md:1 [DRAFT:']);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('every build of a release asks first', () => {
  const root = path.join(__dirname, '..', '..');
  assert.match(JSON.parse(fs.readFileSync(path.join(root, 'desktop', 'package.json'), 'utf8')).scripts.predist, /^node build\/check-texts\.js && /);
  const release = fs.readFileSync(path.join(root, '.github', 'workflows', 'desktop-release.yml'), 'utf8');
  assert.ok(release.indexOf('check-texts.js') > 0 && release.indexOf('check-texts.js') < release.indexOf('npx electron-builder'));
  const images = fs.readFileSync(path.join(root, '.github', 'workflows', 'engine-images.yml'), 'utf8');
  assert.ok(images.indexOf('check-texts.js') > 0 && images.indexOf('check-texts.js') < images.indexOf('push: true'));
});

test('a text that waits for the owner\'s yes stops a release; a build for tests goes on and says so', () => {
  const { spawnSync } = require('child_process');
  const found = ['docs/a.md:1 [[OWNER APPROVAL PENDING: E9]]', 'docs/b.md:2 [[TEXT PENDING: X]]'];
  assert.deepEqual(decide(found, false), { stops: found, warns: [] });
  assert.deepEqual(decide(found, true), { stops: [found[1]], warns: [found[0]] }, 'a text that is not written yet stops both');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'texts-'));
  fs.mkdirSync(path.join(dir, 'desktop', 'build'), { recursive: true });
  fs.mkdirSync(path.join(dir, 'docs'));
  fs.copyFileSync(path.join(__dirname, '..', 'build', 'check-texts.js'), path.join(dir, 'desktop', 'build', 'check-texts.js'));
  const run = (...args) => spawnSync(process.execPath, [path.join(dir, 'desktop', 'build', 'check-texts.js'), ...args], { encoding: 'utf8' });
  fs.writeFileSync(path.join(dir, 'docs', 'a.md'), '| E9 | text <!-- [[OWNER APPROVAL PENDING: E9]] --> |');
  assert.equal(run().status, 1);
  assert.match(run().stderr, /docs\/a\.md:1 \[\[OWNER APPROVAL PENDING: E9\]\]/);
  assert.equal(run('--test-build').status, 0);
  assert.match(run('--test-build').stdout, /not for a release/);
  fs.writeFileSync(path.join(dir, 'docs', 'a.md'), '| E9 | text [[TEXT PENDING: E9]] |');
  assert.equal(run('--test-build').status, 1);
  fs.writeFileSync(path.join(dir, 'docs', 'a.md'), '| E9 | text |');
  assert.equal(run().status, 0);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('only builds for tests go on without the owner\'s yes', () => {
  const root = path.join(__dirname, '..', '..');
  const { scripts } = JSON.parse(fs.readFileSync(path.join(root, 'desktop', 'package.json'), 'utf8'));
  assert.deepEqual(Object.keys(scripts).filter((k) => scripts[k].includes('--test-build')), ['dist:test']);
  assert.match(scripts['dist:test'], /--publish never$/);
  for (const f of fs.readdirSync(path.join(root, '.github', 'workflows'))) assert.ok(!fs.readFileSync(path.join(root, '.github', 'workflows', f), 'utf8').includes('--test-build'), f);
  const sign = fs.readFileSync(path.join(root, 'desktop', 'build', 'release-sign.js'), 'utf8');
  assert.ok(sign.indexOf('pendingTexts(') > sign.indexOf("mode === 'certum'") && sign.indexOf('pendingTexts(') < sign.indexOf('sig.signtoolPath()'), 'signing on the owner\'s PC asks first');
});
