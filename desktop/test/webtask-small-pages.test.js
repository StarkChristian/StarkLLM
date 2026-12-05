// Web tasks with small local models, second part (webtask-small.js, docs/web-tasks.md "Small models"): the short view
// of a page with "read section N", the small vocabulary with its two compound actions, the plan, and how well a model
// suits web tasks. The model is a scripted stand-in: no real model runs.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { runTask, buildMessages, toolsFor } = require('../webtask-core');
const small = require('../webtask-small');
const { suitability, suitabilityOf, adviceFor, plannerOf } = require('../webtask-model');
const { PAGE_SCRIPT } = require('../webtask-page');

function fakeBrowser(pages, start = null) {
  let at = start;
  const typed = {};
  const clicks = [];
  const opened = [];
  const selected = [];
  const sectionsRead = [];
  return {
    typed, clicks, opened, selected, sectionsRead,
    hasPage: () => Boolean(at),
    address: () => at || '',
    async open(url) { opened.push(url); at = pages[url] ? url : '404'; },
    async snapshot() {
      const p = pages[at] || { title: 'Not found', elements: [], text: 'Not found' };
      return { url: at, title: p.title, elements: p.elements.map((e) => (typed[e.i] && e.role === 'textbox' ? { ...e, value: typed[e.i] } : e)), text: p.text || '', more: false, sections: p.sections || [], scroll: p.scroll || 0 };
    },
    async click(i) { clicks.push(i); const el = pages[at].elements.find((e) => e.i === i); if (el && el.go) at = el.go; return {}; },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label, search: el.search }; },
    async type(i, text, enter) { typed[i] = text; const el = pages[at].elements.find((e) => e.i === i); if (enter && el && el.go) at = el.go; return {}; },
    async select(i, o) { selected.push([i, o]); return o; },
    async scroll() {},
    async back() {},
    async leave() { at = null; },
    async read() { return pages[at].text || ''; },
    async readSection(n) { sectionsRead.push(n); const p = pages[at]; const sec = (p.sectionText || {})[n]; if (sec === undefined) return null; p.scroll = n * 100; return { title: p.sections.find((x) => x.n === n).title, text: sec }; },
  };
}

