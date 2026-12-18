// Web tasks: the thirteenth MSI round (18 Dec 2026, Friday), zh and de, on local mock sites. Fake pages and a scripted model.
//  1. de/zh W17: Google's cookie page (consent.google.com) looped: the model chose "Alle ablehnen" about 14 times and no
//     click was logged. The element read again at the press had no consent (the page is no dialog), so the decline button
//     of Google's POST form became a send that needs a yes, and its POST to consent.google.com/save was held as well;
//  2. zh W02: "下周二上午" (next Tuesday, morning): "Nächste Woche" at once (the guard needed an exact time), and the
//     user's "Tuesday 14:30" was lost after "I have no more information"; the answer said the user gave no time.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');

const AT = Date.UTC(2026, 11, 18, 9, 0); // Friday 18 Dec 2026, 10:00 in Berlin
const ZONE = 'Europe/Berlin';
const TODAY = dates.dayIn(AT, ZONE);

// a page as the browser reads it again at the press: the page script's own facts (no consent on a page that is no
// banner); a POST form that leaves the page asks the hold (acts.effect) like the network layer does
function fakeSite(pages, start, { press } = {}) {
  let at = start;
  const did = [];
  return {
    did,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { at = url; },
    async snapshot() {
      const p = pages[at];
      return { url: at, title: p.title, text: p.text || '', shortTexts: [], more: false, elements: p.elements.map((e) => ({ ...e })) };
    },
    async click(i, acts = {}) {
      const el = pages[at].elements.find((e) => e.i === i);
      if (press) { const r = press(el); if (r) return r; }
      const bad = acts.verify ? acts.verify({ ...el }) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      if (acts.effect && el.post && el.go) {
        const ok = await acts.effect({ host: new URL(at).hostname, method: 'POST', path: '/save', navigation: true });
        if (!ok) return { refused: true };
      }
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
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'ok' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'Chinese', press, ...more } = {}) {
  const browser = fakeSite(pages, start, { press });
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e),
    ask: async (q) => { asked.push(q); return answer(q); }, ...more });
  return { r, did: browser.did, asked, events, llm, steps: events.filter((e) => e.type === 'step').map((e) => e.action) };
}

// ── 1. de/zh/en W17: a cookie page of its own ──
// Google's page: a whole page, no dialog, nothing fixed; its buttons send a POST form (consent.google.com/save)
const consentPage = (url, title, decline, accept, target) => ({
  [url]: { title, text: 'Wir verwenden Cookies und Daten / We use cookies and data', elements: [
    { i: 4, role: 'button', label: 'Weitere Optionen / More options', form: true, submits: true, post: true },
    { i: 5, role: 'button', label: decline, form: true, submits: true, post: true, go: target },
    { i: 6, role: 'button', label: accept, form: true, submits: true, post: true, go: target }] },
  [target]: { title: 'Ziel', text: 'Flüge nach Rom / Flights to Rome', elements: [{ i: 1, role: 'link', label: 'Rom', nav: true }] },
});

for (const [language, host, decline, accept, task] of [
  ['German', 'consent.google.com', 'Alle ablehnen', 'Alle akzeptieren', 'Suche Flüge nach Rom'],
  ['English', 'consent.youtube.com', 'Reject all', 'Accept all', 'Search flights to Rome'],
  ['Chinese', 'consent.yahoo.com', '全部拒绝', '全部接受', '搜索去罗马的航班'],
]) {
  test(`W17 (${language}, ${host}): every button of a consent.* page is the banner's: the decline is pressed, nobody is asked, the task goes on`, async () => {
    const G = `https://${host}/ml?continue=https://www.example.com/`;
    const T = 'https://www.example.com/';
    for (const chosen of [5, 6]) {
      const t = await go(consentPage(G, 'Bevor Sie weitergehen', decline, accept, T), G, [['click', { element: chosen }], ['finish', { answer: 'Rom' }]], { task, language, cookies: 'necessary' });
      assert.deepEqual(t.did, ['click 5'], `the stored "necessary", whatever the model chose (${chosen})`);
      assert.deepEqual(t.asked, [], 'no confirm card, no effect card, no hand-off');
      assert.ok(t.steps.includes('click'), 'the click is logged');
      assert.equal(t.r.status, 'done');
      assert.match(said(t.llm.seen[1]), /Flüge nach Rom/, 'the model sees the target page next');
    }
  });
}

