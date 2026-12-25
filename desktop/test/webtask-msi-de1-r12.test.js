// Web tasks: the twelfth MSI round (17 Dec 2026, real app and headless on dd90bedf). W10 an hour picker; W16 English
// prose around German names; W17 an airport field that holds a chip; W09 price and rating texts as confirm cards and
// scrolling without end; zh W14 the same question three times; ar W15 a declined link opened by its address, and a city
// the task never named. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { runTask } = require('../webtask-core');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');
const { clickNeedsYes } = require('../webtask-yes');
const { NOTES } = require('../webtask-texts');

const AT = Date.UTC(2026, 11, 16, 17, 5); // Wednesday 16 Dec 2026, 18:05 in Berlin
const ZONE = 'Europe/Berlin';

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
      return { url: at, title: p.title, text: p.text || '', scroll: p.scroll || 0, shortTexts: [], more: false, elements: p.elements.map((e) => ({ ...e })) };
    },
    async click(i, acts = {}) {
      const el = pages[at].elements.find((e) => e.i === i);
      const bad = acts.verify ? acts.verify({ ...el }) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      did.push(`click ${i}`);
      if (el.go) { if (pages[el.go].empties) pages[el.go].elements.forEach((e) => delete e.value); at = el.go; }
      return {};
    },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    // a field keeps what is typed; a time picker's field does not, but the page around it changes (W10)
    async type(i, text, enter) {
      did.push(`type ${i} ${text}${enter ? ' ENTER' : ''}`);
      const el = pages[at].elements.find((e) => e.i === i);
      if (el.throws) throw new Error('the field did not take the value');
      if (el.keeps === false) at = pages[at].after || at; else el.value = text;
      return {};
    },
    async select(i, option) { did.push(`select ${i} ${option}`); return { chosen: option }; },
    async scroll() { pages[at].scroll = (pages[at].scroll || 0) + 600; }, // the position moves, the page shows nothing new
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

const src = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n'); // a Windows checkout has CRLF