// The stand-in model. The call that plans (call.plan) gets the next of `plans`; a step gets the next of `steps`.
// A string is the text of the reply; an array is a tool call; a step object becomes a JSON action.
function standIn({ plans = [], steps = [] } = {}) {
  const seen = [];
  const planCalls = [];
  const llm = async (messages, tools, call) => {
    if (call && call.plan) {
      planCalls.push({ messages, tools, call });
      const p = plans.shift();
      return { content: p === undefined ? '' : typeof p === 'string' ? p : JSON.stringify({ steps: p }) };
    }
    seen.push({ messages, tools, call });
    const c = steps.shift();
    if (c === undefined) return { content: JSON.stringify({ action: 'finish', ref: 0, text: 'no more steps', reason: '' }) };
    if (typeof c === 'string') return { content: c };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  llm.planCalls = planCalls;
  return llm;
}
const act = (action, ref = 0, text = '', reason = 'because') => JSON.stringify({ action, ref, text, reason });
const SMALL_JSON = { json: true, small: true, plan: false };
const SMALL_TOOLS = { json: false, small: true, plan: false };
const user = (llm, k) => llm.seen[k].messages[1].content;
const system = (llm, k) => llm.seen[k].messages[0].content;

// ── 5. The short view of a page ──

const many = (n) => Array.from({ length: n }, (_, k) => ({ i: k + 1, role: k % 10 === 9 ? 'textbox' : k % 10 === 8 ? 'button' : 'link', label: `Item ${k + 1}`, ...(k >= 60 ? { below: true } : {}), sec: 1 + Math.floor(k / 30) }));

test('the short list: at most about 40 elements, fields and buttons before links, what is in view before what is below, in the order of the page', () => {
  assert.strictEqual(small.SHORT_ELEMENTS, 40);
  const all = many(100);
  const shown = small.shortList(all);
  assert.strictEqual(shown.length, 40);
  assert.deepStrictEqual(shown.map((e) => e.i), [...shown.map((e) => e.i)].sort((a, b) => a - b), 'page order');
  // every field and every button the window shows is there; the rest are links from the top; nothing from below
  for (const e of all.filter((x) => x.role !== 'link' && !x.below)) assert.ok(shown.includes(e), `${e.role} ${e.i}`);
  assert.ok(shown.every((e) => !e.below));
  // a page with few links: its fields and buttons from below come too, fields first
  const few = small.shortList(all.filter((e) => e.role !== 'link' || e.i < 20), { cap: 34 });
  assert.strictEqual(few.filter((e) => e.role === 'textbox').length, 10);
  assert.ok(few.some((e) => e.below && e.role === 'button'));
  // a page with few elements is shown whole
  assert.strictEqual(small.shortList(many(12)).length, 12);
  assert.deepStrictEqual(small.shortList(null), []);
  // the section that was just read comes first
  const focused = small.shortList(all, { focus: 4 });
  assert.ok(all.filter((e) => e.sec === 4).every((e) => focused.includes(e)));
});

test('a small model sees the sections first, then the capped elements and a short text; a larger model sees the page as before', () => {
  const snap = { url: 'https://town.example/', title: 'Town hall', elements: many(100), text: 'x'.repeat(5000), more: true, sections: [{ n: 1, title: 'Opening hours' }, { n: 2, title: 'Contact <b>us</b>' }, { n: 0, title: 'bad' }, { n: 3, title: '   ' }] };
  const vocabulary = small.compactActions(toolsFor({ browserOn: true }));
  const [sys, msg] = buildMessages({ task: 'When is the town hall open?', language: 'English', history: [], snap, nonce: 'abcd1234', compact: vocabulary, json: vocabulary });
  const page = msg.content.slice(msg.content.indexOf('Current page:'));
  assert.ok(page.indexOf('Sections:') > 0 && page.indexOf('Sections:') < page.indexOf('Elements:'), 'sections first');
  assert.match(page, /^§1 Opening hours$/m);
  assert.match(page, /^§2 Contact /m);
  assert.doesNotMatch(page, /§0|§3/);
  assert.strictEqual((page.match(/^\[\d+\] /gm) || []).length, 40);
  assert.match(page, /\(40 of 100 elements are shown\. To see the elements and the text of a section, read that section\.\)/);
  assert.doesNotMatch(page, /scroll/);
  // the sections, the elements and the text are inside the frame of untrusted text
  const frame = page.slice(page.indexOf('<untrusted_web_page_text_abcd1234>'), page.indexOf('</untrusted_web_page_text_abcd1234>'));
  assert.ok(frame.includes('§1 Opening hours') && frame.includes('[10] textbox') && frame.includes('Text:'));
  assert.ok(frame.length < 6000, `short (${frame.length})`);
  assert.match(sys.content, /a short view of the current page: its sections, numbered like §2, and its elements, numbered like \[12\]/);
  // a larger model: all elements, no sections, the old hints
  const [, big] = buildMessages({ task: 'x', language: 'English', history: [], snap, nonce: 'abcd1234' });
  assert.strictEqual((big.content.match(/^\[\d+\] /gm) || []).length, 100);
  assert.doesNotMatch(big.content, /Sections:|§1/);
  assert.match(big.content, /scroll down to see more/);
});

const TOWN = {
  'https://town.example/': {
    title: 'Town hall', text: 'Welcome to the town hall.',
    sections: [{ n: 1, title: 'Opening hours' }, { n: 2, title: 'Contact' }],
    sectionText: { 1: 'Opening hours Monday to Friday 8 to 12.', 2: '' },
    elements: [
      { i: 1, role: 'searchbox', label: 'Search the site', search: true, go: 'https://town.example/results' },
      { i: 2, role: 'select', label: 'Language', options: ['Deutsch', 'English'] },
      { i: 3, role: 'textbox', label: 'Your message' },
      { i: 4, role: 'button', label: 'Send message', go: 'https://town.example/sent' },
      { i: 5, role: 'textbox', label: 'E-mail address' },
      { i: 6, role: 'textbox', label: 'Password', kind: 'password' },
      { i: 7, role: 'link', label: 'Fees', nav: true, go: 'https://town.example/fees' },
    ],
  },
  'https://town.example/results': { title: 'Results', text: 'Passport: 60 EUR.', elements: [{ i: 1, role: 'link', label: 'Home', nav: true, go: 'https://town.example/' }] },
  'https://town.example/fees': { title: 'Fees', text: 'Passport: 60 EUR. ID card: 37 EUR.', elements: [] },
  'https://town.example/sent': { title: 'Sent', text: 'Thank you.', elements: [] },
  'https://duckduckgo.com/?q=town%20hall%20fees&ia=web': { title: 'Results', text: 'town.example', elements: [{ i: 1, role: 'link', label: 'Town hall', nav: true, go: 'https://town.example/' }] },
};

test('"read section N" reads one section, and the next look at the page shows it; without the section the whole page is read', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const llm = standIn({ steps: [act('read', 1), act('read', 2), act('read', 9), act('read', 0), act('finish', 0, '8 to 12')] });
  const r = await runTask({ task: 'When is the town hall open?', browser, llm, ask: async () => ({ ok: false }), model: SMALL_JSON });
  assert.strictEqual(r.answer, '8 to 12');
  assert.deepStrictEqual(browser.sectionsRead, [1, 2]);
  // the text of the section, inside a frame of untrusted text, named as that section
  assert.match(user(llm, 1), /The text of section §1:\n<(untrusted_web_page_text_[0-9a-f]{8})>\nOpening hours Monday to Friday 8 to 12\.\n<\/\1>/);
  // a section whose text is not found: the whole page instead
  assert.match(user(llm, 2), /The whole text of the page:\n<untrusted_[^>]+>\nWelcome to the town hall\./);
  // no such section: the model is told which there are
  assert.match(user(llm, 3), /Note: There is no section §9 on this page\. The sections are §1 to §2\./);
  assert.match(user(llm, 4), /The whole text of the page:/);
  assert.deepStrictEqual(r.steps, ['read: Opening hours', 'read: Town hall', 'read: Town hall']);
});

