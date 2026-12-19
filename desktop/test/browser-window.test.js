// The browser window the user opens (webtask.js), with a stand-in for Electron (testdata/fake-browser.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const { webtask, views, shown, state, act, go, open, call, until, win } = require('../testdata/fake-browser');

test.after(() => { if (win()) win().close(); webtask.shutdown(); });

test('the window opens with its own start page: nothing is loaded', async () => {
  assert.equal((await call('webtask:open-browser')).ok, true);
  await until(() => win() && win().webContents.sent.length && state().start, 'start page');
  assert.equal(views().length, 1);
  assert.deepEqual(views()[0].webContents.loads, [], 'no address, also not the one of the search engine');
  assert.equal(shown(), undefined, 'no page view lies over the start page');
  assert.equal(state().tabs[0].title, 'Start page');
  assert.equal(win().title, 'Start page \u00b7 StarkLLM', 'the window has the name of the page, like every browser');
  assert.equal(state().url, '');
});

test('an address or a search from it opens in the same tab; the house button comes back without a request', async () => {
  open('garden.example');
  await until(() => shown() && !state().start, 'the page');
  assert.equal(views().length, 1);
  assert.deepEqual(shown().webContents.loads, ['https://garden.example']);
  go('home');
  await until(() => state().start, 'start page again');
  assert.deepEqual(views()[0].webContents.loads, ['https://garden.example', 'about:blank']);
  assert.equal(shown(), undefined);
  assert.equal(state().tabs[0].title, 'Start page', 'not "about:blank"');
  assert.equal(state().canBack, true, 'Back returns to the page before');
  assert.deepEqual(state().start.recent.map((p) => p.url), ['https://garden.example/'], 'the blank page is not in the history');
});

test('a new tab shows it too, a panel opens beside it, and the buttons of the page work', async () => {
  act('new-tab');
  await until(() => state().tabs.length === 2 && state().start, 'second tab');
  act('panel', { name: 'history' });
  await until(() => state().panel === 'history', 'panel');
  assert.ok(state().start, 'the start page stays in view');
  act('panel', { name: '' });
  await until(() => !state().panel, 'closed');
  act('start-forget', { url: 'https://garden.example/' });
  await until(() => !state().start.recent.length, 'taken out');
  act('start-lists', { on: false });
  await until(() => state().start.on === false, 'off');
  act('start-lists', { on: true });
  await until(() => state().start.on, 'on');
  win().close();
});

test('a panel opens beside the page and leaves it in view; in a narrow window it covers it', async () => {
  assert.equal((await call('webtask:open-browser')).ok, true);
  open('garden.example');
  await until(() => shown(), 'the page');
  act('panel', { name: 'history' });
  await until(() => state().panel === 'history', 'panel');
  assert.deepEqual([shown().bounds.x, shown().bounds.width, state().side], [0, 796, 384]);
  win().size = [800, 900];
  win().emit('resize');
  await until(() => state().side === 0, 'narrow');
  assert.equal(shown(), undefined);
  act('panel', { name: '' });
  await until(() => shown(), 'the page again');
  assert.equal(shown().bounds.width, 800);
  win().close();
});
