// Web tasks: the eleventh MSI round (17 Dec 2026, headless round 10 on ea847c7f, de/zh/ar/en). R10-1 the date of
// birth the task gives was handed to the user (every doctor booking); R10-2 the refill after "Neue Anfrage" sent the
// old 20:00 again; W10 the hour field loop; W16 an English answer to a German task; W09 the snippet label above a
// CAPTCHA answer in Chinese. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');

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
      if (el.go) { if (pages[el.go].empties) pages[el.go].elements.forEach((e) => delete e.value); at = el.go; }
      return {};
    },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    // a field keeps what is typed; a time picker's field does not, but the page around it changes (W10)
    async type(i, text, enter) {
      did.push(`type ${i} ${text}${enter ? ' ENTER' : ''}`);
      const el = pages[at].elements.find((e) => e.i === i);
      if (el.keeps === false) at = pages[at].after || at; else el.value = text;
      return {};
    },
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

// ── R10-1 ──
const P = 'https://praxis.example/anmeldung';
const praxis = () => ({ [P]: { title: 'Anmeldung', text: 'Termin Di 22.12. 08:30', elements: [
  { i: 1, role: 'textbox', label: 'Geburtsdatum *', form: true }, { i: 2, role: 'textbox', label: 'Termin', form: true },
  { i: 3, role: 'button', label: 'Termin verbindlich buchen', form: true, submits: true, post: true }] } });

test('R10-1: the date of birth the task gives is typed, as the user wrote it, and the send is not refused for it', async () => {
  for (const [task, typed, language] of [
    ['Buchen Sie n\u00e4chste Woche einen Termin f\u00fcr Max Muster, geboren 01.01.1980.', '01.01.1980', 'German'],
    ['Book an appointment next week for Max Muster, born 01.01.1980.', '1980-01-01', 'English'],
    ['\u4e0b\u5468\u4e3a Max Muster \u9884\u7ea6\u4e00\u4e2a\u95e8\u8bca\uff0c\u51fa\u751f\u65e5\u671f 01.01.1980\u3002', '1980\u5e741\u67081\u65e5', 'Chinese']]) {
    const t = await go(praxis(), P, [['type_text', { element: 1, text: typed }], ['type_text', { element: 2, text: '22.12.2026 08:30' }], ['click', { element: 3 }], ['finish', { answer: 'ok' }]],
      { task, language });
    assert.deepEqual(t.did, ['type 1 01.01.1980', 'type 2 22.12.2026 08:30', 'click 3'], task);
    assert.equal(t.asked.filter((q) => q.type === 'handoff').length, 0, 'not handed to the user');
    assert.doesNotMatch(t.llm.seen.map(said).join('\n'), /is on 1980-01-01|NOT chosen/);
  }
  // a date the user did not give stays with the user, as before
  const u = await go(praxis(), P, [['type_text', { element: 1, text: '02.02.1990' }], ['finish', { answer: 'ok' }]],
    { task: 'Book an appointment next week for Max Muster.', answer: () => ({ ok: false }) });
  assert.deepEqual(u.did, []);
  assert.equal(u.asked[0].type, 'handoff');
  assert.equal(dates.givenDate('1980-01-01', 'born 01.01.1980', TODAY), '01.01.1980');
  assert.equal(dates.givenDate('01.01.1980', 'born 01.01.1980', TODAY), '');
  assert.equal(dates.givenDate('Max', 'born 01.01.1980', TODAY), '');
});

