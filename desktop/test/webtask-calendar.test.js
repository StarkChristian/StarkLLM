// Web tasks on a calendar that keeps a whole year in the page (MSI, 18 Dec 2026, W17, Google Flights): 365 days stood
// before the "Done" button, so the list of 160 elements ended before it and the model clicked day after day. Looked at
// on the live page the same evening: every day is <div role=gridcell><div role=button><div aria-label="Sunday, January
// 10, 2027">10</div>, months beside the window included. A small stand-in document, no browser.
const test = require('node:test');
const assert = require('node:assert');
const { PAGE_SCRIPT } = require('../webtask-page');
const replies = require('../webtask-replies');
const { NOTES } = require('../webtask-texts');

class El {
  constructor(tag, attrs = {}, rect = {}, kids = []) {
    Object.assign(this, { tagName: tag.toUpperCase(), attrs, kids, parentElement: null, isContentEditable: false, value: '', isConnected: true });
    this.rect = { left: 10, top: 10, width: 40, height: 20, ...rect };
    for (const k of kids) if (k instanceof El) k.parentElement = this;
  }
  get children() { return this.kids.filter((k) => k instanceof El); }
  get innerText() { return this.kids.map((k) => (k instanceof El ? k.innerText : k)).join(' ').trim(); }
  get id() { return ''; }
  get type() { return this.attrs.type || ''; }
  get form() { return null; }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  hasAttribute(n) { return n in this.attrs; }
  tree() { return this.children.flatMap((k) => [k, ...k.tree()]); }
  contains(x) { return x === this || this.tree().includes(x); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z0-9]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
      if (!m || (m[1] && m[1].toUpperCase() !== this.tagName)) return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => { const [n, v] = a.slice(1, -1).split('='); return n in this.attrs && (v === undefined || String(this.attrs[n]) === v.replace(/"/g, '')); });
    });
  }
  closest(sel) { for (let p = this; p; p = p.parentElement) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() { const r = this.rect; return { ...r, right: r.left + r.width, bottom: r.top + r.height }; }
  compareDocumentPosition() { return 4; }
}
const day = (month, d, left, extra = '') => new El('div', { role: 'gridcell' }, { left, top: 100 + d * 15 }, [
  new El('div', { role: 'button' }, { left, top: 100 + d * 15 }, [new El('div', { 'aria-label': `${month} ${d}, 2027` }, { left }, [String(d)]), ...(extra ? [extra] : [])]),
]);
const days = (month, left) => Array.from({ length: 28 }, (_, k) => day(month, k + 1, left));
function look(parts, { hidden = () => false } = {}) {
  const body = new El('body', {}, { width: 1180, height: 800 }, parts);
  const html = Object.assign(new El('html', {}, { width: 1180, height: 800 }, [body]), { scrollHeight: 800 });
  const window = { innerHeight: 800, innerWidth: 1180, scrollY: 0, addEventListener() {}, getComputedStyle: () => ({ visibility: 'visible', display: 'block', opacity: '1', position: 'static', cursor: 'auto', fontSize: '14px', color: 'rgb(0, 0, 0)' }) };
  const curtain = new El('div');
  const document = {
    documentElement: html, body, title: 'Flights', readyState: 'complete', getElementById: () => null,
    querySelector: (s) => html.querySelector(s), querySelectorAll: (s) => html.querySelectorAll(s),
    elementFromPoint: (x, y) => (hidden(x) ? curtain : html.tree().filter((e) => { const r = e.getBoundingClientRect(); return e.attrs.role === 'button' && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom; })[0] || null),
  };
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, document, new URL('https://flights.example/'), { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  return window.__starkllm.snapshot().elements;
}
const done = () => new El('button', {}, { left: 800, top: 700 }, ['Done']);
const MONTHS = ['March', 'April', 'May', 'June', 'July', 'August', 'September'];

test('the button after a year of hidden days is in the list, the days of hidden months are not', () => {
  const list = look([...days('January', 100), ...days('February', 500), ...MONTHS.flatMap((m, k) => days(m, 1200 + 400 * k)), done()]);
  assert.ok(list.some((e) => e.label === 'Done'));
  assert.ok(list.some((e) => e.label === 'February 1, 2027'));
  assert.ok(!list.some((e) => /March|September/.test(e.label)));
});

test('a month inside the window that the calendar covers is hidden as well', () => {
  const list = look([...days('January', 100), ...days('March', 900), done()], { hidden: (x) => x > 850 });
  assert.ok(list.some((e) => e.label === 'January 5, 2027'));
  assert.ok(!list.some((e) => /March/.test(e.label)));
  assert.ok(list.some((e) => e.label === 'Done'), 'only days are left out');
});

test('a day has its whole date as its name, with the price beside it', () => {
  const list = look([day('February', 9, 100, '\u20ac405'), new El('button', {}, { top: 400 }, ['9'])]);
  assert.deepStrictEqual(list.map((e) => e.label), ['February 9, 2027 \u20ac405', '9']);
});

test('other elements beside the window stay in the list, after what is in it', () => {
  const list = look([new El('button', {}, { left: -300 }, ['Menu entry']), done()]);
  assert.deepStrictEqual(list.map((e) => e.label), ['Done', 'Menu entry']);
});

test('the address of a search the task opened stays in the answer when the site added values to it', () => {
  const urls = new Set();
  replies.sawPage({ url: 'https://www.amazon.de/s?k=sony+wh-1000xm5&crid=2X&ref=nb_sb_noss', elements: [], text: '' }, new Set(), urls);
  assert.deepStrictEqual(replies.linksNotSeen('96,09 EUR: https://www.amazon.de/s?k=sony%20wh-1000xm5', urls), []);
  for (const other of ['https://www.amazon.de/s?k=bose', 'https://www.amazon.de/s', 'https://www.amazon.de/s?k=sony+wh-1000xm5&p=9', 'https://www.amazon.de/dp/B07Q4Q4Q4Q?k=sony+wh-1000xm5']) {
    assert.deepStrictEqual(replies.linksNotSeen(`see ${other}`, urls), [other]);
  }
});

test('a list that is no drop-down of the browser: the model is told to click it', () => {
  assert.match(NOTES.clickList(12, 'One way'), /Click \[12\].*"One way"/);
});

test('a point of a list whose only content was a link that was taken out goes, the others stay', () => {
  const visited = new Set(['example.org']);
  const answer = 'Sources:\n- https://made-up.example/a\n- (https://made-up.example/b\n* example.org: open until 22:00\n1. https://made-up.example/c\n---\n-\nEnd';
  const out = replies.fix(answer, { visited, urls: new Set(), seenNumbers: new Set(['22:00', '22', '00']), language: 'English' }).answer;
  assert.strictEqual(out, 'Sources:\n* example.org: open until 22:00\n---\n-\nEnd');
});

test('"Done. Search for ..." starts a search without a question; "Done" and every other risky word still ask', () => {
  const { clickNeedsYes } = require('../webtask-yes');
  const label = 'Done. Search for one-way flights, departing on February 9, 2027';
  assert.strictEqual(clickNeedsYes({ role: 'button', label }), '');
  for (const other of ['Done', 'Done. ', 'Done. Search for a table and book it', 'Done. Search and pay', 'Done. Order now', 'Book. Search for flights']) {
    assert.strictEqual(clickNeedsYes({ role: 'button', label: other }), 'risky', other);
  }
  for (const how of [{ submits: true, post: true }, { pays: true }]) assert.ok(clickNeedsYes({ role: 'button', label, ...how }), JSON.stringify(how));
});

test('a search button pressed again names the fields that are empty, never what the user filled', () => {
  const { stillEmpty } = require('../webtask-suggest');
  const snap = { url: 'https://flights.example/search?x=1', elements: [
    { role: 'combobox', label: 'Where to?', value: 'New York' }, { role: 'textbox', label: 'Return' }, { role: 'textbox', label: 'Return' },
    { role: 'textbox', label: 'Name', filled: true }, { role: 'textbox', label: 'Date of birth', personal: true }, { role: 'button', label: 'Suchen' }] };
  const button = snap.elements[5];
  const pressed = new Set();
  assert.strictEqual(stillEmpty(button, snap, pressed), '');
  assert.match(stillEmpty(button, snap, pressed), /still empty: "Return"\. /);
  assert.strictEqual(stillEmpty({ role: 'button', label: 'Buchen' }, snap, pressed), '');
  assert.strictEqual(stillEmpty(button, { ...snap, elements: [snap.elements[0]] }, pressed), '');
});

test('text is not typed into a button or a tab: the model gets the fields of the page now', () => {
  const { notAField } = require('../webtask-suggest');
  const snap = { url: 'https://flights.example/', elements: [{ i: 14, role: 'combobox', label: 'Where from?' }, { i: 15, role: 'button', label: 'Explore destinations' },
    { i: 16, role: 'tab', label: 'Frankfurt am Main' }, { i: 17, role: 'textbox', label: 'Password', kind: 'password' }] };
  assert.match(notAField(snap.elements[1], snap), /Nothing was typed: \[15\] "Explore destinations" is a button.*now: \[14\] "Where from\?"\.$/);
  assert.match(notAField(snap.elements[2], snap), /is a tab/);
  assert.strictEqual(notAField(snap.elements[0], snap), '');
  assert.match(notAField(snap.elements[1], { elements: [] }), /no field on the page/);
});
