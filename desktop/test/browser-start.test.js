// The start page of the browser window (browser-start.js): when it shows, what it counts, what can be taken out.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const start = require('../browser-start');
const { createProfile, normalize } = require('../browser-core');

const HOUR = 3600000;
const visit = (url, hoursAgo, more = {}) => ({ id: url + hoursAgo, url, title: url, at: 1e12 - hoursAgo * HOUR, ...more });

test('it shows in a tab without a page, and never where a task works', () => {
  const t = (more) => start.showsStart({ id: 3, ...more });
  assert.equal(t({ url: '' }), true);
  assert.equal(t({ url: 'about:blank' }), true);
  assert.equal(t({ url: 'https://garden.example/' }), false);
  assert.equal(t({ url: '', failed: 'https://garden.example/' }), false, 'the message why a page did not open stays');
  assert.equal(t({ url: '', local: 'http://127.0.0.1:5678' }), false, 'a tab of a local tool');
  assert.equal(t({ url: '', loading: true }), false, 'the first page is on its way');
  assert.equal(t({ url: '', task: { tabId: 3 } }), false);
  assert.equal(t({ url: '', kind: 'task', task: {} }), false, 'the task is about to get this tab');
  assert.equal(t({ url: '', task: { tabId: 4 } }), true, 'a tab of the user next to it');
  assert.equal(t({ url: '', task: { tabId: 3, scheduled: true } }), true);
});

test('often used: days and hours count, not clicks; once is not often; searches and tasks do not count', () => {
  const history = [
    ...[0, 0.1, 0.2, 0.3, 0.35].map((h) => visit('https://shop.example/a', -h - 0.3)), // an afternoon in one shop
    visit('https://www.paper.example/', 1), visit('https://paper.example/news', 25), visit('https://paper.example/news', 49),
    visit('https://library.example/', 2), visit('https://library.example/', 30),
    visit('https://once.example/', 3),
    visit('https://duckduckgo.com/?q=x', 1), visit('https://html.duckduckgo.com/html/?q=y', 30),
    visit('https://robot.example/', 1, { task: true }), visit('https://robot.example/', 40, { task: true }),
  ];
  const often = start.oftenUsed(history);
  assert.deepEqual(often.map((s) => s.host), ['paper.example', 'library.example']);
  assert.equal(often[0].url, 'https://paper.example/news', 'the page of the site opened most');
  assert.deepEqual(start.oftenUsed(history, { hidden: ['paper.example'] }).map((s) => s.host), ['library.example']);
  assert.deepEqual(start.oftenUsed(history, { allowed: (u) => !u.includes('library') }).map((s) => s.host), ['paper.example']);
  const many = Array.from({ length: 12 }, (_, k) => [visit(`https://s${k}.example/`, 1), visit(`https://s${k}.example/`, 40)]).flat();
  assert.equal(start.oftenUsed(many).length, start.MAX_OFTEN);
});

test('the last pages: each address once, newest first, without searches and tasks', () => {
  const history = [visit('https://a.example/x#one', 1), visit('https://a.example/x', 2), visit('https://duckduckgo.com/', 3),
    visit('https://robot.example/', 3, { task: true }), visit('https://b.example/', 4), visit('https://c.example/', 5), visit('https://d.example/', 6), visit('https://e.example/', 7)];
  assert.deepEqual(start.lastPages(history).map((p) => p.url), ['https://a.example/x#one', 'https://b.example/', 'https://c.example/', 'https://d.example/']);
});

test('the switch turns both lists off; a site or a page can be taken out; "Clear history" takes everything', () => {
  let now = 1e12;
  const p = createProfile({ now: () => now });
  for (const u of ['https://a.example/', 'https://b.example/', 'https://a.example/', 'https://b.example/x']) { p.visit(u, 'T'); now += 2 * HOUR; }
  p.visit('https://robot.example/', 'R', true);
  const data = () => start.startData({ history: p.history('', Infinity), settings: p.start });
  assert.deepEqual(data().often.map((s) => s.host), ['b.example', 'a.example']);
  assert.equal(data().recent.length, 3);

  start.act(p, 'start-hide', { host: 'a.example' });
  assert.deepEqual(data().often.map((s) => s.host), ['b.example']);
  start.act(p, 'start-forget', { url: 'https://a.example/' });
  assert.ok(!p.history().some((h) => h.url === 'https://a.example/'), 'every visit of the page is gone from the history');
  start.act(p, 'start-forget', { url: 'not an address' });
  assert.equal(p.history().length, 3);

  start.act(p, 'start-lists', { on: false });
  assert.deepEqual([data().on, data().often, data().recent], [false, [], []]);
  p.clearHistory();
  assert.deepEqual(p.start, { off: true, hidden: [] }, 'the choice stays, the names of sites do not');
  start.act(p, 'start-lists', { on: true });
  assert.equal(data().on, true);
  assert.deepEqual([data().often, data().recent], [[], []]);
});

test('a page a task opened counts once the user opens it too', () => {
  const p = createProfile({ now: () => 5 });
  p.visit('https://a.example/', 'A', true);
  assert.equal(p.history()[0].task, true);
  p.visit('https://a.example/', 'A');
  assert.equal(p.history()[0].task, undefined);
});

test('the file of the account: only what belongs there', () => {
  assert.equal(normalize({ start: 'x' }).start, undefined);
  assert.deepEqual(normalize({ start: { off: 'yes', hidden: ['a.example', 7, '', 'x'.repeat(300)] } }).start, { off: false, hidden: ['a.example'] });
  assert.equal(normalize({ history: [visit('https://a.example/', 1, { task: true })] }).history[0].task, true);
});

test('the page makes no request: the window loads only its own files', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'webtask-bar.html'), 'utf8');
  const csp = html.match(/Content-Security-Policy" content="([^"]+)"/)[1];
  assert.match(csp, /default-src 'none'/);
  assert.doesNotMatch(csp, /connect-src|https?:|\*/);
  for (const f of ['webtask-start.js', 'webtask-start.css']) {
    const text = fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
    assert.doesNotMatch(text, /fetch\(|XMLHttpRequest|innerHTML|https?:\/\/|url\(/, f);
  }
});

test('white letters on the colours of the sites are readable (4.5:1)', () => {
  const css = fs.readFileSync(path.join(__dirname, '..', 'webtask-start.css'), 'utf8');
  const lum = (hex) => [0, 2, 4].map((k) => parseInt(hex.slice(k, k + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((s, v, k) => s + v * [0.2126, 0.7152, 0.0722][k], 0);
  const colours = [...css.matchAll(/\.site\.c\d \{ background:#([0-9a-f]{6})/g)].map((m) => m[1]);
  assert.equal(colours.length, 8);
  for (const c of colours) assert.ok(1.05 / (lum(c) + 0.05) >= 4.5, c);
});