test('W17: a decline on a consent.* page that stays keeps the two-press end text', async () => {
  const G = 'https://consent.google.com/ml';
  const pages = consentPage(G, 'Bevor Sie zu Google weitergehen', 'Alle ablehnen', 'Alle akzeptieren', 'https://www.google.com/');
  for (const e of pages[G].elements) delete e.go;
  const five = ['click', { element: 5 }];
  const t = await go(pages, G, [five, five, five, five], { task: 'Suche Flüge nach Rom', language: 'German', cookies: 'necessary' });
  assert.deepEqual(t.did, ['click 5', 'click 5']);
  assert.deepEqual(t.asked, []);
  assert.equal(t.r.error, 'Die Cookie-Seite von consent.google.com hat die Aufgabe nach „Alle ablehnen“ nicht weitergehen lassen.');
});

test('W17: a click the model chose that comes back without a press is never dropped silently: the model is told', async () => {
  const S = 'https://shop.example/';
  const pages = { [S]: { title: 'Shop', text: 'Angebote', elements: [{ i: 1, role: 'link', label: 'Angebote', nav: true }] } };
  const t = await go(pages, S, [['click', { element: 1 }]], { task: 'Zeig mir die Angebote', language: 'German', press: () => ({ stopped: 'taken' }) });
  assert.deepEqual(t.did, []);
  assert.match(said(t.llm.seen[1]), /"Angebote" was NOT clicked: what is at that place on the page changed/);
});

// ── 2. zh W02: next Tuesday in the morning ──
const W1 = 'https://praxis.test/termine';
const W2 = 'https://praxis.test/termine?woche=2';
const OK = 'https://praxis.test/gebucht';
const praxis = () => ({
  [W1]: { title: 'Termine', text: 'Mo 21.12. | Di 22.12. 08:30 frei, 14:30 frei | Mi 23.12.', elements: [
    { i: 1, role: 'link', label: 'Nächste Woche', nav: true, go: W2 },
    { i: 2, role: 'button', label: '08:30', context: 'Di 22.12.' },
    { i: 3, role: 'button', label: '14:30', context: 'Di 22.12.' },
    { i: 5, role: 'button', label: 'Termin buchen', form: true, submits: true, post: true, go: OK }] },
  [W2]: { title: 'Termine', text: 'Mo 28.12. | Di 29.12. 08:30 frei', elements: [
    { i: 1, role: 'link', label: 'Vorherige Woche', nav: true, go: W1 },
    { i: 4, role: 'button', label: '08:30', context: 'Di 29.12.' },
    { i: 5, role: 'button', label: 'Termin buchen', form: true, submits: true, post: true, go: OK }] },
  [OK]: { title: 'Gebucht', text: 'Vielen Dank! Ihr Termin B-53765 am 22.12. um 14:30 ist best\u00e4tigt.', elements: [] },
});
const MORNING = '请帮我预约下周二上午的门诊，姓名 Max Muster。';

test('W02 (zh): "下周二上午" names the day but no exact time: "Nächste Woche" is refused once while the page shows a slot on 22.12.', async () => {
  const t = await go(praxis(), W1, [['click', { element: 1 }]], { task: MORNING });
  assert.deepEqual(t.did, []);
  assert.match(said(t.llm.seen[1]), /"Nächste Woche" was NOT clicked: this page shows 2026-12-22 with free times/);
  // a page without a slot on that day (full): the step on is free, as before (MSI de1 F3)
  const full = praxis();
  full[W1].elements = full[W1].elements.filter((e) => e.context !== 'Di 22.12.');
  full[W1].text = 'Mo 21.12. | Di 22.12. ausgebucht | Mi 23.12.';
  const on = await go(full, W1, [['click', { element: 1 }]], { task: MORNING });
  assert.deepEqual(on.did, ['click 1']);
});

