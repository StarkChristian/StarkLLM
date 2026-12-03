// Web tasks and cookie banners: the user's setting (Settings > Privacy & network) decides which button of a banner is
// pressed, not the AI model. "Only necessary" is the default; a banner without such a button goes to the user.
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
  const r = await runTask({ task: 'What is the first headline?', browser, llm: script(...calls, ['finish', { answer: 'done' }]), cookies, lookOnly,
    ask: async (q) => { asked.push(q); return answer(q); } });
  return { clicks: browser.clicks, asked, r };
}
const btn = (i, label, more = {}) => ({ i, role: 'button', label, consent: true, ...more });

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

test('default "only necessary": the model clicks the accepting button, the declining one is pressed, in ten languages, without a question', async () => {
  for (const code of Object.keys(ACCEPT)) {
    for (const decline of DECLINE[code]) {
      const { clicks, asked } = await run([btn(1, ACCEPT[code][0]), btn(2, decline), btn(3, 'Cookie settings')], [['click', { element: 1 }]]);
      assert.deepStrictEqual([clicks, asked.length], [[2], 0], `${code} ${decline}`);
    }
  }
});

test('default: the buttons of the usual consent tools are found by the tool\'s own name', async () => {
  const { clicks, asked } = await run([btn(1, 'Alle akzeptieren', { cookies: 'accept' }), btn(2, 'Weiter ohne', { cookies: 'decline' })], [['click', { element: 1 }]]);
  assert.deepStrictEqual([clicks, asked.length], [[2], 0]);
});

test('default: a banner without a button for "only necessary" is handed to the user, once, and never accepted', async () => {
  const banner = [btn(1, 'Accept all'), btn(2, 'Cookie settings')];
  const { clicks, asked, r } = await run(banner, [['click', { element: 1 }], ['click', { element: 1 }]]);
  assert.deepStrictEqual(clicks, []);
  assert.deepStrictEqual(asked.map((q) => [q.type, q.text]), [['handoff', 'cookies']]);
  assert.ok(r.steps.some((s) => s.startsWith('user: the user answered the cookie banner')));
  // the user skips it: still nothing is accepted
  const skipped = await run(banner, [['click', { element: 1 }], ['click', { element: 1 }]], { answer: () => ({ ok: false }) });
  assert.deepStrictEqual([skipped.clicks, skipped.asked.length], [[], 1]);
});

test('default: declining stays free, and the settings of a banner can be opened', async () => {
  const { clicks, asked } = await run([btn(1, 'Accept all'), btn(2, 'Reject all'), btn(3, 'Cookie settings')], [['click', { element: 2 }], ['click', { element: 3 }]]);
  assert.deepStrictEqual([clicks, asked.length], [[2, 3], 0]);
});

test('default: a "decline" that needs a yes of its own is not pressed in place of the model\'s choice', async () => {
  const { clicks, asked } = await run([btn(1, 'Accept all'), btn(2, 'Reject all and subscribe')], [['click', { element: 1 }]]);
  assert.deepStrictEqual(clicks, []);
  assert.deepStrictEqual(asked.map((q) => q.type), ['handoff']);
});

test('"Ask me each time": one card per banner, and the answer decides the button', async () => {
  const banner = [btn(1, 'Accept all'), btn(2, 'Reject all')];
  const twice = [['click', { element: 1 }], ['click', { element: 1 }]];
  const necessary = await run(banner, twice, { cookies: 'ask', answer: () => ({ ok: true, choice: 'necessary' }) });
  assert.deepStrictEqual(necessary.clicks, [2, 2]);
  assert.deepStrictEqual(necessary.asked.map((q) => [q.type, q.text, q.extra.decline]), [['cookies', 'news.example', true]]);
  const accept = await run(banner, [['click', { element: 2 }]], { cookies: 'ask', answer: () => ({ ok: true, choice: 'accept' }) });
  assert.deepStrictEqual([accept.clicks, accept.asked.length], [[1], 1]);
  const leave = await run(banner, twice, { cookies: 'ask', answer: () => ({ ok: false }) });
  assert.deepStrictEqual([leave.clicks, leave.asked.length], [[], 1]);
});

