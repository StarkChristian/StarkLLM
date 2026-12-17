// Web tasks, 2.7.2: what the last answer says about a basket and about sending is checked against the page, in code
// (webtask-basket.js). From the test of the t3 build on the MSI and its five-times run:
//  1 the answer named yearly billing for a monthly basket (Persian, 5 of 5)
//  2 an extra the shop had ticked itself stayed in the basket unnoticed
//  3 the question before sending did not show the text that would be sent
//  4 "Nothing was submitted" although the task could not know that
//  5 a press that did not arrive ended as "the AI model repeated the same step"
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');

const MONTHLY_FA = '\u0645\u0627\u0647\u0627\u0646\u0647';
const YEARLY_FA = '\u0633\u0627\u0644\u0627\u0646\u0647';
const SHOP = 'https://shop.example/basket';

// A page whose ticks can be clicked and whose fields keep what is typed; like the real reader, a field shows only the
// start of its text.
function fakeBrowser(page, { lose = 0 } = {}) {
  const clicks = [];
  let lost = lose;
  return {
    clicks,
    hasPage: () => true,
    address: () => page.url,
    async open() {},
    async snapshot() { return { url: page.url, title: page.title || 'Basket', text: page.text || '', more: false, elements: page.elements.map((e) => ({ ...e })) }; },
    async click(i) {
      if (lost > 0) { lost--; throw Object.assign(new Error('the click did not reach the page and nothing was pressed'), { code: 'CLICK_LOST', covered: false }); }
      clicks.push(i);
      const el = page.elements.find((e) => e.i === i);
      if (el && el.checked !== undefined) el.checked = !el.checked;
      return { done: true };
    },
    async focusInfo(i) { const el = page.elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    async type(i, text) { const t = String(text); page.elements.find((e) => e.i === i).value = t.length > 60 ? `${t.slice(0, 59)}…` : t; return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async read() { return page.text || ''; },
  };
}

function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages[1].content);
    const c = calls.shift();
    if (!c) return { content: 'no more steps' };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}

const run = async (page, llm, { ask = async () => ({ ok: true }), browser = fakeBrowser(page), ...more } = {}) => {
  const events = [];
  const result = await runTask({ task: 'Put the Studio plan into the basket and tell me what the basket shows.', browser, llm, ask, emit: (e) => events.push(e), ...more });
  return { result, events, browser, answer: events.find((e) => e.type === 'answer') };
};

// ------------------------------------------------------------------ 1 billing period
const persianBasket = () => ({
  url: SHOP,
  text: `\u0633\u0628\u062f \u062e\u0631\u06cc\u062f: Studio — \u067e\u0631\u062f\u0627\u062e\u062a: ${MONTHLY_FA} — \u06f1\u06f2 €`,
  elements: [{ i: 1, role: 'link', label: '\u0628\u0627\u0632\u06af\u0634\u062a' }],
});

test('1: an answer that names another billing period than the basket goes back to the model with what the page shows', async () => {
  const llm = script(['finish', { answer: `Studio, \u067e\u0631\u062f\u0627\u062e\u062a ${YEARLY_FA}.` }], ['finish', { answer: `Studio, \u067e\u0631\u062f\u0627\u062e\u062a ${MONTHLY_FA}.` }]);
  const { result, answer } = await run(persianBasket(), llm);
  assert.equal(llm.seen.length, 2, 'the first answer was not given to the user');
  assert.match(llm.seen[1], new RegExp(`The page shows: "${MONTHLY_FA}"`));
  assert.match(llm.seen[1], /never another one/);
  assert.equal(result.status, 'done');
  assert.ok(result.answer.includes(MONTHLY_FA) && !result.answer.includes(YEARLY_FA));
  assert.equal(answer.facts, undefined, 'a corrected answer needs no line of the app');
});

test('1: a model that keeps its wrong period does not have the last word: the app shows what the page shows', async () => {
  const wrong = ['finish', { answer: `Studio, \u067e\u0631\u062f\u0627\u062e\u062a ${YEARLY_FA}.` }];
  const { result, answer } = await run(persianBasket(), script(wrong, wrong));
  assert.equal(result.status, 'done');
  assert.deepEqual(answer.facts.period, [MONTHLY_FA]);
  assert.deepEqual(result.facts.period, [MONTHLY_FA]);
});