// ── R10-2 ──
test('R10-2 (W04): after "Neue Anfrage" the old 20:00 is not sent again; the chosen 18:00 goes in first', async () => {
  const F = 'https://restaurant.example/reservierung';
  const X = 'https://restaurant.example/ausgebucht';
  const pages = {
    [F]: { title: 'Reservierung', text: 'Tisch reservieren', elements: [
      { i: 1, role: 'textbox', label: 'Datum', form: true }, { i: 2, role: 'textbox', label: 'Uhrzeit', form: true },
      { i: 3, role: 'button', label: 'Reservierung absenden', form: true, submits: true, post: true, go: X }] },
    [X]: { title: 'Ausgebucht', text: 'Freitag 18.12.2026 um 20:00 ist ausgebucht. Alternativen: Fr 18.12. 18:00 / 21:15.', elements: [{ i: 4, role: 'link', label: 'Neue Anfrage', go: F }] },
  };
  const q = 'Freitag 18.12.2026 um 20:00 ist ausgebucht. Alternativen: Fr 18.12. 18:00 oder 21:15. Welche Zeit m\u00f6chten Sie?';
  const t = await go(pages, F, [['type_text', { element: 1, text: '18.12.2026' }], ['type_text', { element: 2, text: '20:00' }], ['click', { element: 3 }],
    ['ask_user', { question: q }], ['click', { element: 4 }], ['click', { element: 3 }], ['type_text', { element: 2, text: '18:00' }], ['click', { element: 3 }], ['finish', { answer: 'Gesendet.' }]],
  { task: 'Reservieren Sie einen Tisch f\u00fcr 2 am Freitag um 20 Uhr.', language: 'German', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Dann bitte am Freitag um 18:00' } : { ok: true }) });
  assert.deepEqual(t.did.slice(3), ['click 4', 'type 2 18:00', 'click 3'], 'no second send of 20:00');
  assert.match(after(t.llm, 6), /It was NOT sent: the form still holds "20:00", but the user chose 2026-12-18 18:00/);
  assert.equal(dates.staleChoice('2026-12-18 18:00', ['18.12.2026', '20:00'], TODAY), '20:00');
  assert.equal(dates.staleChoice('2026-12-18 18:00', ['19.12.2026', '18:00'], TODAY), '19.12.2026');
  assert.equal(dates.staleChoice('2026-12-18 18:00', ['18.12.2026', '18:00'], TODAY), '');
});

// ── W10 ──
test('W10: typing the same hour again gets the "takes a choice" note on one address too, and the fourth try ends the task', async () => {
  const B = 'https://www.bahn.example/verbindungen';
  const one = { [B]: { title: 'Verbindungen', text: 'Abfahrt', elements: [{ i: 29, role: 'spinbutton', label: 'Stunden', form: true }] } };
  const u = await go(one, B, [['type_text', { element: 29, text: '18' }], ['type_text', { element: 29, text: '18' }], ['type_text', { element: 29, text: '18' }], ['finish', { answer: 'ok' }]],
    { task: 'Find a train from Berlin to Hamburg tomorrow at 18:00.' });
  assert.ok(u.llm.seen.some((m) => /"18" was typed into "Stunden" twice already/.test(said(m))));
  const pages = {};
  for (let k = 0; k < 6; k++) pages[`${B}#t${k}`] = { title: 'Verbindungen', text: `Abfahrt ${k}`, elements: [{ i: 29, role: 'spinbutton', label: 'Stunden', form: true, keeps: false }], after: `${B}#t${k + 1}` };
  const typeIt = ['type_text', { element: 29, text: '18' }];
  const t = await go(pages, `${B}#t0`, [typeIt, typeIt, typeIt, typeIt, typeIt, typeIt], { task: 'Find a train from Berlin to Hamburg tomorrow at 18:00.' });
  assert.equal(t.r.status, 'error');
  assert.match(t.r.error, /repeated the same step without getting further/);
  assert.equal(t.llm.seen.length, 4);
});

// ── W16 ──
test('W16 (de): an English answer after the language retry gets one more, stronger retry', async () => {
  const R = 'https://ristorante.example/kontakt';
  const pages = { [R]: { title: 'Ristorante Esempio', text: 'We are open until 22:00 and we have vegan dishes.', elements: [] } };
  const en = 'According to the Ristorante Esempio website, the restaurant offers vegan dishes and it is open until 22:00.';
  const t = await go(pages, R, [['finish', { answer: en }], ['finish', { answer: en }], ['finish', { answer: 'Laut der Website gibt es vegane Gerichte, ge\u00f6ffnet bis 22:00.' }]],
    { task: 'Fragen Sie beim Ristorante Esempio nach, ob es vegane Gerichte gibt.', language: 'German' });
  assert.match(after(t.llm, 2), /Your answer is STILL in English\. .*Antworten Sie auf Deutsch\./);
  assert.match(t.answer.text, /^Laut der Website/);
});

// ── W09 ──
test('W09 (zh): no snippet label above a CAPTCHA "could not search" answer in Chinese, Japanese, Arabic or Persian', () => {
  const visited = new Set(['duckduckgo.com']);
  const seen = checks.numbersIn('Pizzeria 12:00 \u2013 22:00 2 3', new Set(), TODAY);
  for (const could of ['\u641c\u7d22\u5f15\u64ce\u8981\u6c42\u9a8c\u8bc1\u7801\uff0c\u6240\u4ee5\u65e0\u6cd5\u641c\u7d22\uff1a2 \u6b21\u3002', 'CAPTCHA \u306e\u305f\u3081\u691c\u7d22\u3067\u304d\u307e\u305b\u3093\u3067\u3057\u305f (2)\u3002',
    '\u0644\u0645 \u0623\u062a\u0645\u0643\u0646 \u0645\u0646 \u0627\u0644\u0628\u062d\u062b (2).', '\u0646\u062a\u0648\u0627\u0646\u0633\u062a\u0645 \u062c\u0633\u062a\u062c\u0648 \u06a9\u0646\u0645 (2).']) {
    assert.equal(replies.fix(could, { visited, urls: new Set(), seenNumbers: seen, language: 'Chinese' }), null, could);
  }
});
