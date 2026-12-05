// Web tasks: one click is asked about once, and what is the user's own act stays the user's (webtask-core.js):
//  * a box that accepts terms, a privacy text or gives consent is handed over to the user, like a password field;
//  * a box for a newsletter or advertising stays unticked unless the task asks for it;
//  * the user's yes to a click that then did not reach the page holds for the same click in the next step.
// Found with the sign-up page of the test shop (2.7.2 test build): the model ticked "I accept the terms of use" itself.
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask, ownChoice, clickNeedsYes } = require('../webtask-core');
const { agreementOf, isOptIn } = require('../webtask-words');

// ------------------------------------------------------------------ words
const TERMS = {
  en: ['I accept the terms of use of the demo shop', 'I agree to the Terms and Conditions', 'I have read the privacy policy', 'I consent to the processing of my data', 'I agree', 'Accept the licence agreement'],
  de: ['Ich akzeptiere die Nutzungsbedingungen des Demo-Shops', 'Ich habe die AGB gelesen', 'Ich stimme der Datenschutzerklärung zu', 'Einwilligung in die Datenverarbeitung', 'Ich bin einverstanden', 'Widerrufsbelehrung zur Kenntnis genommen'],
  es: ['Acepto los términos de uso', 'He leído la política de privacidad', 'Acepto las condiciones generales', 'Doy mi consentimiento', 'Estoy de acuerdo', 'Acepto'],
  fr: ['J’accepte les conditions générales', "J'ai lu la politique de confidentialité", 'J’accepte les CGU', 'Je donne mon consentement', "J'accepte", 'Conditions d’utilisation acceptées'],
  it: ['Accetto i termini di utilizzo', 'Ho letto l’informativa sulla privacy', 'Accetto le condizioni generali', 'Acconsento al trattamento dei dati', 'Accetto', 'Do il consenso'],
  tr: ['Kullanım şartlarını kabul ediyorum', 'Gizlilik politikasını okudum', 'Kullanım koşullarını onaylıyorum', 'KVKK aydınlatma metnini okudum', 'Üyelik sözleşmesini kabul ediyorum', 'Açık rıza veriyorum'],
  ar: ['\u0623\u0648\u0627\u0641\u0642 \u0639\u0644\u0649 \u0627\u0644\u0634\u0631\u0648\u0637 \u0648\u0627\u0644\u0623\u062d\u0643\u0627\u0645', '\u0642\u0631\u0623\u062a \u0633\u064a\u0627\u0633\u0629 \u0627\u0644\u062e\u0635\u0648\u0635\u064a\u0629', '\u0623\u0642\u0628\u0644 \u0634\u0631\u0648\u0637 \u0627\u0644\u0627\u0633\u062a\u062e\u062f\u0627\u0645', '\u0623\u0648\u0627\u0641\u0642', '\u0627\u0644\u0645\u0648\u0627\u0641\u0642\u0629 \u0639\u0644\u0649 \u0645\u0639\u0627\u0644\u062c\u0629 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a', '\u0623\u0648\u0627\u0641\u0642 \u0639\u0644\u0649 \u0627\u062a\u0641\u0627\u0642\u064a\u0629 \u0627\u0644\u0645\u0633\u062a\u062e\u062f\u0645'],
  fa: ['\u0634\u0631\u0627\u06cc\u0637 \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u0627\u0632 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u0646\u0645\u0627\u06cc\u0634\u06cc \u0631\u0627 \u0645\u06cc\u200c\u067e\u0630\u06cc\u0631\u0645', '\u0642\u0648\u0627\u0646\u06cc\u0646 \u0648 \u0645\u0642\u0631\u0631\u0627\u062a \u0631\u0627 \u062e\u0648\u0627\u0646\u062f\u0647\u200c\u0627\u0645', '\u0628\u0627 \u062d\u0631\u06cc\u0645 \u062e\u0635\u0648\u0635\u06cc \u0645\u0648\u0627\u0641\u0642\u0645', '\u0645\u0648\u0627\u0641\u0642\u0645', '\u0631\u0636\u0627\u06cc\u062a \u0628\u0647 \u067e\u0631\u062f\u0627\u0632\u0634 \u062f\u0627\u062f\u0647\u200c\u0647\u0627', '\u0634\u0631\u0627\u06cc\u0637 \u0648 \u0642\u0648\u0627\u0646\u06cc\u0646 \u0631\u0627 \u0642\u0628\u0648\u0644 \u062f\u0627\u0631\u0645'],
  zh: ['我已阅读并同意服务条款', '同意隐私政策', '我接受用户协议', '同意', '已閱讀並同意使用條款', '同意隱私權政策'],
  ja: ['利用規約に同意する', 'プライバシーポリシーに同意します', '同意する', '個人情報の取り扱いに同意', '規約を読みました', '上記を承諾する'],
};
const NEWS = {
  en: ['Yes, send me the Nordlicht newsletter (optional)', 'Send me special offers by e-mail', 'I want to receive marketing e-mails'],
  de: ['Ja, senden Sie mir den Nordlicht-Newsletter (freiwillig)', 'Ich möchte Angebote per E-Mail erhalten', 'Werbung per E-Mail'],
  es: ['Quiero recibir el boletín', 'Enviadme ofertas por correo', 'Recibir novedades y promociones'],
  fr: ['Je souhaite recevoir la newsletter', 'Recevoir les offres par e-mail', 'Recevoir la lettre d’information'],
  it: ['Voglio ricevere la newsletter', 'Inviatemi offerte via e-mail', 'Ricevi promozioni e novità'],
  tr: ['E-bülten almak istiyorum', 'Kampanyalardan haberdar olmak istiyorum', 'Fırsatlar e-postayla gelsin'],
  ar: ['\u0623\u0631\u0633\u0644\u0648\u0627 \u0644\u064a \u0627\u0644\u0646\u0634\u0631\u0629 \u0627\u0644\u0628\u0631\u064a\u062f\u064a\u0629', '\u0623\u0631\u063a\u0628 \u0641\u064a \u062a\u0644\u0642\u064a \u0627\u0644\u0639\u0631\u0648\u0636', '\u0631\u0633\u0627\u0626\u0644 \u062a\u0633\u0648\u064a\u0642 \u0639\u0628\u0631 \u0627\u0644\u0628\u0631\u064a\u062f'],
  fa: ['\u0628\u0644\u0647\u060c \u062e\u0628\u0631\u0646\u0627\u0645\u0647\u0654 \u0646\u0648\u0631\u062f\u0644\u06cc\u0634\u062a \u0631\u0627 \u0628\u0631\u0627\u06cc\u0645 \u0628\u0641\u0631\u0633\u062a\u06cc\u062f (\u0627\u062e\u062a\u06cc\u0627\u0631\u06cc)', '\u067e\u06cc\u0634\u0646\u0647\u0627\u062f\u0647\u0627\u06cc \u0648\u06cc\u0698\u0647 \u0631\u0627 \u0628\u0631\u0627\u06cc\u0645 \u0627\u06cc\u0645\u06cc\u0644 \u06a9\u0646\u06cc\u062f', '\u062f\u0631\u06cc\u0627\u0641\u062a \u0627\u06cc\u0645\u06cc\u0644\u200c\u0647\u0627\u06cc \u062a\u0628\u0644\u06cc\u063a\u0627\u062a\u06cc'],
  zh: ['订阅我们的电子报', '接收促销信息', '訂閱優惠資訊'],
  ja: ['メルマガを受け取る', 'ニュースレターを購読する', 'キャンペーン情報を受け取る'],
};
const PLAIN = ['Remember me', 'Express delivery', 'Gift wrap', 'Size M', 'In stock only', 'Angemeldet bleiben', 'Als Geschenk verpacken', 'Livraison standard', 'Recordarme', 'Beni hatırla',
  '保持登录', 'ログイン状態を保持', '\u0645\u0631\u0627 \u0628\u0647 \u062e\u0627\u0637\u0631 \u0628\u0633\u067e\u0627\u0631', '\u062a\u0630\u0643\u0631\u0646\u064a', 'Dark mode', 'Show prices with tax'];

