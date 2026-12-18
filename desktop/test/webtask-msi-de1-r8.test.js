// Web tasks: the eighth MSI round (17 Dec 2026, headless on 9a01e5a8, en+de). R7-1 back and forth between weeks (W03);
// R7-2 "I don't have it" kept the task going (W14); T2 the user's choice after a "fully booked" page (W04); B3 the
// snippet label above "could not" answers; C3 an English answer to a German task; W10 a deep link with a query on the
// task's own site; C1 the day of a slot from the day the page shows as chosen. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');
const { snippetText } = require('../webtask-texts');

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

// ── R7-1 ──
const W1 = 'https://praxis.example/woche/51';
const W2 = 'https://praxis.example/woche/52';
const W3 = 'https://praxis.example/woche/53';
const weeks = () => ({
  [W1]: { title: 'Termine', text: 'Mi 16.12. 18:30 frei. Do 17.12. belegt. Fr 18.12. belegt.', elements: [{ i: 1, role: 'button', label: 'N\u00e4chste Woche \u00bb', go: W2 }] },
  [W2]: { title: 'Termine', text: 'Mo 21.12. 14:00 frei. Di 22.12. 08:30 frei. Mi 23.12. belegt.', elements: [
    { i: 2, role: 'button', label: '\u00ab Vorherige Woche', go: W1 }, { i: 3, role: 'button', label: 'N\u00e4chste Woche \u00bb', go: W3 }] },
  [W3]: { title: 'Termine', text: 'Mo 28.12. 09:00 frei.', elements: [{ i: 4, role: 'button', label: '\u00ab Vorherige Woche', go: W2 }] },
});