// the page script on a small document (the stand-in document of test/webtask-invented272.test.js)
const all = [];
class El {
  constructor(tag, attrs = {}, ...kids) {
    this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = kids.filter((k) => k instanceof El); this.parentElement = null;
    this.words = kids.filter((k) => typeof k === 'string').join(' ');
    for (const k of this.kids) k.parentElement = this;
    this.disabled = false; this.isContentEditable = false; this.value = attrs.value || ''; this.checked = false; this.scrolled = 0;
  }
  get innerText() { return [this.words, ...this.kids.map((k) => k.innerText)].join(' ').trim(); }
  get id() { return this.attrs.id || ''; }
  get type() { return this.attrs.type || (this.tagName === 'BUTTON' ? 'submit' : 'text'); }
  get maxLength() { return -1; }
  get href() { return this.attrs.href || ''; }
  get src() { return this.attrs.src || ''; }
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
      const m = one.trim().match(/^([a-z0-9]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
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
  scrollIntoView() { this.scrolled++; }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, ...kids);
function pageOf(html) {
  all.length = 0;
  all.push(html, ...html.tree());
  const window = { innerHeight: 800, innerWidth: 1000, scrollY: 0, getComputedStyle: () => ({ visibility: 'visible', display: 'block', opacity: '1', position: 'static' }) };
  const document = { documentElement: Object.assign(html, { scrollHeight: 500 }), body: html.kids[0], title: 'Town hall', querySelector: (s) => html.querySelector(s), querySelectorAll: (s) => html.querySelectorAll(s), getElementById: () => null };
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, document, { href: 'https://town.example/', hostname: 'town.example' }, { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  return window.__starkllm;
}

test('the page: its headings are its sections, each element knows its section, and a section is read up to the next heading', () => {
  const hours = h('h2', {}, 'Opening hours');
  const contact = h('h2', {}, 'Contact');
  const page = pageOf(h('html', {}, h('body', {},
    h('a', { href: 'https://town.example/start' }, 'Start'),
    h('h1', {}, 'Town hall'), h('p', {}, 'Welcome.'),
    hours, h('p', {}, 'Monday to Friday 8 to 12.'), h('a', { href: 'https://town.example/holidays' }, 'Holidays'),
    contact, h('p', {}, 'Phone 0123.'), h('button', {}, 'Call back'),
    h('div', { role: 'heading' }, 'Imprint'), h('h4', {}, 'not a section'))));
  const snap = page.snapshot();
  assert.deepStrictEqual(snap.sections, [{ n: 1, title: 'Town hall' }, { n: 2, title: 'Opening hours' }, { n: 3, title: 'Contact' }, { n: 4, title: 'Imprint' }]);
  const secOf = Object.fromEntries(snap.elements.map((e) => [e.label, e.sec]));
  assert.deepStrictEqual(secOf, { Start: undefined, Holidays: 2, 'Call back': 3 });
  assert.deepStrictEqual(page.section(2), { title: 'Opening hours', text: 'Opening hours Monday to Friday 8 to 12. Holidays' });
  assert.strictEqual(hours.scrolled, 1, 'the page goes to the section');
  assert.deepStrictEqual(page.section(3), { title: 'Contact', text: 'Contact Phone 0123. Call back' });
  assert.strictEqual(page.section(4).text, 'Imprint not a section');
  assert.strictEqual(page.section(9), null);
  assert.strictEqual(page.section(0), null);
  // a page without headings has no sections
  assert.deepStrictEqual(pageOf(h('html', {}, h('body', {}, h('p', {}, 'Only text.')))).snapshot().sections, []);
});

// ── 6. The small vocabulary and its compound actions ──

test('the small vocabulary: seven actions, two of them compound, as JSON actions or as tools of the same names', () => {
  const tools = toolsFor({ browserOn: true });
  const actions = small.compactActions(tools);
  assert.deepStrictEqual(actions, ['search', 'click', 'fill', 'fill_and_submit', 'read', 'ask', 'finish']);
  assert.deepStrictEqual(small.actionSchema(actions).properties.action.enum, actions);
  assert.deepStrictEqual(small.compactTools(tools).map((x) => x.function.name), ['search', 'click', 'fill', 'fill_and_submit', 'read', 'ask_user', 'finish']);
  assert.deepStrictEqual(small.compactTools(tools).find((x) => x.function.name === 'fill_and_submit').function.parameters.required, ['element', 'text']);
  // fully offline: no browser, so only asking and finishing
  assert.deepStrictEqual(small.compactActions(toolsFor({ browserOn: false })), ['ask', 'finish']);
  // the prompt: the vocabulary and exactly two examples, in both forms
  for (const json of [true, false]) {
    const prompt = small.compactPrompt(actions, { json, rules: ['Write in English.'] });
    assert.strictEqual((prompt.match(/^Example \d\./gm) || []).length, 2);
    for (const a of ['search', 'click', 'fill', 'fill_and_submit', 'read']) assert.match(prompt, new RegExp(`^- ${a}: `, 'm'));
    assert.match(prompt, /Never make up data about the user/);
    assert.match(prompt, /Never type passwords/);
    assert.match(prompt, /^- Write in English\.$/m);
    assert.match(prompt, json ? /"action": "fill_and_submit", "ref": 7, "text": "kettle X200"/ : /You call fill_and_submit with element 7 and text "kettle X200"\./);
    assert.strictEqual(/You cannot call tools/.test(prompt), json);
    assert.doesNotMatch(prompt, /open_url|search_web|type_text|select_option|scroll|go_back/);
  }
});

test('each action of the small vocabulary becomes the step of the loop', () => {
  const snap = TOWN['https://town.example/'];
  const actions = Object.keys(small.COMPACT);
  const call = (text) => { const c = small.parseAction({ content: text }, actions, { compact: true, snap }); return [c.name, c.args]; };
  assert.deepStrictEqual(call(act('search', 0, 'town hall fees')), ['search_web', { query: 'town hall fees' }]);
  assert.deepStrictEqual(call(act('search', 0, 'https://town.example/fees')), ['open_url', { url: 'https://town.example/fees' }]);
  assert.deepStrictEqual(call(act('search', 0, ' town.example ')), ['open_url', { url: 'town.example' }]);
  assert.deepStrictEqual(call(act('click', 7)), ['click', { element: 7 }]);
  assert.deepStrictEqual(call(act('click', 7, 'ignored on a link')), ['click', { element: 7 }]);
  assert.deepStrictEqual(call(act('click', 2, 'English')), ['select_option', { element: 2, option: 'English' }]);
  assert.deepStrictEqual(call(act('fill', 3, 'hello')), ['type_text', { element: 3, text: 'hello' }]);
  assert.deepStrictEqual(call(act('fill_and_submit', 1, 'passport')), ['type_text', { element: 1, text: 'passport', press_enter: true }]);
  assert.deepStrictEqual(call(act('read', 2)), ['read_section', { section: 2 }]);
  assert.deepStrictEqual(call(act('read', 0)), ['read_page', {}]);
  assert.deepStrictEqual(call(act('ask', 0, 'Which office?')), ['ask_user', { question: 'Which office?' }]);
  assert.deepStrictEqual(call(act('finish', 0, 'done')), ['finish', { answer: 'done' }]);
  // an action of the long vocabulary is none here
  assert.strictEqual(small.parseAction({ content: act('scroll', 0, 'down') }, actions, { compact: true, snap }), null);
  // the same as tool calls
  const tool = (name, args) => { const c = small.fromCompactCall({ name, args }, snap); return [c.name, c.args]; };
  assert.deepStrictEqual(tool('search', { query: 'https://town.example/' }), ['open_url', { url: 'https://town.example/' }]);
  assert.deepStrictEqual(tool('click', { element: 2, option: 'English' }), ['select_option', { element: 2, option: 'English' }]);
  assert.deepStrictEqual(tool('fill_and_submit', { element: '1', text: 'passport' }), ['type_text', { element: 1, text: 'passport', press_enter: true }]);
  assert.deepStrictEqual(tool('read', { section: 1 }), ['read_section', { section: 1 }]);
  assert.deepStrictEqual(tool('finish', { answer: 'ok' }), ['finish', { answer: 'ok' }]);
  assert.strictEqual(small.fromCompactCall(null, snap), null);
});

test('search and fill_and_submit do in one step what takes two: a search on the web, a search on the site', async () => {
  const browser = fakeBrowser(TOWN);
  const llm = standIn({ steps: [act('search', 0, 'town hall fees'), act('click', 1), act('fill_and_submit', 1, 'passport'), act('finish', 0, '60 EUR')] });
  const asked = [];
  const r = await runTask({ task: 'What does a passport cost at the town hall?', browser, llm, ask: async (q) => { asked.push(q); return { ok: false }; }, model: SMALL_JSON });
  assert.strictEqual(r.answer, '60 EUR');
  assert.deepStrictEqual(asked, [], 'a search asks nothing');
  assert.deepStrictEqual(browser.opened, ['https://duckduckgo.com/?q=town%20hall%20fees&ia=web']);
  assert.deepStrictEqual(browser.typed, { 1: 'passport' });
  assert.deepStrictEqual(r.steps, ['search: town hall fees', 'click: [1] Town hall', 'type: [1] Search the site = "passport" + Enter']);
  // the model was asked with the small vocabulary and no tools
  assert.strictEqual(llm.seen[0].tools, null);
  assert.deepStrictEqual(llm.seen[0].call.format.properties.action.enum, ['search', 'click', 'fill', 'fill_and_submit', 'read', 'ask', 'finish']);
  assert.match(user(llm, 0), /No page is open yet\. Start with search\./);
});

test('fill_and_submit outside a search field goes through the yes-card; a no sends and types nothing', async () => {
  for (const model of [SMALL_JSON, SMALL_TOOLS]) {
    const step = model.json ? act('fill_and_submit', 3, 'Please call me back') : ['fill_and_submit', { element: 3, text: 'Please call me back' }];
    const done = model.json ? act('finish', 0, 'ok') : ['finish', { answer: 'ok' }];
    const no = fakeBrowser(TOWN, 'https://town.example/');
    const asked = [];
    await runTask({ task: 'Write "Please call me back" to the town hall', browser: no, llm: standIn({ steps: [step, done] }), ask: async (q) => { asked.push(q); return { ok: false }; }, model });
    assert.strictEqual(asked.length, 1);
    assert.strictEqual(asked[0].type, 'confirm');
    assert.strictEqual(asked[0].extra.how, 'enter');
    assert.strictEqual(asked[0].extra.value, 'Please call me back', 'the card shows what would be sent');
    assert.deepStrictEqual(no.typed, {});
    const yes = fakeBrowser(TOWN, 'https://town.example/');
    await runTask({ task: 'Write "Please call me back" to the town hall', browser: yes, llm: standIn({ steps: [step, done] }), ask: async () => ({ ok: true }), model });
    assert.deepStrictEqual(yes.typed, { 3: 'Please call me back' });
  }
});

test('the small vocabulary keeps every other rule: a button that sends asks, a password and invented data go to the user', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const asked = [];
  await runTask({
    task: 'Ask the town hall for an appointment', browser,
    llm: standIn({ steps: [act('click', 4), act('fill', 6, 'hunter2'), act('fill', 5, 'alex.muster@example.com'), act('fill_and_submit', 5, 'alex.muster@example.com'), act('finish', 0, 'ok')] }),
    ask: async (q) => { asked.push(q.type); return { ok: false }; }, model: SMALL_JSON,
  });
  assert.deepStrictEqual(asked, ['confirm', 'handoff', 'handoff', 'handoff']);
  assert.deepStrictEqual(browser.clicks, []);
  assert.deepStrictEqual(browser.typed, {});
});

test('a small model with tools gets the small vocabulary as tools; a drop-down list is chosen with click and the option', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const llm = standIn({ steps: [['click', { element: 2, option: 'English' }], ['search', { query: 'https://town.example/fees' }], ['read', { section: 0 }], ['finish', { answer: '37 EUR' }]] });
  const r = await runTask({ task: 'What does an ID card cost? Open https://town.example/fees', browser, llm, ask: async () => ({ ok: true }), model: SMALL_TOOLS });
  assert.strictEqual(r.answer, '37 EUR');
  assert.deepStrictEqual(browser.selected, [[2, 'English']]);
  assert.deepStrictEqual(browser.opened, ['https://town.example/fees']);
  assert.deepStrictEqual(llm.seen[0].tools.map((x) => x.function.name), ['search', 'click', 'fill', 'fill_and_submit', 'read', 'ask_user', 'finish']);
  assert.strictEqual(llm.seen[0].call.format, undefined);
  assert.match(system(llm, 0), /Call exactly one tool per turn\. The tools:/);
  assert.match(system(llm, 0), /^- ask_user: /m);
  // a note of the loop names the small vocabulary
  const typed = fakeBrowser(TOWN, 'https://town.example/');
  const second = standIn({ steps: [['click', { element: 3 }], ['finish', { answer: 'ok' }]] });
  await runTask({ task: 'x', browser: typed, llm: second, ask: async () => ({ ok: false }), model: SMALL_TOOLS });
  assert.match(user(second, 1), /Note: \[3\] is a text field\. Use fill to write into it\./);
});

test('a larger model keeps the long vocabulary and the whole page', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const llm = standIn({ steps: [['finish', { answer: 'ok' }]] });
  await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), model: { json: false, small: false } });
  assert.strictEqual(llm.planCalls.length, 0);
  assert.ok(llm.seen[0].tools.some((x) => x.function.name === 'open_url') && !llm.seen[0].tools.some((x) => x.function.name === 'fill_and_submit'));
  assert.doesNotMatch(user(llm, 0), /Sections:|of the plan/);
});

