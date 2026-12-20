// Web tasks and cookie banners: the user's own choice decides which button of a banner is pressed, not the AI model.
// The first banner asks once; the answer is stored for all sites and can be changed under Settings > Privacy and permissions.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { runTask, cookieKind, cookieSetting, systemPrompt } = require('../webtask-core');
const { cookieButton } = require('../webtask-words');
const { readSettings, writeCookies } = require('../webtask-settings');

const URL0 = 'https://news.example/';
function site(elements) {
  const clicks = [];
  return {
    clicks,
    hasPage: () => true,
    address: () => URL0,
    async open() {},
    async snapshot() { return { url: URL0, title: 'News', elements, text: 'We use cookies.', more: false }; },
    async click(i) { clicks.push(i); return {}; },
    async focusInfo() { return {}; },
    async type() { return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async read() { return ''; },
  };
}
const script = (...calls) => async () => {
  const c = calls.shift();
  return c ? { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] } : { content: 'no more steps' };
};
async function run(elements, calls, { cookies, lookOnly = false, answer = () => ({ ok: true }) } = {}) {
  const browser = site(elements);
  const asked = [];
  const saved = [];
  const r = await runTask({ task: 'What is the first headline?', browser, llm: script(...calls, ['finish', { answer: 'done' }]), cookies, lookOnly,
    saveCookies: (c) => saved.push(c), ask: async (q) => { asked.push(q); return answer(q); } });
  return { clicks: browser.clicks, asked, saved, r };
}
const choose = (choice) => (q) => (q.type === 'cookies' ? { ok: true, choice } : { ok: true });
const btn = (i, label, more = {}) => ({ i, role: 'button', label, consent: true, ...more });
const BANNER = [btn(1, 'Accept all'), btn(2, 'Reject all'), btn(3, 'Cookie settings')];

const ACCEPT = {
  en: ['Accept all', 'Accept all cookies', 'Allow all', 'I agree', 'Got it', 'OK'], de: ['Alle akzeptieren', 'Zustimmen', 'Alle zulassen', 'Einverstanden'],
  es: ['Aceptar todo', 'Aceptar todas las cookies', 'Permitir todas'], fr: ['Tout accepter', "J'accepte", 'Autoriser tous les cookies'],
  it: ['Accetta tutti', 'Accetto', 'Acconsento'], tr: ['Tümünü kabul et', 'Kabul ediyorum', 'İzin ver'],
  ar: ['\u0642\u0628\u0648\u0644 \u0627\u0644\u0643\u0644', '\u0645\u0648\u0627\u0641\u0642', '\u0627\u0644\u0633\u0645\u0627\u062d \u0644\u0644\u0643\u0644'],
  fa: ['\u067e\u0630\u06cc\u0631\u0641\u062a\u0646 \u0647\u0645\u0647', '\u0645\u0648\u0627\u0641\u0642\u0645', '\u0642\u0628\u0648\u0644'],
  zh: ['全部接受', '同意', '允许所有 Cookie'], ja: ['すべて同意する', '同意する', 'すべて許可'],
};
const DECLINE = {
  en: ['Reject all', 'Only necessary', 'Deny', 'Disagree and close', 'Accept necessary cookies', 'Decline optional cookies', 'Continue without accepting'],
  de: ['Alle ablehnen', 'Nur notwendige Cookies', 'Nur notwendige akzeptieren', 'Nicht zustimmen', 'Nur erforderliche Cookies zulassen'],
  es: ['Rechazar todo', 'Solo necesarias', 'Aceptar solo las necesarias'], fr: ['Tout refuser', 'Continuer sans accepter', 'Refuser et fermer'],
  it: ['Rifiuta tutto', 'Solo necessari', 'Continua senza accettare'], tr: ['Tümünü reddet', 'Yalnızca gerekli çerezler', 'Kabul etme'],
  ar: ['\u0631\u0641\u0636 \u0627\u0644\u0643\u0644', '\u0627\u0644\u0636\u0631\u0648\u0631\u064a\u0629 \u0641\u0642\u0637'],
  fa: ['\u0631\u062f \u0647\u0645\u0647', '\u0641\u0642\u0637 \u0636\u0631\u0648\u0631\u06cc'],
  zh: ['全部拒绝', '仅必要', '不同意'], ja: ['すべて拒否', '必要なもののみ', '同意しない'],
};

