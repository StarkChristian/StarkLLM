// Web tasks: the fifth MSI round (16 Dec 2026, real app on be6fd4cf). B1 the browser window full of task tabs (from the
// 21st task on every task failed, and the end text blamed the model); B2 "not sent" for a search; B3 an answer from a
// search result snippet; B4 the wanted date may already be on the page; B5 a made-up product address. Fake pages and a
// scripted model, as in webtask-msi-de1.test.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask, systemPrompt } = require('../webtask-core');
const { createTabs, taskTabChoice, MAX_TABS } = require('../browser-core');
const { endText, TOO_MANY_TABS, snippetText } = require('../webtask-texts');
const replies = require('../webtask-replies');

const AT = Date.UTC(2026, 11, 16, 17, 5);
const ZONE = 'Europe/Berlin';

function fakeSite(pages, start, { openFails = null } = {}) {
  let at = start;
  const did = [];
  return {
    did,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) {
      if (openFails) throw openFails();
      did.push(`open ${url}`);
      at = url;
    },
    async snapshot() {
      const p = pages[at] || { title: '', text: '', elements: [] };
      return { url: at, title: p.title, text: p.text || '', shortTexts: [], more: false, elements: p.elements.map((e) => ({ ...e })) };
    },
    async click(i) { did.push(`click ${i}`); const el = pages[at].elements.find((e) => e.i === i); if (el.go) at = el.go; return {}; },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    async type(i, text, enter) { did.push(`type ${i} ${text}${enter ? ' ENTER' : ''}`); return {}; },
    async select(i, option) { did.push(`select ${i} ${option}`); return { chosen: option }; },
    async scroll() {},
    async back() {},
    async read() { return (pages[at] || {}).text || ''; },
  };
}
function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const c = calls.shift();
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Fertig.' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
async function go(pages, start, calls, { task, language = 'German', openFails = null, answer = () => ({ ok: true }), ...more } = {}) {
  const browser = fakeSite(pages, start, { openFails });
  const llm = script(...calls);
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e), ask: async (q) => answer(q), ...more });
  return { r, did: browser.did, events, llm, answer: events.find((e) => e.type === 'answer'), error: events.find((e) => e.type === 'error') };
}

// ── B1 ──
test('B1 (1): a new task takes over a finished task tab; a full window never leaves the task without a tab', () => {
  const tabs = createTabs({ max: 4 });
  tabs.add('user');
  const t1 = tabs.add('task').id;
  const t2 = tabs.add('task').id;
  // the tab of the task before, else the oldest task tab
  assert.deepEqual(taskTabChoice(tabs.list, { last: t2, full: tabs.full() }), { reuse: t2 });
  assert.deepEqual(taskTabChoice(tabs.list, { last: null, full: tabs.full() }), { reuse: t1 });
  assert.deepEqual(taskTabChoice(tabs.list, { last: 99, full: tabs.full() }), { reuse: t1 }, 'a closed last tab: the oldest');
  // a task in a local tool needs a tab with that tool's storage: none fits -> a new tab, or room made when full
  const local = (id) => id === t2;
  assert.deepEqual(taskTabChoice(tabs.list, { last: t1, fits: local, full: false }), { reuse: t2 });
  assert.deepEqual(taskTabChoice(tabs.list, { last: t1, fits: () => false, full: false }), {});
  tabs.add('user');
  assert.equal(tabs.full(), true);
  assert.equal(tabs.add('task'), null, 'the window is full (as at MAX_TABS)');
  assert.deepEqual(taskTabChoice(tabs.list, { last: null, fits: () => false, full: tabs.full() }), { close: t1 }, 'the oldest task tab makes room');
  // twenty finished tasks in a window of MAX_TABS: the 21st (and every later one) still gets a tab
  const big = createTabs();
  let last = null;
  for (let k = 1; k <= 30; k++) {
    const c = taskTabChoice(big.list, { last, full: big.full() });
    if (c.close != null) big.remove(c.close);
    const id = c.reuse != null ? c.reuse : (big.add('task') || {}).id;
    assert.ok(id != null, `task ${k} has a tab`);
    last = id;
  }
  assert.ok(big.count <= MAX_TABS);
  // only user tabs and a full window: no task tab to take, the caller says so (TOO_MANY_TABS)
  const users = createTabs({ max: 2 });
  users.add('user'); users.add('user');
  assert.deepEqual(taskTabChoice(users.list, { full: users.full() }), {});
});

