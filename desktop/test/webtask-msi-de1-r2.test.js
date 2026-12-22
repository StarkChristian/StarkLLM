// Web tasks: the second round of the MSI test (16 Dec 2026, W01-W17 in de/en/ar on a3dbb2a8). R1 a link with the yes is
// not a send, and a "booked" that stays after the one more try is taken out; R2 date and time fields; R3 the next days
// in the prompt and the date of the form that is sent; R4 Google's consent page; R5 the end texts in the task's
// language; R6 a yes/no about sending goes through the confirm card; R7 dates as one number, a consent box after the
// hand-off. Fake pages and a scripted model, as in webtask-msi-de1.test.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const checks = require('../webtask-checks');
const { endText, notDoneText } = require('../webtask-texts');
const { pageCall } = require('../webtask-page');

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

const HOME = 'https://restaurant.example/';
const FORM = 'https://restaurant.example/reservierung';
const restaurant = () => ({
  [HOME]: { title: 'Restaurant', text: 'Willkommen.', elements: [{ i: 1, role: 'link', label: 'Tisch reservieren', nav: true, href: FORM, go: FORM }] },
  [FORM]: { title: 'Tisch reservieren', text: 'Bitte wählen Sie Datum und Uhrzeit.', elements: [
    { i: 2, role: 'textbox', label: 'Datum', form: true, dateKind: 'date' },
    { i: 3, role: 'textbox', label: 'Uhrzeit', form: true, dateKind: 'time' },
    { i: 4, role: 'button', label: 'Reservierung absenden', form: true, submits: true, post: true },
  ] },
});

test('R1a: a link pressed with the yes ("Tisch reservieren") only opened the form: nothing was sent', async () => {
  const claim = 'Die Reservierung wurde erfolgreich übermittelt.';
  const t = await go(restaurant(), HOME, [['click', { element: 1 }], ['finish', { answer: claim }], ['finish', { answer: claim }]],
    { task: 'Reservieren Sie einen Tisch für Freitag um 19 Uhr.', answer: () => ({ ok: true }) });
  assert.deepEqual(t.did, ['click 1']);
  assert.equal(t.r.facts.saved, 'notsent', 'not "nosuccess": the button that sends was never pressed');
});

test('R1b: still "reserved" after the one more try: the claim is replaced in the task\'s language (en, ar)', async () => {
  const en = 'Your table for 4 on Friday at 19:00 has been reserved. Enjoy your dinner!';
  const t = await go(restaurant(), FORM, [['finish', { answer: en }], ['finish', { answer: en }]], { task: 'Book a table for 4 on Friday at 7 pm.', language: 'English' });
  assert.match(said(t.llm.seen[1]), /nothing was sent, booked or ordered/, 'one forced retry with the note first');
  assert.equal(t.answer.text, `${notDoneText('English', 'notsent')}\n\nEnjoy your dinner!`);
  assert.doesNotMatch(t.r.answer, /has been reserved/);
  const arClaim = '\u062a\u0645\u062a \u0639\u0645\u0644\u064a\u0629 \u0627\u0644\u0634\u0631\u0627\u0621 \u0628\u0646\u062c\u0627\u062d.';
  const ar = await go(restaurant(), FORM, [['finish', { answer: arClaim }], ['finish', { answer: arClaim }]], { task: '\u0627\u062d\u062c\u0632 \u0637\u0627\u0648\u0644\u0629 \u064a\u0648\u0645 \u0627\u0644\u062c\u0645\u0639\u0629', language: 'Arabic' });
  assert.equal(ar.answer.text, notDoneText('Arabic', 'notsent'));
  assert.notEqual(notDoneText('Arabic', 'notsent'), notDoneText('English', 'notsent'));
  // a sentence that says it was NOT done stays
  const { sentences } = require('../webtask-basket');
  assert.equal(checks.withoutSuccess('Die Reservierung wurde nicht übermittelt.', sentences).removed, 0);
  assert.equal(checks.withoutSuccess('The price is confirmed on the page.', sentences).removed, 0);
});