test('the words of a cookie banner in ten languages: accepting, declining, and neither', () => {
  for (const [code, labels] of Object.entries(ACCEPT)) for (const l of labels) assert.strictEqual(cookieButton(l), 'accept', `${code} ${l}`);
  for (const [code, labels] of Object.entries(DECLINE)) for (const l of labels) assert.strictEqual(cookieButton(l), 'decline', `${code} ${l}`);
  for (const l of ['Cookie settings', 'Manage preferences', 'Privacy policy', 'Mehr erfahren', 'Einstellungen', 'Save preferences', 'Paramétrer', '']) assert.strictEqual(cookieButton(l), '', l);
});

test('only a button inside a cookie banner has a kind; the name a consent tool gives it counts when its words say nothing', () => {
  assert.strictEqual(cookieKind({ role: 'button', label: 'Accept all' }), '');
  assert.strictEqual(cookieKind(btn(1, 'Accept all')), 'accept');
  assert.strictEqual(cookieKind(btn(1, '✕', { cookies: 'decline' })), 'decline');
  assert.strictEqual(cookieKind(btn(1, 'Weiter', { cookies: 'accept' })), 'accept');
  // words that accept win over a name that says "decline"
  assert.strictEqual(cookieKind(btn(1, 'Accept all', { cookies: 'decline' })), 'accept');
  assert.strictEqual(cookieKind(btn(1, 'Reject', { also: ['Accept all'] })), 'accept');
});

test('the first banner a task meets: the user is asked once, before the model goes on, and the answer is stored', async () => {
  for (const [choice, pressed] of [['accept', 1], ['necessary', 2]]) {
    // the model clicks the other button each time: the user's answer decides
    const other = pressed === 1 ? 2 : 1;
    const { clicks, asked, saved } = await run(BANNER, [['click', { element: other }], ['click', { element: other }]], { answer: choose(choice) });
    // a banner that is still there after a press is pressed once more (its own bound, not the loop guard: MSI test
    // 16 Dec 2026, webtask-msi-de1.test.js); the user's answer decides which button, each time
    assert.deepStrictEqual(clicks, [pressed, pressed], choice);
    assert.deepStrictEqual(asked.map((q) => [q.type, q.text, q.extra.decline, q.extra.accept]), [['cookies', 'news.example', true, true]], choice);
    assert.deepStrictEqual(saved, [choice]);
  }
});

test('the question comes also when the model does not touch the banner, and a page without a banner asks nothing', async () => {
  const met = await run([...BANNER, { i: 4, role: 'link', label: 'More news', nav: true }], [['click', { element: 4 }]], { answer: choose('necessary') });
  assert.deepStrictEqual([met.clicks, met.asked.map((q) => q.type), met.saved], [[4], ['cookies'], ['necessary']]);
  const none = await run([{ i: 1, role: 'link', label: 'Reject', nav: true }, { i: 2, role: 'link', label: 'More news', nav: true }], [['click', { element: 2 }]]);
  assert.deepStrictEqual([none.clicks, none.asked.length, none.saved], [[2], 0, []]);
});

test('a question that is not answered stores nothing and leaves the banner alone; the task is asked once', async () => {
  const { clicks, asked, saved } = await run(BANNER, [['click', { element: 1 }], ['click', { element: 2 }]], { answer: () => ({ ok: false }) });
  assert.deepStrictEqual([clicks, asked.length, saved], [[], 1, []]);
});