// ── 1. W10 ──
test('W10: an hour picker (role=spinbutton) is set with the arrow keys and read back; the snapshot shows its number', () => {
  const page = src('webtask-page.js');
  assert.match(page, /'\[role=spinbutton\]', '\[role=slider\]'/);
  assert.match(page, /function spinOf\(el\) \{\n    if \(!el \|\| el\.tagName === 'INPUT' \|\| !\['spinbutton', 'slider'\]\.includes\(el\.getAttribute\('role'\)\)\) return null;/);
  assert.match(page, /\.\.\.\(spinOf\(el\) \? \{ spin: spinOf\(el\) \} : \{\}\)/);
  const main = src('webtask.js');
  assert.match(main, /else if \(info\.spin\) await spinTo\(wc, i, info\.spin, text\);/);
  assert.match(main, /keyCode: key \}, \{ type: 'keyUp', keyCode: key \}\);\n  await sleep\(150\);\n  const now = await inPage\(wc, `window\.__starkllm\.spinNow/);
});

const B = 'https://www.bahn.example/verbindungen';
test('W10: a list takes no typing (its options are named at once); a field that holds the text is not typed again; a failed typing names the choice', async () => {
  const list = { [B]: { title: 'Verbindungen', text: 'Abfahrt', elements: [{ i: 29, role: 'select', label: 'Stunden', form: true, options: ['17', '18', '19'], value: '17' }] } };
  const t = await go(list, B, [['type_text', { element: 29, text: '18' }], ['finish', { answer: 'ok' }]], { task: 'Find a train from Berlin to Hamburg tomorrow at 18:00.' });
  assert.deepEqual(t.did, []);
  assert.match(after(t.llm, 1), /\[29\] is a drop-down list\. Use select_option with element 29 and one of its options: "17", "18", "19"/);
  const kept = { [B]: { title: 'Verbindungen', text: 'Abfahrt', elements: [{ i: 29, role: 'textbox', label: 'Stunden', form: true }] } };
  const u = await go(kept, B, [['type_text', { element: 29, text: '18' }], ['scroll', { direction: 'down' }], ['type_text', { element: 29, text: '18' }], ['finish', { answer: 'ok' }]],
    { task: 'Find a train from Berlin to Hamburg tomorrow at 18:00.' });
  assert.deepEqual(u.did, ['type 29 18']);
  assert.match(after(u.llm, 3), /"Stunden" already holds "18": it was not typed again/);
  const broken = { [B]: { title: 'Verbindungen', text: 'Abfahrt', elements: [{ i: 30, role: 'spinbutton', label: 'Minuten', form: true, throws: true }] } };
  const v = await go(broken, B, [['type_text', { element: 30, text: '00' }], ['finish', { answer: 'ok' }]], { task: 'Find a train tomorrow at 18:00.' });
  // the fake cannot type into it: the error note names the choice
  assert.ok(v.llm.seen.some((m) => said(m).includes(NOTES.noTyping)));
});

// ── 2. W16 ──
test('W16 (de): English prose around German names and opening hours is English', () => {
  const en = 'According to the website of B\u00e4ckerei M\u00fcller in K\u00f6ln (Hauptstra\u00dfe 5), the bakery is open until 18:00 on Saturdays; \u00d6ffnungszeiten: Mo\u2013Sa 7\u201318 Uhr, Sonntag geschlossen.';
  assert.equal(replies.inEnglish(en, 'German'), true);
  assert.equal(replies.inEnglish('Laut der Website der B\u00e4ckerei M\u00fcller in K\u00f6ln ist die B\u00e4ckerei samstags bis 18:00 ge\u00f6ffnet ("open until 18:00 on Saturdays").', 'German'), false);
  assert.equal(replies.inEnglish('Le restaurant est ouvert jusqu\u2019\u00e0 22:00 selon le site (Ristorante Esempio, Kantstra\u00dfe 3).', 'French'), false);
});

// ── 3. W17 ──
test('W17: an airport field suggests entries: after typing, the model is told to click the suggestion; an empty one loses its chip first', async () => {
  const S = 'https://www.flights.example/';
  const pages = { [S]: { title: 'Flights', text: '', elements: [{ i: 12, role: 'combobox', label: 'K\u00f6ln (CGN)' }] } };
  const t = await go(pages, S, [['type_text', { element: 12, text: 'Berlin' }], ['finish', { answer: 'ok' }]], { task: 'Find a flight from Berlin to Rome next week.' });
  assert.deepEqual(t.did, ['type 12 Berlin']);
  assert.match(after(t.llm, 1), /This field suggests entries as you type: click the fitting one in the list that opened/);
  assert.match(src('webtask.js'), /if \(info\.chip\) sendInput\(wc, \{ type: 'keyDown', keyCode: 'Backspace' \}/);
  assert.match(src('webtask-page.js'), /roleOf\(el\) === 'combobox' && el\.tagName === 'INPUT' && !el\.value \? \{ chip: true \}/);
});

// ── 4. W09 ──
test('W09: a price or a rating as the whole name needs no confirm card and is no field; a scroll that showed nothing new is not done again', async () => {
  for (const label of ['64,99 \u20ac 64 , 99\u20ac UVP: 89,99 \u20ac', '4,3 von 5 Sternen, Details zur Bewertung', '4.3 out of 5 stars']) {
    assert.equal(clickNeedsYes({ role: 'button', label, price: true, foreign: true }), '', label);
  }
  assert.notEqual(clickNeedsYes({ role: 'button', label: 'In den Warenkorb 64,99 \u20ac', submits: true, post: true, form: true }), '');
  const A = 'https://shop.example/p/1';
  const pages = { [A]: { title: 'Kopfh\u00f6rer', text: 'Kopfh\u00f6rer', elements: [{ i: 5, role: 'button', label: '64,99 \u20ac 64 , 99\u20ac UVP: 89,99 \u20ac' }] } };
  const t = await go(pages, A, [['click', { element: 5 }], ['type_text', { element: 5, text: 'x', press_enter: true }], ['scroll', { direction: 'down' }], ['scroll', { direction: 'down' }], ['finish', { answer: 'Der Preis ist 64,99 \u20ac.' }]],
    { task: 'Was kostet der Kopfh\u00f6rer bei shop.example?', language: 'German' });
  assert.deepEqual(t.asked.map((q) => q.type), [], 'no confirm card');
  assert.deepEqual(t.did, ['click 5']);
  assert.match(after(t.llm, 2), /is no field and no button: it only shows a price or a rating/);
  assert.match(after(t.llm, 4), /The last scroll showed nothing new, so it was NOT done again/);
  assert.equal(t.r.status, 'done');
});

// ── 5. zh W14 ──
test('zh W14: "no more information" is no answer to ask again; the same question in other words is not asked again', async () => {
  const P = 'https://praxis.example/termine';
  const pages = { [P]: { title: 'Termine', text: 'Di 22.12. 08:30 frei, 09:00 frei', elements: [{ i: 1, role: 'button', label: 'Di 22.12. 08:30' }, { i: 2, role: 'button', label: 'Di 22.12. 09:00' }] } };
  const q1 = '\u60a8\u5e0c\u671b\u9884\u7ea6\u54ea\u4e2a\u65f6\u6bb5\uff1a08:30 \u8fd8\u662f 09:00\uff1f';
  const q2 = '\u60a8\u8fd8\u6ca1\u6709\u544a\u8bc9\u6211\u60a8\u5e0c\u671b\u9884\u7ea6\u54ea\u4e2a\u65f6\u6bb5\uff1f08:30 \u8fd8\u662f 09:00\uff1f';
  const t = await go(pages, P, [['ask_user', { question: q1 }], ['ask_user', { question: q2 }], ['finish', { answer: '\u5df2\u9009\u62e9 08:30\u3002' }]],
    { task: '\u8bf7\u5e2e\u6211\u9884\u7ea6\u4e0b\u5468\u4e8c\u4e0a\u5348\u7684\u95e8\u8bca\u3002', language: 'Chinese', answer: () => ({ ok: true, text: '\u6211\u6ca1\u6709\u66f4\u591a\u4fe1\u606f\u4e86' }) });
  assert.equal(t.asked.length, 1);
  assert.match(after(t.llm, 1), /take the first option that fits the task/);
  assert.match(after(t.llm, 2), /The user has no more to say about this/);
  assert.equal(checks.sameQuestion(q1, q2), true);
  assert.equal(checks.doesNotKnow('egal'), true);
  assert.equal(checks.doesNotKnow('No preference.'), true);
});

// ── 6. ar W15 ──
test('ar W15: a link target the user declined is not opened by its address; a city the task never named is not searched', async () => {
  const C = 'https://casalot.de/ar';
  const R = 'https://casalot.de/ar/reservation';
  const pages = { [C]: { title: 'Casalot', text: 'Casalot', elements: [{ i: 1, role: 'link', label: 'Book a table', href: R, nav: true, go: R }] }, [R]: { title: 'R', text: '', elements: [] } };
  const t = await go(pages, C, [['click', { element: 1 }], ['open_url', { url: `${R}?lang=ar` }], ['finish', { answer: 'ok' }]],
    { task: 'Book a table at casalot.de.', answer: () => ({ ok: false }) });
  assert.equal(t.did.filter((x) => x.startsWith('open')).length, 0);
  assert.match(after(t.llm, 2), /The user did NOT allow going to https:\/\/casalot\.de\/ar\/reservation\?lang=ar/);
  assert.equal(replies.targetOf('https://www.casalot.de/ar/reservation/?x=1#y'), 'casalot.de/ar/reservation');
  const s = await go(pages, C, [['search_web', { query: 'casalot \u0645\u0637\u0639\u0645 \u0628\u0631\u0644\u064a\u0646' }], ['finish', { answer: 'ok' }]], { task: '\u0627\u062d\u062c\u0632 \u0637\u0627\u0648\u0644\u0629 \u0641\u064a casalot', language: 'Arabic' });
  assert.match(after(s.llm, 1), /was NOT searched: the user did not name this place/);
  assert.equal(checks.addedPlace('casalot Berlin', 'Book a table at casalot in Berlin.'), '');
  assert.equal(checks.addedPlace('casalot Restaurant', 'casalot'), '');
});