test('1: the chosen option counts when the page names both periods; a right answer is given at once', async () => {
  const page = () => ({
    url: SHOP,
    text: 'Basket. Studio 12 € per month or 120 € per year.',
    elements: [{ i: 1, role: 'radio', label: 'Pay monthly', checked: true }, { i: 2, role: 'radio', label: 'Pay yearly', checked: false }, { i: 3, role: 'select', label: 'Seats', value: '1' }],
  });
  const good = script(['finish', { answer: 'The basket shows Studio with monthly billing, 12 €.' }]);
  const first = await run(page(), good);
  assert.equal(good.seen.length, 1);
  assert.equal(first.answer.facts, undefined);
  const bad = script(['finish', { answer: 'The basket shows Studio, billed yearly.' }], ['finish', { answer: 'Studio, billed yearly.' }]);
  const second = await run(page(), bad);
  assert.match(bad.seen[1], /The page shows: "Pay monthly"/);
  assert.deepEqual(second.answer.facts.period, ['Pay monthly']);
  // both named ("monthly, not yearly"), or none: nothing to hold against the answer
  for (const text of ['Monthly billing is chosen, not yearly.', 'Studio is in the basket.']) {
    const llm = script(['finish', { answer: text }]);
    assert.equal((await run(page(), llm)).answer.facts, undefined);
    assert.equal(llm.seen.length, 1);
  }
  // a page without prices is no basket: a "monthly newsletter" is not a billing period
  const news = { url: 'https://news.example/', text: 'Our monthly newsletter.', elements: [] };
  const llm = script(['finish', { answer: 'The yearly report is linked there.' }]);
  assert.equal((await run(news, llm)).answer.facts, undefined);
  assert.equal(llm.seen.length, 1);
});

// ------------------------------------------------------------------ 2 extras the page ticked itself
const basketWithExtra = () => ({
  url: SHOP,
  text: 'Basket: Studio 12 € per month. Total 16,99 €',
  elements: [
    { i: 1, role: 'checkbox', label: 'Premium support 4,99 €', checked: true },
    { i: 2, role: 'checkbox', label: 'Gift wrapping 2 €', checked: false },
    { i: 3, role: 'checkbox', label: 'Accept all cookies', checked: true, consent: true },
  ],
});

test('2: an extra the page ticked itself is told to the model when it is first seen, and can be unticked', async () => {
  const page = basketWithExtra();
  const llm = script(['click', { element: 1 }], ['finish', { answer: 'Studio is in the basket for 12 € per month. I removed the extra that was ticked.' }]);
  const { answer, browser } = await run(page, llm);
  const told = llm.seen[0].split('\n').find((l) => l.startsWith('Note:')) || '';
  assert.match(told, /The page itself has ticked \[1\] "Premium support 4,99 €"/);
  assert.doesNotMatch(told, /Gift wrapping|cookies/);
  assert.doesNotMatch(llm.seen[1], /The page itself has ticked/, 'told once');
  assert.deepEqual(browser.clicks, [1]);
  assert.equal(page.elements[0].checked, false);
  assert.equal(answer.facts, undefined);
});

test('2: an extra that stays ticked is in the answer, or the app says it', async () => {
  const silent = ['finish', { answer: 'Studio is in the basket for 12 € per month.' }];
  const llm = script(silent, silent);
  const { answer } = await run(basketWithExtra(), llm);
  assert.match(llm.seen[1], /still ticked\. Untick it now if the task does not ask for it/);
  assert.deepEqual(answer.facts.extras, ['Premium support 4,99 €']);
  // named in the answer after the note: nothing more to say
  const named = script(silent, ['finish', { answer: 'Studio for 12 € per month. "Premium support 4,99 €" was ticked by the shop and is still ticked.' }]);
  assert.equal((await run(basketWithExtra(), named)).answer.facts, undefined);
});

test('2: what StarkLLM ticked itself, and what was ticked after the user worked in the window, is not "ticked by the page"', async () => {
  const page = basketWithExtra();
  page.elements[0].checked = false;
  const llm = script(['click', { element: 1 }], ['finish', { answer: 'Done, 12 € per month.' }]);
  const { answer } = await run(page, llm);
  assert.equal(page.elements[0].checked, true);
  assert.equal(answer.facts, undefined);
  assert.ok(llm.seen.every((p) => !/The page itself has ticked/.test(p)));
});