// ── 7. The plan ──

test('the planner\'s reply: 3 to 6 steps from a JSON object, a list or numbered lines; anything else is no plan', () => {
  assert.deepStrictEqual(small.PLAN_SCHEMA.properties.steps, { type: 'array', items: { type: 'string' }, minItems: 3, maxItems: 6 });
  const plan = (content) => small.parsePlan({ content });
  assert.deepStrictEqual(plan('{"steps": ["Open town.example", " Read   the fees ", "Answer the user"]}'), ['Open town.example', 'Read the fees', 'Answer the user']);
  assert.deepStrictEqual(plan('<think>hm</think>Here is the plan: {"steps": ["a", "b", "c"]} Good luck.'), ['a', 'b', 'c']);
  assert.deepStrictEqual(plan('["a", "b", "c", "d"]'), ['a', 'b', 'c', 'd']);
  assert.deepStrictEqual(plan('1. Search for the zoo\n2) Open the site\n- Read the prices\n* Answer'), ['Search for the zoo', 'Open the site', 'Read the prices', 'Answer']);
  assert.strictEqual(plan('{"steps": ["a", "b", "c", "d", "e", "f", "g", "h"]}').length, 6, 'cut to six');
  assert.strictEqual(plan('{"steps": ["a", "b"]}'), null, 'fewer than three');
  assert.strictEqual(plan('{"steps": ["a", 7, "", null, "b"]}'), null);
  assert.strictEqual(plan('I would search the web and then answer.'), null);
  assert.strictEqual(plan(''), null);
  assert.strictEqual(small.parsePlan(null), null);
  assert.strictEqual(plan(JSON.stringify({ steps: ['x'.repeat(500), 'b', 'c'] }))[0].length, 200);
});

