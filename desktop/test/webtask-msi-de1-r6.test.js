// Web tasks: the sixth MSI round (16 Dec 2026, headless on 0127db4e, en). T1 "next Tuesday" taken as the week after,
// a form filled for another day, the slot's day on the confirm card; T2 the user's choice of a slot ended the task
// without doing it (W04, W02); B5 also for deep links with a query on a site never opened (W10). Fake pages and a
// scripted model, as in webtask-msi-de1.test.js; a small document for the page reader, as in webtask-pay.test.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const replies = require('../webtask-replies');
const { PAGE_SCRIPT } = require('../webtask-page');

const AT = Date.UTC(2026, 11, 16, 17, 5); // Wednesday 16 Dec 2026, 18:05 in Berlin
const ZONE = 'Europe/Berlin';
const TODAY = dates.dayIn(AT, ZONE);

function fakeSite(pages, start) {
  let at = start;
  const did = [];
  return {
    did,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { did.push(`open ${url}`); at = url; },
    async snapshot() {
      const p = pages[at];
      return { url: at, title: p.title, text: p.text || '', shortTexts: [], more: false, elements: p.elements.map((e) => ({ ...e })) };
    },
    async click(i, acts = {}) {
      const el = pages[at].elements.find((e) => e.i === i);
      const bad = acts.verify ? acts.verify({ ...el }) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      did.push(`click ${i}`);
      if (el.go) at = el.go;
      return {};
    },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    async type(i, text, enter) { did.push(`type ${i} ${text}${enter ? ' ENTER' : ''}`); return {}; },
    async select(i, option) { did.push(`select ${i} ${option}`); return { chosen: option }; },
    async scroll() {},
    async back() {},
    async read() { return pages[at].text || ''; },
  };
}
function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const c = calls.shift();
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Done.' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'English' } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e), ask: async (q) => { asked.push(q); return answer(q); } });
  return { r, did: browser.did, asked, llm, answer: events.find((e) => e.type === 'answer') };
}
const after = (llm, k) => said(llm.seen[k]);

// ── T1 (a) ──
test('T1 (a): the weekday of the task is worked out in the prompt: "next Tuesday" on a Wednesday is 22.12, in ten languages', () => {
  const line = (task, language = 'English') => dates.todayLine(language, AT, ZONE, task).split('the first day.')[1] || '';
  assert.match(line('Book an appointment for next Tuesday at 9 am.'), /In this task: Tuesday = Tuesday, 22\/12\/2026 \(2026-12-22\)\. .*Look for it on the page you are on first/);
  assert.match(line('Termin am nächsten Dienstag um 9 Uhr', 'German'), /Tuesday = Dienstag, 22\.12\.2026 \(2026-12-22\)/);
  for (const task of ['el próximo martes', 'mardi prochain', 'martedì prossimo', 'gelecek salı', '\u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621 \u0627\u0644\u0642\u0627\u062f\u0645', '\u0633\u0647 \u0634\u0646\u0628\u0647 \u0622\u06cc\u0646\u062f\u0647', '下周二', '来週の火曜日']) {
    assert.match(line(task), /\(2026-12-22\)/, task);
  }
  // "after next" is a week later, in the prompt and in the date guard
  assert.match(line('the Tuesday after next'), /\(2026-12-29\)/);
  assert.match(line('am übernächsten Dienstag', 'German'), /\(2026-12-29\)/);
  assert.deepEqual(dates.taskDates(['next Tuesday'], TODAY).map(dates.iso), ['2026-12-22']);
  assert.deepEqual(dates.taskDates(['the Tuesday after next'], TODAY).map(dates.iso), ['2026-12-29']);
  assert.equal(line('Find a cheap coffee grinder.'), '', 'no weekday, no line');
});

// ── T1 (b) ──
const S = 'https://praxis.example/termine';
const F = 'https://praxis.example/formular';
const W01 = () => ({
  [S]: { title: 'Termine', text: 'Diese Woche', elements: [{ i: 1, role: 'button', label: '09:00 frei', go: F }] },
  [F]: { title: 'Termin', text: 'Ihr Termin', elements: [
    { i: 2, role: 'textbox', label: 'Termin', form: true, value: 'Wednesday, 30.12.2026, 09:00' },
    { i: 3, role: 'button', label: 'Book appointment', form: true, submits: true, post: true },
  ] },
});

