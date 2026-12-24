// Deadline notices (deadline-notice.js): 3 days before a deadline and on the day, once a day at most, never what the letter says
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const i18n = require('../i18n');
const { group, pick, words, createDeadlineNotice, register } = require('../deadline-notice');

const D = (key, days, more = {}) => ({ key, days, date: `2027-01-${String(10 + days).padStart(2, '0')}`, done: false, incoming: false, kind: 'deadline', title: 'Mahnung Stadtwerke', amount: '120,00 EUR', ...more });

function parts({ supported = true } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'deadline-notice-'));
  const shown = []; const sent = []; let opened = 0;
  let answer = { today: '2027-01-10', deadlines: [] };
  class Notification {
    constructor(opts) { this.opts = opts; this.on = (name, f) => { this[name] = f; }; }
    show() { shown.push(this); }
    close() { this.closed = true; }
    static isSupported() { return supported; }
  }
  const win = { isDestroyed: () => false, webContents: { send: (...a) => sent.push(a) } };
  const asked = [];
  const p = {
    dir, shown, sent, opened: () => opened, asked,
    answer: (a) => { answer = a; },
    Notification, getWindow: () => win, openWindow: () => { opened += 1; },
    getApi: async () => ({ url: 'http://127.0.0.1:8000', token: 'tok' }),
    fetchImpl: async (url, opts) => { asked.push([url, opts.headers.Authorization]); return { ok: true, json: async () => answer }; },
  };
  return p;
}

test('3 days before and on the day; nothing for later, past, done deadlines or money the user gets', () => {
  const list = [D('a', 3), D('b', 4), D('c', -1), D('d', 0, { done: true }), D('e', 2, { incoming: true }), D('f', 0)];
  const r = pick(list, '2027-01-10', {});
  assert.deepEqual(r.due, [3, 0]);
  assert.deepEqual(Object.keys(r.sent).sort(), ['a', 'f']);
});

test('once for "soon" and once on the day, never twice a day, and past deadlines are forgotten', () => {
  let r = pick([D('a', 3)], '2027-01-10', {});
  assert.deepEqual(r.due, [3]);
  r = pick([D('a', 3)], '2027-01-10', r.sent);                   // the next check of the same day
  assert.deepEqual(r.due, []);
  r = pick([D('a', 2)], '2027-01-11', r.sent);                   // "soon" was told already
  assert.deepEqual(r.due, []);
  r = pick([{ ...D('a', 0), date: '2027-01-13' }], '2027-01-13', r.sent);   // the day itself
  assert.deepEqual(r.due, [0]);
  r = pick([], '2027-01-14', r.sent);
  assert.deepEqual(r.sent, {});
  // first seen on the day: one notice that day, not a second one for "soon"
  r = pick([D('b', 0)], '2027-01-10', {});
  assert.deepEqual(pick([D('b', 0)], '2027-01-10', r.sent).due, []);
});

test('a click goes to the workspace of the most urgent deadline of the notice; the knowledge base has none', () => {
  assert.equal(pick([D('a', 3, { workspace_id: 2 }), D('b', 0, { workspace_id: 5 }), D('c', 1, { workspace_id: 7 })], '2027-01-10', {}).workspaceId, 5);
  assert.equal(pick([D('a', 2, { workspace_id: 2 }), D('b', 2, { workspace_id: 5 })], '2027-01-10', {}).workspaceId, 2);
  assert.equal(pick([D('a', 0, { scope: 'kb', workspace_id: null }), D('b', 3, { workspace_id: 5 })], '2027-01-10', {}).workspaceId, null);
  // a deadline told about already does not decide the place
  const before = pick([D('a', 0, { workspace_id: 2 })], '2027-01-10', {}).sent;
  assert.equal(pick([D('a', 0, { workspace_id: 2 }), D('b', 3, { workspace_id: 5 })], '2027-01-10', before).workspaceId, 5);
});

test('the words name how many and when, never the letter, the sender or the amount', () => {
  i18n.setLanguage('en');
  assert.deepEqual(words([0], ['deadline']), { title: 'A deadline is today', body: 'Click here to see your deadlines.' });
  assert.equal(words([1], ['deadline']).title, 'A deadline is tomorrow');
  assert.equal(words([3], ['deadline']).title, 'A deadline is in 3 days');
  assert.equal(words([3, 0], ['deadline', 'deadline']).title, '2 deadlines in the next 3 days');
  i18n.setLanguage('de');
  assert.equal(words([0], ['deadline']).title, 'Heute endet eine Frist');
  i18n.setLanguage('en');
});

