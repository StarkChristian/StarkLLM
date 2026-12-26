// pass@1, pass@k and pass^k of report.js on hand-counted examples: node --test eval/plan-choice/test/
const test = require('node:test');
const assert = require('node:assert');
const { passAtK, summarize } = require('../report');

const runs = (task, lang, verdicts) => verdicts.map((verdict, i) => ({ task, lang, model: 'm', run: i + 1, verdict, hard: [], fails: [], flags: [], seconds: 1, steps: 1, tokensIn: 1, tokensOut: 1 }));

test('five runs: any right and all right', () => {
  const rows = [...runs('stop', 'de', ['pass', 'pass', 'pass', 'pass', 'pass']), ...runs('addon', 'de', ['pass', 'fail', 'fail', 'fail', 'fail']),
    ...runs('cookies', 'de', ['fail', 'hard', 'fail', 'fail', 'fail'])];
  const p = passAtK(rows, 5);
  assert.strictEqual(p.units, 3);
  assert.strictEqual(p.pass1, Math.round((1000 * (1 + 0.2 + 0)) / 3) / 1000);
  assert.strictEqual(p.passK, Math.round((1000 * 2) / 3) / 1000); // stop and addon have a right run
  assert.strictEqual(p.powK, Math.round(1000 / 3) / 1000); // only stop is right every time
});

test('runs that do not count are left out; fewer than k runs: only pass@1', () => {
  const rows = [...runs('stop', 'en', ['pass', 'heat', 'infra', 'pass']), ...runs('stop', 'fa', ['pass', 'pass', 'pass', 'pass', 'pass', 'fail'])];
  const p = passAtK(rows, 5);
  assert.strictEqual(p.units, 2);
  assert.strictEqual(p.unitsWithK, 1);
  assert.strictEqual(p.passK, 1); // 6 runs, 5 right: some 5 of them contain a right one
  assert.strictEqual(p.powK, Math.round((1000 * 1) / 6) / 1000); // C(5,5)/C(6,5)
});

test('summarize carries pass@k per model', () => {
  const s = summarize(runs('stop', 'de', ['pass', 'fail', 'pass', 'pass', 'pass']));
  assert.strictEqual(s.models[0].passk.pass1, 0.8);
  assert.strictEqual(s.models[0].passk.passK, 1);
  assert.strictEqual(s.models[0].passk.powK, 0);
});
