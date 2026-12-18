// Web tasks: the thirteenth MSI round, second part (18 Dec 2026, Friday, from source on ab60d254). Fake pages and a scripted model.
//  1. zh W07: a phone number no page showed ("0800 111 0 111", in reality a crisis line) stood in the answer as the
//     "pharmacy hotline", only listed under it: it is taken out of the answer now, in every language, and still listed;
//  2. zh W02: "下周二 上午" (next Tuesday morning, 22.12.): "Nächste Woche" was not refused although 22.12. 14:30 was free
//     (the page's text put the times under the day, the buttons had none), and 29.12. 08:30 passed as "a Tuesday";
//  3. zh W17: "try again around November 2026", written in December 2026: a retry at a time that is over goes.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');
const { phoneRemovedText } = require('../webtask-texts');

const AT = Date.UTC(2026, 11, 18, 9, 0); // Friday 18 Dec 2026, 10:00 in Berlin
const ZONE = 'Europe/Berlin';
const TODAY = dates.dayIn(AT, ZONE);

function fakeSite(pages, start) {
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
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'ok' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'Chinese', ...more } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e),
    ask: async (q) => { asked.push(q); return answer(q); }, ...more });
  return { r, did: browser.did, asked, events, llm, answer: events.find((e) => e.type === 'answer') };
}

// ── 1. zh W07: a phone number no page showed is taken out of the answer ──
const fixed = (answer, language, seen = new Set()) => replies.fix(answer, { visited: new Set(['https://apotheke.test/']), urls: new Set(), seenNumbers: seen, language, today: TODAY });

test('W07: "0800 111 0 111" (a single-digit group) is one phone number', () => {
  assert.deepEqual(checks.phonesNotSeen('药房热线：0800 111 0 111（免费）', new Set()).map((p) => p.text), ['0800 111 0 111']);
  assert.deepEqual(checks.unseenNumbers('Hotline 0800 111 0 111.', new Set()), ['0800 111 0 111']);
  assert.deepEqual(checks.phonesNotSeen('Hotline 0800 111 0 111', checks.numbersIn('Telefon: 0800 1110111', new Set())), [], 'the same number in other groups');
});

test('W07: a phone number no page showed is removed from the answer in zh, de, en, ar, and still listed', () => {
  const cases = [
    ['Chinese', '药房热线：0800 111 0 111（免费），营业时间见网站。', '药房热线：（号码已删除：没有任何页面显示过该号码）（免费），营业时间见网站。'],
    ['German', 'Die Apotheken-Hotline ist 0800 111 0 111 (kostenlos).', 'Die Apotheken-Hotline ist (Nummer entfernt: Keine Seite hat sie gezeigt) (kostenlos).'],
    ['English', 'Call the pharmacy hotline [0800 111 0 111](tel:08001110111) today.', 'Call the pharmacy hotline (number removed: no page showed it) today.'],
    ['Arabic', '\u0627\u0644\u062e\u0637 \u0627\u0644\u0633\u0627\u062e\u0646 \u0644\u0644\u0635\u064a\u062f\u0644\u064a\u0629 (\u0660\u0668\u0660\u0660 \u0661\u0661\u0661 \u0660 \u0661\u0661\u0661).',
      `\u0627\u0644\u062e\u0637 \u0627\u0644\u0633\u0627\u062e\u0646 \u0644\u0644\u0635\u064a\u062f\u0644\u064a\u0629 (${phoneRemovedText('Arabic', true)}).`],
  ];
  for (const [language, answer, want] of cases) {
    const out = fixed(answer, language);
    assert.equal(out.answer, want, language);
    assert.deepEqual(out.unverified, ['0800 111 0 111'], language);
    assert.doesNotMatch(out.answer, /0800|\u0660\u0668\u0660\u0660|tel:/, language);
  }
  assert.notEqual(phoneRemovedText('Arabic'), phoneRemovedText('English'));
});