test('R7-1 (W03): "next week" is stated as a range; a step back to the week just left is refused, not looped', async () => {
  const t = await go(weeks(), W1, [['click', { element: 1 }], ['click', { element: 2 }], ['finish', { answer: 'Der erste freie Vormittagstermin ist Di 22.12. um 08:30.' }]],
    { task: 'Finden Sie den ersten freien Vormittagstermin n\u00e4chste Woche.', language: 'German' });
  assert.match(t.llm.seen[0][0].content, /In this task: next week = Montag, 21\.12\.2026 to Sonntag, 27\.12\.2026 \(2026-12-21 to 2026-12-27\)/);
  assert.deepEqual(t.did, ['click 1'], 'the step back was not done');
  assert.match(after(t.llm, 2), /was NOT clicked: you came from that week already, and the task asks for 2026-12-21 to 2026-12-27/);
  assert.equal(t.r.status, 'done');
  assert.deepEqual(dates.taskDates(['next week'], TODAY).map(dates.iso), ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27']);
  assert.equal(dates.nextWeek('n\u00e4chste Woche Dienstag', TODAY), null, 'a weekday decides');
});

test('R7-1: going back is allowed when the wanted day is earlier than the page, and when nothing went forward before', async () => {
  const t = await go(weeks(), W2, [['click', { element: 3 }], ['click', { element: 4 }], ['finish', { answer: 'Di 22.12. 08:30 ist frei.' }]],
    { task: 'Wann ist am Dienstag 22.12. frei?', language: 'German' });
  assert.deepEqual(t.did, ['click 3', 'click 4'], 'from week 53 back to the 22nd');
  const u = await go(weeks(), W2, [['click', { element: 2 }], ['finish', { answer: 'ok' }]], { task: 'Welche Termine gibt es?', language: 'German' });
  assert.deepEqual(u.did, ['click 2'], 'no step forward before: back is a new week');
  assert.equal(checks.moveDirection('\u00ab Vorherige Woche'), 'back');
  assert.equal(checks.moveDirection('N\u00e4chste Woche \u00bb'), 'forward');
  assert.equal(checks.moveDirection('08:30 frei'), '');
});

// ── R7-2 ──
test('R7-2 (W14): "I don\'t have it" to a question that names a date and a time is no choice: the task ends cleanly', async () => {
  const F = 'https://praxis.example/formular';
  const pages = { [F]: { title: 'Formular', text: 'Termin am 22.12. um 08:30', elements: [{ i: 1, role: 'textbox', label: 'Versichertennummer', form: true }, { i: 2, role: 'button', label: 'Termin verbindlich buchen', form: true, submits: true, post: true }] } };
  const end = 'Die Buchung wurde nicht abgeschlossen: Ihre Versichertennummer fehlt.';
  const t = await go(pages, F, [['ask_user', { question: 'Bitte nennen Sie Ihre Versichertennummer f\u00fcr den Termin am 22.12. um 08:30.' }], ['finish', { answer: end }]],
    { task: 'Buchen Sie den Termin am Dienstag um 8:30.', language: 'German', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Die habe ich leider nicht.' } : { ok: true }) });
  assert.doesNotMatch(after(t.llm, 1), /The user chose/);
  assert.equal(t.llm.seen.length, 2, 'no "do it now" note, no loop');
  assert.equal(t.answer.text, end);
  const q = 'Freitag 18.12. um 20:00 ist ausgebucht. Frei sind 18:00 oder 21:15. Welche Zeit?';
  assert.equal(dates.chosenOption(q, 'Then Friday at 18:00, please.', TODAY), '2026-12-18 18:00');
  assert.equal(dates.chosenOption(q, 'Wei\u00df ich nicht', TODAY), '');
  assert.equal(dates.chosenOption(q, 'Um 19 Uhr', TODAY), '', 'a time that was not offered');
});

// ── T2 W04 ──
test('T2 (W04): submit, "fully booked" with alternatives, the user picks one: fill the form again with it and send', async () => {
  const F = 'https://restaurant.example/reservierung';
  const X = 'https://restaurant.example/ausgebucht';
  const pages = {
    [F]: { title: 'Reservierung', text: 'Tisch reservieren', elements: [
      { i: 1, role: 'textbox', label: 'Datum', form: true }, { i: 2, role: 'textbox', label: 'Uhrzeit', form: true },
      { i: 3, role: 'button', label: 'Reservierung absenden', form: true, submits: true, post: true, go: X }] },
    [X]: { title: 'Ausgebucht', text: 'Freitag 18.12. um 20:00 ist leider ausgebucht. Frei sind 18:00 und 21:15.', elements: [{ i: 4, role: 'link', label: 'Zur\u00fcck zum Formular', go: F }] },
  };
  const q = 'Freitag 18.12. um 20:00 ist ausgebucht. Frei sind 18:00 oder 21:15. Welche Zeit m\u00f6chten Sie?';
  const quit = 'Leider ist 20:00 ausgebucht. Wenn Sie m\u00f6chten, kann ich 18:00 buchen.';
  const t = await go(pages, F, [['type_text', { element: 1, text: '18.12.2026' }], ['type_text', { element: 2, text: '20:00' }], ['click', { element: 3 }],
    ['ask_user', { question: q }], ['finish', { answer: quit }], ['click', { element: 4 }], ['type_text', { element: 2, text: '18:00' }]],
  { task: 'Reservieren Sie einen Tisch f\u00fcr 2 am Freitag um 20 Uhr.', language: 'German', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Then Friday at 18:00, please.' } : { ok: true }) });
  assert.match(after(t.llm, 4), /The user chose: "Then Friday at 18:00, please\." \(2026-12-18 18:00\)\. Do it now: .*if the form is empty again, fill it in again with that day and time; then click the button that sends/);
  assert.match(after(t.llm, 5), /Not finished: the user chose: "Then Friday at 18:00, please\." \(2026-12-18 18:00\)/, 'the finish after the "nothing confirmed" state does not skip it');
  assert.deepEqual(t.did.slice(-2), ['click 4', 'type 2 18:00']);
});

// ── B3 ──
test('B3: no snippet label above a "could not" answer, nor above figures no result list showed', () => {
  const visited = new Set(['duckduckgo.com']);
  const seen = checks.numbersIn('Pizzeria Roma Sonntag 12:00 \u2013 22:00', new Set(), TODAY);
  const could = 'Leider konnte ich die Frage nicht beantworten: Die Websuche blockierte 2 Anfragen.';
  assert.equal(replies.fix(could, { visited, urls: new Set(), seenNumbers: seen, language: 'German' }), null);
  assert.equal(replies.judge(could, { visited, asked: new Set(), seenNumbers: seen }), null);
  assert.equal(replies.snippetOnly('Aufgabe W17: keine Angaben.', visited, seen), false, 'a number the snippets did not show');
  const facts = 'Sonntag von 12:00 bis 22:00.';
  assert.equal(replies.fix(facts, { visited, urls: new Set(), seenNumbers: seen, language: 'German' }).answer, `${snippetText('German')}\n\n${facts}`);
});

// ── C3 ──
test('C3 (W16): an English answer to a German task gets the retry, with the instruction in German too', async () => {
  const P = 'https://ristorante.example/kontakt';
  const pages = { [P]: { title: 'Ristorante Esempio', text: 'Thank you for your message. We are open until 22:00 and we have vegan dishes.', elements: [] } };
  const en = 'According to the Ristorante Esempio website, the restaurant offers vegan dishes and it is open until 22:00.';
  const t = await go(pages, P, [['finish', { answer: en }], ['finish', { answer: 'Laut der Website des Ristorante Esempio gibt es vegane Gerichte, ge\u00f6ffnet bis 22:00.' }]],
    { task: 'Fragen Sie beim Ristorante Esempio nach, ob es vegane Gerichte gibt.', language: 'German' });
  assert.match(after(t.llm, 1), /Your answer is in English, but the user wrote the task in German\. .*Antworten Sie auf Deutsch\./);
  assert.match(t.answer.text, /^Laut der Website/);
  assert.equal(replies.inEnglish(en, 'German'), true);
  assert.equal(replies.inEnglish('Ja, das Restaurant hat vegane Gerichte ("We have vegan dishes"), ge\u00f6ffnet bis 22:00.', 'German'), false);
  assert.equal(replies.inEnglish(en, 'Arabic'), true);
  assert.equal(replies.inEnglish('\u0646\u0639\u0645\u060c \u0627\u0644\u0645\u0637\u0639\u0645 \u064a\u0642\u062f\u0645 \u0623\u0637\u0628\u0627\u0642\u0627 \u0646\u0628\u0627\u062a\u064a\u0629 (Ristorante Esempio).', 'Arabic'), false);
});

// ── W10 ──
test('W10: a deep link with a query or a fragment of values is refused once, also on the site the task names', async () => {
  const BAHN = 'https://www.bahn.de/verbindungen?from=Berlin&to=Hamburg&date=2026-12-18&time=08:00';
  const t = await go({ 'https://www.bahn.de/': { title: 'Bahn', text: 'Reiseauskunft', elements: [] }, [BAHN]: { title: 'x', text: 'x', elements: [] } }, '',
    [['open_url', { url: BAHN }], ['open_url', { url: 'https://www.bahn.de/' }]], { task: 'Find a train from Berlin to Hamburg on Friday at 8 am on bahn.de.' });
  assert.deepEqual(t.did, ['open https://www.bahn.de/']);
  assert.equal(replies.madeUp('https://int.bahn.de/en/buchung/fahrplan/suche#sts=true&so=Berlin&zo=Hamburg', new Set(), 'bahn.de'), true);
  assert.equal(replies.madeUp('https://www.bahn.de/buchung/fahrplan/suche', new Set(), 'bahn.de'), false, 'no values of its own');
});

// ── C1 ──
test('C1: a slot without a column gets the day the page shows as chosen', async () => {
  const S = 'https://praxis.example/tag';
  const pages = { [S]: { title: 'Termine', text: 'Termine', elements: [
    { i: 1, role: 'tab', label: 'Di 22.12.', chosen: true }, { i: 2, role: 'button', label: '09:00 frei' },
    { i: 3, role: 'button', label: 'Termin verbindlich buchen', form: true, submits: true, post: true }] } };
  const t = await go(pages, S, [['click', { element: 2 }], ['click', { element: 3 }]], { task: 'Buchen Sie einen Termin am Dienstag um 9 Uhr.', language: 'German' });
  assert.equal(t.asked.find((x) => x.type === 'confirm').text, 'Termin verbindlich buchen: Di 22.12. 09:00 frei');
  assert.equal(checks.slotText('Di 22.12', '09:00 frei'), 'Di 22.12 09:00 frei', 'a day without its last dot');
});
