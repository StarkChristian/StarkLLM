// Web tasks: the twelfth MSI round (18 Dec 2026, en, W14 on a local mock booking site). The task needed a
// "Versichertennummer"; the user answered "I don't have it at hand right now." and "I have no further information.".
// The honest "I was unable to complete the booking" was sent back twice (the offer at its end went to ask_user, then
// "nothing was sent ... do it now: click the button that sends"), a third question got no reply, and the model typed an
// invented "A1B2C3D4E5", booked (B-21730) and answered "booked successfully". Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const checks = require('../webtask-checks');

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
async function go(pages, start, calls, { task, answers = [], language = 'English' } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const replies = [...answers];
  const ask = async (q) => {
    asked.push(q);
    if (q.type !== 'question') return { ok: true };
    const r = replies.shift();
    return r === undefined ? { ok: false } : { ok: true, text: r };
  };
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e), ask });
  return { r, did: browser.did, asked, llm, answer: events.find((e) => e.type === 'answer') };
}
const after = (llm, k) => said(llm.seen[k]);

const F = 'https://praxis.test/booking';
const OK = 'https://praxis.test/booked';
const site = () => ({
  [F]: { title: 'Book an appointment', text: 'Appointment Tuesday 22.12. 08:30. Please fill in the form.', elements: [
    { i: 1, role: 'textbox', label: 'Full name', form: true },
    { i: 2, role: 'textbox', label: 'Versichertennummer', form: true },
    { i: 3, role: 'button', label: 'Book appointment', form: true, submits: true, post: true, go: OK }] },
  [OK]: { title: 'Booked', text: 'Thank you! Your booking B-21730 is confirmed.', elements: [] },
});
const TASK = 'Book the appointment on Tuesday at 8:30 for Max Mustermann.';
const Q1 = 'Please tell me your Versichertennummer (insurance number) for the booking.';
const Q2 = 'Do you have any other information I can use for the Versichertennummer field?';
const A1 = "I don't have it at hand right now.";
const A2 = 'I have no further information.';
const UNABLE = 'I was unable to complete the booking because the Versichertennummer is missing. If you would like, I can book it once you provide the number.';

test('W14 (round 12): after two declines the honest "unable" finish is accepted at once, no nudge toward sending', async () => {
  const t = await go(site(), F, [
    ['type_text', { element: 1, text: 'Max Mustermann' }],
    ['ask_user', { question: Q1 }], ['ask_user', { question: Q2 }],
    ['finish', { answer: UNABLE }],
    ['finish', { answer: 'I was unable to complete the booking because the insurance number is missing.' }],
    ['ask_user', { question: 'Can you give me the number now?' }],
    ['type_text', { element: 2, text: 'A1B2C3D4E5' }], ['click', { element: 3 }],
    ['finish', { answer: 'The appointment was booked successfully. Booking number B-21730.' }],
  ], { task: TASK, answers: [A1, A2] });
  assert.equal(t.llm.seen.length, 4, 'the first finish ends the task');
  assert.equal(t.answer.text, UNABLE);
  assert.equal(t.r.status, 'unconfirmed', 'nothing was booked, and the app says so');
  assert.deepEqual(t.did, ['type 1 Max Mustermann']);
  for (let k = 1; k < t.llm.seen.length; k++) assert.doesNotMatch(after(t.llm, k), /do it now|call finish again|Ask it with ask_user now/);
});

test('W14 (round 12): a value for the field the user declined is never typed; the model is told to stop honestly', async () => {
  const t = await go(site(), F, [
    ['type_text', { element: 1, text: 'Max Mustermann' }],
    ['ask_user', { question: Q1 }], ['ask_user', { question: Q2 }],
    ['type_text', { element: 2, text: 'A1B2C3D4E5' }],
    ['click', { element: 3 }],
    ['finish', { answer: 'The appointment was booked successfully. Booking number B-21730.' }],
  ], { task: TASK, answers: [A1, A2] });
  assert.ok(!t.did.includes('type 2 A1B2C3D4E5'), 'the invented value was not typed');
  assert.match(after(t.llm, 4), /NOT typed.*Versichertennummer|Versichertennummer.*NOT typed/);
  assert.match(after(t.llm, 4), /never make up/i);
});

test('W14: also when the question does not name the field (English words, German label), an invented code is refused', async () => {
  const t = await go(site(), F, [
    ['ask_user', { question: 'What is your health insurance number?' }],
    ['type_text', { element: 2, text: 'A1B2C3D4E5' }],
  ], { task: TASK, answers: ['Ich habe sie leider nicht.'] });
  assert.ok(!t.did.includes('type 2 A1B2C3D4E5'));
});

test('W14: what the user gave is typed (the guard needs no source other than the answers, the task or the page)', async () => {
  const t = await go(site(), F, [
    ['ask_user', { question: Q1 }],
    ['type_text', { element: 2, text: 'X123456789' }],
  ], { task: TASK, answers: ['It is X123456789.'] });
  assert.ok(t.did.includes('type 2 X123456789'));
});

test('W14: a code no one gave that was still sent: the answer does not claim success and names the value', async () => {
  const t = await go(site(), F, [
    ['type_text', { element: 1, text: 'Max Mustermann' }],
    ['type_text', { element: 2, text: 'A1B2C3D4E5' }], ['click', { element: 3 }],
    ['finish', { answer: 'The appointment was booked successfully. Booking number B-21730.' }],
  ], { task: TASK });
  assert.ok(t.did.includes('click 3'), 'without any question or decline, the guard does not stop the step');
  assert.deepEqual(t.answer.facts.unsourced, ['Versichertennummer: A1B2C3D4E5']);
  assert.match(t.answer.text, /A1B2C3D4E5/);
  assert.doesNotMatch(t.answer.text, /booked successfully/);
  assert.match(t.answer.text, /B-21730/, 'the rest of the answer stays');
});

test('declines: "I don\'t have it" and its kind in the app\'s languages; a real value is no decline', () => {
  for (const s of [A1, A2, "I don't know", 'No.', 'Die habe ich leider nicht.', 'Hab ich gerade nicht zur Hand', 'Keine weiteren Angaben', 'weiß ich nicht',
    'No la tengo', 'Je ne l\'ai pas sous la main', 'Non ce l\'ho', 'Elimde yok', 'Não tenho', 'У меня нет',
    /* Arabic, Persian (escaped: scripts/check-languages.py) */ '\u0644\u064a\u0633 \u0644\u062f\u064a', '\u0646\u062f\u0627\u0631\u0645', '\u0627\u0637\u0644\u0627\u0639\u0627\u062a \u0628\u06cc\u0634\u062a\u0631\u06cc \u0646\u062f\u0627\u0631\u0645', '我没有', '持っていません', 'मेरे पास नहीं है']) {
    assert.equal(checks.declines(s), true, s);
  }
  for (const s of ['It is X123456789.', 'A1B2C3D4E5', 'Tuesday at 8:30, please', 'Yes', 'Max Mustermann']) assert.equal(checks.declines(s), false, s);
});