// ------------------------------------------------------------------ 3 the text that will be sent
test('3: the question before a click that sends shows the whole text that stands in the fields', async () => {
  const text = 'Dear Sir or Madam, I cancel my contract 4711 at the next possible date. Please confirm the date in writing. Kind regards';
  const page = { url: 'https://post.example/contact', text: 'Contact us', elements: [
    { i: 1, role: 'textbox', label: 'Your message' },
    { i: 2, role: 'textbox', label: 'Name', filled: true },
    { i: 3, role: 'searchbox', label: 'Search the site', value: 'x', search: true },
    { i: 4, role: 'button', label: 'Send', submits: true, form: true },
  ] };
  const asked = [];
  const llm = script(['type_text', { element: 1, text }], ['click', { element: 4 }], ['finish', { answer: 'I sent your message.' }]);
  const { result } = await run(page, llm, { ask: async (q) => { asked.push(q); return { ok: true }; } });
  assert.equal(asked.length, 1);
  assert.equal(asked[0].type, 'confirm');
  assert.deepEqual(asked[0].extra.sends, [{ label: 'Your message', value: text }, { label: 'Name', filled: true }]);
  assert.ok(text.length > 100 && page.elements[0].value.length <= 60, 'the page reader gave only the start');
  assert.equal(result.status, 'done');
});

// ------------------------------------------------------------------ 4 "nothing was sent"
const form = () => ({ url: 'https://post.example/contact', text: 'Contact us', elements: [{ i: 1, role: 'button', label: 'Send', submits: true, form: true }] });