test('stored "only necessary": the declining button is pressed whatever the model clicked, in ten languages, never a question', async () => {
  for (const code of Object.keys(ACCEPT)) {
    for (const decline of DECLINE[code]) {
      const { clicks, asked, saved } = await run([btn(1, ACCEPT[code][0]), btn(2, decline), btn(3, 'Cookie settings')], [['click', { element: 1 }]], { cookies: 'necessary' });
      assert.deepStrictEqual([clicks, asked.length, saved], [[2], 0, []], `${code} ${decline}`);
    }
  }
});

test('stored "accept": the accepting button is pressed whatever the model clicked, in ten languages, never a question', async () => {
  for (const code of Object.keys(ACCEPT)) {
    for (const accept of ACCEPT[code]) {
      const { clicks, asked, saved } = await run([btn(1, DECLINE[code][0]), btn(2, accept)], [['click', { element: 1 }]], { cookies: 'accept' });
      assert.deepStrictEqual([clicks, asked.length, saved], [[2], 0, []], `${code} ${accept}`);
    }
  }
});

test('the buttons of the usual consent tools are found by the tool\'s own name', async () => {
  const tool = [btn(1, 'Alle akzeptieren', { cookies: 'accept' }), btn(2, 'Weiter ohne', { cookies: 'decline' })];
  assert.deepStrictEqual((await run(tool, [['click', { element: 1 }]], { cookies: 'necessary' })).clicks, [2]);
  const icons = [btn(1, 'Weiter', { cookies: 'accept' }), btn(2, 'Nur notwendige Cookies')];
  assert.deepStrictEqual((await run(icons, [['click', { element: 2 }]], { cookies: 'accept' })).clicks, [1]);
});

test('no fitting button: the banner is handed to the user, once per site, and the other button is never pressed', async () => {
  for (const [cookies, banner] of [['necessary', [btn(1, 'Accept all'), btn(2, 'Cookie settings')]], ['accept', [btn(1, 'Reject all'), btn(2, 'Cookie settings')]]]) {
    const { clicks, asked, r } = await run(banner, [['click', { element: 1 }], ['click', { element: 1 }]], { cookies });
    assert.deepStrictEqual(clicks, [], cookies);
    assert.deepStrictEqual(asked.map((q) => [q.type, q.text]), [['handoff', 'cookies']], cookies);
    assert.ok(r.steps.some((s) => s.startsWith('user: the user answered the cookie banner')));
    const skipped = await run(banner, [['click', { element: 1 }], ['click', { element: 1 }]], { cookies, answer: () => ({ ok: false }) });
    assert.deepStrictEqual([skipped.clicks, skipped.asked.length], [[], 1], cookies);
  }
});

test('the first question says when the banner has no button for "only necessary"; choosing it hands the banner over', async () => {
  const { clicks, asked, saved } = await run([btn(1, 'Accept all')], [['click', { element: 1 }]], { answer: choose('necessary') });
  assert.deepStrictEqual(clicks, []);
  assert.deepStrictEqual(asked.map((q) => q.type), ['cookies', 'handoff']);
  assert.strictEqual(asked[0].extra.decline, false);
  assert.deepStrictEqual(saved, ['necessary']);
});

test('the settings of a banner can be opened, and a button that needs a yes of its own is not pressed for the user', async () => {
  const open = await run(BANNER, [['click', { element: 3 }]], { cookies: 'necessary' });
  assert.deepStrictEqual([open.clicks, open.asked.length], [[3], 0]);
  const { clicks, asked } = await run([btn(1, 'Accept all'), btn(2, 'Reject all and subscribe')], [['click', { element: 1 }]], { cookies: 'necessary' });
  assert.deepStrictEqual(clicks, []);
  assert.deepStrictEqual(asked.map((q) => q.type), ['handoff']);
});

