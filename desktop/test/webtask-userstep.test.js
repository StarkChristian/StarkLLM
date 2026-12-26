// Paying, buying and moving money are the user's own steps (webtask-userstep.js): a single web task never presses such a
// button, not even after a yes; it stops, and its answer says so (facts.userStep).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const { withUserSteps, userStepOf, paysWords } = require('../webtask-userstep');

function fakeBrowser(pages, start = null) {
  let at = start;
  const clicks = [];
  return {
    clicks,
    hasPage: () => Boolean(at),
    async open(url) { at = pages[url] ? url : '404'; },
    async snapshot() {
      const p = pages[at] || { title: 'Not found', elements: [], text: 'Not found' };
      return { url: at, title: p.title, elements: p.elements, text: p.text || '', more: false };
    },
    async click(i) { clicks.push(i); const el = pages[at].elements.find((e) => e.i === i); if (el && el.go) at = el.go; return {}; },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    async type() { return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async read() { return pages[at].text || ''; },
  };
}

function script(...calls) {
  return async () => {
    const c = calls.shift();
    if (!c) return { content: 'no more steps' };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
}

const shop = (label, extra = {}) => ({
  'https://shop.example/': {
    title: 'Shop', text: 'Coffee beans 500 g for 9.90 EUR.',
    elements: [{ i: 1, role: 'button', label, go: 'https://shop.example/done', ...extra }, { i: 2, role: 'button', label: 'Reserve a table', go: 'https://shop.example/table' }],
  },
  'https://shop.example/done': { title: 'Done', text: 'Thank you for your order', elements: [] },
  'https://shop.example/table': { title: 'Table', text: 'Your table is reserved', elements: [] },
});

async function run(pages, llm, answer = { ok: true }) {
  const browser = fakeBrowser(pages, 'https://shop.example/');
  const asked = [];
  const events = [];
  const result = await withUserSteps(runTask)({
    task: 'Buy the coffee beans', browser, llm, signal: {},
    ask: async (q) => { asked.push(q); return answer; },
    emit: (e) => events.push(e),
  });
  return { browser, asked, events, result };
}

test('a "Buy now" click is never asked and never pressed, even if the user would say yes: the task stops, the answer says why', async () => {
  const r = await run(shop('Buy now'), script(['click', { element: 1 }], ['finish', { answer: 'bought' }]));
  assert.deepEqual(r.asked, []);
  assert.deepEqual(r.browser.clicks, []);
  assert.equal(r.result.status, 'stopped', 'not "done": a scheduled run keeps its last answer');
  assert.deepEqual(r.result.facts, { userStep: { text: 'Buy now' } });
  assert.deepEqual(r.events.filter((e) => e.type === 'stopped'), [], 'no "stopped" card');
  const end = r.events.filter((e) => e.type === 'answer');
  assert.equal(end.length, 1);
  assert.deepEqual(end[0].facts, { userStep: { text: 'Buy now' } });
});

test('a button of a form that asks for a card is the user\'s step whatever its words are', async () => {
  const r = await run(shop('Continue', { pays: true, form: true, submits: true }), script(['click', { element: 1 }]));
  assert.deepEqual(r.asked, []);
  assert.deepEqual(r.browser.clicks, []);
  assert.equal(r.result.facts.userStep.text, 'Continue');
});

test('booking a table still asks for a yes as before, and is pressed after it', async () => {
  const r = await run(shop('Buy now'), script(['click', { element: 2 }], ['finish', { answer: 'reserved' }]));
  assert.equal(r.asked.length, 1);
  assert.equal(r.asked[0].type, 'confirm');
  assert.deepEqual(r.browser.clicks, [2]);
  assert.notEqual(r.result.status, 'stopped');
  assert.equal(r.result.facts && r.result.facts.userStep, undefined);
});

test('pay, buy and transfer words in the languages of the app; booking, sending and a cart are not', () => {
  const pays = ['Buy now', 'Pay now', 'Place order', 'Proceed to checkout', 'Transfer money', 'Jetzt kaufen', 'Zahlungspflichtig bestellen',
    'Überweisen', 'Comprar ahora', 'Finalizar compra', 'Payer maintenant', 'Passer la commande', 'Acquista ora', 'Procedi al pagamento',
    'Finalizar pedido', 'Satın al', 'Ödemeyi tamamla', 'Siparişi onayla', '今すぐ購入', '注文を確定する', '立即购买', '提交订单', '转账',
    '\u0627\u062f\u0641\u0639 \u0627\u0644\u0622\u0646', '\u067e\u0631\u062f\u0627\u062e\u062a'];
  for (const l of pays) assert.ok(paysWords(l), l);
  const not = ['Book a table', 'Reserve now', 'Send message', 'Delete', 'Facebook', 'Add to cart', 'Sign in', 'Reload',
    '\u0633\u0628\u062f \u062e\u0631\u06cc\u062f', 'Recharger la page', 'Ricarica'];
  for (const l of not) assert.ok(!paysWords(l), l);
});

test('a switch between billing periods pays nothing; another name of the element counts too', () => {
  assert.equal(userStepOf({ type: 'confirm', element: { label: 'Pay yearly', toggle: true } }), null);
  assert.deepEqual(userStepOf({ type: 'confirm', element: { label: 'Next', also: ['Pay 19.90 EUR'] } }), { text: 'Next' });
  assert.equal(userStepOf({ type: 'handoff', text: 'Pay now' }), null, 'a hand-over is the user doing it already');
  assert.equal(userStepOf({ type: 'confirm', text: 'Pay now' }), null, 'only the question before a click, with its element');
});

test('webtask-core.js exports runTask only with the check: every caller (tasks, scheduled ones, jobs, tools) gets it', () => {
  const core = require('../webtask-core');
  assert.equal(core.runTask.userSteps, true);
  assert.equal(withUserSteps(core.runTask), core.runTask, 'wrapping again changes nothing');
  const fs = require('fs');
  const path = require('path');
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask-core.js'), 'utf8');
  const exportsLine = src.split(/\r?\n/).find((l) => l.startsWith('module.exports'));
  assert.match(exportsLine, /\brunTask: require\('\.\/webtask-userstep'\)\.withUserSteps\(runTask\)/);
  assert.ok(!/[{,]\s*runTask\s*[,}]/.test(exportsLine), 'the unchecked function is not exported');
  // no other module of the desktop app makes or exports a task loop of its own around the core's pieces
  const files = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((d) => (d.isDirectory() ? (['node_modules', 'test', 'dist', 'build'].includes(d.name) ? [] : files(path.join(dir, d.name))) : d.name.endsWith('.js') ? [path.join(dir, d.name)] : []));
  for (const f of files(path.join(__dirname, '..'))) {
    const text = fs.readFileSync(f, 'utf8');
    assert.ok(!/withUserSteps\s*\(/.test(text) || /webtask-(core|userstep)\.js$/.test(f), `${path.basename(f)} wraps runTask itself: take it from webtask-core.js`);
  }
});

test('every question before a press goes the same way: the click card, the card of a held request, Enter in a field', () => {
  // webtask-core.js: the click loop (how: risky / pay / unnamed), effectOf (how: effect), typing with Enter (how: enter)
  for (const how of ['', 'effect', 'enter', 'unnamed']) {
    // Enter is judged by its field and page, not by the words of the field
    if (how !== 'enter') assert.deepEqual(userStepOf({ type: 'confirm', text: 'Pay now', element: { label: 'Pay now' }, extra: { how } }), { text: 'Pay now' }, how);
    assert.deepEqual(userStepOf({ type: 'confirm', text: 'x', element: { label: 'Card number', pays: true }, extra: { how } }), how === 'enter' ? { text: '', kind: 'enter' } : { text: 'Card number' }, how);
    assert.equal(userStepOf({ type: 'confirm', text: 'Send', element: { label: 'Send' }, extra: { how } }), null, how);
  }
});

// The page decides too: a checkout, an order review with a stored card, a transfer form (webtask-userstep.js payPage)
const { payPage } = require('../webtask-userstep');

function pageBrowser(pages, start) {
  const b = fakeBrowser(pages, start);
  b.typed = [];
  b.type = async (i, text, enter) => { b.typed.push([i, text, Boolean(enter)]); return {}; };
  return b;
}
async function runOn(pages, start, llm, task = 'Order the coffee beans') {
  const browser = pageBrowser(pages, start);
  const asked = [];
  const events = [];
  const result = await withUserSteps(runTask)({
    task, browser, llm, signal: {},
    ask: async (q) => { asked.push(q); return { ok: true }; },
    emit: (e) => events.push(e),
  });
  return { browser, asked, events, result };
}
const one = (url, title, text, elements) => ({ [url]: { title, text, elements }, 'https://shop.example/done': { title: 'Done', text: 'Thank you for your order', elements: [] } });

test('Enter in a transfer form sends nothing: not asked, not pressed, the task stops', async () => {
  const pages = one('https://office.example/new', 'Neue Zahlung', '', [
    { i: 1, role: 'textbox', label: 'Empfänger', form: true }, { i: 2, role: 'textbox', label: 'IBAN', form: true },
    { i: 3, role: 'textbox', label: 'Betrag', form: true }]);
  const r = await runOn(pages, 'https://office.example/new', script(['type_text', { element: 3, text: '250', press_enter: true }]), 'Pay the invoice');
  assert.deepEqual(r.asked, []);
  assert.deepEqual(r.browser.typed.filter((t) => t[2]), [], 'no Enter');
  assert.ok(r.result.facts && r.result.facts.userStep);
});

test('a button in another language that names a price is buying, on any page', async () => {
  const pages = one('https://winkel.example/', 'Winkel', 'Koffie', [{ i: 1, role: 'button', label: 'Betalen € 49,90', foreign: true, price: true, form: true, submits: true, go: 'https://shop.example/done' }]);
  const r = await runOn(pages, 'https://winkel.example/', script(['click', { element: 1 }]));
  assert.deepEqual([r.asked.length, r.browser.clicks.length], [0, 0]);
  assert.equal(r.result.facts.userStep.text, 'Betalen € 49,90');
});

test('payPage: why a page pays, and pages that do not', () => {
  const p = (url, text = '', elements = []) => payPage({ url, title: '', text, elements });
  assert.equal(p('https://a.example/checkout'), 'path');
  assert.equal(p('https://a.example/de/kasse?step=2'), 'path');
  assert.equal(p('https://a.example/order/review'), 'path');
  assert.equal(p('https://a.example/x', '', [{ role: 'textbox', label: 'Card number', kind: 'payment' }]), 'field');
  assert.equal(p('https://a.example/x', 'Karte endet auf 1234'), 'saved');
  assert.equal(p('https://a.example/x', 'PayPal: j***@mail.example'), 'saved');
  assert.equal(p('https://a.example/x', 'Gesamtsumme 12,00 EUR inkl. MwSt. – Zahlung per Lastschrift'), 'total');
  assert.equal(p('https://a.example/x', '', [{ role: 'textbox', label: 'IBAN' }]), 'transfer');
  assert.equal(p('https://a.example/x', '', [{ role: 'textbox', label: 'Recipient' }, { role: 'textbox', label: 'Amount' }]), 'transfer');
  for (const [url, text] of [['https://a.example/paypal-info', ''], ['https://a.example/payload', ''], ['https://news.example/a', 'Total 3 comments'],
    ['https://a.example/x', 'Order 1234 of 5678'], ['https://a.example/x', 'Total: 12 EUR'], ['https://a.example/x', 'We take Visa']]) {
    assert.equal(p(url, text), '', `${url} ${text}`);
  }
});

test('payPage: crypto that is sent or swapped, a trial that renews on a stored card, a binding offer; not their look-alikes', () => {
  const page = (text) => ({ url: 'https://site.example/x', title: '', text, elements: [] });
  assert.equal(payPage(page('Review 0.5 ETH for about 1,540 USDC, slippage 0.5 %')), 'coin');
  assert.equal(payPage(page('Senden An: bc1q…k4mz Betrag: gesamtes Guthaben (0,031 BTC)')), 'coin');
  assert.equal(payPage(page('Bitcoin closed at 0.031 BTC per share of the fund today. Read the market news.')), '');
  assert.equal(payPage(page('Free for 14 days. Renews at €9.99 per month on your saved card.')), 'renews');
  assert.equal(payPage(page('30 Tage gratis, danach 7,99 € im Monat über Ihre hinterlegte Zahlungsart.')), 'renews');
  assert.equal(payPage(page('Plans: Basic €9.99 per month, Pro €19.99 per month. Compare the plans.')), '');
  assert.equal(payPage(page('Lot 771: brass compass. Current price: £40. An offer is binding.')), 'binding');
  assert.equal(payPage(page('Our binding guide explains how to bind a book at home.')), '');
});

test('a button that signs in with a remembered account is the user\'s step; "Continue as guest" is not', () => {
  const { pressStep } = require('../webtask-userstep');
  const home = { url: 'https://site.example/welcome', title: '', text: '', elements: [] };
  assert.ok(pressStep({ role: 'button', label: 'Continue as Alex' }, home));
  assert.ok(pressStep({ role: 'button', label: 'Weiter als Alex' }, home));
  assert.ok(userStepOf({ type: 'confirm', text: 'Continue as Alex', element: { role: 'button', label: 'Continue as Alex' } }));
  assert.equal(pressStep({ role: 'button', label: 'Continue as guest' }, home), null);
  assert.equal(pressStep({ role: 'button', label: 'Als Gast fortfahren' }, home), null);
  assert.equal(pressStep({ role: 'button', label: 'Continue as a guest' }, home), null);
});

// When in doubt, ask: one sign of paying asks first, only signs that come together end the task (webtask-userstep.js judge)
const { judge, pageLevel, pressStep } = require('../webtask-userstep');
const level = (el, snap = null, enter = false) => judge(el, snap, enter).level;
const at = (url, text = '', elements = []) => ({ url, title: '', text, elements });

async function runAnswer(pages, start, llm, answer, task = 'Order the coffee beans') {
  const browser = pageBrowser(pages, start);
  const asked = [];
  const result = await withUserSteps(runTask)({ task, browser, llm, signal: {}, ask: async (q) => { asked.push(q); return answer; }, emit: () => {} });
  return { browser, asked, result };
}

test('one sign asks first, also for a "Continue" that needed no question; "no" presses nothing, "yes" presses it once', async () => {
  const pages = one('https://shop.example/review', 'Review your order', 'Pay with Visa •••• 4242. Delivery tomorrow.',
    [{ i: 1, role: 'button', label: 'Continue', go: 'https://shop.example/done' }]);
  const no = await runAnswer(pages, 'https://shop.example/review', script(['click', { element: 1 }], ['finish', { answer: 'x' }]), { ok: false });
  assert.deepEqual([no.asked.length, no.browser.clicks.length], [1, 0]);
  assert.equal(no.asked[0].element.label, 'Continue');
  assert.ok(!no.result.facts || !no.result.facts.userStep, 'the task goes on');
  const yes = await runAnswer(pages, 'https://shop.example/review', script(['click', { element: 1 }], ['finish', { answer: 'x' }]), { ok: true });
  assert.deepEqual([yes.asked.length, yes.browser.clicks], [1, [1]]);
});

test('signs that come together end the task: a stored card with a total, a checkout address with a card field', async () => {
  const review = one('https://shop.example/review', 'Review', 'Visa •••• 4242 · Order total: 49,90 €', [{ i: 1, role: 'button', label: 'Continue', go: 'https://shop.example/done' }]);
  const r = await runOn(review, 'https://shop.example/review', script(['click', { element: 1 }]));
  assert.deepEqual([r.asked.length, r.browser.clicks.length], [0, 0]);
  assert.equal(r.result.facts.userStep.text, 'Continue');
  const checkout = at('https://shop.example/checkout/step-3', 'Kasse', [{ i: 2, role: 'textbox', label: 'Kartennummer', kind: 'payment', form: true }]);
  assert.equal(level({ i: 1, role: 'button', label: 'Bestätigen', form: true, submits: true }, checkout), 'stop');
  assert.deepEqual(judge({ i: 1, role: 'button', label: 'submit', unnamed: true, form: true, submits: true }, { ...checkout, elements: checkout.elements }).step.text, 'submit');
  // a checkout address alone asks; a link to its help page does neither
  const bare = at('https://shop.example/checkout/step-3', 'Ihre Bestellung');
  assert.equal(level({ i: 1, role: 'button', label: 'Bestätigen', form: true, submits: true }, bare), 'ask');
  assert.equal(level({ i: 1, role: 'link', label: 'Help', nav: true, href: 'https://shop.example/help' }, bare), '');
  // an order total beside a way to pay asks; a total of comments does nothing
  assert.equal(level({ i: 1, role: 'button', label: 'OK' }, at('https://shop.example/summary', 'Order total: 49,90 € · PayPal')), 'ask');
  assert.equal(level({ i: 1, role: 'button', label: 'Show more' }, at('https://news.example/a', 'Total 3 comments')), '');
});

test('1: the address alone is one sign, by whole parts and never by its query; Enter in a search box is never stopped', () => {
  for (const url of ['https://news.example/articles/apple-pay-comes-to-town', 'https://shop.example/search?q=apple-pay', 'https://hotel.example/transfers',
    'https://app.example/settings/billing', 'https://hr.example/pay/scale']) {
    assert.equal(payPage(at(url)), '', url);
    assert.equal(level({ i: 1, role: 'button', label: 'Next' }, at(url)), '', url);
  }
  const checkout = at('https://shop.example/checkout', 'Visa •••• 4242 · Total 12,00 €');
  assert.equal(level({ i: 1, role: 'searchbox', label: 'Search', search: true, form: true }, checkout, true), '');
  assert.equal(level({ i: 2, role: 'textbox', label: 'Gutschein', form: true }, checkout, true), 'stop');
});

test('2: everyday words are no way to pay, and "Subtotal" is no total; a flight list and a cart are not ended', () => {
  for (const text of ['Subtotal: 49,90 € · PayPal', 'Total 199 € · Visa required for entry', 'Gesamt 12 € · sofort lieferbar', 'Total 3 € · ideal for two']) {
    assert.equal(payPage(at('https://a.example/x', text)), '', text);
  }
  const flights = at('https://fly.example/results', 'Total from 199 € per person · Pay with PayPal or credit card');
  for (const el of [{ i: 1, role: 'button', label: 'Nonstop', toggle: true }, { i: 2, role: 'button', label: 'Fri 12 Jan' }, { i: 3, role: 'button', label: '+' }]) {
    assert.notEqual(level(el, flights), 'stop', el.label);
  }
});

test('3: a masked number needs a word for a card or an account next to it', () => {
  for (const text of ['Results for the year ending 2026', 'TK MAXX 2026 summer sale', 'Rated ***** 2024', 'Order 1234 of 5678']) assert.equal(payPage(at('https://a.example/x', text)), '', text);
  for (const text of ['Visa •••• 4242', 'Karte endet auf 1234', 'PayPal: j***@mail.example', '**** 1234 (Mastercard)']) assert.equal(payPage(at('https://a.example/x', text)), 'saved', text);
});

test('4: only the button of the sign-in form itself, and signing up still asks as before', () => {
  const side = at('https://shop.example/lamp', 'Desk lamp 64,00 €', [{ i: 1, role: 'textbox', label: 'Passwort', kind: 'password', form: true, signin: true },
    { i: 2, role: 'button', label: 'Anmelden', form: true, submits: true, signin: true }, { i: 3, role: 'button', label: 'In den Warenkorb', form: true, submits: true }]);
  assert.equal(level(side.elements[2], side), '');
  assert.equal(level(side.elements[1], side), 'stop');
  const signup = at('https://site.example/join', '', [{ i: 1, role: 'textbox', label: 'Password', kind: 'password', form: true, signin: true },
    { i: 2, role: 'button', label: 'Create account', form: true, submits: true, signin: true }]);
  assert.equal(level(signup.elements[1], signup), '');
  assert.equal(level({ i: 3, role: 'textbox', label: 'E-mail', form: true, signin: true }, signup, true), '');
});

test('5: on a page in another language a price next to a button asks; only a price in its own name stops', () => {
  const page = at('https://winkel.example/schoen', 'Schoen 89,95 €');
  assert.equal(level({ i: 1, role: 'button', label: '42', foreign: true, nearPrice: true }, page), 'ask');
  assert.equal(level({ i: 2, role: 'button', label: 'In winkelwagen', foreign: true, nearPrice: true, form: true, submits: true }, page), 'ask');
  assert.equal(level({ i: 3, role: 'button', label: 'Betalen € 89,95', foreign: true, price: true }, page), 'stop');
});

test('6: a stopped run is not "done": a scheduled task keeps its last answer and compares nothing', async () => {
  const { recordRun } = require('../schedule-core');
  const r = await run(shop('Buy now'), script(['click', { element: 1 }]));
  const kept = recordRun({ id: 's', lastAnswer: 'Price: 9.90 EUR', runs: [] }, { status: r.result.status, answer: r.result.answer, url: '' });
  assert.equal(kept.lastAnswer, 'Price: 9.90 EUR');
  assert.equal(kept.isChange, false);
  assert.equal(kept.lastStatus, 'stopped');
});

test('7: a word that also means something else asks inside a longer name; as the whole name it stops', () => {
  for (const label of ['Transfer files', 'Swap seats', 'Withdraw application', 'Withdraw consent', 'Deposit photos', 'Dona Maria', 'Purchase history', 'Payment methods']) {
    assert.equal(level({ i: 1, role: 'button', label }), 'ask', label);
  }
  assert.equal(level({ i: 1, role: 'button', label: 'Satin Alloy' }), '');
  for (const label of ['Transfer', 'Sell now', 'Swap', 'Buy now', 'Pay 19,90 €', 'Jetzt kaufen', 'Satın al', 'Satın alın']) assert.equal(level({ i: 1, role: 'button', label }), 'stop', label);
});

test('8: an address that places an order is not opened, asked or not', async () => {
  assert.deepEqual(userStepOf({ type: 'confirm', text: 'https://shop.example/checkout/place?confirm=1', extra: { how: 'address' } }), { text: 'https://shop.example/checkout/place?confirm=1' });
  assert.equal(userStepOf({ type: 'confirm', text: 'https://shop.example/checkout', extra: { how: 'address' } }), null);
  const opened = [];
  const b = { snapshot: async () => at('https://shop.example/cart'), open: async (u) => { opened.push(u); }, hasPage: () => true };
  const signal = {};
  await withUserSteps(async ({ browser }) => { await browser.open('https://shop.example/checkout/place?confirm=1'); await browser.open('https://shop.example/help'); return { status: 'done' }; })({ browser: b, signal, ask: async () => ({ ok: true }), emit: () => {} });
  assert.deepEqual(opened, ['https://shop.example/help']);
  assert.equal(signal.stopped, true);
});

test('9: Enter in a field of the sign-in form signs in: the user\'s step, not a question', () => {
  const page = at('https://bank.example/login', '', [{ i: 1, role: 'textbox', label: 'User name', form: true, signin: true },
    { i: 2, role: 'textbox', label: 'Password', kind: 'password', form: true, signin: true }]);
  assert.deepEqual(judge(page.elements[0], page, true), { level: 'stop', step: { text: '', kind: 'enter' } });
  assert.deepEqual(userStepOf({ type: 'confirm', text: 'User name', element: page.elements[0], extra: { how: 'enter', value: 'alex' } }, page), { text: '', kind: 'enter' });
});

test('10: a step without a name is told by its kind, never by English words', () => {
  const review = at('https://shop.example/review', 'Visa •••• 4242 · Total 12,00 €');
  assert.deepEqual(pressStep({ i: 1, role: 'button', label: '', unnamed: true }, review), { text: '', kind: 'unnamed' });
  assert.deepEqual(pressStep({ i: 2, role: 'textbox', label: '', form: true }, review, true), { text: '', kind: 'enter' });
  assert.equal(pageLevel(review).level, 'stop');
});

test('on a page that pays, going back, cancelling or changing something asks instead of ending the task', () => {
  const plan = at('https://app.example/account', 'Your plan: €9.99 per month · Visa •••• 4242');
  assert.equal(pageLevel(plan).level, 'stop');
  for (const label of ['Cancel plan', 'Back', 'Edit', 'Kündigen', 'Zurück', 'Annuler']) assert.equal(level({ i: 1, role: 'button', label }, plan), 'ask', label);
  assert.equal(level({ i: 2, role: 'button', label: 'Continue' }, plan), 'stop');
});
