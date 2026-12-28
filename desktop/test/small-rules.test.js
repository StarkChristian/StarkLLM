// Small rules of the main process: project folders, the key of the environment, test settings of an installed app, the PDF printer.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { pathToFileURL } = require('url');
const { spawnSync } = require('child_process');
require('../testdata/no-electron');

// in a process of its own, with a fake Electron
function run(code, env = {}) {
  const script = `
const Module = require('module'), path = require('path'), fs = require('fs');
const any = () => new Proxy(function () {}, { get: (t, k) => (k === 'then' ? undefined : k === Symbol.toPrimitive ? () => '' : any()), apply: () => any(), construct: () => any() });
const app = { isPackaged: process.env.PACKED === '1', getPath: (n) => path.join(process.env.HOMEDIR, 'userData'), getVersion: () => '2.7.1', getLocale: () => 'en', on() {}, whenReady: () => new Promise(() => {}) };
const load = Module._load;
Module._load = function (r, ...a) { return r === 'electron' ? new Proxy({ app }, { get: (t, k) => t[k] || any() }) : load.call(this, r, ...a); };
Object.defineProperty(process, 'resourcesPath', { value: path.join(process.env.HOMEDIR, 'prog', 'resources'), configurable: true });
Object.defineProperty(process, 'execPath', { value: path.join(process.env.HOMEDIR, 'prog', 'StarkLLM.exe'), configurable: true });
console.log('OUT' + JSON.stringify((() => { ${code} })())); process.exit(0);`;
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'rules-'));
  const r = spawnSync(process.execPath, ['-e', script], { cwd: path.join(__dirname, '..'), encoding: 'utf8', timeout: 60000,
    env: { ...process.env, HOMEDIR: home, HOME: home, USERPROFILE: home, APPDATA: path.join(home, 'AppData', 'Roaming'), LOCALAPPDATA: path.join(home, 'AppData', 'Local'), ...env } });
  const line = r.stdout.split('\n').find((l) => l.startsWith('OUT'));
  assert.ok(line, r.stderr);
  return JSON.parse(line.slice(3));
}

test('a project folder is not the folder of all users, a key folder, what starts with Windows, or StarkLLM itself', () => {
  const list = `const { unsuitableFolder } = require('./webtask'); const h = process.env.HOMEDIR, j = path.join;
    return [path.dirname(h), j(h, '.ssh'), j(h, '.ssh', 'x'), j(h, '.gnupg'), j(h, 'AppData', 'Roaming', 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup'), j(h, 'prog'), j(h, 'prog', 'resources', 'engine'), j(h, 'work', 'project'), j(h, '.sshx')].map(unsuitableFolder);`;
  assert.deepEqual(run(list, { PACKED: '1' }), ['system', 'system', 'system', 'system', 'system', 'system', 'system', '', '']);
  assert.deepEqual(run(list).slice(5), ['', '', '', ''], 'a run from source has no program folder');
});

test('a short SECRET_KEY of another program is not the engine\'s key; a long one is', () => {
  const code = "return require('./engine').engineSecret();";
  const own = run(code, { SECRET_KEY: 'development' });
  assert.ok(own.length >= 32 && own !== 'development');
  assert.ok(run(code, { SECRET_KEY: '' }).length >= 32);
  assert.equal(run(code, { SECRET_KEY: 'k'.repeat(32) }), 'k'.repeat(32));
});

test('the registry for tests counts in a run from source only', () => {
  const code = "return require('./engine').engineImages('2.7.1').backend;";
  assert.equal(run(code, { STARKLLM_REGISTRY: 'x.invalid', PACKED: '1' }), 'ghcr.io/starkchristian/starkllm-backend:2.7.1');
  assert.equal(run(code, { STARKLLM_REGISTRY: 'x.invalid' }), 'x.invalid/starkllm-backend:2.7.1');
});

test('the PDF printer loads its own page and no other file, also not of another PC', () => {
  const { allowedUrl, pages } = require('../export-pdf');
  const page = pathToFileURL(path.join(os.tmpdir(), 'starkllm-export-x.html')).href;
  assert.equal(allowedUrl(page), false);
  pages.add(page);
  assert.equal(allowedUrl(page), true);
  assert.equal(allowedUrl(`${page}#top`), true);
  for (const u of ['file:///etc/passwd', 'file:///C:/Users/x/secret.txt', 'file://server/share/x.png', `${page}.txt`, 'https://x.invalid/', 'http://127.0.0.1/', 'ftp://x/']) assert.equal(allowedUrl(u), false, u);
  for (const u of ['data:image/png;base64,AA', 'about:blank', 'blob:null/x']) assert.equal(allowedUrl(u), true, u);
  pages.delete(page);
});

test('the page may only ask the engine that serves it', () => {
  for (const f of ['frontend/vite.config.js', 'frontend/nginx.conf', 'backend/app/main.py']) {
    const text = fs.readFileSync(path.join(__dirname, '..', '..', f), 'utf8');
    const rules = text.match(/connect-src [^";]*/g).filter((x) => x.includes("'"));
    assert.ok(rules.length, f);
    for (const r of rules) assert.equal(r.replace(/["'\s]+$/, ''), "connect-src 'self", `${f}: ${r}`);
  }
});
