// An Ollama that StarkLLM starts while fully offline runs in Ollama's documented local only mode; online nothing is added.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { ollamaEnv } = require('../ollama-env');
const { startOllama } = require('../ollama-mac');

test('the setting is added only while fully offline, and to nothing but the copy for Ollama', () => {
  const env = { PATH: '/usr/bin', HOME: '/h' };
  assert.deepEqual(ollamaEnv({ offline: true, env }), { PATH: '/usr/bin', HOME: '/h', OLLAMA_NO_CLOUD: '1' });
  assert.equal(ollamaEnv({ offline: false, env }), env);
  assert.deepEqual(env, { PATH: '/usr/bin', HOME: '/h' }, 'the environment of StarkLLM is not changed');
  // a choice of the user stays as it is online
  assert.equal(ollamaEnv({ offline: false, env: { OLLAMA_NO_CLOUD: '1' } }).OLLAMA_NO_CLOUD, '1');
});

test('macOS: the server and the app get it', () => {
  const calls = [];
  const spawnImpl = (cmd, args, opts) => { calls.push({ cmd, args, no: opts.env.OLLAMA_NO_CLOUD }); return { on() {}, unref() {} }; };
  const cli = { kind: 'cli', path: '/usr/local/bin/ollama' };
  const app = { kind: 'app', path: '/Applications/Ollama.app' };
  for (const found of [cli, app]) for (const offline of [true, false]) startOllama({ found, offline, spawnImpl, env: {} });
  assert.deepEqual(calls.map((c) => [c.no, c.args.join(' ')]), [
    ['1', 'serve'], [undefined, 'serve'],
    ['1', '-g -j --env OLLAMA_NO_CLOUD=1 /Applications/Ollama.app'], [undefined, '-g -j /Applications/Ollama.app'],
  ]);
});

test('every start of Ollama in engine.js goes through it, and no other program does', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  const starts = src.match(/launchDetached\(OLLAMA_APP[^\n]*/g);
  assert.equal(starts.length, 1);  // restartOllama; the start goes through ollama-start.js with the same environment
  for (const s of starts) assert.match(s, /launchDetached\(OLLAMA_APP, ollamaEnv\(\{ offline: getShared\(\)\.isOffline\(\) \}\)\)/);
  assert.match(src, /startOllamaWin\(\{ appFile: OLLAMA_APP,[^]*?launch: \(file, args\) => launchDetached\(file, ollamaEnv\(\{ offline: getShared\(\)\.isOffline\(\) \}\), args\)/);
  assert.equal((src.match(/=> launchDetached\(file/g) || []).length, 1);
  assert.match(src, /ollamaMac\.startOllama\(\{ log, offline: getShared\(\)\.isOffline\(\) \}\)/);
  assert.match(src, /launchDetached\(DOCKER_DESKTOP\)/);
  assert.doesNotMatch(src, /server\.json/, 'the user\'s Ollama settings are not touched');
});
