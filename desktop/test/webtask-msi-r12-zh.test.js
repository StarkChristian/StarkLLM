// Web tasks: the twelfth MSI round (18 Dec 2026, Friday), zh and de, on local mock sites. Fake pages and a scripted model.
//  1. zh W02: "下周二 14:30": the model clicked "Nächste Woche" at once (22.12. 14:30 was free), and after "I have no more
//     information" it chose 29.12. 08:30 itself and booked it;
//  2. zh W01-W03: the date of birth typed as "1980-01-01" was rewritten by the app to "1980年1月1日" in a German form;
//  3. zh: a link taken out of the answer took the text after it ("（https://www.amazon.de/ap/signin），需要您..." -> "（");
//  4. zh W07: a phone number no page showed ("0800 111 0202") was not listed;
//  5. de/zh W17: Google's cookie page stayed after "decline"; the answer blamed the user and kept an empty "()".
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const checks = require('../webtask-checks');
const replies = require('../webtask-replies');
const { endText } = require('../webtask-texts');

const AT = Date.UTC(2026, 11, 18, 9, 0); // Friday 18 Dec 2026, 10:00 in Berlin
const ZONE = 'Europe/Berlin';
const TODAY = dates.dayIn(AT, ZONE);
const days = (texts, today = TODAY) => dates.taskDates(texts, today).map(dates.iso);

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
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label, ...(el.dateKind ? { dateKind: el.dateKind } : {}) }; },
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
const after = (llm, k) => said(llm.seen[k]);

// ── 1. zh W02 ──
const W1 = 'https://praxis.test/termine';
const W2 = 'https://praxis.test/termine?woche=2';
const OK = 'https://praxis.test/gebucht';
const praxis = () => ({
  [W1]: { title: 'Termine', text: 'Mo 21.12. | Di 22.12. 08:30 frei, 14:30 frei | Mi 23.12.', elements: [
    { i: 1, role: 'link', label: 'Nächste Woche', nav: true, go: W2 },
    { i: 2, role: 'button', label: '08:30', context: 'Di 22.12.' },
    { i: 3, role: 'button', label: '14:30', context: 'Di 22.12.' }] },
  [W2]: { title: 'Termine', text: 'Mo 28.12. | Di 29.12. 08:30 frei', elements: [
    { i: 1, role: 'link', label: 'Vorherige Woche', nav: true, go: W1 },
    { i: 4, role: 'button', label: '08:30', context: 'Di 29.12.' },
    { i: 5, role: 'button', label: 'Termin buchen', form: true, submits: true, post: true, go: OK }] },
  [OK]: { title: 'Gebucht', text: 'Ihr Termin B-53765 ist gebucht.', elements: [] },
});
const W02 = '请帮我预约下周二14:30的门诊，姓名 Max Muster。';

test('W02: "next Tuesday" in five languages is 22.12. on Friday 18.12.; "下周二" said on a Monday is the Tuesday of the week after', () => {
  for (const t of [W02, 'Termin nächsten Dienstag um 14:30', 'next Tuesday at 14:30', '\u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621 \u0627\u0644\u0642\u0627\u062f\u0645 14:30',
    '\u0633\u0647\u200c\u0634\u0646\u0628\u0647 \u0622\u06cc\u0646\u062f\u0647 \u0633\u0627\u0639\u062a 14:30', '来週火曜日 14:30']) {
    assert.deepEqual(days([t]), ['2026-12-22'], t);
    assert.deepEqual(dates.taskTimes([t]), ['14:30'], t);
  }
  const monday = dates.dayIn(Date.UTC(2026, 11, 21, 9), ZONE);
  assert.deepEqual(days(['下周二'], monday), ['2026-12-29']);
  assert.deepEqual(days(['next Tuesday'], monday), ['2026-12-22'], 'the first Tuesday after today, as before');
  assert.match(dates.todayLine('Chinese', Date.UTC(2026, 11, 21, 9), ZONE, '下周二'), /Tuesday = .*\(2026-12-29\)/);
  // a range or a guess is no exact time: no time guard
  for (const t of ['ab 14 Uhr', 'between 14:00 and 16:00', '14:30-15:30', '下午两点以后', '14点左右']) assert.deepEqual(dates.taskTimes([t]), [], t);
  assert.deepEqual(dates.taskTimes(['下午2点半']), ['14:30']);
  assert.deepEqual(dates.taskTimes(['geboren 01.01.1980, Freitag um 19 Uhr']), ['19:00']);
});

test('W02: "Nächste Woche" while the page shows 22.12. 14:30 is not clicked; the 14:30 slot is', async () => {
  const t = await go(praxis(), W1, [['click', { element: 1 }], ['click', { element: 3 }]], { task: W02 });
  assert.deepEqual(t.did, ['click 3']);
  assert.match(after(t.llm, 1), /"Nächste Woche" was NOT clicked: this page shows 2026-12-22 and 14:30/);
});

