// Web tasks: the third round of the MSI test (16 Dec 2026, de/en/ar on 75213452). S1 a slot counts with the day of its
// column or heading, and the confirm card names the chosen day and time; S2 the user's choice among the alternatives is
// taken; S3 a consent box the user declined ends the task; S4 no cookie question once the choice is known, also on
// Google's consent page; S5 going back to the wanted week, and no question in the final answer; S6 dates of every page
// count as seen, bare day numbers are not listed. Fake pages and a scripted model, as in webtask-msi-de1-r2.test.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const checks = require('../webtask-checks');

const AT = Date.UTC(2026, 11, 16, 17, 5); // Wednesday 16 Dec 2026, 18:05 in Berlin
const ZONE = 'Europe/Berlin';
const TODAY = dates.dayIn(AT, ZONE);

function fakeSite(pages, start) {
  let at = start;
  const did = [];
  const values = {};
  return {
    did,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { at = url; },
    async snapshot() {
      const p = pages[at];
      return { url: at, title: p.title, text: p.text || '', shortTexts: [], more: false,
        elements: p.elements.map((e) => ({ ...e, ...(values[e.i] !== undefined ? { value: values[e.i] } : {}) })) };
    },
    async click(i, acts = {}) {
      const el = pages[at].elements.find((e) => e.i === i);
      const bad = acts.verify ? acts.verify({ ...el }) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      did.push(`click ${i}`);
      if (el.go) at = el.go;
      return {};
    },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label, ...(el.dateKind ? { dateKind: el.dateKind } : {}) }; },
    async type(i, text, enter, acts = {}) { did.push(`type ${i} ${text}${acts.fill ? ' (fill)' : ''}${enter ? ' ENTER' : ''}`); values[i] = text; return {}; },
    async select(i, option) { did.push(`select ${i} ${option}`); values[i] = option; return { chosen: option }; },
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
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Fertig.' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'German', ...more } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e),
    ask: async (q) => { asked.push(q); return answer(q); }, ...more });
  return { r, did: browser.did, asked, events, llm, answer: events.find((e) => e.type === 'answer') };
}

const S = 'https://praxis.example/termine';
const calendar = () => ({ [S]: { title: 'Termine', text: 'Di 22.12. ausgebucht. Mi 23.12. 10:00 frei. Fr 25.12. 18:00 frei.', elements: [
  { i: 1, role: 'button', label: '10:00 frei', context: 'Mi 23.12.' },
  { i: 2, role: 'button', label: '10:00 frei', context: 'Di 22.12.' },
  { i: 3, role: 'button', label: '18:00 frei', context: 'Fr 25.12.' },
  { i: 4, role: 'button', label: 'Vorherige Woche', context: 'KW 52: 21.12. bis 27.12.' },
  { i: 5, role: 'button', label: 'Termin verbindlich buchen', form: true, submits: true, post: true },
] } });
const TUESDAY_AR = '\u0627\u062d\u062c\u0632 \u0645\u0648\u0639\u062f\u0627 \u064a\u0648\u0645 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621 \u0627\u0644\u0642\u0627\u062f\u0645';

test('S1: "10:00 frei" in the column of Wednesday is refused for a Tuesday task, before any card; the card names the day', async () => {
  const t = await go(calendar(), S, [['click', { element: 1 }], ['click', { element: 4 }], ['click', { element: 2 }], ['click', { element: 5 }]], { task: TUESDAY_AR, language: 'Arabic' });
  assert.deepEqual(t.did, ['click 4', 'click 2', 'click 5'], 'not the Wednesday; the step back through the calendar is free');
  assert.match(said(t.llm.seen[1]), /is on 2026-12-23, but the task asks for 2026-12-22/);
  const cards = t.asked.filter((q) => q.type === 'confirm');
  assert.equal(cards.length, 1);
  assert.equal(cards[0].text, 'Termin verbindlich buchen: Di 22.12. 10:00 frei');
  assert.equal(checks.movesOnly('Vorherige Woche'), true);
  assert.equal(checks.movesOnly('10:00 frei'), false);
});