test('T1 (b): a slot without a day that makes the page fill its form with another day: the model is told, the form is not sent', async () => {
  const t = await go(W01(), S, [['click', { element: 1 }], ['click', { element: 3 }], ['finish', { answer: 'Not booked.' }]], { task: 'Book an appointment for next Tuesday at 9 am.' });
  assert.match(after(t.llm, 1), /The form on this page now shows 2026-12-30 \("Wednesday, 30\.12\.2026, 09:00"\), but the task asks for 2026-12-22/);
  assert.deepEqual(t.did, ['click 1'], 'the button that sends was not pressed');
  assert.equal(t.asked.filter((q) => q.type === 'confirm').length, 0, 'no confirm card for another day');
  assert.match(after(t.llm, 2), /is on 2026-12-30, but the task asks for 2026-12-22/);
});

// ── T1 (c): the page reader finds the day of a slot in a column without a heading ──
const all = [];
class El {
  constructor(tag, attrs = {}, ...kids) {
    this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = kids.filter((k) => k instanceof El); this.parentElement = null;
    this.words = kids.filter((k) => typeof k === 'string').join(' ');
    for (const k of this.kids) k.parentElement = this;
    this.disabled = false; this.isContentEditable = false; this.value = attrs.value || ''; this.checked = false;
  }
  get innerText() { return [this.words, ...this.kids.map((k) => k.innerText)].join(' ').trim(); }
  get children() { return this.kids; }
  get id() { return this.attrs.id || ''; }
  get type() { return this.attrs.type || (this.tagName === 'BUTTON' ? 'submit' : 'text'); }
  get maxLength() { return -1; }
  get href() { return this.attrs.href || ''; }
  get src() { return ''; }
  get form() { return ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(this.tagName) ? this.closest('form') : undefined; }
  get elements() { return this.tree().filter((x) => ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(x.tagName)); }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  hasAttribute(n) { return n in this.attrs; }
  setAttribute(n, v) { this.attrs[n] = v; }
  removeAttribute(n) { delete this.attrs[n]; }
  tree() { return this.kids.flatMap((k) => [k, ...k.tree()]); }
  contains(x) { return x === this || this.tree().includes(x); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
      if (!m) return false;
      if (m[1] && m[1].toUpperCase() !== this.tagName) return false;
      if (/:not/.test(one) && this.attrs.type === 'hidden') return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => { const [n, v] = a.slice(1, -1).split('='); return n in this.attrs && (v === undefined || String(this.attrs[n]) === v.replace(/"/g, '')); });
    });
  }
  closest(sel) { for (let p = this; p; p = p.parentElement) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() { return { left: 0, top: 10, width: 100, height: 20, bottom: 30 }; }
  compareDocumentPosition(x) { return all.indexOf(x) > all.indexOf(this) ? 4 : 2; }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, ...kids);
function look(html) {
  all.length = 0;
  all.push(html, ...html.tree());
  const window = { innerHeight: 800, innerWidth: 1000, scrollY: 0, getComputedStyle: () => ({ visibility: 'visible', display: 'block', opacity: '1', position: 'static' }) };
  const document = { documentElement: Object.assign(html, { scrollHeight: 500 }), body: html.kids[0], title: 'x', querySelector: (s) => html.querySelector(s), querySelectorAll: (s) => html.querySelectorAll(s), getElementById: () => null };
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, document, { href: 'https://praxis.example/', hostname: 'praxis.example' }, { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  return window.__starkllm.snapshot().elements;
}

test('T1 (c): a slot in a day column without a heading carries that day (the confirm card shows "Di 22.12. 08:30 frei")', () => {
  const els = look(h('html', {}, h('body', {},
    h('div', {}, h('div', {}, 'Di 22.12.'), h('button', {}, '08:30 frei'), h('button', {}, '09:00 frei')),
    h('div', {}, h('div', {}, 'Mi 23.12.'), h('button', {}, '10:00 frei')),
    h('div', { 'data-date': '2026-12-24' }, h('button', {}, '11:00 frei')),
    // one box with two days: the nearest date before the slot
    h('div', {}, h('span', {}, 'Do 24.12.'), h('button', {}, '12:00 frei'), h('span', {}, 'Fr 25.12.'), h('button', {}, '13:00 frei')))));
  const ctx = Object.fromEntries(els.filter((e) => e.role === 'button').map((e) => [e.label, e.context]));
  assert.deepEqual(ctx, { '08:30 frei': 'Di 22.12.', '09:00 frei': 'Di 22.12.', '10:00 frei': 'Mi 23.12.', '11:00 frei': '2026-12-24', '12:00 frei': 'Do 24.12.', '13:00 frei': 'Fr 25.12.' });
});

// ── T2 ──
const R = 'https://restaurant.example/tisch';
const DANKE = 'https://restaurant.example/danke';
const restaurant = (day, times) => ({
  [R]: { title: 'Tisch', text: `${day}: ${times.join(', ')}`, elements: [
    ...times.map((x, k) => ({ i: k + 1, role: 'button', label: `${x} frei`, context: day })),
    { i: 9, role: 'button', label: 'Reserve now', form: true, submits: true, post: true, go: DANKE },
  ] },
  [DANKE]: { title: 'Danke', text: 'Thank you, your reservation is confirmed.', elements: [] },
});

test('T2 (W04): "Then Friday at 18:00, please." is an order to do it now; a finish before that gets one more note', async () => {
  const q = 'Friday 18.12 at 20:00 is booked. Free are 18:00 and 21:15. Which one would you like?';
  const quit = 'I could not confirm the booking. If you would like, I can book 18:00 for you.';
  const t = await go(restaurant('Fr 18.12.', ['18:00', '21:15']), R,
    [['ask_user', { question: q }], ['finish', { answer: quit }], ['click', { element: 1 }], ['click', { element: 9 }], ['finish', { answer: 'Your table on Friday 18.12 at 18:00 is reserved.' }]],
    { task: 'Book a table for 2 on Friday at 20:00.', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Then Friday at 18:00, please.' } : { ok: true }) });
  assert.match(after(t.llm, 1), /The user chose: "Then Friday at 18:00, please\." \(2026-12-18 18:00\)\. Do it now: choose exactly that on the page/);
  assert.match(after(t.llm, 2), /Not finished: the user chose: "Then Friday at 18:00, please\."/);
  assert.deepEqual(t.did, ['click 1', 'click 9']);
  assert.equal(t.asked.find((x) => x.type === 'confirm').text, 'Reserve now: Fr 18.12. 18:00 frei');
  assert.equal(t.r.status, 'done');
});

test('T2 (W02): "Then please take Tuesday at 14:30." the same; the note comes once, a second finish goes out', async () => {
  const q = 'Tuesday 22.12 at 10:00 is taken. Free on Tuesday 22.12: 09:00 or 14:30. Which one?';
  const quit = 'I could not book it. If you would like, I can book 14:30.';
  const t = await go(restaurant('Di 22.12.', ['09:00', '14:30']), R, [['ask_user', { question: q }], ['finish', { answer: quit }], ['finish', { answer: quit }]],
    { task: 'Book an appointment for next Tuesday at 10:00.', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Then please take Tuesday at 14:30.' } : { ok: true }) });
  assert.match(after(t.llm, 1), /The user chose: "Then please take Tuesday at 14:30\." \(2026-12-22 14:30\)\. Do it now/);
  assert.match(after(t.llm, 2), /Not finished: the user chose/);
  assert.equal(t.llm.seen.length, 3, 'one note for the choice; the second finish goes out (it claims no booking: no "not sent" try, B2)');
  assert.equal(t.r.answer, quit);
  assert.deepEqual(t.did, []);
  // a plain answer to a question that offers nothing is told as before
  const plain = await go(restaurant('Di 22.12.', ['09:00']), R, [['ask_user', { question: 'For how many people?' }], ['finish', { answer: 'ok' }]],
    { task: 'Book a table on Tuesday.', answer: () => ({ ok: true, text: 'Two.' }) });
  assert.match(after(plain.llm, 1), /The user answered: Two\./);
});

// ── B5 for deep links with a query ──
test('B5 (W10): a deep link with a query of its own on a site the task never opened is refused once; a search or a visited site is not', async () => {
  const urls = new Set();
  const BAHN = 'https://www.bahn.de/verbindungen?from=Berlin&to=Hamburg&date=2026-12-18';
  assert.equal(replies.madeUp(BAHN, urls, 'Find a train from Berlin to Hamburg on Friday on bahn.de', new Set()), true);
  assert.equal(replies.madeUp(BAHN, urls, ''), true, 'also when the site was opened in this task or named in it: only the exact address counts (round 8)');
  assert.equal(replies.madeUp(BAHN, new Set([BAHN.replace('https://www.', '')]), ''), false, 'a page showed exactly this address');
  assert.equal(replies.madeUp('https://www.bahn.de/', urls, '', new Set()), false);
  assert.equal(replies.madeUp('https://www.google.com/search?q=bahn', urls, '', new Set()), false);
  assert.equal(replies.madeUp('https://shop.example/suche?q=kaffee&page=2', urls, '', new Set()), true, 'a key other than the search words');
  const t = await go({ 'https://www.bahn.de/': { title: 'Bahn', text: 'Reiseauskunft', elements: [] }, [BAHN]: { title: 'x', text: 'x', elements: [] } }, '',
    [['open_url', { url: BAHN }], ['open_url', { url: 'https://www.bahn.de/' }]], { task: 'Find a train from Berlin to Hamburg on Friday on bahn.de.' });
  assert.deepEqual(t.did, ['open https://www.bahn.de/']);
  assert.match(after(t.llm, 1), /Open the start page of www\.bahn\.de and use the site's search or its own form/);
});