test('the call that plans sees the task and where the browser is, never the text of a page', () => {
  const [sys, msg] = small.planMessages({ task: 'What does a passport cost at the town hall?', language: 'German', page: { host: 'town.example' } });
  assert.match(sys.content, /\{"steps": \["\.\.\.", "\.\.\."\]\} with 3 to 6 short steps/);
  assert.match(sys.content, /Never invent data about the user/);
  assert.match(sys.content, /Do not plan to buy, book, pay, send, post or sign up unless the task says so/);
  assert.match(msg.content, /^Task of the user: What does a passport cost at the town hall\?$/m);
  assert.match(msg.content, /The browser shows a page of town\.example\./);
  assert.match(small.planMessages({ task: 'x' })[1].content, /No page is open yet\./);
  const again = small.planMessages({ task: 'x', failed: { k: 2, step: 'Open "casino.example"', reason: 'the site casino.example is not allowed' } })[1].content;
  assert.match(again, /An earlier plan did not work: its step 2 \("Open casino\.example ?"\) failed, because the site casino\.example is not allowed\. Make a different plan/);
});

const PLAN = ['Open the fees page of town.example', 'Read the fees', 'Answer the user with the fee'];

test('one call up front makes the plan; the model that acts sees one step at a time, and the next after a step that changed the page', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const llm = standIn({ plans: [PLAN], steps: [act('click', 7), act('read', 0), act('finish', 0, '60 EUR')] });
  const events = [];
  const r = await runTask({ task: 'What does a passport cost?', browser, llm, ask: async () => ({ ok: false }), model: { json: true, small: true }, emit: (e) => events.push(e) });
  assert.strictEqual(r.answer, '60 EUR');
  // one plan call, before the first step, held to the schema of a plan, without tools and without a page
  assert.strictEqual(llm.planCalls.length, 1);
  assert.deepStrictEqual(llm.planCalls[0].call.format, small.PLAN_SCHEMA);
  assert.strictEqual(llm.planCalls[0].tools, null);
  assert.doesNotMatch(llm.planCalls[0].messages[1].content, /Welcome to the town hall|untrusted/);
  assert.deepStrictEqual(events.filter((e) => e.type === 'plan').map((e) => e.steps), [PLAN]);
  // each turn: the task, and only the step that is to be done now
  assert.match(user(llm, 0), /^Task of the user: What does a passport cost\?\nStep 1 of 3 of the plan, do this now: Open the fees page of town\.example\nDo this step only\. When the whole task is already done, finish\.$/m);
  assert.doesNotMatch(user(llm, 0), /Read the fees|Answer the user with the fee/);
  assert.match(user(llm, 1), /Step 2 of 3 of the plan, do this now: Read the fees/);
  assert.doesNotMatch(user(llm, 1), /Open the fees page|Answer the user with the fee/);
  assert.match(user(llm, 2), /Step 3 of 3 of the plan, do this now: Answer the user with the fee/);
});