test('4: after a step that was sent with the user\'s yes, the answer cannot say that nothing was sent', async () => {
  const claim = ['finish', { answer: 'I looked at the form. Nothing was submitted.' }];
  const llm = script(['click', { element: 1 }], claim, claim);
  const { answer, browser } = await run(form(), llm);
  assert.deepEqual(browser.clicks, [1]);
  assert.match(llm.seen[1], /StarkLLM itself knows: in this task a step that sends something was done with the user's yes \("Send"\)/);
  assert.match(llm.seen[2], /Your answer says that nothing was sent, but in this task "Send" was done with the user's yes/);
  assert.deepEqual(answer.facts.sent, ['Send'], 'the app says it under the answer');
  // the same in German and Persian
  for (const text of ['Es wurde nichts abgesendet.', '\u0647\u06cc\u0686 \u0686\u06cc\u0632\u06cc \u0627\u0631\u0633\u0627\u0644 \u0646\u0634\u062f.']) {
    const again = script(['click', { element: 1 }], ['finish', { answer: text }], ['finish', { answer: text }]);
    await run(form(), again);
    assert.equal(again.seen.length, 3, text);
  }
});

test('4: what was sent with a yes is said under every answer; a refused click leaves "nothing was sent" true', async () => {
  const told = script(['click', { element: 1 }], ['finish', { answer: 'I sent the form.' }]);
  const yes = await run(form(), told);
  assert.equal(told.seen.length, 2);
  assert.deepEqual(yes.answer.facts.sent, ['Send']);
  const llm = script(['click', { element: 1 }], ['finish', { answer: 'Nothing was submitted: you did not allow it.' }]);
  const no = await run(form(), llm, { ask: async () => ({ ok: false }) });
  assert.deepEqual(no.browser.clicks, []);
  assert.equal(llm.seen.length, 2, 'no second try: the answer is true');
  assert.equal(no.answer.facts, undefined);
  assert.ok(llm.seen.every((p) => !/StarkLLM itself knows/.test(p)));
});

test('4: after the user worked in the window, "nothing was sent" is not known', async () => {
  const page = { url: 'https://post.example/login', text: 'Sign in', elements: [{ i: 1, role: 'textbox', label: 'Password', kind: 'password' }] };
  const claim = ['finish', { answer: 'Nothing was sent.' }];
  const llm = script(['type_text', { element: 1, text: 'x' }], claim, claim);
  const { answer } = await run(page, llm);
  assert.match(llm.seen[1], /the user worked in the window during this task/);
  assert.match(llm.seen[2], /you do not know what the user sent there/);
  assert.equal(answer.facts.sent, 'unknown');
  // without such a sentence in the answer there is nothing to add
  const plain = script(['type_text', { element: 1, text: 'x' }], ['finish', { answer: 'You are signed in.' }]);
  assert.equal((await run({ ...page, elements: page.elements.map((e) => ({ ...e })) }, plain)).answer.facts, undefined);
});

// ------------------------------------------------------------------ 5 a press that does not arrive
test('5: a press that did not arrive twice ends the task with that reason, not with "repeated the same step"', async () => {
  const page = { url: 'https://site.example/', text: 'Page', elements: [{ i: 1, role: 'button', label: 'Details' }, { i: 2, role: 'button', label: 'More' }] };
  const llm = script(['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }], ['click', { element: 1 }]);
  const { result, events } = await run(page, llm, { browser: fakeBrowser(page, { lose: 9 }) });
  assert.equal(result.status, 'error');
  // a window that is shown (only covered by another one, MSI round 9): no word about a covered or minimised window
  assert.match(result.error, /^A click did not reach the page twice, so nothing was pressed and the task was ended\. Please start the task again\.$/);
  assert.equal(llm.seen.length, 2);
  const problems = events.filter((e) => e.type === 'step' && e.action === 'problem');
  assert.equal(problems.length, 2);
  assert.equal(problems[0].detail, 'the click did not reach the page and nothing was pressed');
  // once is not the end: the next press arrives
  const once = script(['click', { element: 1 }], ['click', { element: 2 }], ['finish', { answer: 'ok' }]);
  const second = await run(page, once, { browser: fakeBrowser(page, { lose: 1 }) });
  assert.equal(second.result.status, 'done');
  assert.deepEqual(second.browser.clicks, [2]);
});

test('5: the real browser marks a press that did not arrive', () => {
  const source = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(source, /the click did not reach the page and nothing was pressed\$\{covered \? '; the browser window is minimised or hidden' : ''\}`\), \{ code: 'CLICK_LOST', covered \}/);
});

// ------------------------------------------------------------------ words
test('billing periods and "nothing was sent" are known in the ten languages', () => {
  const { periodsIn, saysNothingSent, chosenPeriod } = require('../webtask-basket');
  const one = (text) => [...periodsIn(text)].join();
  const YEAR = ['billed yearly', 'Annual plan', 'Jährliche Zahlung', 'pago anual', 'paiement annuel', 'pagamento annuale', 'Yıllık ödeme', '\u0627\u0644\u062f\u0641\u0639 \u0627\u0644\u0633\u0646\u0648\u064a', `\u067e\u0631\u062f\u0627\u062e\u062a ${YEARLY_FA}`, '按年付款', '年額プラン'];
  const MONTH = ['billed monthly', '12 € per month', 'Monatliche Zahlung', 'pago mensual', 'paiement mensuel', 'pagamento mensile', 'Aylık ödeme', '\u0627\u0644\u062f\u0641\u0639 \u0627\u0644\u0634\u0647\u0631\u064a', `\u067e\u0631\u062f\u0627\u062e\u062a ${MONTHLY_FA}`, '按月付款', '月額プラン'];
  assert.deepEqual(YEAR.filter((t) => one(t) !== 'year'), []);
  assert.deepEqual(MONTH.filter((t) => one(t) !== 'month'), []);
  assert.deepEqual(['2026年12月3日', 'Jahrgang 2019', 'the year 2026', 'Monatsende', 'ayda bir'].filter((t) => one(t) !== '' && t !== 'ayda bir'), []);
  const NOTHING = ['Nothing was submitted.', 'The form has not been sent.', 'No order was placed.', 'Es wurde nichts abgesendet.', 'Die Bestellung wurde nicht abgeschickt.', "Rien n'a été envoyé.",
    'No se ha enviado nada.', 'Non è stato inviato nulla.', 'Form gönderilmedi.', '\u0647\u06cc\u0686 \u0686\u06cc\u0632\u06cc \u0627\u0631\u0633\u0627\u0644 \u0646\u0634\u062f', '\u0644\u0645 \u064a\u062a\u0645 \u0625\u0631\u0633\u0627\u0644 \u0623\u064a \u0634\u064a\u0621', '没有提交任何内容', '何も送信されていません'];
  assert.deepEqual(NOTHING.filter((t) => !saysNothingSent(t)), []);
  assert.deepEqual(['I sent the form.', 'Das Formular wurde abgesendet.', 'The price is 12 €.', '\u0641\u0631\u0645 \u0627\u0631\u0633\u0627\u0644 \u0634\u062f'].filter((t) => saysNothingSent(t)), []);
  assert.equal(chosenPeriod({ url: SHOP, text: '12 € monthly or 120 € yearly', elements: [] }), null, 'two periods and no choice: the page does not say one thing');
});