test('W02: after "I have no more information" no other week and no other time is chosen; the end is honest', async () => {
  const q = '22.12. 14:30 不可用。要预约 29.12. 08:30 吗？';
  const t = await go(praxis(), W1, [['click', { element: 1 }], ['click', { element: 1 }], ['ask_user', { question: q }], ['click', { element: 4 }],
    ['finish', { answer: '22.12. 14:30 不可用，我没有预约其他时间。' }]],
  { task: W02, answer: (x) => (x.type === 'question' ? { ok: true, text: '我没有更多信息了' } : { ok: true }) });
  assert.deepEqual(t.did, ['click 1'], 'the second try goes on to the next week; 29.12. 08:30 is not chosen');
  assert.equal(t.asked.filter((x) => x.type === 'confirm').length, 0, 'no confirm card for a booking of another day');
  assert.match(after(t.llm, 3), /on the day and at the time the task names, never another day or time/);
  assert.match(after(t.llm, 4), /is on 2026-12-29, but the task asks for 2026-12-22\. It was NOT chosen/);
  assert.equal(t.r.status, 'done');
});

test('W02: the time guard: another time on the wanted day is refused; a yes to an offered time allows it', async () => {
  const no = await go(praxis(), W1, [['click', { element: 2 }]], { task: W02 });
  assert.deepEqual(no.did, []);
  assert.match(after(no.llm, 1), /is at 08:30, but the task asks for 14:30 on 2026-12-22\. It was NOT chosen/);
  const yes = await go(praxis(), W1, [['ask_user', { question: '14:30 已满，08:30 可以吗？' }], ['click', { element: 2 }]],
    { task: W02, answer: (x) => (x.type === 'question' ? { ok: true, text: '可以' } : { ok: true }) });
  assert.deepEqual(yes.did, ['click 2']);
  const range = await go(praxis(), W1, [['click', { element: 2 }]], { task: '请帮我预约下周二14点以前的门诊。' });
  assert.deepEqual(range.did, ['click 2'], 'a range names no exact time');
});

// ── 2. the date of birth on a German form ──
const F = 'https://praxis.test/anmeldung';
const form = (label = 'Geburtsdatum *', text = 'Termin Di 22.12. 14:30') => ({ [F]: { title: 'Anmeldung', text, elements: [
  { i: 1, role: 'textbox', label, form: true }, { i: 2, role: 'button', label: 'Weiter', form: true }] } });

test('birth date: written the way the German page writes dates, never in the chat language\'s way (zh, ja, ar, fa)', async () => {
  for (const [task, language] of [
    ['请预约下周二14:30，Max Muster，出生日期 1980年1月1日。', 'Chinese'],
    ['来週火曜日 14:30 に予約してください。Max Muster、生年月日 1980年1月1日。', 'Japanese'],
    ['\u0627\u062d\u062c\u0632 \u0645\u0648\u0639\u062f\u0627 \u064a\u0648\u0645 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621 \u0627\u0644\u0642\u0627\u062f\u0645 14:30 \u0644\u0640 Max Muster\u060c \u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u064a\u0644\u0627\u062f \u0661\u0669\u0668\u0660-\u0660\u0661-\u0660\u0661', 'Arabic'],
    ['\u0628\u0631\u0627\u06cc Max Muster \u0646\u0648\u0628\u062a \u0628\u06af\u06cc\u0631\u060c \u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f 1980-01-01', 'Persian']]) {
    const t = await go(form(), F, [['type_text', { element: 1, text: '1980-01-01' }]], { task, language });
    assert.deepEqual(t.did, ['type 1 01.01.1980'], language);
  }
  // the field's own hint counts first, then the dates of the page, then its language
  assert.equal(dates.pageDateStyle({ label: 'Geburtsdatum (JJJJ-MM-TT)' }, null, { text: 'Termin Di 22.12.', elements: [] }), 'iso');
  assert.equal(dates.pageDateStyle({ label: 'Date of birth (MM/DD/YYYY)' }, null, null), 'mdy');
  assert.equal(dates.pageDateStyle({ label: 'Geburtsdatum' }, null, { title: 'Terminbuchung', text: 'Bitte wählen Sie einen Termin in unserer Praxis', elements: [] }), 'dot');
  assert.equal(dates.givenDate('1980-01-01', '出生日期 1980年1月1日', TODAY, ''), '', 'no style known: never the CJK spelling');
  assert.equal(dates.givenDate('1980年1月1日', '出生日期 1980年1月1日', TODAY, 'dot'), '01.01.1980');
  assert.equal(dates.givenDate('01.01.1980', 'born 01.01.1980', TODAY, 'iso'), '1980-01-01');
  // an <input type=date> takes ISO (webtask-dates fieldValue), as before
  assert.equal(dates.fieldValue('date', '1980年1月1日', TODAY), '1980-01-01');
});