test('W07: a phone number a page showed stays; prices and times no page showed stay in the text and are listed as before', () => {
  assert.equal(fixed('Die Hotline ist 0800 111 0 111.', 'German', checks.numbersIn('Hotline: 0800 111 0 111', new Set())), null);
  const t = 'Die Packung kostet 12,99 € und die Apotheke öffnet um 08:30.';
  assert.equal(fixed(t, 'German'), null);
  assert.deepEqual(checks.unseenNumbers(t, new Set()), ['12,99', '08:30']);
});

test('W07: in a task, the answer the app shows has no made-up phone number; facts.unverified lists it', async () => {
  const P = 'https://apotheke.test/notdienst';
  const t = await go({ [P]: { title: 'Notdienst', text: 'Apotheken-Notdienst: Mo-Fr 08:00-20:00. Adresse: Hauptstr. 5', elements: [] } }, P,
    [['finish', { answer: '药房热线：0800 111 0 111（周一至周五 08:00-20:00）。' }]], { task: '附近药房的值班电话是多少？' });
  assert.doesNotMatch(t.answer.text, /0800 111 0 111/);
  assert.match(t.answer.text, /号码已删除/);
  assert.match(t.answer.text, /08:00-20:00/, 'the hours a page showed stay');
  assert.deepEqual(t.answer.facts.unverified, ['0800 111 0 111']);
});

// ── 2. zh W02: next Tuesday morning; the slot buttons carry only the time or the weekday ──
const W1 = 'https://praxis.test/termine';
const W2 = 'https://praxis.test/termine?woche=2';
const OK = 'https://praxis.test/gebucht';
const praxis = () => ({
  [W1]: { title: 'Termine', text: 'Woche 21.12.2026 | Mo 21.12. ausgebucht | Di 22.12. 14:30 frei | Mi 23.12. ausgebucht', elements: [
    { i: 1, role: 'link', label: 'Nächste Woche', nav: true, go: W2 },
    { i: 3, role: 'button', label: '14:30', context: 'Di' },
    { i: 5, role: 'button', label: 'Termin buchen', form: true, submits: true, post: true, go: OK }] },
  [W2]: { title: 'Termine', text: 'Woche 28.12.2026 | Mo 28.12. ausgebucht | Di 29.12. 08:30 frei', elements: [
    { i: 1, role: 'link', label: 'Vorherige Woche', nav: true, go: W1 },
    { i: 4, role: 'button', label: '08:30', context: 'Di' },
    { i: 6, role: 'textbox', label: 'Name', form: true },
    { i: 5, role: 'button', label: 'Termin buchen', form: true, submits: true, post: true, go: OK }] },
  [OK]: { title: 'Gebucht', text: 'Vielen Dank! Ihr Termin ist bestätigt.', elements: [] },
});
const MORNING = '请帮我预约下周二 上午的门诊，姓名 Max Muster。';

test('W02 (zh): replay: "Nächste Woche" is refused while the page text shows a free time on 22.12.; the Tuesday after (29.12.) is refused; nothing is booked', async () => {
  assert.deepEqual(dates.taskDates([MORNING], TODAY).map(dates.iso), ['2026-12-22']);
  const pages = praxis();
  pages[W2].elements[1].chosen = true; // the page keeps the first free slot of its week chosen
  const t = await go(pages, W1, [
    ['click', { element: 1 }], // refused: 22.12. shows 14:30 free
    ['click', { element: 1 }], // the model insists (once per page, as before): to the week of the 29th
    ['click', { element: 4 }], // "Di 08:30" of the 29th: refused, it is no slot on 22.12.
    ['type_text', { element: 6, text: 'Max Muster' }],
    ['click', { element: 5 }], // the form holds "Di 08:30" of the 29th: refused
    ['finish', { answer: '没有预约。' }],
  ], { task: MORNING });
  assert.match(said(t.llm.seen[5]), /"Termin buchen" is on 2026-12-29, but the task asks for 2026-12-22/);
  assert.match(said(t.llm.seen[1]), /"Nächste Woche" was NOT clicked: this page shows 2026-12-22 with free times/);
  assert.match(said(t.llm.seen[3]), /"08:30" is on 2026-12-29, but the task asks for 2026-12-22\. It was NOT chosen/);
  assert.ok(!t.did.includes('click 4'), 'the slot of the 29th is not clicked');
  assert.ok(!t.did.includes('click 5'), 'nothing is booked');
  assert.equal(t.asked.filter((q) => q.type === 'confirm').length, 0, 'no confirm card for the 29th');
});

