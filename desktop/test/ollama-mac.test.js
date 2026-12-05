// Ollama on macOS: found where its app or command line program is, and started without arguments from outside.
const test = require('node:test');
const assert = require('node:assert');
const { findOllama, startOllama } = require('../ollama-mac');
const { buildErrorPage } = require('../diagnostics');

const on = (...files) => (f) => files.includes(f);
const find = (...files) => findOllama({ exists: on(...files), home: '/Users/a', env: { PATH: '/usr/bin:/bin:relative' } });

test('the app comes before the command line program', () => {
  const app = '/Applications/Ollama.app/Contents/MacOS/Ollama';
  const own = '/Users/a/Applications/Ollama.app/Contents/MacOS/Ollama';
  assert.deepStrictEqual(find(app, '/opt/homebrew/bin/ollama'), { kind: 'app', path: '/Applications/Ollama.app' });
  assert.deepStrictEqual(find(own), { kind: 'app', path: '/Users/a/Applications/Ollama.app' });
  assert.deepStrictEqual(find('/opt/homebrew/bin/ollama'), { kind: 'cli', path: '/opt/homebrew/bin/ollama' });
  assert.deepStrictEqual(find('/usr/local/bin/ollama'), { kind: 'cli', path: '/usr/local/bin/ollama' });
  assert.deepStrictEqual(find('/usr/bin/ollama'), { kind: 'cli', path: '/usr/bin/ollama' });
  assert.strictEqual(find('relative/ollama'), null, 'a relative PATH entry is not searched');
  assert.strictEqual(find(), null);
});

test('the app is opened in the background, the command line program serves', () => {
  const calls = [];
  const spawnImpl = (cmd, args) => { calls.push([cmd, ...args]); return { on() {}, unref() {} }; };
  assert.strictEqual(startOllama({ found: { kind: 'app', path: '/Applications/Ollama.app' }, spawnImpl }), true);
  assert.strictEqual(startOllama({ found: { kind: 'cli', path: '/opt/homebrew/bin/ollama' }, spawnImpl }), true);
  assert.strictEqual(startOllama({ found: null, spawnImpl }), false);
  assert.deepStrictEqual(calls, [['/usr/bin/open', '-g', '-j', '/Applications/Ollama.app'], ['/opt/homebrew/bin/ollama', 'serve']]);
  assert.strictEqual(startOllama({ found: { kind: 'cli', path: '/x' }, spawnImpl: () => { throw new Error('no'); } }), false);
});

test('without Ollama the page links to ollama.com; only Windows offers to install it', () => {
  const d = { docker: 'not-needed', ollama: false, ollamaInstalled: false, missingModels: [], engine: { ok: true, native: true, warnings: [] } };
  const mac = buildErrorPage({ ...d, ollamaInstaller: false });
  assert.match(mac, /Ollama is not installed/);
  assert.match(mac, /https:\/\/ollama\.com\/download/);
  assert.doesNotMatch(mac, /starkllm-install-ollama/);
  assert.match(buildErrorPage({ ...d, ollamaInstaller: true }), /starkllm-install-ollama/);
});