test('B1 (2): no tab for the task: a clear end text in the task language, not "the model chose the same step"', async () => {
  const t = await go({}, '', [['open_url', { url: 'http://shop.example/' }]], { task: 'Öffne shop.example und suche Kaffee.',
    openFails: () => Object.assign(new Error('too many tabs are open'), { code: 'STARKLLM_TABS' }) });
  assert.equal(t.r.status, 'error');
  assert.equal(t.r.error, endText('German', TOO_MANY_TABS));
  assert.match(t.r.error, /zu viele Tabs/);
  assert.equal(t.error.lang, 'de');
  assert.equal(t.error.stop, undefined);
  assert.equal(endText('English', TOO_MANY_TABS), TOO_MANY_TABS);
  for (const lang of ['Spanish', 'French', 'Italian', 'Turkish', 'Arabic', 'Persian', 'Chinese', 'Japanese']) assert.notEqual(endText(lang, TOO_MANY_TABS), TOO_MANY_TABS, lang);
});

test('B1 (3): a step that throws never counts as the model going in circles; the third failure says the real error', async () => {
  const calls = [['open_url', { url: 'https://shop.example/' }], ['open_url', { url: 'https://shop.example/' }], ['open_url', { url: 'https://shop.example/' }], ['open_url', { url: 'https://shop.example/' }]];
  const t = await go({}, '', calls, { task: 'Öffne shop.example und suche Kaffee.', openFails: () => new TypeError("Cannot read properties of null (reading 'loadURL')") });
  assert.equal(t.r.status, 'error');
  assert.equal(t.r.stop, undefined, 'not the loop stop');
  assert.doesNotMatch(t.r.error, /dreimal denselben Schritt gewählt|chose the same step/);
  assert.match(t.r.error, /^Derselbe Schritt ist dreimal fehlgeschlagen \(open https:\/\/shop\.example\/\): Cannot read properties of null/);
  assert.equal(t.llm.seen.length, 3, 'tried three times, no "you did the same step" refusals in between');
});

test('B1 (4): the loop end text is in the task language, also without a site and with a line break or brackets in the step', () => {
  const base = (what, site) => `The AI model chose the same step three times (${what}) and the page did not change, so the task was stopped after 0 steps${site ? ` on ${site}` : ''}.`;
  for (const [what, site] of [['open http://127.0.0.1:8605/', ''], ['open http://127.0.0.1:8605/', '127.0.0.1'], ['type [3] Nachricht = "Hallo\nWelt"', 'example.com'], ['click [4] Senden (jetzt)', '']]) {
    const de = endText('German', base(what, site));
    assert.match(de, /^StarkLLM hat diese Aufgabe gestoppt|KI-Modell/, `${what} / ${site}: ${de}`);
    assert.doesNotMatch(de, /^The AI model/);
  }
  assert.match(endText('German', 'The same step failed three times (open x): boom'), /^Derselbe Schritt ist dreimal fehlgeschlagen \(open x\): boom$/);
});

// ── B2 ──
const PRAXEN = 'https://praxen.example/berlin';
const praxen = { [PRAXEN]: { title: 'Zahnarztpraxen Berlin', text: 'Praxis Dr. Klein, Hauptstr. 5. Praxis Dr. Groß, Ringstr. 12. Termin online buchen.', elements: [
  { i: 1, role: 'searchbox', label: 'Suche', search: true },
  { i: 2, role: 'textbox', label: 'Ihr Name', form: true },
  { i: 3, role: 'button', label: 'Termin buchen', form: true, submits: true, post: true },
] } };

test('B2: a search for practices where one "can book" is no unsent form: no "not sent" line, the answer stays', async () => {
  const answerText = 'Gefunden: Praxis Dr. Klein (Hauptstr. 5) und Praxis Dr. Groß (Ringstr. 12).';
  const t = await go(praxen, PRAXEN, [['type_text', { element: 1, text: 'Zahnarzt', press_enter: true }], ['finish', { answer: answerText }]],
    { task: 'Finde Zahnarztpraxen in Berlin, bei denen man online einen Termin buchen kann.' });
  assert.equal(t.answer.text, answerText);
  assert.equal((t.r.facts || {}).saved, undefined);
  assert.equal(t.llm.seen.length, 2, 'no extra try with the "nothing was sent" note');
  assert.doesNotMatch(said(t.llm.seen[1]), /nothing was sent, booked or ordered/);
});

test('B2: a form that was filled in and not sent still gets "not sent"', async () => {
  const t = await go(praxen, PRAXEN, [['type_text', { element: 2, text: 'Max Muster' }], ['finish', { answer: 'Fertig.' }], ['finish', { answer: 'Fertig.' }]],
    { task: 'Buche einen Termin bei Dr. Klein für Max Muster.' });
  assert.match(said(t.llm.seen[2]), /nothing was sent, booked or ordered/);
  assert.equal(t.r.facts.saved, 'notsent');
});