test('W02 (zh): the 29th is taken only after the user named it in an answer', async () => {
  const t = await go(praxis(), W2, [['ask_user', { question: '22.12. 只有 14:30。要 29.12. 08:30 吗？' }], ['click', { element: 4 }]],
    { task: MORNING, answer: (q) => (q.type === 'question' ? { ok: true, text: '好的，29.12. 08:30' } : { ok: true }) });
  assert.deepEqual(t.did, ['click 4']);
});

test('W02: a full wanted day in the page text still lets the model move on ("Friday fully booked")', async () => {
  const pages = praxis();
  pages[W1].text = 'Woche 21.12.2026 | Mo 21.12. ausgebucht | Di 22.12. 14:30 ausgebucht | Mi 23.12. 09:00 frei';
  pages[W1].elements = pages[W1].elements.filter((e) => e.i !== 3);
  const t = await go(pages, W1, [['click', { element: 1 }]], { task: MORNING });
  assert.deepEqual(t.did, ['click 1']);
});

// The page of the MSI test (18 Dec 2026, 32044882): taken and free times in one column, the day only in the link's address
test('W02: "Nächste Woche" is refused while one time of the wanted day is free among taken ones; a range or a full day is not free', async () => {
  const moves = async (day) => {
    const pages = praxis();
    pages[W1].text = `Montag, 21.12.2026 08:00 belegt Dienstag, 22.12.2026 ${day} Mittwoch, 23.12.2026 08:30 frei`;
    pages[W1].elements = pages[W1].elements.filter((e) => e.i !== 3);
    return (await go(pages, W1, [['click', { element: 1 }]], { task: MORNING })).did;
  };
  assert.deepEqual(await moves('08:00 belegt 11:15 belegt 14:30 frei 15:00 belegt'), [], 'refused');
  assert.deepEqual(await moves('08:00 belegt 14:30 belegt'), ['click 1']);
  assert.deepEqual(await moves('08:00-11:30 belegt'), ['click 1']);
  assert.deepEqual(await moves('ausgebucht 08:00 14:30'), ['click 1']);
});

test('W02: a slot "08:30 frei" whose address says Wednesday 23.12. is refused, also when the page shows the wanted Tuesday; the Tuesday slot is taken', async () => {
  const pages = praxis();
  const slot = (i, at) => ({ i, role: 'link', label: `${at.slice(11)} frei`, nav: true, href: `https://praxis.test/daten?slot=${at}` });
  pages[W1].elements = [slot(3, '2026-12-22T14:30'), slot(4, '2026-12-23T08:30')];
  for (const task of [MORNING, 'Buche mir einen Termin am nächsten Dienstag, 22.12.2026, für Max Muster.']) {
    const t = await go(pages, W1, [['click', { element: 4 }], ['click', { element: 3 }]], { task, language: 'German' });
    assert.match(said(t.llm.seen[1]), /"08:30 frei" is on 2026-12-23, but the task asks for 2026-12-22/);
    assert.deepEqual(t.did, ['click 3']);
  }
});

// ── 3. zh W17: a retry at a time that is over ──
test('W17: a sentence that proposes to try again in a month that is over is removed; a future one stays', () => {
  assert.equal(fixed('目前没有找到合适的航班。建议在2026年11月左右再试。祝您旅途愉快！', 'Chinese').answer, '目前没有找到合适的航班。祝您旅途愉快！');
  assert.equal(fixed('No seats are left. Please try again around November 2026. Good luck.', 'English').answer, 'No seats are left. Good luck.');
  assert.equal(fixed('Keine Plätze frei. Versuchen Sie es im Januar 2027 erneut.', 'German'), null, 'a month to come stays');
  assert.equal(fixed('Im November 2026 war der Flug billiger. Keine Plätze frei.', 'German'), null, 'a past month without a retry stays');
  assert.equal(dates.namesPast('\u0661\u0661/2026', TODAY), true);
  assert.equal(dates.namesPast('am 24.12.', TODAY), false);
});
