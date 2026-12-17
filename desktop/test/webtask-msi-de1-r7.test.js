// Web tasks: the seventh MSI round (16 Dec 2026, headless on 0127db4e, de). C1 the confirm card named a whole calendar
// row; C2 the end text cut a consent label mid-word; C3 a German task answered in English after English pages. Fake
// pages and a scripted model, as in webtask-msi-de1.test.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');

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
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'German' } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e), ask: async (q) => { asked.push(q); return answer(q); } });
  return { r, did: browser.did, asked, llm, answer: events.find((e) => e.type === 'answer') };
}
const after = (llm, k) => said(llm.seen[k]);

// ── C1 ──
const S = 'https://praxis.example/termine';
const ROW = '08:00 belegt 08:30 frei 09:00 belegt 09:30 frei 10:00 belegt 10:30 frei';
const calendar = () => ({ [S]: { title: 'Termine', text: 'Di 22.12.', elements: [
  { i: 1, role: 'button', label: ROW },
  { i: 2, role: 'textbox', label: 'Datum', form: true, value: '22.12.2026' },
  { i: 3, role: 'textbox', label: 'Uhrzeit', form: true, value: '08:30' },
  { i: 4, role: 'button', label: 'Termin verbindlich buchen', form: true, submits: true, post: true },
] } });

test('C1: a click on a whole calendar row names no slot; the card names the form\'s date and time instead', async () => {
  const t = await go(calendar(), S, [['click', { element: 1 }], ['click', { element: 4 }]], { task: 'Buchen Sie einen Termin am nächsten Dienstag um 8:30.' });
  assert.deepEqual(t.did, ['click 1', 'click 4']);
  assert.equal(t.asked.find((x) => x.type === 'confirm').text, 'Termin verbindlich buchen: 22.12.2026 \u00b7 08:30');
  // one slot: its day and its time; a row of many is none
  assert.equal(checks.slotText('', ROW), '');
  assert.equal(checks.slotText('Di 22.12.', '08:30 frei'), 'Di 22.12. 08:30 frei');
  assert.equal(checks.slotText(`Di 22.12. ${ROW}`, '08:30 frei'), 'Di 22.12. 08:30 frei', 'a day text that holds a row: only its date');
  assert.equal(checks.slotText('', 'Tisch reservieren'), '');
});

// ── C2 ──
test('C2: the end text after a declined consent box keeps the whole label, cut only after a word', async () => {
  const A = 'https://praxis.example/anmeldung';
  const long = 'Ich habe die Datenschutzerklärung gelesen und akzeptiere sie, einschließlich der Verarbeitung meiner Gesundheitsdaten durch die Praxis und ihre Dienstleister';
  const pages = { [A]: { title: 'Anmeldung', text: '', elements: [{ i: 1, role: 'checkbox', label: long, form: true, checked: false }] } };
  const t = await go(pages, A, [['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }]], { task: 'Melden Sie mich an.', answer: () => ({ ok: false }) });
  assert.equal(t.r.status, 'error');
  assert.match(t.r.error, /akzeptiere sie, einschließlich der Verarbeitung meiner Gesundheitsdaten \u2026\u201c nicht angekreuzt/);
  assert.doesNotMatch(t.r.error, /\s\S+\u2026\S/);
  const short = [{ i: 1, role: 'checkbox', label: 'Ich akzeptiere die AGB', form: true, checked: false }];
  const s = await go({ [A]: { title: 'A', text: '', elements: short } }, A, [['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }]], { task: 'Melden Sie mich an.', answer: () => ({ ok: false }) });
  assert.match(s.r.error, /\u201eIch akzeptiere die AGB\u201c/);
});

// ── C3 ──
const P = 'https://restaurant.example/kontakt';
const english = () => ({ [P]: { title: 'Contact us', text: 'Thank you for your message. We do have vegan dishes every day.', elements: [] } });

test('C3: a German task answered in English (English page): one more try in German; the task language never comes from a page', async () => {
  const en = 'Yes, the restaurant has vegan dishes every day.';
  const de = 'Ja, das Restaurant hat jeden Tag vegane Gerichte ("We do have vegan dishes every day").';
  const t = await go(english(), P, [['finish', { answer: en }], ['finish', { answer: de }]], { task: 'Fragen Sie das Restaurant über das Kontaktformular, ob es vegane Gerichte gibt.' });
  assert.match(after(t.llm, 1), /Your answer is in English, but the user wrote the task in German/);
  assert.equal(t.answer.text, de, 'a German answer with an English quote passes');
  assert.match(t.llm.seen[0][0].content, /Antworten Sie auf Deutsch/, 'the prompt asks for the task language, whatever the page says');
  // asked twice (round 11, W16): a third English answer goes out as it is
  const twice = await go(english(), P, [['finish', { answer: en }], ['finish', { answer: en }], ['finish', { answer: en }]], { task: 'Fragen Sie das Restaurant, ob es vegane Gerichte gibt.' });
  assert.match(after(twice.llm, 2), /STILL in English/);
  assert.equal(twice.llm.seen.slice(3).filter((m) => /in English, but the user wrote/.test(said(m).slice(-3000))).length, 0, 'no third language note');
  // an English task is never asked about its language
  assert.equal(replies.judge(en, { visited: new Set(['restaurant.example']), asked: new Set(), language: 'English' }), null);
});
