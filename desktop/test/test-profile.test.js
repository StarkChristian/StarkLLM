// A separate test copy of the desktop app (test-profile.js): with --starkllm-profile or STARKLLM_PROFILE every file goes
// to that folder, the Knowledge Base too; without it nothing changes. No Electron start: a fake app.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { profileDir, applyProfile, kbDir } = require('../test-profile');

const fakeApp = (value) => {
  const set = {};
  return { set, commandLine: { getSwitchValue: (name) => (name === 'starkllm-profile' ? value : '') }, setPath: (k, v) => { set[k] = v; } };
};

test('without the switch nothing changes: no path is set, the Knowledge Base stays the user\'s', () => {
  const app = fakeApp('');
  assert.equal(applyProfile(app, {}), '');
  assert.deepEqual(app.set, {});
  assert.equal(kbDir('C:/Users/x/Documents/StarkLLM Knowledge Base', { STARKLLM_KB_DIR: 'D:/elsewhere' }, ''), 'C:/Users/x/Documents/StarkLLM Knowledge Base', 'STARKLLM_KB_DIR alone does nothing');
  assert.equal(profileDir('', { STARKLLM_PROFILE: '   ' }), '');
});

test('with the switch (or STARKLLM_PROFILE) userData is that folder, made if missing; the Knowledge Base goes there too', () => {
  const dir = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-profile-')), 'copy');
  const app = fakeApp(dir);
  assert.equal(applyProfile(app, {}), path.resolve(dir));
  assert.deepEqual(app.set, { userData: path.resolve(dir) });
  assert.ok(fs.existsSync(dir));
  const fromEnv = fakeApp('');
  assert.equal(applyProfile(fromEnv, { STARKLLM_PROFILE: dir }), path.resolve(dir));
  assert.equal(profileDir('rel/copy', {}), path.resolve('rel/copy'));
  assert.equal(kbDir('C:/Users/x/Documents/StarkLLM Knowledge Base', {}, dir), path.join(dir, 'Knowledge Base'));
  assert.equal(kbDir('C:/Users/x/Documents/StarkLLM Knowledge Base', { STARKLLM_KB_DIR: path.join(dir, 'kb') }, dir), path.resolve(dir, 'kb'));
  fs.rmSync(path.dirname(dir), { recursive: true, force: true });
});

test('main.js applies it before the single-instance lock; engine.js takes the Knowledge Base folder from it', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  const at = main.indexOf("require('./test-profile').applyProfile(app);");
  assert.ok(at > 0 && at < main.indexOf('app.requestSingleInstanceLock()') && at < main.indexOf("getPath('userData')"));
  const engine = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  assert.match(engine, /kb: require\('\.\/test-profile'\)\.kbDir\(path\.join\(app\.getPath\('documents'\), 'StarkLLM Knowledge Base'\)\)/);
});