test('S2: "Then Friday at 18:00, please." to the alternatives: the Friday of the question is taken and booked through the card', async () => {
  const q = 'Dienstag 22.12. ist ausgebucht. Frei sind: Mi 23.12. 10:00 oder Fr 25.12. 18:00. Welcher Termin?';
  const t = await go(calendar(), S, [['ask_user', { question: q }], ['click', { element: 3 }], ['click', { element: 5 }]],
    { task: 'Buchen Sie einen Termin am Dienstag.', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Then Friday at 18:00, please.' } : { ok: true }) });
  assert.deepEqual(t.did, ['click 3', 'click 5']);
  assert.equal(t.asked.find((x) => x.type === 'confirm').text, 'Termin verbindlich buchen: Fr 25.12. 18:00 frei');
  assert.deepEqual(dates.chosenDates(q, 'Then Friday at 18:00, please.', TODAY), ['2026-12-25']);
  assert.deepEqual(dates.chosenDates(q, 'Nimm den 23.12.', TODAY), [], 'an answer with its own date needs no help');
});

test('S3: a consent box the user declined to tick, clicked again: the task ends with that, in the task\'s language', async () => {
  const A = 'https://praxis.example/anmeldung';
  const pages = { [A]: { title: 'Anmeldung', text: '', elements: [{ i: 1, role: 'checkbox', label: 'Ich willige in die Datenschutzerklärung ein', form: true, checked: false }] } };
  const t = await go(pages, A, [['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }]], { task: 'Melden Sie mich an.', answer: () => ({ ok: false }) });
  assert.deepEqual(t.asked.map((x) => x.type), ['handoff']);
  assert.deepEqual(t.did, []);
  assert.equal(t.r.status, 'error');
  assert.equal(t.r.error, 'Sie haben \u201eIch willige in die Datenschutzerklärung ein\u201c nicht angekreuzt, und das dürfen nur Sie tun. Deshalb wurde die Aufgabe beendet.');
});

test('S4: once the user said "decline" in the task, no more cookie questions; on Google\'s consent page none at all', async () => {
  const K = 'https://www.kayak.de/';
  const pages = { [K]: { title: 'KAYAK', text: 'Wir verwenden Cookies', elements: [{ i: 1, role: 'button', label: 'Ablehnen', consent: true }] } };
  const t = await go(pages, K, [['ask_user', { question: 'Möchten Sie die Cookies akzeptieren oder ablehnen?' }],
    ['ask_user', { question: 'Die KAYAK-Seite zeigt einen Cookie-Banner. Möchten Sie die Cookies akzeptieren?' }]],
  { task: 'Suche Flüge nach Rom', answer: (x) => (x.type === 'question' ? { ok: true, text: 'Ablehnen' } : { ok: true }) });
  assert.equal(t.asked.length, 1);
  assert.match(said(t.llm.seen[2]), /do not ask about cookies/);
  const G = 'https://consent.google.com/m';
  const google = { [G]: { title: 'Before you continue to Google', text: '', elements: [{ i: 1, role: 'button', label: 'Reject all' }, { i: 2, role: 'button', label: 'Accept all' }] } };
  const g = await go(google, G, [['ask_user', { question: 'Google asks before I can continue. Which button should I press?' }]], { task: 'Find flights to Rome', language: 'English', cookies: 'necessary' });
  assert.deepEqual(g.asked, []);
  assert.equal(checks.asksAboutCookies('Reject all or accept all?'), true);
});

test('S5: the prompt allows going back to the wanted week; a question in the final answer is sent back to ask_user', async () => {
  const q = 'Tuesday is fully booked. Shall I take Wednesday 10:00 or Friday 18:00?';
  const t = await go(calendar(), S, [['finish', { answer: q }], ['finish', { answer: q }]], { task: 'Book an appointment on Tuesday.', language: 'English' });
  assert.match(said(t.llm.seen[1]), /Ask it with ask_user now/);
  assert.match(t.llm.seen[0][0].content, /if you passed the wanted day, go back to it/);
  assert.equal(checks.endsWithQuestion('\u0623\u064a \u0645\u0648\u0639\u062f\u061f'), true);
});

test('S6: dates of a page without year count as seen; a bare day number is not listed', async () => {
  const P = 'https://praxis.example/woche';
  const pages = { [S]: { title: 'Termine', text: 'Diese Woche', elements: [{ i: 1, role: 'link', label: 'Nächste Woche', go: P }] },
    [P]: { title: 'Termine', text: 'Do 24.12 geschlossen | Fr 25.12 18:00 frei', elements: [] } };
  const t = await go(pages, S, [['click', { element: 1 }], ['finish', { answer: 'Am 24.12.2026 ist geschlossen, am 25. ist 18:00 frei.' }]], { task: 'Wann ist nächste Woche frei?' });
  assert.equal(t.answer.facts.unverified, undefined, 'nothing listed: 24.12 and 25.12 were on the second page, "25." is a bare day');
  assert.equal(t.answer.facts.seenAt, new Date(AT).toISOString(), 'the time of day still gets the app clock');
});
