// The harness lets the web task open its invented shop and nothing else of this PC (webtask.js testHost, a test host
// of the program itself): checked in the sources, without Electron. node --test eval/plan-choice/test/*.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { HOST } = require('../site');

const run = fs.readFileSync(path.join(__dirname, '..', 'run.js'), 'utf8');
const webtask = fs.readFileSync(path.join(__dirname, '..', '..', '..', 'desktop', 'webtask.js'), 'utf8');

test('the web task reads its test hosts from STARKLLM_WEBTASK_TEST_HOSTS', () => {
  assert.match(webtask, /process\.env\.STARKLLM_WEBTASK_TEST_HOSTS/);
  assert.match(webtask, /allowLocal: testHost/);
});

test('the harness names the invented shop, and only it, before it loads the web task', () => {
  const set = run.indexOf('process.env.STARKLLM_WEBTASK_TEST_HOSTS = HOST;');
  assert.ok(set > 0, 'run.js sets the variable to HOST');
  assert.ok(set < run.indexOf("require(path.join(DESKTOP, 'webtask'))"), 'before webtask.js is loaded');
  assert.strictEqual((run.match(/STARKLLM_WEBTASK_TEST_HOSTS/g) || []).length, 1);
  assert.match(HOST, /\.example$/); // a reserved name: never a real site
});

test('the self-test does not touch a page that is not open', () => {
  assert.match(run, /if \(!v\) \{ check\(id, false/);
});
