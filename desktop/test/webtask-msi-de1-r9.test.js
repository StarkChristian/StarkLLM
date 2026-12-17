// Web tasks: the ninth MSI round (17 Dec 2026, real app on signed 0127db4e). C-LOST a click that did not arrive in a
// covered window (13 of 34 tasks); A1 "nothing was looked up" on an answer that only asks; W02 an offer instead of a
// question at the end of a booking answer. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { runTask } = require('../webtask-core');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');
const { CLICK_LOST_END, CLICK_LOST_PLAIN, nothingReadText } = require('../webtask-texts');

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
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'English' } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e), ask: async (q) => { asked.push(q); return answer(q); } });
  return { r, did: browser.did, asked, llm, answer: events.find((e) => e.type === 'answer') };
}

const after = (llm, k) => said(llm.seen[k]);
const BOOK = 'https://praxis.example/termin';
const bookPage = () => ({ [BOOK]: { title: 'Termin', text: 'Do 17.12. 14:30 frei.', elements: [{ i: 1, role: 'button', label: 'Termin buchen 14:30' }] } });
async function lost(covered) {
  const pages = bookPage();
  const browser = fakeSite(pages, BOOK);
  let tries = 0;
  browser.click = async () => { tries++; throw Object.assign(new Error(`the click did not reach the page and nothing was pressed${covered ? '; the browser window is minimised or hidden' : ''}`), { code: 'CLICK_LOST', covered }); };
  const llm = script(['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }]);
  const events = [];
  const r = await runTask({ task: 'Look at praxis.example/termin and tell me what the button does.', language: 'English', browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e), ask: async () => ({ ok: true }) });
  return { r, tries, events };
}

test('C-LOST: a window that is shown gets the neutral end text, never "covered or minimised"', async () => {
  const { r, tries } = await lost(false);
  assert.equal(tries, 2);
  assert.equal(r.status, 'error');
  assert.equal(r.answer || r.error || r.text, CLICK_LOST_PLAIN);
  assert.doesNotMatch(CLICK_LOST_PLAIN, /covered|minimised/);
});

test('C-LOST: a minimised or hidden window keeps the text that says so', async () => {
  const { r } = await lost(true);
  assert.equal(r.answer || r.error || r.text, CLICK_LOST_END);
  assert.match(CLICK_LOST_END, /minimised/);
});

test('C-LOST: occlusion off (merged into disable-features), task views not throttled, one in-page click on the same element', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(src, /appendSwitch\('disable-features', \[app\.commandLine\.getSwitchValue\('disable-features'\), 'CalculateNativeWinOcclusion'\]/);
  assert.match(src, /setBackgroundThrottling\(false\); \/\/ a covered task tab keeps working/);
  const at = src.indexOf("window.__starkllm.clickArrived()");
  const part = src.slice(at, at + 900);
  // the fallback clicks element i (the one the gates checked), and the step's hold still decides
  assert.match(part, /clickedInPage\(wc, i, before\)/); // clickHere(i) of the same element (owner demo, D3: a page that went on counts)
  assert.match(part, /win\.isMinimized\(\) \|\| !win\.isVisible\(\)/);
  assert.match(part, /step\.settled\(\)\)\.refused/);
});

test('A1 (W15 en): an answer that only asks for the restaurant name is kept, not replaced by "nothing was looked up"', () => {
  const visited = new Set();
  const ask = 'To look this up I need the name of the restaurant. Which restaurant do you mean?';
  const need = 'I need the name of the restaurant to find its opening hours.';
  for (const answer of [ask, need]) {
    assert.equal(replies.judge(answer, { visited, asked: new Set(), language: 'English' }), null, answer);
    assert.equal(replies.fix(answer, { visited, urls: new Set(), seenNumbers: new Set(), language: 'English' }), null, answer);
  }
  // figures or a finding with no page read: still replaced
  const made = 'The restaurant is open until 22:00 and a main course costs 18 EUR.';
  assert.equal(replies.judge(made, { visited, asked: new Set(), language: 'English' }).kind, 'unread');
  assert.equal(replies.fix(made, { visited, urls: new Set(), seenNumbers: new Set(), language: 'English' }).answer, nothingReadText('English'));
  assert.equal(checks.statesFacts('I found the restaurant on its own website.'), true);
  assert.equal(checks.statesFacts('Ich habe das Restaurant gefunden.'), true);
  assert.equal(checks.statesFacts('Welches Restaurant meinen Sie?'), false);
});

test('W02 (en): "If you would like, I can book the 14:30 slot" in a booking task goes to ask_user', async () => {
  const offer = 'The only free slot on Thursday is 14:30. If you would like, I can book the 14:30 slot.';
  const t = await go(bookPage(), BOOK, [['finish', { answer: offer }], ['ask_user', { question: 'Shall I book Thursday 14:30?' }], ['finish', { answer: 'Nothing was booked.' }]],
    { task: 'Book an appointment at praxis.example/termin on Thursday afternoon.', answer: () => ({ ok: true, answer: 'No' }) });
  assert.match(after(t.llm, 1), /Ask it with ask_user now/);
  assert.notEqual(t.answer && t.answer.text, 'The only free slot on Thursday is 14:30. If you would like, I can book the 14:30 slot.'); // the offer did not end the task
});

test('W02: offers in other languages count, plain statements do not', () => {
  for (const s of ['Soll ich den Termin um 14:30 buchen.', 'Wenn Sie m\u00f6chten, kann ich den Termin um 14:30 buchen.', 'Si lo desea, puedo reservar a las 14:30.',
    'Si vous le souhaitez, je peux r\u00e9server 14 h 30.', 'Isterseniz 14:30 i\u00e7in rezervasyon yapabilirim.',
    '\u0627\u06af\u0631 \u0645\u0627\u06cc\u0644 \u0628\u0627\u0634\u06cc\u062f\u060c \u0633\u0627\u0639\u062a \u06f1\u06f4:\u06f3\u06f0 \u0631\u0627 \u0631\u0632\u0631\u0648 \u0645\u06cc\u200c\u06a9\u0646\u0645.']) {
    assert.equal(checks.offersAtEnd(s), true, s);
  }
  for (const s of ['The appointment on Thursday at 14:30 was booked.', 'Der Termin wurde gebucht.']) assert.equal(checks.offersAtEnd(s), false, s);
});