test('"Ask me each time": the card says when the banner has no button for "only necessary"; choosing it hands the banner over', async () => {
  const { clicks, asked } = await run([btn(1, 'Accept all')], [['click', { element: 1 }]], { cookies: 'ask', answer: (q) => (q.type === 'cookies' ? { ok: true, choice: 'necessary' } : { ok: true }) });
  assert.deepStrictEqual(clicks, []);
  assert.deepStrictEqual(asked.map((q) => q.type), ['cookies', 'handoff']);
  assert.strictEqual(asked[0].extra.decline, false);
});

test('"Accept all": the accepting button is pressed without a question', async () => {
  const banner = [btn(1, 'Accept all'), btn(2, 'Reject all')];
  for (const first of [1, 2]) {
    const { clicks, asked } = await run(banner, [['click', { element: first }]], { cookies: 'accept' });
    assert.deepStrictEqual([clicks, asked.length], [[1], 0]);
  }
});

test('a scheduled run never accepts cookies, whatever the setting', async () => {
  const none = await run([btn(1, 'Accept all')], [['click', { element: 1 }]], { cookies: 'accept', lookOnly: true });
  assert.deepStrictEqual([none.clicks, none.asked.length], [[], 0]);
  const declined = await run([btn(1, 'Accept all'), btn(2, 'Reject all')], [['click', { element: 1 }]], { cookies: 'ask', lookOnly: true });
  assert.deepStrictEqual([declined.clicks, declined.asked.length], [[2], 0]);
});

test('a button outside a cookie banner is not touched by the setting', async () => {
  const { clicks } = await run([{ i: 1, role: 'link', label: 'Reject', nav: true }, { i: 2, role: 'link', label: 'More news', nav: true }], [['click', { element: 2 }]], { cookies: 'accept' });
  assert.deepStrictEqual(clicks, [2]);
});

test('the setting: "only necessary" unless one of the three choices is stored', () => {
  for (const v of ['', 'all', null, undefined, 'ACCEPT', {}]) assert.strictEqual(cookieSetting(v), 'necessary');
  for (const v of ['necessary', 'ask', 'accept']) assert.strictEqual(cookieSetting(v), v);
  const files = {};
  const fake = { readFileSync: (f) => { if (!(f in files)) throw new Error('none'); return files[f]; }, writeFileSync: (f, t) => { files[f] = t; } };
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: 'necessary' });
  assert.strictEqual(writeCookies('s.json', fake, 'everything'), null);
  assert.deepStrictEqual(Object.keys(files), []);
  assert.deepStrictEqual(writeCookies('s.json', fake, 'ask'), { cookies: 'ask' });
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: 'ask' });
  files['s.json'] = '{"cookies":"sell"}';
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: 'necessary' });
  files['s.json'] = 'not json';
  assert.deepStrictEqual(readSettings('s.json', fake), { cookies: 'necessary' });
});

test('the model is told the setting, and the app passes it on', () => {
  assert.match(systemPrompt('English'), /most private option.*Never accept all cookies/);
  assert.match(systemPrompt('English', { cookies: 'ask' }), /StarkLLM then asks the user what to choose/);
  assert.match(systemPrompt('English', { cookies: 'accept' }), /click the button that accepts/);
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  assert.match(read('webtask.js'), /cookies: readSettings\(settingsFile\(\), fs\)\.cookies/);
  assert.match(read('webtask.js'), /ipcMain\.handle\('webtask:set-cookies'/);
  assert.match(read('preload.js'), /choice: answer && \(answer\.choice === 'accept' \|\| answer\.choice === 'necessary'\)/);
  // the page tells the names the consent tools give their buttons
  const page = read('webtask-page.js');
  for (const id of ['onetrust-reject-all-handler', 'CybotCookiebotDialogBodyButtonDecline', 'didomi-notice-disagree-button', 'cky-btn-reject', 'cmplz-deny', 'uc-deny-all-button']) assert.ok(page.includes(id), id);
});
