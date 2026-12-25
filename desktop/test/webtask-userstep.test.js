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

test('webtask.js runs every task, also a scheduled one, through withUserSteps', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(src, /\nconst runTask = require\('\.\/webtask-userstep'\)\.withUserSteps\(require\('\.\/webtask-core'\)\.runTask\);\r?\n/);
  assert.equal((src.match(/require\('\.\/webtask-core'\)/g) || []).length, 2);
  assert.ok(!/\{[^}]*\brunTask\b[^}]*\} = require\('\.\/webtask-core'\)/.test(src), 'the unwrapped runTask is not taken out');
});

test('every question before a press goes the same way: the click card, the card of a held request, Enter in a field', () => {
  // webtask-core.js: the click loop (how: risky / pay / unnamed), effectOf (how: effect), typing with Enter (how: enter)
  for (const how of ['', 'effect', 'enter', 'unnamed']) {
    assert.deepEqual(userStepOf({ type: 'confirm', text: 'Pay now', element: { label: 'Pay now' }, extra: { how } }), { text: 'Pay now' }, how);
    assert.deepEqual(userStepOf({ type: 'confirm', text: 'x', element: { label: 'Card number', pays: true }, extra: { how } }), { text: 'Card number' }, how);
    assert.equal(userStepOf({ type: 'confirm', text: 'Send', element: { label: 'Send' }, extra: { how } }), null, how);
  }
});