test('a step without effect stays the step to do; a plan that fails is made again once, and only once', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const NEW = ['Use the search of the site for: passport', 'Read the result', 'Answer the user'];
  const llm = standIn({
    plans: [PLAN, NEW, ['never', 'asked', 'for']],
    // fill changes nothing the plan counts... it changes the field: step 2; then the same read twice: the second is a repeat
    steps: [act('read', 0), act('read', 0), act('fill_and_submit', 1, 'passport'), act('read', 0), act('read', 0), act('finish', 0, '60 EUR')],
  });
  const r = await runTask({ task: 'What does a passport cost?', browser, llm, ask: async () => ({ ok: false }), model: { json: true, small: true } });
  assert.strictEqual(r.answer, '60 EUR');
  assert.strictEqual(llm.planCalls.length, 2, 'the first plan and one new plan');
  assert.match(llm.planCalls[1].messages[1].content, /An earlier plan did not work: its step 2 \("Read the fees"\) failed, because it did not change the page\./);
  assert.match(user(llm, 0), /Step 1 of 3 of the plan, do this now: Open the fees page/);
  assert.match(user(llm, 1), /Step 2 of 3 of the plan, do this now: Read the fees/);
  // after the repeat: the new plan from its first step, with the result of the repeat
  assert.match(user(llm, 2), /Step 1 of 3 of the plan, do this now: Use the search of the site for: passport/);
  assert.match(user(llm, 2), /not done again: this did not change the page; choose a different action/);
  assert.match(user(llm, 3), /Step 2 of 3 of the plan, do this now: Read the result/);
  // the second failure makes no third plan
  assert.match(user(llm, 5), /Step 3 of 3 of the plan, do this now: Answer the user/);
});

