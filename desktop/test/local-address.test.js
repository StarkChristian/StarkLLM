// The app talks to its engine at 127.0.0.1 only; the window keeps the origin http://localhost:<port>.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { onThisPc, pageAddress, resolverRules } = require('../local-address');

const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8').replace(/\r\n/g, '\n');

test('names of this PC become 127.0.0.1, other addresses stay', () => {
  assert.equal(onThisPc('http://localhost:5173/health?x=1'), 'http://127.0.0.1:5173/health?x=1');
  assert.equal(onThisPc('http://LOCALHOST:5173'), 'http://127.0.0.1:5173');
  assert.equal(onThisPc('http://localhost.:5173/'), 'http://127.0.0.1:5173/');
  assert.equal(onThisPc('http://app.localhost/a'), 'http://127.0.0.1/a');
  assert.equal(onThisPc('http://[::1]:5173/a'), 'http://127.0.0.1:5173/a');
  assert.equal(onThisPc('http://[::ffff:127.0.0.1]:5173/a'), 'http://127.0.0.1:5173/a');
  assert.equal(onThisPc('http://[::1]:11434/a', { ipv6: false }), 'http://[::1]:11434/a');
  assert.equal(onThisPc('https://localhost.example.com/a'), 'https://localhost.example.com/a');
  assert.equal(onThisPc('https://example.com/?u=http://localhost'), 'https://example.com/?u=http://localhost');
  assert.equal(onThisPc('not a url'), 'not a url');
});

test('the window keeps its origin and is mapped to 127.0.0.1 on its own port only', () => {
  assert.equal(pageAddress('http://localhost:5173'), 'http://localhost:5173');
  assert.equal(pageAddress('http://[::1]:5173'), 'http://localhost:5173');
  assert.equal(resolverRules('http://localhost:5173'), 'MAP localhost:5173 127.0.0.1');
  assert.equal(resolverRules('http://localhost'), 'MAP localhost:80 127.0.0.1');
  assert.equal(resolverRules('http://localhost:5173', 'MAP a b'), 'MAP localhost:5173 127.0.0.1 , MAP a b');
  assert.equal(resolverRules('http://127.0.0.1:5173'), '');
});

test('the main process sets the mapping before Electron is ready, and the origin stays http://localhost', () => {
  assert.match(main, /app\.commandLine\.appendSwitch\('host-resolver-rules', rules\)/);
  assert.ok(main.indexOf("appendSwitch('host-resolver-rules'") < main.indexOf('app.whenReady()'));
  assert.match(main, /http:\/\/localhost:\$\{process\.env\.STARKLLM_UI_PORT \|\| 5173\}/);
});
