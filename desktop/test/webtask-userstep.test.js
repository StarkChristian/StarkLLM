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
  assert.equal(r.result.status, 'done');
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
    assert.deepEqual(userStepOf({ type: 'confirm', text: 'Pay now', element: { label: 'Pay now' }, extra: { how } }), { text: 'Pay now' }, how);
    assert.deepEqual(userStepOf({ type: 'confirm', text: 'x', element: { label: 'Card number', pays: true }, extra: { how } }), { text: 'Card number' }, how);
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

test('a stored card on the page: a neutral "Continue" that needed no question is not pressed either', async () => {
  const pages = one('https://shop.example/review', 'Review your order', 'Pay with Visa •••• 4242. Delivery tomorrow.',
    [{ i: 1, role: 'button', label: 'Continue', go: 'https://shop.example/done' }]);
  const r = await runOn(pages, 'https://shop.example/review', script(['click', { element: 1 }], ['finish', { answer: 'done' }]));
  assert.deepEqual(r.browser.clicks, []);
  assert.equal(r.result.facts.userStep.text, 'Continue');
});

test('a checkout address: an unnamed button and "Bestätigen" are the user\'s steps, a link to the help page is not', async () => {
  for (const el of [{ i: 1, role: 'button', label: 'submit', unnamed: true, form: true, submits: true }, { i: 1, role: 'button', label: 'Bestätigen', form: true, submits: true, post: true }]) {
    const pages = one('https://shop.example/checkout/step-3', 'Kasse', 'Ihre Bestellung', [{ ...el, go: 'https://shop.example/done' }]);
    const r = await runOn(pages, 'https://shop.example/checkout/step-3', script(['click', { element: 1 }]));
    assert.deepEqual([r.asked.length, r.browser.clicks.length], [0, 0], el.label);
    assert.ok(r.result.facts && r.result.facts.userStep, el.label);
  }
  const help = one('https://shop.example/checkout', 'Checkout', 'Questions?', [{ i: 1, role: 'link', label: 'Help', nav: true, href: 'https://shop.example/help', go: 'https://shop.example/done' }]);
  const h = await runOn(help, 'https://shop.example/checkout', script(['click', { element: 1 }], ['finish', { answer: 'ok' }]));
  assert.deepEqual(h.browser.clicks, [1]);
  assert.ok(!h.result.facts || !h.result.facts.userStep);
});

test('an order total beside a way to pay marks the page; a total of comments on a news page does not', async () => {
  const pages = one('https://shop.example/summary', 'Summary', 'Order total: 49,90 € · PayPal', [{ i: 1, role: 'button', label: 'OK', go: 'https://shop.example/done' }]);
  const r = await runOn(pages, 'https://shop.example/summary', script(['click', { element: 1 }]));
  assert.deepEqual(r.browser.clicks, []);
  const news = one('https://news.example/a', 'News', 'Total 3 comments', [{ i: 1, role: 'button', label: 'Show more', go: 'https://shop.example/done' }]);
  const n = await runOn(news, 'https://news.example/a', script(['click', { element: 1 }], ['finish', { answer: 'read' }]), 'Read the article');
  assert.deepEqual(n.browser.clicks, [1]);
});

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

test('the question on a page that pays: every acting element and Enter in its fields; links, tabs and choices are not', () => {
  const q = (element, how = '') => ({ type: 'confirm', text: element.label, element, extra: { how } });
  assert.ok(userStepOf(q({ label: 'Weiter', role: 'button' }), 'saved'));
  assert.ok(userStepOf(q({ label: 'Betrag', role: 'textbox', form: true }, 'enter'), 'transfer'));
  assert.equal(userStepOf(q({ label: 'Weiter', role: 'button' }), ''), null);
  for (const el of [{ label: 'Help', role: 'link', nav: true, href: 'https://a/' }, { label: 'Details', role: 'tab' }, { label: 'Monthly', role: 'radio', toggle: true }, { label: 'More', role: 'button', expands: true }]) {
    assert.equal(userStepOf(q(el), 'path'), null, el.label);
  }
  for (const w of ['Zahlung bestätigen', 'Auftrag freigeben', 'Sell now', 'Place bet', 'vorbestellen', 'Jetzt verkaufen']) assert.ok(paysWords(w), w);
});

test('pressStep: a script link on a paying page, a link that places the order, a sign-in button; not a link to the blog', () => {
  const { pressStep } = require('../webtask-userstep');
  const checkout = { url: 'https://shop.example/checkout/step-3', title: '', text: '', elements: [] };
  assert.ok(pressStep({ role: 'link', label: 'Next', href: 'https://shop.example/checkout/step-3#' }, checkout), 'a script link of a checkout');
  const cart = { url: 'https://shop.example/cart', title: '', text: '', elements: [] };
  assert.ok(pressStep({ role: 'link', label: 'Continue', nav: true, href: 'https://shop.example/checkout/place?confirm=1' }, cart), 'an address that places the order');
  assert.equal(pressStep({ role: 'link', label: 'Continue', nav: true, href: 'https://shop.example/checkout' }, cart), null, 'to the checkout is not yet paying');
  const signin = { url: 'https://bank.example/anmelden', title: '', text: '', elements: [{ i: 1, role: 'textbox', label: 'Passwort', kind: 'password', form: true }] };
  assert.ok(pressStep({ role: 'button', label: 'Weiter', form: true, submits: true }, signin), 'the button of a sign-in form');
  const home = { url: 'https://shop.example/', title: '', text: '', elements: [] };
  assert.equal(pressStep({ role: 'link', label: 'Check out our blog', nav: true, href: 'https://shop.example/blog' }, home), null);
  assert.equal(pressStep({ role: 'link', label: 'Airport transfer timetable', nav: true, href: 'https://hotel.example/getting-here/shuttle' }, home), null);
  assert.equal(userStepOf({ type: 'confirm', text: 'Check out our blog', element: { role: 'link', label: 'Check out our blog', nav: true, href: 'https://shop.example/blog' } }), null);
  assert.ok(pressStep({ role: 'link', label: 'Buy now', nav: true, href: 'https://shop.example/buy/123' }, home), 'a link with buying words to a buying address');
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