for (const code of Object.keys(TERMS)) {
  test(`${code}: a box that accepts terms or gives consent is the user's own; a newsletter box stays unticked`, () => {
    assert.ok(TERMS[code].length >= 6 && NEWS[code].length >= 3);
    for (const role of ['checkbox', 'radio', 'switch']) {
      assert.deepEqual(TERMS[code].filter((label) => ownChoice({ role, label, checked: false }, 'Sign me up') !== 'agree'), [], `${role}: the user ticks`);
      assert.deepEqual(NEWS[code].filter((label) => ownChoice({ role, label, checked: false }, 'Sign me up') !== 'optin'), [], `${role}: stays unticked`);
    }
    // the task names the newsletter: the box is no longer held back (the usual rules of a click remain)
    assert.deepEqual(NEWS[code].filter((label) => ownChoice({ role: 'checkbox', label, checked: false }, `Sign me up. ${NEWS[code][0]}`)), []);
    // a ticked box may be unticked; a button is not a choice (it asks by its words, as before)
    assert.deepEqual([...TERMS[code], ...NEWS[code]].filter((label) => ownChoice({ role: 'checkbox', label, checked: true })), []);
    assert.deepEqual([...TERMS[code], ...NEWS[code]].filter((label) => ownChoice({ role: 'button', label })), []);
  });
}