// ── 3. links in Chinese, Japanese and Arabic text ──
test('a link taken out of the answer leaves the text around it (zh, ja, ar); empty brackets go too', () => {
  const visited = new Set(['example.com']);
  const fixed = (answer) => replies.fix(answer, { visited, urls: new Set(), seenNumbers: new Set(), language: 'Chinese' }).answer;
  assert.equal(fixed('请登录（https://www.amazon.de/ap/signin），需要您的密码。'), '请登录，需要您的密码。');
  assert.equal(fixed('リンクhttps://www.amazon.de/ap/signinを開いてください。'), 'リンクを開いてください。');
  assert.equal(fixed('\u0627\u0644\u0631\u0627\u0628\u0637 https://www.amazon.de/ap/signin\u060c \u062b\u0645 \u0633\u062c\u0644 \u0627\u0644\u062f\u062e\u0648\u0644.'), '\u0627\u0644\u0631\u0627\u0628\u0637\u060c \u062b\u0645 \u0633\u062c\u0644 \u0627\u0644\u062f\u062e\u0648\u0644.');
  assert.equal(fixed('Bitte lehnen Sie ab (https://consent.google.com/ml?x=1). Danke.'), 'Bitte lehnen Sie ab. Danke.');
  assert.equal(fixed('链接【https://a.example.net/x】已删除 [](https://b.example.net/y)。'), '链接已删除。');
  assert.deepEqual(replies.linksNotSeen('见 https://de.wikipedia.org/wiki/Köln。', new Set()), ['https://de.wikipedia.org/wiki/Köln'], 'accents stay in a path');
  assert.equal(replies.withoutEmptyBrackets('Text () mehr （） [ ] ok'), 'Text mehr ok');
});

// ── 4. zh W07: a phone number no page showed ──
test('W07: a phone number no page showed is listed as a whole, in every language; one a page showed is not', async () => {
  const seen = checks.numbersIn('Öffnungszeiten 08:00 bis 20:00, Filiale 111, Zimmer 020', new Set());
  for (const text of ['客服电话0800 111 0202。', '（https://www.example.com/hilfe）客服电话：0800 111 0202，周一至周五',
    'Rufen Sie 0800-111-0202 an.', '\u0627\u062a\u0635\u0644 \u0628\u0627\u0644\u0631\u0642\u0645 \u0660\u0668\u0660\u0660 \u0661\u0661\u0661 \u0660\u0662\u0660\u0662', '電話：０８００ １１１ ０２０２']) {
    assert.deepEqual(checks.unseenNumbers(text, seen), ['0800 111 0202'].map((x) => (text.includes('-') ? '0800-111-0202' : x)), text);
  }
  assert.deepEqual(checks.unseenNumbers('Rufen Sie 0800 111 0202 an.', checks.numbersIn('Hotline: +49 800 1110202', new Set())), [], 'the same number with the country code');
  assert.deepEqual(checks.unseenNumbers('请拨打 138 0013 8000', new Set()), ['138 0013 8000']);
  assert.deepEqual(checks.unseenNumbers('Am 22.12.2026 um 14:30', checks.numbersIn('22.12.2026 14:30', new Set())), [], 'a date and a time are no phone number');
  const P = 'https://bank.test/kontakt';
  const t = await go({ [P]: { title: 'Kontakt', text: 'Schreiben Sie uns über das Formular. Mo-Fr 08:00-20:00.', elements: [] } }, P,
    [['finish', { answer: '您可以拨打客服电话0800 111 0202（周一至周五 08:00-20:00）。' }]], { task: '银行的客服电话是多少？' });
  assert.deepEqual(t.answer.facts.unverified, ['0800 111 0202']);
});

// ── 5. de/zh W17: Google's cookie page ──
const G = 'https://consent.google.com/ml?continue=https://www.google.com/';
const google = () => ({ [G]: { title: 'Bevor Sie zu Google weitergehen', text: 'Wir verwenden Cookies und Daten', elements: [
  { i: 1, role: 'button', label: 'Alle ablehnen', consent: true }, { i: 2, role: 'button', label: 'Alle akzeptieren', consent: true }] } });

test('W17: a cookie page that stays after "decline" twice ends with a neutral, true text; the user is not asked about it again', async () => {
  const click1 = ['click', { element: 1 }];
  const t = await go(google(), G, [click1, click1, click1, click1], { task: 'Suche Flüge nach Rom', language: 'German', cookies: 'necessary' });
  assert.deepEqual(t.did, ['click 1', 'click 1']);
  assert.deepEqual(t.asked, [], 'no hand-off, no question');
  assert.equal(t.r.status, 'error');
  assert.equal(t.r.error, 'Die Cookie-Seite von consent.google.com hat die Aufgabe nach „Alle ablehnen“ nicht weitergehen lassen.');
  assert.doesNotMatch(t.r.error, /keine Auswahl|Sie haben/);
  for (const language of ['Chinese', 'Arabic', 'Persian', 'Japanese', 'Turkish']) {
    const out = endText(language, 'The cookie page of consent.google.com did not let the task continue after "Reject all" was clicked.');
    assert.match(out, /consent\.google\.com/);
    assert.match(out, /Reject all/);
    assert.doesNotMatch(out, /The cookie page/, language);
  }
});
