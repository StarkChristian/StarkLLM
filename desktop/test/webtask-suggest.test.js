// Web tasks: the real-app test of beta.3 on the MSI (18 Dec 2026), W17, a flight search. en/de/zh: "Berlin" with Enter into
// "Von wo?" chose no suggestion, the page went to its explore view with the old value, and the model repeated it until
// the loop stop; ar: "the cheapest is 459" while the page's tab "cheapest" said 442. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const { PAGE_SCRIPT } = require('../webtask-page');
const { notKept, sameValue, cheaperShown } = require('../webtask-suggest');

// ── the page script on a small stand-in document ──
const all = [];
class El {
  constructor(tag, attrs = {}, ...kids) {
    this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = kids; this.value = attrs.value || ''; this.isConnected = true; this.maxLength = -1;
    for (const k of kids) k.parentElement = this;
  }
  get id() { return this.attrs.id || ''; }
  get type() { return this.attrs.type || 'text'; }
  get innerText() { return ''; }
  get children() { return this.kids; }
  get form() { return this.closest('form'); }
  get elements() { return this.tree().filter((x) => ['INPUT', 'TEXTAREA', 'BUTTON'].includes(x.tagName)); }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  hasAttribute(n) { return n in this.attrs; }
  tree() { return this.kids.flatMap((k) => [k, ...k.tree()]); }
  contains(x) { return x === this || this.tree().includes(x); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
      if (!m || (m[1] && m[1].toUpperCase() !== this.tagName)) return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => { const [n, v] = a.slice(1, -1).split('='); return n in this.attrs && (v === undefined || String(this.attrs[n]) === v.replace(/"/g, '')); });
    });
  }
  closest(sel) { for (let p = this; p; p = p.parentElement) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() { return this.attrs.gone ? { left: 0, top: 0, width: 0, height: 0, bottom: 0 } : { left: 0, top: 10, width: 100, height: 20, bottom: 30 }; }
  compareDocumentPosition(x) { return all.indexOf(x) > all.indexOf(this) ? 4 : 2; }
  scrollIntoView() {}
  focus() {}
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, ...kids);
function look(...body) {
  const html = h('html', { lang: 'en' }, h('body', {}, ...body));
  all.length = 0;
  all.push(html, ...html.tree());
  const window = { innerHeight: 800, innerWidth: 1000, scrollY: 0, getComputedStyle: () => ({ visibility: 'visible', display: 'block', opacity: '1', position: 'static' }) };
  const document = { documentElement: Object.assign(html, { scrollHeight: 500 }), body: html.kids[0], title: 'x', querySelector: (s) => html.querySelector(s), querySelectorAll: (s) => html.querySelectorAll(s), getElementById: (id) => html.tree().find((x) => x.id === id) || null };
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, document, { href: 'https://x.example/', hostname: 'x.example' }, { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  const page = window.__starkllm;
  return page.snapshot().elements.map((e) => [e.label, Boolean(e.picks), Boolean(page.focusField(e.i).picks)]);
}
const combo = (label, more) => h('input', { 'aria-label': label, role: 'combobox', 'aria-autocomplete': 'list', ...more });
const picked = (els) => els.filter((e) => e[1] && e[2]).map((e) => e[0]);

test('which field wants a suggestion chosen: several place fields, or one beside a date field, with or without a form', () => {
  assert.deepEqual(picked(look(combo('Von wo?'), combo('Wohin?'), h('input', { 'aria-label': 'Abflug' }))), ['Von wo?', 'Wohin?']);
  assert.deepEqual(picked(look(h('div', { role: 'search' }, combo('Von wo?'), combo('Wohin?')))), ['Von wo?', 'Wohin?']);
  assert.deepEqual(picked(look(h('form', {}, combo('City'), h('input', { type: 'date', 'aria-label': 'Check-in' })))), ['City']);
  // other signals than the role
  const old = (label, more) => h('input', { 'aria-label': label, ...more });
  assert.deepEqual(picked(look(h('ul', { id: 'l', role: 'listbox' }), old('From', { 'aria-controls': 'l' }), old('To', { 'aria-haspopup': 'listbox' }), old('Name'))), ['From', 'To']);
});

test('a search box keeps its Enter, also with role combobox: by type, role or name, or as the only one of its kind', () => {
  const q = (more) => combo('Search', more);
  assert.deepEqual(picked(look(h('form', { role: 'search' }, h('textarea', { 'aria-label': 'Search', role: 'combobox', 'aria-autocomplete': 'both', name: 'q' })))), []);
  for (const more of [{ name: 'q' }, { type: 'search' }, { name: 'field-keywords' }]) assert.deepEqual(picked(look(q(more), combo('From'), combo('To'))), ['From', 'To'], JSON.stringify(more));
  // a shop: the search in its own form or in none, a newsletter field, the same search once more for phones (hidden or not)
  assert.deepEqual(picked(look(h('form', {}, q()), h('form', {}, h('input', { type: 'email', 'aria-label': 'Newsletter' })))), []);
  assert.deepEqual(picked(look(q(), q({ gone: '1' }), combo('Menu', { gone: '1' }), h('input', { type: 'email', 'aria-label': 'Newsletter' }))), []);
  // "what" (name q) and "where": the one place field beside a search box sends the search as before
  assert.deepEqual(picked(look(h('form', {}, q({ name: 'q' }), combo('Where', { name: 'l' })))), []);
});

// ── the task loop ──
const F = 'https://flights.example/';
function site(elements, { text = '', typed = (el, t) => { el.value = t; }, focus = () => ({}) } = {}) {
  const did = [];
  let at = F;
  return {
    did, hasPage: () => true, address: () => at,
    snapshot: async () => ({ url: at, title: 'x', text, shortTexts: [], elements: elements.map((e) => ({ ...e })) }),
    open: async (url) => { at = url; },
    focusInfo: async (i) => { const el = elements.find((e) => e.i === i); return { role: el.role, label: el.label, search: Boolean(el.search), ...focus(el) }; },
    async type(i, t, enter) { did.push(`type ${i} ${t}${enter ? ' ENTER' : ''}`); typed(elements.find((e) => e.i === i), t, enter, (url) => { at = url; }); return {}; },
    async click(i) { did.push(`click ${i}`); return {}; },
  };
}
async function go(browser, calls, { task = 'Find a flight from Berlin to Rome.', language = 'English' } = {}) {
  const seen = [];
  const asked = [];
  const llm = async (messages) => {
    seen.push(messages.map((m) => String(m.content || '')).join('\n'));
    const c = calls.shift() || ['finish', { answer: 'Done.' }];
    return { tool_calls: [{ function: { name: c[0], arguments: { ...c[1] } } }] };
  };
  const r = await runTask({ task, language, browser, llm, ask: async (q) => { asked.push(q); return { ok: false }; } });
  return { r, seen, asked, did: browser.did };
}
const enter = (element, text) => ['type_text', { element, text, press_enter: true }];

test('W17: Enter is not pressed in a field that wants a suggestion; the model is told so and to click the suggestion', async () => {
  for (const el of [{ picks: true }, { picks: true, search: true }, {}]) { // seen in the snapshot, in a search area, or only once the field has the keyboard
    const t = await go(site([{ i: 1, role: 'combobox', label: 'Von wo?', value: 'Maastricht', ...el }], { focus: () => ({ picks: true }) }), [enter(1, 'Berlin')]);
    assert.deepEqual([t.did, t.asked.length], [['type 1 Berlin'], 0]);
    assert.match(t.seen[1], /Enter was NOT pressed in "Von wo\?".*click the fitting one in the list that opened/);
    assert.doesNotMatch(t.seen[1], /now shows/);
  }
  // typed again: the field holds it, the suggestion is still to be clicked
  const again = await go(site([{ i: 1, role: 'combobox', label: 'Von wo?', picks: true }]), [enter(1, 'Berlin'), ['type_text', { element: 1, text: 'Berlin' }]]);
  assert.deepEqual(again.did, ['type 1 Berlin']);
  assert.match(again.seen[2], /already holds "Berlin": it was not typed again\. This field suggests entries/);
});

test('a true search box with role combobox is sent with Enter, without a question and without the note', async () => {
  const t = await go(site([{ i: 1, role: 'combobox', label: 'Search', search: true }]), [enter(1, 'flights to Rome')]);
  assert.deepEqual([t.did, t.asked.length], [['type 1 flights to Rome ENTER'], 0]);
  assert.doesNotMatch(t.seen[1], /NOT pressed|suggests entries/);
});

test('W17: a value that did not stay is named, also after the page went to another address of the site', async () => {
  const back = site([{ i: 1, role: 'combobox', label: 'Von wo?', value: 'Maastricht' }], { typed: (el, t, e, to) => to(`${F}travel/explore`) });
  const t = await go(back, [enter(1, 'Berlin')]);
  assert.deepEqual(t.did, ['type 1 Berlin ENTER']);
  assert.match(t.seen[1], /"Von wo\?" now shows "Maastricht", not "Berlin"/);
  assert.doesNotMatch(t.seen[2] || '', /now shows/);
});

test('a value the page writes its own way, an emptied field, another site or a hidden value is no lost value', () => {
  for (const [a, b] of [['Berlin', 'Berlin BER'], ['18:00', '18'], ['2026-12-20', 'So., 20. Dez.'], ['1000', '1.000 \u20ac'], ['05', '5'], ['x', '']]) assert.equal(sameValue(a, b), true, `${a} / ${b}`);
  assert.equal(sameValue('Berlin', 'Maastricht'), false);
  const typed = { label: 'From', text: 'Berlin', host: 'flights.example' };
  const snap = (e, url = F) => ({ url, elements: [{ i: 1, role: 'combobox', label: 'From', ...e }] });
  assert.notEqual(notKept(typed, snap({ value: 'Rome' })), '');
  for (const s of [snap({}), snap({ filled: true }), snap({ value: 'Rome' }, 'https://other.example/'), snap({ value: 'Rome', label: 'To' })]) assert.equal(notKept(typed, s), '');
  assert.equal(notKept(null, snap({ value: 'Rome' })), '');
});

const AR = '\u0623\u0631\u062e\u0635 \u0631\u062d\u0644\u0629 \u0628\u0633\u0639\u0631 459 \u064a\u0648\u0631\u0648.'; // "the cheapest flight at 459 euro"
test('W17 (ar): an answer that names a cheapest price above the page\'s own "cheapest" tab goes back once, not twice', async () => {
  const tab = { i: 3, role: 'tab', label: '\u0627\u0644\u0623\u0631\u062e\u0635 \u0645\u0646 442 \u20ac' };
  const t = await go(site([tab], { text: '459 \u20ac 442 \u20ac' }), [['scroll', {}], ['finish', { answer: AR }], ['finish', { answer: AR }]], { language: 'Arabic' });
  assert.equal(t.seen.filter((s) => /your answer names a cheapest price, but this page shows a lower one/.test(s)).length, 1);
  assert.equal(t.r.status, 'done');
});

test('the cheapest check raises no false alarm', () => {
  const page = (label, role = 'tab') => ({ elements: [{ i: 1, role, label }] });
  const says = 'The cheapest flight costs 459 \u20ac.';
  assert.match(cheaperShown(says, page('Cheapest from \u20ac442')), /442/);
  assert.match(cheaperShown('Am g\u00fcnstigsten: 1.459,50 \u20ac', page('G\u00fcnstigste ab 1.442 \u20ac')), /1442/);
  for (const [answer, p] of [
    ['The flight costs 459 \u20ac.', page('Cheapest from \u20ac442')], // claims no cheapest
    ['The cheapest is 442 \u20ac, the fastest 459 \u20ac.', page('Cheapest from \u20ac442')],
    [says, page('Cheapest from $442')], // another currency
    [says, page('Cheapest flights from \u20ac19', 'link')], // an advertisement
    [says, page('Best \u20ac442')],
    [says, page('Cheapest \u20ac442 \u20ac461')], // two prices
    ['The cheapest is 1234 \u20ac.', page('Cheapest from 1 234 \u20ac')], // a space inside the number
    [says, null],
  ]) assert.equal(cheaperShown(answer, p), '', `${answer} ${JSON.stringify(p)}`);
});