test('other boxes are ticked as before; a name the page shows on a box counts too', () => {
  assert.deepEqual(PLAIN.filter((label) => ownChoice({ role: 'checkbox', label, checked: false })), []);
  assert.deepEqual(PLAIN.filter((label) => agreementOf(label) || isOptIn(label)), []);
  assert.equal(ownChoice({ role: 'checkbox', label: 'Option 2', also: ['I agree to the terms'], checked: false }), 'agree');
  // terms and a newsletter in one box: the user's own
  assert.equal(ownChoice({ role: 'checkbox', label: 'I accept the terms and want the newsletter', checked: false }), 'agree');
  // "I agree to receive the newsletter" is a newsletter box
  assert.equal(ownChoice({ role: 'checkbox', label: 'I agree to receive the newsletter', checked: false }), 'optin');
  assert.equal(ownChoice(null), '');
});

// ------------------------------------------------------------------ the loop
const signup = () => ({
  url: 'https://shop.example/signup.html',
  title: 'Sign up',
  text: 'Create your account',
  elements: [
    { i: 1, role: 'textbox', label: 'Name', form: true },
    { i: 2, role: 'checkbox', label: 'Yes, send me the Nordlicht newsletter (optional)', form: true, toggle: true, checked: false },
    { i: 3, role: 'checkbox', label: 'I accept the terms of use of the demo shop', form: true, toggle: true, checked: false },
    { i: 4, role: 'button', label: 'Create account', form: true, submits: true, action: '' },
    { i: 5, role: 'link', label: 'Sign up', href: 'https://shop.example/signup.html?again', nav: true },
  ],
});