test('R2: a date and a time field get their own format (YYYY-MM-DD, HH:MM), set as a value, not typed', async () => {
  const t = await go(restaurant(), FORM, [['type_text', { element: 2, text: '18.12.2026' }], ['type_text', { element: 3, text: '19 Uhr' }]],
    { task: 'Reservieren Sie einen Tisch für Freitag um 19 Uhr.' });
  assert.deepEqual(t.did, ['type 2 2026-12-18 (fill)', 'type 3 19:00 (fill)']);
  for (const [kind, text, want] of [['date', 'Freitag', '2026-12-18'], ['date', '2026-12-22', '2026-12-22'], ['time', '7 pm', '19:00'], ['time', '19.30 Uhr', '19:30'],
    ['datetime-local', '18.12.2026 19:30', '2026-12-18T19:30'], ['month', '18.12.2026', '2026-12'], ['time', 'abends', '']]) assert.equal(dates.fieldValue(kind, text, TODAY), want, `${kind} ${text}`);
  // the page side exists and is defined with every call (a field that is gone: null)
  const ctx = vm.createContext({ window: {}, document: {} });
  assert.equal(vm.runInContext(pageCall('window.__starkllm.fillValue(7, "2026-12-18")'), ctx), null);
});

test('R3: the prompt lists the next seven days with their weekdays; "next Tuesday" is the first one', async () => {
  const line = dates.todayLine('English', AT, ZONE);
  assert.match(line, /The next days: Thursday, 17\/12\/2026 \(2026-12-17\);.*Tuesday, 22\/12\/2026 \(2026-12-22\); Wednesday, 23\/12\/2026 \(2026-12-23\)\./);
  assert.match(line, /"next Friday" or "this Friday" is the first Friday in it/);
  assert.match(dates.todayLine('Arabic', AT, ZONE), /\u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621.*\(2026-12-22\)/);
  assert.deepEqual(dates.taskDates(['next Tuesday'], TODAY).map(dates.iso), ['2026-12-22']);
});

test('R3: the button that books is not pressed when the form holds another day than the task\'s (ar W01)', async () => {
  const S = 'https://restaurant.example/slots';
  const pages = (chosen) => ({ [S]: { title: 'Slots', text: '', elements: [
    { i: 1, role: 'button', label: 'Mi 30.12. 19:00', form: true, chosen: chosen === 1 },
    { i: 2, role: 'button', label: 'Di 22.12. 19:00', form: true, chosen: chosen === 2 },
    { i: 3, role: 'button', label: '\u0627\u062d\u062c\u0632 \u0627\u0644\u0622\u0646', form: true, submits: true, post: true },
  ] } });
  const task = '\u0627\u062d\u062c\u0632 \u0637\u0627\u0648\u0644\u0629 \u064a\u0648\u0645 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621';
  const wrong = await go(pages(1), S, [['click', { element: 3 }]], { task, language: 'Arabic' });
  assert.deepEqual(wrong.did, []);
  assert.equal(wrong.asked.length, 0, 'refused before the confirm card');
  assert.match(said(wrong.llm.seen[1]), /is on 2026-12-30, but the task asks for 2026-12-22/);
  const typed = await go({ [FORM]: restaurant()[FORM] }, FORM, [['click', { element: 4 }]], { task: 'Reservieren Sie einen Tisch für Dienstag.' });
  assert.deepEqual(typed.did, ['click 4'], 'a form without a date: nothing to compare, the confirm card decides');
  const right = await go(pages(2), S, [['click', { element: 3 }]], { task, language: 'Arabic' });
  assert.deepEqual(right.did, ['click 3']);
  assert.equal(right.asked.filter((q) => q.type === 'confirm').length, 1);
});

test('R4: Google\'s consent page is a cookie banner: the stored "decline" is pressed, nobody is asked', async () => {
  const G = 'https://consent.google.com/m?continue=https://www.google.com/';
  const pages = { [G]: { title: 'Bevor Sie zu Google weitergehen', text: 'Wir verwenden Cookies und Daten', elements: [
    { i: 1, role: 'button', label: 'Alle ablehnen', go: 'https://www.google.com/' }, { i: 2, role: 'button', label: 'Alle akzeptieren', go: 'https://www.google.com/' },
  ] }, 'https://www.google.com/': { title: 'Google', text: '', elements: [] } };
  const t = await go(pages, G, [['click', { element: 2 }]], { task: 'Suche nach Flügen', cookies: 'necessary' });
  assert.deepEqual(t.did, ['click 1'], 'the stored choice, not the model\'s');
  assert.deepEqual(t.asked, []);
});

