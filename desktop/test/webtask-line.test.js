// Lucy's line above the page (webtask-line.js): what she does now, the last steps, the time.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { createLine, stepText, KEPT } = require('../webtask-line');
const { setLanguage } = require('../i18n');
const frame = require('../webtask-frame');

test.beforeEach(() => setLanguage('en'));
const step = (action, detail = '') => ({ type: 'step', action, detail });

test('the last steps in plain words, the newest last, numbered', () => {
  const line = createLine();
  assert.deepEqual(line.data().steps, []);
  assert.equal(line.event(step('open', 'https://garden.example/tulips?x=1')), true);
  for (const e of [step('click', '[12] Select'), step('type', '[3] From = "Aachen" + Enter'), step('scroll', 'down'), step('read', 'Garden'), step('asked', 'Which day?')]) line.event(e);
  const { steps } = line.data();
  assert.equal(steps.length, KEPT);
  assert.deepEqual(steps[0], { n: 2, text: 'Clicked Select' }, 'without the number the model uses');
  assert.equal(steps[1].text, 'Typed From = "Aachen" + Enter');
  assert.deepEqual(steps.at(-1), { n: 6, text: 'Asked you: Which day?' });
  assert.equal(line.data().step, 'Step 7');
  assert.equal(stepText({ action: 'open', detail: 'https://garden.example/tulips?x=1' }), 'Opened garden.example/tulips');
  assert.equal(stepText({ action: 'tutor', detail: 'Ich öffne den Editor' }), 'Ich öffne den Editor', 'the n8n tutor');
  assert.ok(stepText({ action: 'click', detail: 'x'.repeat(500) }).length < 110);
});

test('what is not a step, or a step in a project folder, changes nothing', () => {
  const line = createLine();
  for (const e of [null, { type: 'started' }, { type: 'answer', text: 'x' }, step('command', 'npm test'), step('edit', 'a.js')]) assert.equal(line.event(e), false);
  assert.equal(line.data().step, 'Step 1');
});

test('English reasons of the task are not shown in another language', () => {
  setLanguage('de');
  for (const a of ['problem', 'refused', 'user']) assert.doesNotMatch(stepText({ action: a, detail: 'the user did not allow "Buy"' }), /the user/, a);
  assert.equal(stepText({ action: 'problem', detail: 'net::ERR_FAILED' }), 'Ein Schritt hat nicht funktioniert');
});

test('while a function of the browser runs the line says so; result, error and "this" stay', async () => {
  const seen = [];
  const line = createLine({ changed: () => seen.push(line.data().doing) });
  const browser = line.watch({
    name: 'b',
    async click(i) { return `${this.name}${i}`; },
    async read() { await this.click(1); throw Object.assign(new Error('x'), { code: 'STARKLLM_USER' }); },
    describe: 5,
  });
  assert.equal(line.data().doing, 'Thinks about the next step');
  assert.equal(await browser.click(7), 'b7');
  assert.deepEqual(seen, ['Clicks', 'Thinks about the next step']);
  await assert.rejects(browser.read(), { code: 'STARKLLM_USER' });
  assert.deepEqual(seen.slice(2), ['Reads the page', 'Clicks', 'Reads the page', 'Thinks about the next step']);
  assert.equal(browser.describe, 5);
});

test('the time since the start', () => {
  let now = 1000;
  const line = createLine({ now: () => now });
  now = 103000;
  assert.equal(line.data().since, 102000);
});

test('the open list lies above the page; while the AI works the page keeps its size, in your turn all of it is seen', () => {
  const at = { width: 1180, height: 940, top: 92, space: true };
  const closed = frame.pageBounds({ ...at, working: true });
  const working = frame.pageBounds({ ...at, steps: true, working: true });
  assert.deepEqual([working.y, working.width, working.height], [closed.y + frame.STEPS, closed.width, closed.height]);
  const user = frame.pageBounds({ ...at, steps: true });
  assert.equal(user.y + user.height, 940 - frame.EDGE);
  assert.deepEqual(frame.pageBounds({ ...at, space: false, steps: true }), frame.pageBounds({ ...at, space: false }), 'no task: no list');
});

test('a question is answered in the chat only: the line has no other button than these', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'webtask-bar.html'), 'utf8');
  const strip = html.match(/<section class="ai-strip[\s\S]*?<\/section>/)[0];
  assert.deepEqual([...strip.matchAll(/<button id="(\w+)"/g)].map((m) => m[1]), ['aiMore', 'aiTake', 'aiBack', 'aiChat', 'aiStop']);
});