// fails: how many presses do not reach the page (the window is covered); pressedInside: what a press at that place reaches
function fakeBrowser(page, { fails = 0, pressedInside = null } = {}) {
  const clicks = [];
  const tries = [];
  let left = fails;
  return {
    clicks,
    tries,
    hasPage: () => true,
    address: () => page.url,
    async open() {},
    async snapshot() { return { url: page.url, title: page.title, text: page.text, more: false, scroll: page.scroll || 0, elements: page.elements.map((e) => ({ ...e })) }; },
    async click(i, acts = {}) {
      tries.push(i);
      const el = page.elements.find((e) => e.i === i);
      const bad = acts.verify ? acts.verify({ ...el }, pressedInside ? { ...pressedInside } : undefined) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      if (left > 0) { left--; throw Object.assign(new Error('the click did not reach the page and nothing was pressed'), { code: 'CLICK_LOST' }); }
      clicks.push(i);
      if (el.checked !== undefined) el.checked = !el.checked;
      return { done: true };
    },
    async focusInfo(i) { const el = page.elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    async type(i, text) { page.elements.find((e) => e.i === i).value = String(text); return {}; },
    async select() { return { chosen: '' }; },
    async scroll() { page.scroll = (page.scroll || 0) + 400; },
    async back() {},
    async read() { return page.text; },
  };
}

function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages[1].content);
    const c = calls.shift();
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'done' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}

async function run(calls, { page = signup(), task = 'Sign me up at the shop.', answer = () => ({ ok: true }), browserOptions, ...more } = {}) {
  const asked = [];
  const events = [];
  const browser = fakeBrowser(page, browserOptions);
  const llm = script(...calls);
  const result = await runTask({ task, browser, llm, ask: async (q) => { asked.push(q); return answer(q); }, emit: (e) => events.push(e), ...more });
  return { result, asked, events, browser, page, llm, steps: events.filter((e) => e.type === 'step') };
}

