// Web tasks: the tenth MSI round (17 Dec 2026, headless round 8, en). R8-1 a date of birth in the task became the wanted
// date (W03); T2 the user's choice after "fully booked" was not filled in again (W04); W05 a "*" in the end text; W10
// the same hour typed into a time picker again and again. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');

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

// ── R8-1 ──
test('R8-1 (W03): a date of birth and a date in the past are never the wanted date; "next week" stays the range', () => {
  const week = ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27'];
  const wanted = (t) => dates.taskDates([t], TODAY).map(dates.iso);
  assert.deepEqual(wanted('Book a first appointment next week for Max Muster, born 01.01.1980, insured at AOK.'), week);
  assert.deepEqual(wanted('Termin n\u00e4chste Woche f\u00fcr Max Muster (geb. 01.01.1980)'), week);
  assert.deepEqual(wanted('Geburtsdatum: 1. Januar 1980. Termin am 22.12.'), ['2026-12-22']);
  assert.deepEqual(wanted('Date of birth 1980-01-01, appointment on Tuesday'), ['2026-12-22']);
  assert.deepEqual(wanted('Cita para Ana, nacida el 03/04/1985, el martes'), ['2026-12-22']);
  // Persian and Arabic: "date of birth" before the date
  assert.deepEqual(wanted('\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f \u06f1\u06f3\u06f5\u06f9/\u06f1\u06f0/\u06f1\u06f1 \u0648 \u0646\u0648\u0628\u062a \u0628\u0631\u0627\u06cc \u0633\u0647\u200c\u0634\u0646\u0628\u0647'), ['2026-12-22']);
  assert.deepEqual(wanted('\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u064a\u0644\u0627\u062f 01.01.1980'), []);
  assert.deepEqual(wanted('Versichert seit 01.01.2010, Termin am Dienstag'), ['2026-12-22'], 'a date in the past is data');
  assert.deepEqual(wanted('Termin am 23.12.2026'), ['2026-12-23']);
});

test('R8-1: the slot of next week is clicked, not refused for 01.01.1980', async () => {
  const P = 'https://praxis.example/termine';
  const pages = { [P]: { title: 'Termine', text: 'Di 22.12. 08:30 frei', elements: [{ i: 1, role: 'button', label: 'Di 22.12. 08:30' }] } };
  const t = await go(pages, P, [['click', { element: 1 }], ['finish', { answer: 'Chose Tuesday 22.12 at 08:30.' }]],
    { task: 'Find a free appointment next week for Max Muster, born 01.01.1980.' });
  assert.deepEqual(t.did, ['click 1']);
  assert.doesNotMatch(after(t.llm, 1), /NOT chosen|asks for 1980/);
});

// ── T2 W04 ──
const F = 'https://restaurant.example/reservierung';
const X = 'https://restaurant.example/ausgebucht';
const restaurant = () => ({
  [F]: { title: 'Reservierung', text: 'Tisch reservieren', empties: true, elements: [
    { i: 1, role: 'textbox', label: 'Datum', form: true }, { i: 2, role: 'textbox', label: 'Uhrzeit', form: true },
    { i: 3, role: 'button', label: 'Reservierung absenden', form: true, submits: true, post: true, go: X }] },
  [X]: { title: 'Ausgebucht', text: 'Am Freitag, 18.12.2026 um 20:00 ist leider ausgebucht. Alternativen: Fr 18.12. 18:00 / 21:15, Sa 19.12. 19:00.',
    elements: [{ i: 4, role: 'link', label: 'Zur\u00fcck zum Formular', go: F }] },
});