test('a scheduled run never asks: without a stored choice it never accepts, with one it follows it', async () => {
  const undecided = await run(BANNER, [['click', { element: 1 }]], { lookOnly: true });
  assert.deepStrictEqual([undecided.clicks, undecided.asked.length, undecided.saved], [[2], 0, []]);
  const noButton = await run([btn(1, 'Accept all')], [['click', { element: 1 }]], { lookOnly: true });
  assert.deepStrictEqual([noButton.clicks, noButton.asked.length, noButton.saved], [[], 0, []]);
  const accept = await run(BANNER, [['click', { element: 2 }]], { lookOnly: true, cookies: 'accept' });
  assert.deepStrictEqual([accept.clicks, accept.asked.length], [[1], 0]);
  const necessary = await run(BANNER, [['click', { element: 1 }]], { lookOnly: true, cookies: 'necessary' });
  assert.deepStrictEqual([necessary.clicks, necessary.asked.length], [[2], 0]);
  // a stored "accept" opens nothing else in a scheduled run: a button that sends a form is still not pressed
  const form = await run([btn(1, 'Accept all', { form: true, submits: true, post: true })], [['click', { element: 1 }]], { lookOnly: true, cookies: 'accept' });
  assert.deepStrictEqual([form.clicks, form.asked.length], [[], 0]);
});

test('the stored choice: "accept", "only necessary" or not decided', () => {
  for (const v of ['all', 'ask', null, undefined, 'ACCEPT', {}]) assert.strictEqual(cookieSetting(v), '');
  for (const v of ['necessary', 'accept', '']) assert.strictEqual(cookieSetting(v), v);
  const files = {};
  const fake = { readFileSync: (f) => { if (!(f in files)) throw new Error('none'); return files[f]; }, writeFileSync: (f, t) => { files[f] = t; } };
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: '' });
  assert.strictEqual(writeCookies('s.json', fake, 'everything'), null);
  assert.deepStrictEqual(Object.keys(files), []);
  assert.deepStrictEqual(writeCookies('s.json', fake, 'accept'), { cookies: 'accept' });
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: 'accept' });
  assert.deepStrictEqual(writeCookies('s.json', fake, 'necessary'), { cookies: 'necessary' });
  // "Not decided yet": the next banner asks again
  assert.deepStrictEqual(writeCookies('s.json', fake, ''), { cookies: '' });
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: '' });
  files['s.json'] = '{"cookies":"sell"}';
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: '' });
  files['s.json'] = 'not json';
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: '' });
});

test('the model is told the choice, and the app passes it on and stores the answer', () => {
  assert.match(systemPrompt('English', { cookies: 'necessary' }), /most private option.*Never accept all cookies/);
  assert.match(systemPrompt('English', { cookies: '' }), /StarkLLM asks the user what to choose/);
  assert.match(systemPrompt('English', { cookies: 'accept' }), /click the button that accepts/);
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const main = read('webtask.js');
  assert.match(main, /cookies: readSettings\(settingsFile\(\), fs\)\.cookies, saveCookies: \(choice\) => \{ writeCookies\(settingsFile\(\), fs, choice\); \}/);
  // a scheduled run gets the stored choice and no way to store one
  assert.match(main, /lookOnly: true,[^\n]*cookies: readSettings\(settingsFile\(\), fs\)\.cookies,\r?\n/);
  assert.strictEqual(main.split('saveCookies').length - 1, 1);
  assert.match(main, /ipcMain\.handle\('webtask:set-cookies'/);
  assert.match(read('preload.js'), /choice: answer && \(answer\.choice === 'accept' \|\| answer\.choice === 'necessary'\)/);
  assert.match(read('preload.js'), /\['accept', 'necessary', ''\]\.includes\(value\)/);
  // the page tells the names the consent tools give their buttons
  const page = read('webtask-page.js');
  for (const id of ['onetrust-reject-all-handler', 'CybotCookiebotDialogBodyButtonDecline', 'didomi-notice-disagree-button', 'cky-btn-reject', 'cmplz-deny', 'uc-deny-all-button']) assert.ok(page.includes(id), id);
});