// ── B3 ──
const DDG = 'https://duckduckgo.com/?q=Pizzeria%20Roma%20%C3%96ffnungszeiten&ia=web';
const ddg = { [DDG]: { title: 'DuckDuckGo', text: 'Pizzeria Roma – 11880.com: Sonntag 12:00 – 22:00 geöffnet.', elements: [{ i: 1, role: 'link', label: 'Pizzeria Roma – 11880.com', href: 'https://www.11880.com/roma', go: 'https://www.11880.com/roma' }] },
  'https://www.11880.com/roma': { title: 'Pizzeria Roma', text: 'Öffnungszeiten: Sonntag 12:00 – 22:00', elements: [] } };

test('B3: facts only from a search result snippet: one try "open the source page", then the answer is labelled', async () => {
  const claim = 'Sonntag von 12:00 bis 22:00. Quelle: 11880.com';
  const t = await go(ddg, '', [['search_web', { query: 'Pizzeria Roma Öffnungszeiten' }], ['finish', { answer: claim }], ['finish', { answer: claim }]],
    { task: 'Wann hat die Pizzeria Roma am Sonntag geöffnet?' });
  assert.match(said(t.llm.seen[2]), /You opened only the results of a search engine/);
  assert.equal(t.answer.text, `${snippetText('German')}\n\n${claim}`);
  assert.match(snippetText('German'), /Suchergebnisses/);
  assert.notEqual(snippetText('Persian'), snippetText('English'));
  assert.deepEqual(t.r.facts.unverified || [], [], 'the snippet showed the figures; the site is in the label, not listed');
});

test('B3: the source page opened after the note: no label', async () => {
  const claim = 'Sonntag von 12:00 bis 22:00 (11880.com).';
  const t = await go(ddg, '', [['search_web', { query: 'Pizzeria Roma Öffnungszeiten' }], ['finish', { answer: claim }], ['click', { element: 1 }], ['finish', { answer: claim }]],
    { task: 'Wann hat die Pizzeria Roma am Sonntag geöffnet?' });
  assert.equal(t.answer.text, claim);
  assert.equal(replies.snippetOnly('Kein Treffer.', new Set(['duckduckgo.com'])), false, 'no figures: nothing to label');
  assert.equal(replies.snippetOnly('12:00', new Set(['google.de', 'maps.google.de'])), false, 'Google Maps is a page of its own');
});

// ── B4 + B3 prompt ──
test('B4: the prompt says the wanted date may already be on the current page; B3: open the source page for hours and prices', () => {
  for (const p of [systemPrompt('English'), systemPrompt('English', { compact: [] })]) {
    assert.match(p, /Check the current page first: the wanted date may already be visible there/);
    assert.match(p, /open the source page before you answer: a search result snippet is not enough/);
  }
});

// ── B5 ──
test('B5: a product address no page showed is refused once ("use the site\'s search"); a second try is opened', async () => {
  const FAKE = 'https://www.amazon.de/dp/B07Q4Q4Q4Q';
  const t = await go({}, '', [['open_url', { url: FAKE }], ['open_url', { url: FAKE }]], { task: 'Finde eine günstige Kaffeemühle auf Amazon.' });
  assert.deepEqual(t.did, [`open ${FAKE}`], 'not opened the first time');
  assert.match(said(t.llm.seen[1]), /No page of this task showed this address[\s\S]*Open the start page of (www\.)?amazon\.de and use the site's search/);
  assert.equal(t.events.filter((e) => e.type === 'step' && e.action === 'refused').length, 0, 'not shown as the user\'s no');
});

test('B5: only a product number counts; the start page, a search, an address of the task and a link a page showed are opened at once', () => {
  const urls = new Set(['shop.example/p/123']);
  assert.equal(replies.madeUp('https://www.amazon.de/', urls, ''), false);
  assert.equal(replies.madeUp('https://www.amazon.de/s?k=kaffeem%C3%BChle', urls, ''), false);
  assert.equal(replies.madeUp('https://duckduckgo.com/?q=x', urls, ''), false);
  assert.equal(replies.madeUp('https://shop.example/p/123', urls, ''), false, 'seen');
  assert.equal(replies.madeUp('https://shop.example/p/123?ref=a', urls, ''), true, 'with a query of its own only the exact address counts (round 8)');
  assert.equal(replies.madeUp('https://www.amazon.de/dp/B0ABC12345', urls, 'öffne amazon.de/dp/B0ABC12345 bitte'), false, 'the user gave it');
  assert.equal(replies.madeUp('https://www.amazon.de/dp/B07Q4Q4Q4Q', urls, 'Finde eine Kaffeemühle'), true);
  assert.equal(replies.madeUp('https://www.ebay.de/itm/1234567890', urls, ''), true);
  // deeper addresses without a product number are left to the prompt rule, as before (a model knows Wikipedia articles)
  assert.equal(replies.madeUp('https://de.wikipedia.org/wiki/Berlin', urls, ''), false);
  assert.equal(replies.madeUp('https://www.bahn.de/buchung/fahrplan/suche', urls, ''), false);
});