test('T2 (W04 replay): back to the form and a "could not confirm" finish get one more note; then filled again and sent', async () => {
  const q = 'Friday 18.12.2026 at 20:00 is fully booked. Alternatives: Fr 18.12. 18:00 / 21:15, Sa 19.12. 19:00. Which one would you like?';
  const quit = 'I could not confirm that the reservation was successful.';
  const t = await go(restaurant(), F, [['type_text', { element: 1, text: '18.12.2026' }], ['type_text', { element: 2, text: '20:00' }], ['click', { element: 3 }],
    ['ask_user', { question: q }], ['click', { element: 4 }], ['finish', { answer: quit }],
    ['type_text', { element: 1, text: '18.12.2026' }], ['type_text', { element: 2, text: '18:00' }], ['click', { element: 3 }], ['finish', { answer: 'Sent.' }]],
  { task: 'Reserve a table for 2 on Friday at 8 pm at restaurant.example.', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Then Friday at 18:00, please.' } : { ok: true }) });
  assert.match(after(t.llm, 4), /The user chose: "Then Friday at 18:00, please\." \(2026-12-18 18:00\)/);
  assert.match(after(t.llm, 6), /Not finished: the user chose: "Then Friday at 18:00, please\." \(2026-12-18 18:00\)/, 'the finish after "back to the form" does not end the task');
  // the date typed again into the emptied form is no loop (it was refused as "the same step again" before)
  assert.deepEqual(t.did.slice(3), ['click 4', 'type 1 18.12.2026', 'type 2 18:00', 'click 3']);
});

test('T2: the option is found in whole hours ("18 Uhr") and by weekday alone', () => {
  const A = 'Then Friday at 18:00, please.';
  assert.equal(dates.chosenOption('Freitag, 18. Dezember 2026: 20 Uhr ausgebucht. Frei: 18 Uhr, 21.15 Uhr. Samstag 19.12.: 19 Uhr.', A, TODAY), '2026-12-18 18:00');
  assert.equal(dates.chosenOption('Fully booked on Friday at 20:00. Options: Friday 18:00, Friday 21:15, Saturday 18:00.', A, TODAY), '2026-12-18 18:00');
  assert.equal(dates.chosenOption('Freitag 18.12. um 20:00 ist ausgebucht. Frei sind 18:00 oder 21:15.', 'Um 19 Uhr', TODAY), '');
});

// ── W05 ──
test('W05: the end text names the consent box without its "*" or "(required)"', async () => {
  const A = 'https://praxis.example/anmeldung';
  for (const label of ['Ich akzeptiere die AGB *', 'Ich akzeptiere die AGB*', 'Ich akzeptiere die AGB (Pflichtfeld)']) {
    const s = await go({ [A]: { title: 'A', text: '', elements: [{ i: 1, role: 'checkbox', label, form: true, checked: false }] } }, A,
      [['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }]], { task: 'Melden Sie mich an.', language: 'German', answer: () => ({ ok: false }) });
    assert.match(s.r.error, /\u201eIch akzeptiere die AGB\u201c/, label);
  }
});

// ── W10 ──
test('W10: the same hour typed into the same field a third time is refused with a note to choose it instead', async () => {
  const B = 'https://www.bahn.example/verbindungen';
  // the page writes the picker's state into its address: every typing step is on another address (bahn.de)
  const hour = () => [{ i: 29, role: 'spinbutton', label: 'Stunden', form: true, keeps: false }];
  const pages = {};
  for (let k = 0; k < 5; k++) pages[`${B}#t${k}`] = { title: 'Verbindungen', text: `Abfahrt ${k}`, elements: hour(), after: `${B}#t${k + 1}` };
  const t = await go(pages, `${B}#t0`, [['type_text', { element: 29, text: '18' }], ['type_text', { element: 29, text: '18' }], ['type_text', { element: 29, text: '18' }], ['finish', { answer: 'ok' }]],
    { task: 'Find a train from Berlin to Hamburg tomorrow at 18:00.' });
  assert.deepEqual(t.did, ['type 29 18', 'type 29 18']);
  assert.match(after(t.llm, 3), /"18" was typed into "Stunden" twice already .* NOT typed again\. This field takes a choice/);
});