test('R5: the end texts are written in the task\'s language by the desktop app itself', () => {
  assert.equal(endText('German', 'The AI model asked more than five times and was stopped.'), 'Das KI-Modell hat mehr als fünfmal gefragt und wurde gestoppt.');
  for (const language of ['German', 'Arabic', 'Japanese', 'Persian']) {
    for (const text of ['The site asked to check that a person is there (CAPTCHA). StarkLLM does not answer such checks; the user did not either.',
      'The AI model repeated the same step without getting further. Try a larger model or describe the task differently.',
      'The AI model chose the same step three times (click [1] Mehr) and the page did not change, so the task was stopped after 7 steps on a.example.',
      'The AI model kept trying "Buchen", which the user did not allow, and was stopped.']) {
      const out = endText(language, text);
      assert.notEqual(out, text, `${language}: ${text.slice(0, 40)}`);
      assert.doesNotMatch(out, /\{\w+\}/);
    }
  }
  assert.equal(endText('English', 'The AI model asked more than five times and was stopped.'), 'The AI model asked more than five times and was stopped.');
  assert.equal(endText('German', 'The address 127.0.0.1:5678 of this PC is blocked and was not opened.'), 'The address 127.0.0.1:5678 of this PC is blocked and was not opened.', 'the chat offers a settings page for it');
});

test('R6: "Soll ich den Termin verbindlich buchen?" is not a question in words: the model is told to click, the confirm card asks', async () => {
  const t = await go({ [FORM]: restaurant()[FORM] }, FORM, [['ask_user', { question: 'Soll ich den Termin verbindlich buchen?' }], ['click', { element: 4 }]],
    { task: 'Reservieren Sie einen Tisch für Freitag um 19 Uhr.' });
  assert.deepEqual(t.asked.map((q) => q.type), ['confirm'], 'no hand-off, no question: only the card of the click');
  assert.deepEqual(t.did, ['click 4']);
  assert.match(said(t.llm.seen[1]), /click the button that does it/);
  assert.match(t.llm.seen[0][0].content, /Never ask the user in words whether to send, book or order/);
  const { isSendTask } = require('../webtask-evidence');
  assert.equal(checks.asksToSend('Welche Uhrzeit möchten Sie?', isSendTask), false);
  assert.equal(checks.asksToSend('Shall I book the table now?', isSendTask), true);
  assert.equal(checks.asksToSend('\u0647\u0644 \u062a\u0631\u064a\u062f \u0623\u0646 \u0623\u062d\u062c\u0632 \u0627\u0644\u0637\u0627\u0648\u0644\u0629\u061f', isSendTask), true);
});

test('R7: a date is one number; a consent box handed to the user is not asked for or clicked again on the same site', async () => {
  const seen = checks.numbersIn('Termin am Dienstag, 22. Dezember 2026 um 19:00', new Set(), TODAY);
  assert.deepEqual(checks.unseenNumbers('Am 22.12.2026 und 18.12.2026 um 19:00', seen), ['18.12.2026'], 'not "18.12.202"');
  const A = 'https://praxis.example/anmeldung';
  const box = { i: 1, role: 'checkbox', label: 'Ich stimme den AGB zu', form: true, checked: false };
  const pages = { [A]: { title: 'Anmeldung', text: '', elements: [box, { i: 2, role: 'link', label: 'Weiter', go: `${A}?step=2` }] },
    [`${A}?step=2`]: { title: 'Anmeldung', text: '', elements: [{ ...box }] } };
  const t = await go(pages, A, [['click', { element: 1 }], ['click', { element: 2 }], ['click', { element: 1 }], ['click', { element: 1 }]], { task: 'Melden Sie mich an.', answer: () => ({ ok: false }) });
  assert.deepEqual(t.asked.map((q) => q.type), ['handoff']);
  assert.deepEqual(t.did, ['click 2']);
});