test('a blocked site fails the plan too; no plan, a broken plan or a planner that fails lets the task run without one', async () => {
  const blocked = fakeBrowser(TOWN);
  const llm = standIn({ plans: [['Open casino.example', 'Read the page', 'Answer the user'], PLAN], steps: [act('search', 0, 'https://casino.example/'), act('search', 0, 'https://town.example/fees'), act('finish', 0, 'ok')] });
  await runTask({ task: 'x', browser: blocked, llm, ask: async () => ({ ok: false }), model: { json: true, small: true }, siteRule: (host) => (host === 'casino.example' ? 'block' : '') });
  assert.strictEqual(llm.planCalls.length, 2);
  assert.match(llm.planCalls[1].messages[1].content, /failed, because the site casino\.example is not allowed/);
  assert.match(user(llm, 1), /Step 1 of 3 of the plan, do this now: Open the fees page of town\.example/);
  for (const plans of [[], ['I will just try.'], [['only', 'two']]]) {
    const none = standIn({ plans, steps: [act('finish', 0, 'ok')] });
    const r = await runTask({ task: 'x', browser: fakeBrowser(TOWN, 'https://town.example/'), llm: none, ask: async () => ({ ok: false }), model: { json: true, small: true } });
    assert.strictEqual(r.answer, 'ok');
    assert.doesNotMatch(user(none, 0), /of the plan/);
  }
  const failing = async (messages, tools, call) => { if (call && call.plan) throw new Error('Ollama 500'); return { content: act('finish', 0, 'ok') }; };
  assert.strictEqual((await runTask({ task: 'x', browser: fakeBrowser(TOWN, 'https://town.example/'), llm: failing, ask: async () => ({ ok: false }), model: { json: true, small: true } })).answer, 'ok');
});

test('a larger model can plan while the small one acts; the plan can be switched off', async () => {
  const browser = fakeBrowser(TOWN, 'https://town.example/');
  const big = standIn({ plans: [PLAN] });
  const llm = standIn({ plans: [['the', 'small', 'model']], steps: [act('finish', 0, 'ok')] });
  await runTask({ task: 'x', browser, llm, planner: big, ask: async () => ({ ok: false }), model: { json: true, small: true } });
  assert.strictEqual(big.planCalls.length, 1);
  assert.strictEqual(llm.planCalls.length, 0);
  assert.strictEqual(big.seen.length, 0, 'the planner never chooses a step');
  // the planner gets the sampling of a larger model, the one that acts that of a small one
  assert.strictEqual(big.planCalls[0].call.options.temperature, 0.1);
  assert.strictEqual(llm.seen[0].call.options.temperature, 0.3);
  assert.match(user(llm, 0), /Step 1 of 3 of the plan, do this now: Open the fees page/);
  const off = standIn({ plans: [PLAN], steps: [act('finish', 0, 'ok')] });
  await runTask({ task: 'x', browser: fakeBrowser(TOWN, 'https://town.example/'), llm: off, ask: async () => ({ ok: false }), model: SMALL_JSON });
  assert.strictEqual(off.planCalls.length, 0);
  assert.deepStrictEqual(['same', 'bigger', 'off', 'nonsense', undefined].map((planner) => plannerOf({ planner })), ['same', 'bigger', 'off', 'same', 'same']);
});

test('the user can stop while the plan is made', async () => {
  const signal = { stopped: false };
  const llm = async (messages, tools, call) => { if (call && call.plan) signal.stopped = true; return { content: '' }; };
  const r = await runTask({ task: 'x', browser: fakeBrowser(TOWN, 'https://town.example/'), llm, ask: async () => ({ ok: false }), model: { json: true, small: true }, signal });
  assert.strictEqual(r.status, 'stopped');
});

// ── 8. How well a model suits web tasks ──

const caps = (list, size) => ({ capabilities: list, details: { parameter_size: size } });
function ollama({ show = {}, tags = [] } = {}) {
  const calls = [];
  const post = async (url, options = {}) => {
    calls.push(`${options.method || 'GET'} ${url}`);
    if (url.endsWith('/api/tags')) return { ok: true, json: async () => ({ models: tags }) };
    const name = JSON.parse(options.body).model;
    return show[name] ? { ok: true, json: async () => show[name] } : { ok: false, json: async () => ({}) };
  };
  post.calls = calls;
  return post;
}

