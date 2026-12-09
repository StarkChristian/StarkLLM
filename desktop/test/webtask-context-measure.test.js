// Web tasks, context step 4 (P7): what goes into the prompt of a long task, measured with the real loop (runTask), a
// fake browser and a scripted model. A price comparison over four shops, 40+ steps: the price of shop B is seen on
// step ~20 and is needed in the final answer. Run with MEASURE=1 to print the table of the PR.
const test = require('node:test');
const assert = require('node:assert');
const { runTask } = require('../webtask-core');
const { neededWindow } = require('../context-size');

const SHOPS = [['shop-a.example', '31.90'], ['shop-b.example', '23.40'], ['shop-c.example', '27.50'], ['shop-d.example', '29.99']];
const filler = (n, seed) => Array.from({ length: Math.ceil(n / 60) }, (_, k) => `Line ${k} of ${seed}: kettles, cups, filters and more. `).join('').slice(0, n);

function shopSite({ huge }) {
  const pages = {};
  for (const [host, price] of SHOPS) {
    const elements = (page) => Array.from({ length: huge ? 160 : 25 }, (_, k) => ({
      i: k + 1, role: 'link', label: `${page} link ${k + 1} ${huge ? filler(90, `${host} ${k}`) : ''}`.trim(), below: huge && k > 40,
    }));
    const at = (path, title, text, read) => { pages[`https://${host}${path}`] = { title, text, read: read || text, elements: elements(title) }; };
    at('/', `${host} home`, huge ? filler(3500, host) : `Welcome to ${host}. Kitchen things.`);
    for (let c = 1; c <= 6; c++) at(`/c${c}`, `${host} category ${c}`, huge ? filler(3500, `${host} c${c}`) : `Category ${c} of ${host}: pots, pans.`);
    const moka = `Moka pot 6 cups, aluminium. Price: ${price} EUR incl. VAT. In stock.`;
    at('/moka', `Moka pot at ${host}`, huge ? `${moka} ${filler(3400, `${host} moka`)}` : moka, huge ? `${moka} ${filler(11900, `${host} moka read`)}` : `${moka} Ships in 2 days.`);
  }
  return pages;
}

function fakeBrowser(pages) {
  let at = null;
  return {
    hasPage: () => Boolean(at),
    async open(url) { at = url; },
    async snapshot() { const p = pages[at]; return { url: at, title: p.title, elements: p.elements, text: p.text, more: true }; },
    async click() { return {}; }, async focusInfo() { return {}; }, async type() { return {}; }, async select(i, o) { return o; },
    async scroll() {}, async back() {},
    async read() { return pages[at].read; },
  };
}

// The model: four shops, each: start page, six categories, the product, read it, (write the price down if it can);
// then finish with the cheapest of the prices it can still see in its prompt.
function scriptedModel(window) {
  const per = [];
  let plan = null;
  let k = 0;
  const steps = [];
  SHOPS.forEach(([host], s) => {
    steps.push(['open_url', { url: `https://${host}/` }]);
    for (let c = 1; c <= 6; c++) steps.push(['open_url', { url: `https://${host}/c${c}` }]);
    steps.push(['open_url', { url: `https://${host}/moka` }], ['read_page', {}], ['note?', { text: `Moka pot 6 cups: ${SHOPS[s][1]} EUR`, host }], ['plan?', { done: [s + 1] }]);
  });
  const llm = async (messages, tools, call = {}) => {
    const names = new Set((tools || []).map((t) => t.function.name));
    const user = messages[1].content;
    per.push({ tokens: neededWindow(messages, tools, call.options && call.options.num_predict), user });
    if (plan === null) {
      plan = names.has('plan');
      if (plan) return { tool_calls: [{ function: { name: 'plan', arguments: { items: SHOPS.map(([h]) => `price at ${h}`) } } }] };
    }
    while (k < steps.length) {
      const [name, args] = steps[k++];
      if (name === 'note?') { if (names.has('note')) return { tool_calls: [{ function: { name: 'note', arguments: { text: args.text } } }] }; continue; }
      if (name === 'plan?') { if (names.has('plan')) return { tool_calls: [{ function: { name: 'plan', arguments: { done: args.done } } }] }; continue; }
      return { tool_calls: [{ function: { name, arguments: args } }] };
    }
    const seen = SHOPS.filter(([, p]) => user.includes(p));
    const best = seen.sort((a, b) => Number(a[1]) - Number(b[1]))[0];
    return { tool_calls: [{ function: { name: 'finish', arguments: { answer: best ? `Cheapest: ${best[0]}, ${best[1]} EUR (compared ${seen.length} of 4 shops).` : 'No prices.' } } }] };
  };
  llm.per = per;
  llm.window = window;
  return llm;
}

async function measure({ huge, window }) {
  const llm = scriptedModel(window);
  const res = await runTask({ task: 'Compare the price of the Moka pot 6 cups at shop-a.example, shop-b.example, shop-c.example and shop-d.example and tell me where it is cheapest.',
    browser: fakeBrowser(shopSite({ huge })), llm, ask: async () => ({ ok: true }), maxSteps: 60, maxMinutes: 60, contextWindow: window, siteRule: () => 'allow' });
  const per = llm.per;
  const last = per[per.length - 1];
  // shop B's page is left at about step 20: from step 30 on, is its price still in the prompt?
  const late = per.slice(29);
  const row = {
    pages: huge ? 'huge' : 'normal', window: window || '-', calls: per.length, status: res.status,
    t1: per[0].tokens, t10: (per[9] || {}).tokens, t20: (per[19] || {}).tokens, t30: (per[29] || {}).tokens, tLast: last.tokens,
    max: Math.max(...per.map((p) => p.tokens)), over: window ? per.filter((p) => p.tokens > window).length : 0,
    bLate: `${late.filter((p) => p.user.includes('23.40')).length}/${late.length}`,
    allLast: SHOPS.filter(([, p]) => last.user.includes(p)).length,
    answer: res.answer || res.error,
  };
  if (process.env.MEASURE) console.log('MEASURE', JSON.stringify(row));
  return row;
}

test('a long price comparison on normal pages: what was found early is still in the prompt at the end', async () => {
  const row = await measure({ huge: false, window: 0 });
  assert.strictEqual(row.status, 'done');
  assert.ok(row.calls >= 30, `a long task: ${row.calls} steps`);
  assert.strictEqual(row.allLast, 4, 'all four prices are in the last prompt');
  assert.match(row.answer, /shop-b\.example, 23\.40 EUR/);
  assert.strictEqual(row.bLate.split('/')[0], row.bLate.split('/')[1], 'the price of shop B stays in every prompt from step 30');
  // the steps are folded: the prompt at the end is not much larger than at step 10
  assert.ok(row.tLast < row.t10 * 1.6, `flat prompt: step 10 ${row.t10}, last ${row.tLast}`);
});

test('a long price comparison on huge pages: the prompt fits the window of the model at every step', async () => {
  const row = await measure({ huge: true, window: 8192 });
  assert.strictEqual(row.status, 'done');
  assert.strictEqual(row.over, 0, `no step is larger than the window (largest ${row.max})`);
  assert.strictEqual(row.allLast, 4);
  assert.match(row.answer, /shop-b\.example, 23\.40 EUR/);
});