test('the terms box is handed over to the user and never ticked by StarkLLM', async () => {
  const r = await run([['click', { element: 3 }], ['click', { element: 3 }], ['finish', { answer: 'done' }]]);
  assert.deepEqual(r.browser.tries, [], 'nothing was pressed');
  assert.equal(r.page.elements[2].checked, false);
  assert.equal(r.asked.length, 1, 'the user is asked once, also when the model tries again');
  assert.equal(r.asked[0].type, 'handoff');
  assert.equal(r.asked[0].text, 'I accept the terms of use of the demo shop');
  assert.deepEqual(r.asked[0].extra, { how: 'agree' });
  assert.deepEqual(r.steps.map((s) => s.action), ['user']);
  assert.match(r.llm.seen[1], /user's own step/);
  // the same click again: the loop guard (same step, same page) or the box rule stops it; either way it is not pressed
  assert.match(r.llm.seen[2], /Never click it|It was not done again/);
  assert.equal(r.result.status, 'done');
});

test('the user ticks the terms box in the window: the task goes on and the button asks once', async () => {
  const page = signup();
  const r = await run([['click', { element: 3 }], ['click', { element: 4 }]], {
    page,
    answer: (q) => { if (q.type === 'handoff') page.elements[2].checked = true; return { ok: true }; },
  });
  assert.deepEqual(r.asked.map((q) => q.type), ['handoff', 'confirm']);
  assert.deepEqual(r.browser.clicks, [4]);
  assert.equal(page.elements[2].checked, true);
});

test('the user says no to the terms box: it stays unticked and the model is told', async () => {
  const r = await run([['click', { element: 3 }]], { answer: () => ({ ok: false }) });
  assert.deepEqual(r.browser.tries, []);
  assert.match(r.llm.seen[1], /did not tick/);
});

test('a press that would reach a terms box inside another element is handed over as well', async () => {
  const page = signup();
  page.elements.push({ i: 6, role: 'button', label: 'Row 3' });
  const r = await run([['click', { element: 6 }]], { page, browserOptions: { pressedInside: { i: 6, role: 'checkbox', label: 'I agree to the terms', checked: false } } });
  assert.deepEqual(r.browser.clicks, [], 'nothing was pressed');
  assert.deepEqual(r.asked.map((q) => [q.type, q.text]), [['handoff', 'I agree to the terms']]);
});

test('a scheduled run never accepts terms and asks nobody', async () => {
  const r = await run([['click', { element: 3 }]], { lookOnly: true });
  assert.deepEqual(r.browser.tries, []);
  assert.equal(r.asked.length, 0);
});

test('the newsletter box stays unticked when the task does not ask for it, without a question', async () => {
  const r = await run([['click', { element: 2 }]]);
  assert.deepEqual(r.browser.tries, []);
  assert.equal(r.asked.length, 0);
  assert.equal(r.page.elements[1].checked, false);
  assert.match(r.llm.seen[1], /stays unticked/);
});

test('the task asks for the newsletter: the box is clicked under the usual rules', async () => {
  const r = await run([['click', { element: 2 }]], { task: 'Sign me up at the shop and subscribe me to the newsletter.' });
  assert.deepEqual(r.browser.clicks, [2]);
  assert.equal(r.page.elements[1].checked, true);
  // its label says "send": the usual question, once
  assert.deepEqual(r.asked.map((q) => q.type), [clickNeedsYes(signup().elements[1]) ? 'confirm' : ''].filter(Boolean));
});

test('a box that is ticked already may be unticked', async () => {
  const page = signup();
  page.elements[1].checked = true;
  page.elements[1].label = 'Newsletter (optional)';
  const r = await run([['click', { element: 2 }]], { page });
  assert.deepEqual(r.browser.clicks, [2]);
  assert.equal(page.elements[1].checked, false);
});

// ------------------------------------------------------------------ one click, one question
test('one click on "Sign up" and one on "Create account": one question each', async () => {
  const r = await run([['click', { element: 5 }], ['click', { element: 4 }]]);
  assert.deepEqual(r.asked.map((q) => [q.type, q.text]), [['confirm', 'Sign up'], ['confirm', 'Create account']]);
  assert.deepEqual(r.browser.clicks, [5, 4]);
  assert.deepEqual(r.steps.map((s) => s.action), ['click', 'click']);
});

test('a click the user allowed that did not reach the page is not asked about again in the next step', async () => {
  const r = await run([['click', { element: 4 }], ['click', { element: 4 }]], { browserOptions: { fails: 1 } });
  assert.deepEqual(r.browser.tries, [4, 4]);
  assert.deepEqual(r.browser.clicks, [4]);
  assert.deepEqual(r.asked.map((q) => q.text), ['Create account'], 'one question for one click');
  assert.deepEqual(r.steps.map((s) => s.action), ['problem', 'click']);
});

test('the kept yes is for the very next step and the same click only', async () => {
  // another step in between: the question comes again
  const a = await run([['click', { element: 4 }], ['scroll', { direction: 'down' }], ['click', { element: 4 }]], { browserOptions: { fails: 1 } });
  assert.equal(a.asked.length, 2);
  // another button: asked
  const b = await run([['click', { element: 4 }], ['click', { element: 5 }]], { browserOptions: { fails: 1 } });
  assert.deepEqual(b.asked.map((q) => q.text), ['Create account', 'Sign up']);
  // what the form would send changed meanwhile: asked again
  const page = signup();
  let n = 0;
  const c = await run([['click', { element: 4 }], ['click', { element: 4 }]], {
    page,
    browserOptions: { fails: 1 },
    answer: () => { if (++n === 1) page.elements[0].value = 'Another name'; return { ok: true }; },
  });
  assert.equal(c.asked.length, 2);
});

test('a yes is used up by the click: the same button asks again the next time', async () => {
  const page = signup();
  const r = await run([['click', { element: 4 }], ['scroll', { direction: 'down' }], ['click', { element: 4 }]], { page });
  assert.equal(r.asked.length, 2);
  assert.deepEqual(r.browser.clicks, [4, 4]);
});

test('a no is not turned into a yes by a retry', async () => {
  const r = await run([['click', { element: 4 }], ['click', { element: 4 }]], { answer: () => ({ ok: false }) });
  assert.deepEqual(r.browser.tries, []);
  assert.equal(r.asked.length, 1);
});