test('good, limited or not suitable, from the capabilities and the size', () => {
  assert.strictEqual(suitability(caps(['completion', 'tools', 'thinking'], '14.8B'), 'qwen3:14b'), 'good');
  assert.strictEqual(suitability(caps(['completion', 'tools'], '32.8B'), 'qwen3:32b'), 'good');
  assert.strictEqual(suitability(caps(['completion', 'tools'], '8.2B'), 'qwen3:8b'), 'limited');
  assert.strictEqual(suitability(caps(['completion', 'tools'], '9.1B'), 'qwen3.5:9b'), 'limited');
  assert.strictEqual(suitability(caps(['completion'], '8.0B'), 'dolphin3:8b'), 'limited', 'no tools: JSON actions');
  assert.strictEqual(suitability(caps(['completion', 'vision'], '27.4B'), 'gemma3:27b'), 'limited');
  assert.strictEqual(suitability(caps(['completion', 'tools'], '3.2B'), 'llama3.2:3b'), 'limited');
  assert.strictEqual(suitability(caps(['completion', 'tools'], '1.7B'), 'qwen3:1.7b'), 'unsuitable');
  assert.strictEqual(suitability(caps(['completion'], '999.89M'), 'gemma3:1b'), 'unsuitable');
  assert.strictEqual(suitability(caps(['embedding'], '137M'), 'nomic-embed-text'), 'unsuitable', 'no chat model');
  // nothing known, or not a model of this PC: no badge
  assert.strictEqual(suitability({}, 'my-model'), '');
  assert.strictEqual(suitability(null, 'qwen3:14b'), '');
  assert.strictEqual(suitability({ details: { parameter_size: '14.8B' } }, 'qwen3:14b'), '', 'an Ollama that names no capabilities');
  assert.strictEqual(suitability({ ...caps(['completion', 'tools'], '120B'), remote_host: 'https://ollama.com' }, 'big'), '');
  assert.strictEqual(suitability(caps(['completion', 'tools'], '120B'), 'big:120b-cloud'), '');
});

test('the badges of the installed models and the stronger model on this PC: Ollama is only asked, nothing is downloaded', async () => {
  const show = { 'qwen3:14b': caps(['completion', 'tools'], '14.8B'), 'qwen3:8b': caps(['completion', 'tools'], '8.2B'), 'dolphin3:8b': caps(['completion'], '8.0B'), 'nomic-embed-text': caps(['embedding'], '137M') };
  const tags = Object.keys(show).map((name) => ({ name, details: show[name].details }));
  const post = ollama({ show, tags });
  assert.deepStrictEqual(await suitabilityOf({ models: ['qwen3:14b', 'qwen3:8b', 'dolphin3:8b', 'nomic-embed-text', 'gone', '', 'qwen3:8b'], post, baseUrl: 'http://o' }),
    { 'qwen3:14b': 'good', 'qwen3:8b': 'limited', 'dolphin3:8b': 'limited', 'nomic-embed-text': 'unsuitable', gone: '' });
  assert.deepStrictEqual(await suitabilityOf({ models: null, post, baseUrl: 'http://o' }), {});
  assert.deepStrictEqual(await adviceFor({ model: 'qwen3:8b', post, baseUrl: 'http://o' }), { fit: 'limited', stronger: 'qwen3:14b' });
  assert.deepStrictEqual(await adviceFor({ model: 'dolphin3:8b', post, baseUrl: 'http://o' }), { fit: 'limited', stronger: 'qwen3:14b' });
  assert.deepStrictEqual(await adviceFor({ model: 'qwen3:14b', post, baseUrl: 'http://o' }), { fit: 'good', stronger: '' });
  assert.deepStrictEqual(await adviceFor({ model: 'gone', post, baseUrl: 'http://o' }), { fit: '', stronger: '' });
  // no stronger model on this PC: none is named
  const alone = ollama({ show: { 'qwen3:8b': show['qwen3:8b'] }, tags: [tags[1]] });
  assert.deepStrictEqual(await adviceFor({ model: 'qwen3:8b', post: alone, baseUrl: 'http://o' }), { fit: 'limited', stronger: '' });
  assert.deepStrictEqual(await adviceFor({ model: 'x', post: async () => { throw new Error('refused'); }, baseUrl: 'http://o' }), { fit: '', stronger: '' });
  assert.deepStrictEqual([...new Set([...post.calls, ...alone.calls])].sort(), ['GET http://o/api/tags', 'POST http://o/api/show']);
});

test('the app: the page can ask for the badges and the advice; a larger model plans only when the setting says so', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const main = read('webtask.js');
  assert.match(main, /ipcMain\.handle\('webtask:model-fits', allowed\(/);
  assert.match(main, /ipcMain\.handle\('webtask:model-advice', allowed\(/);
  const check = main.slice(main.indexOf('async function modelCheck'), main.indexOf('// ── Scheduled web tasks'));
  assert.match(check, /plan: plannerOf\(settings\) !== 'off', planner: ''/);
  assert.match(check, /fit\.small && plannerOf\(settings\) === 'bigger' && !folder\) profile\.planner = \(await suitableInstalled\(/);
  assert.match(main, /planner: profile && profile\.planner \? ollamaChat\(profile\.planner, current\) : null,/);
  assert.match(main, /async readSection\(n, opts = \{\}\)/);
  assert.doesNotMatch(read('webtask-model.js') + read('webtask-small.js'), /api\/pull|api\/create|ollama pull/);
  const preload = read('preload.js');
  assert.match(preload, /modelFits: \(models\) => ipcRenderer\.invoke\('webtask:model-fits'/);
  assert.match(preload, /modelAdvice: \(model\) => ipcRenderer\.invoke\('webtask:model-advice'/);
});