test('an appointment is called an appointment and a payment a payment; mixed or unknown kinds get neutral words', () => {
  i18n.setLanguage('en');
  assert.deepEqual([0, 1, 3].map((d) => words([d], ['appointment']).title), ['An appointment is today', 'An appointment is tomorrow', 'An appointment is in 3 days']);
  assert.deepEqual([0, 1, 2].map((d) => words([d], ['payment']).title), ['A payment is due today', 'A payment is due tomorrow', 'A payment is due in 2 days']);
  assert.deepEqual([0, 1, 2].map((d) => words([d], ['other']).title), ['Something in your letters is due today', 'Something in your letters is due tomorrow', 'Something in your letters is due in 2 days']);
  assert.equal(words([0]).title, 'Something in your letters is due today');                 // no kind at all
  assert.equal(words([0], ['constructor']).title, 'Something in your letters is due today');
  assert.equal(words([1, 2], ['appointment', 'appointment']).title, '2 appointments in the next 3 days');
  assert.equal(words([0, 2, 3], ['payment', 'payment', 'payment']).title, '3 payments are due in the next 3 days');
  assert.equal(words([0, 2], ['payment', 'appointment']).title, '2 things in your letters are due in the next 3 days');
  assert.equal(words([0, 2], ['deadline', 'other']).title, '2 things in your letters are due in the next 3 days');
  i18n.setLanguage('de');
  assert.equal(words([0], ['appointment']).title, 'Heute haben Sie einen Termin');
  assert.equal(words([1], ['payment']).title, 'Morgen ist eine Zahlung f\u00e4llig');
  i18n.setLanguage('en');
  // the kind comes from the engine's list; an objection deadline is a deadline, a kind with an amount keeps its kind
  assert.deepEqual(['deadline', 'objection', 'appointment', 'payment', 'payment:45.00EUR', 'change', undefined].map(group),
    ['deadline', 'deadline', 'appointment', 'payment', 'payment', 'other', 'other']);
  const r = pick([D('a', 3, { kind: 'appointment' }), D('b', 0, { kind: 'payment' }), D('c', 1, { kind: undefined })], '2027-01-10', {});
  assert.deepEqual([r.due, r.kinds], [[3, 0, 1], ['appointment', 'payment', 'other']]);
});

test('the notice of a check uses the kind the engine gave, and still nothing of the letter', async () => {
  i18n.setLanguage('en');
  const p = parts();
  p.answer({ today: '2027-01-10', deadlines: [D('a', 1, { kind: 'appointment', title: 'Dr. Weber', time: '09:30' })] });
  assert.equal(await createDeadlineNotice(p).tick(), 1);
  assert.deepEqual(p.shown[0].opts, { title: 'An appointment is tomorrow', body: 'Click here to see your deadlines.' });
  const q = parts();
  q.answer({ today: '2027-01-10', deadlines: [D('a', 0, { kind: 'payment' }), D('b', 2, { kind: 'payment' })] });
  assert.equal(await createDeadlineNotice(q).tick(), 2);
  assert.equal(q.shown[0].opts.title, '2 payments are due in the next 3 days');
  assert.doesNotMatch(JSON.stringify(q.shown[0].opts), /Mahnung|Stadtwerke|120/);
});

test('a check asks the engine, shows one notice, keeps the marks in a file; a click opens the list of deadlines', async () => {
  const p = parts();
  p.answer({ today: '2027-01-10', deadlines: [D('a', 3, { workspace_id: 4 }), D('b', 1, { workspace_id: 9 })] });
  const notice = createDeadlineNotice(p);
  assert.equal(await notice.tick(), 2);
  assert.deepEqual(p.asked, [['http://127.0.0.1:8000/api/v1/dashboard/deadlines', 'Bearer tok']]);
  assert.equal(p.shown.length, 1);
  assert.deepEqual(p.shown[0].opts, { title: '2 deadlines in the next 3 days', body: 'Click here to see your deadlines.' });
  assert.doesNotMatch(JSON.stringify(p.shown[0].opts), /Mahnung|Stadtwerke|120/);
  assert.equal(await createDeadlineNotice(p).tick(), 0);         // a restart of the app on the same day: no second notice
  p.shown[0].click();
  assert.equal(p.opened(), 1);
  assert.deepEqual(p.sent, [['deadlines:open', { workspaceId: 9 }]]);   // the workspace of the most urgent deadline
});

test('switched off: no check and no notice; on again: the notice comes', async () => {
  const p = parts();
  p.answer({ today: '2027-01-10', deadlines: [D('a', 0)] });
  const notice = createDeadlineNotice(p);
  assert.equal(notice.on(), true);                               // on by default
  notice.setOn(false);
  assert.equal(createDeadlineNotice(p).on(), false);             // kept in the file
  assert.equal(await notice.tick(), 0);
  assert.deepEqual([p.asked.length, p.shown.length], [0, 0]);
  notice.setOn(true);
  assert.equal(await notice.tick(), 1);
});

test('no engine, no notices of the system, or an error: nothing is marked, so the next check tries again', async () => {
  const p = parts({ supported: false });
  p.answer({ today: '2027-01-10', deadlines: [D('a', 0)] });
  assert.equal(await createDeadlineNotice(p).tick(), 0);
  assert.equal(await createDeadlineNotice({ ...p, getApi: async () => null }).tick(), 0);
  assert.equal(await createDeadlineNotice({ ...p, fetchImpl: async () => ({ ok: false }) }).tick(), 0);
  assert.equal(fs.existsSync(path.join(p.dir, 'deadline-notices.json')), false);
});

test('only the app\'s own page reads or changes the switch; the checks are started', async () => {
  const p = parts();
  const handlers = {};
  const timers = [];
  register({ handle: (name, f) => { handlers[name] = f; } }, { ...p, fromApp: (e) => e.ours, timers: { setTimeout: (f, ms) => timers.push(['once', ms]), setInterval: (f, ms) => timers.push(['every', ms]) } });
  assert.deepEqual(timers, [['once', 180000], ['every', 1800000]]);   // a first check after the start, then every half hour
  assert.equal(handlers['deadline-notice:set']({ ours: false }, false), null);
  assert.equal(handlers['deadline-notice:get']({ ours: true }), true);
  handlers['deadline-notice:set']({ ours: true }, false);
  assert.equal(handlers['deadline-notice:get']({ ours: true }), false);
});

test('the app registers the notices and the page has the bridge', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /require\('\.\/deadline-notice'\)\.register\(ipcMain/);
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  assert.match(preload, /deadlineNotices: \{/);
  assert.match(preload, /'deadlines:open'/);
});