test('W02 (zh): replay: "Tuesday 14:30" after "22.12. or 29.12.?" is wanted from then on, "I have no more information" keeps it, 22.12. 14:30 is booked', async () => {
  const answers = ['Tuesday 14:30', 'I have no more information'];
  const t = await go(praxis(), W1, [
    ['click', { element: 1 }], // refused once
    ['click', { element: 1 }], // the model insists: to the week of the 29th
    ['ask_user', { question: '您要 22.12. 还是 29.12.？' }],
    ['click', { element: 1 }], // back to the week of the 22nd
    ['ask_user', { question: '请确认：22.12. 还是 29.12.？' }],
    ['finish', { answer: '您没有给出其他可接受的时间，所以没有预约。' }],
    ['click', { element: 3 }],
    ['click', { element: 5 }],
    ['finish', { answer: '已预约 22.12. 14:30。' }],
  ], { task: MORNING, answer: (q) => (q.type === 'question' ? { ok: true, text: answers.shift() || 'I have no more information' } : { ok: true }) });
  assert.deepEqual(t.did, ['click 1', 'click 1', 'click 3', 'click 5'], 'the 14:30 of the 22nd, then the booking');
  assert.equal(t.asked.filter((q) => q.type === 'confirm').length, 1, 'the confirm card of the booking');
  assert.equal(t.r.status, 'done');
  assert.match(said(t.llm.seen[3]), /The user chose: "Tuesday 14:30" \(2026-12-22 14:30\)/);
  assert.match(said(t.llm.seen[6]), /the user DID name a time in an answer: 14:30 \(on 2026-12-22\)/, 'the answer that said "no time given" went back');
  assert.match(t.r.answer, /14:30/);
});

test('W02: a time in the user\'s answer is wanted: "Dienstag 14:30", "周二14:30" allow 22.12. 14:30; the slot of the 29th stays refused', async () => {
  for (const text of ['Tuesday 14:30', 'Dienstag 14:30', '周二14:30']) {
    const t = await go(praxis(), W2, [['ask_user', { question: '22.12. 还是 29.12.？' }], ['click', { element: 4 }], ['click', { element: 1 }], ['click', { element: 2 }], ['click', { element: 3 }]],
      { task: MORNING, answer: (q) => (q.type === 'question' ? { ok: true, text } : { ok: true }) });
    assert.deepEqual(t.did, ['click 1', 'click 3'], text);
  }
  assert.deepEqual(dates.chosenDates('22.12. 还是 29.12.？', 'Tuesday 14:30', TODAY), ['2026-12-22'], 'the Tuesday the word means');
  assert.deepEqual(dates.chosenDates('Fr 25.12. 18:00?', 'Then Friday', TODAY), ['2026-12-25'], 'a weekday that only the question dates have: as before');
  assert.equal(dates.chosenOption('22.12. 还是 29.12.？', '周二14:30', TODAY), '2026-12-22 14:30');
});

test('W02: the final answer never says the user gave no time when an answer named one (told once, then the end)', async () => {
  const pages = praxis();
  const gaveUp = '您没有给出其他可接受的时间。';
  const t = await go(pages, W1, [['ask_user', { question: '几点？' }], ['finish', { answer: gaveUp }], ['finish', { answer: '14:30 不可用，没有预约其他时间。' }]],
    { task: MORNING, answer: (q) => (q.type === 'question' ? { ok: true, text: '14:30' } : { ok: true }) });
  assert.match(said(t.llm.seen[2]), /the user DID name a time in an answer: 14:30 \(on 2026-12-22\)\. Never write that the user gave no time/);
  assert.equal(t.r.status, 'done');
  assert.doesNotMatch(String(t.r.answer || ''), /没有给出/);
});
