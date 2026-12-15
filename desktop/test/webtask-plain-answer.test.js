// Web tasks: a reply with text and no tool call is not the answer at once (#641). A chatty model ("Let me look at the
// prices first ...") ended the task half done, because its text became the answer. Now the model is sent back once to
// choose an action or call finish; plain text again right after that ends the task with an "incomplete answer".
const test = require('node:test');
const assert = require('node:assert');
const { runTask, PLAIN_TEXT_NOTE } = require('../webtask-core');

const START = 'https://shop.example/';
const PAGES = {
  [START]: { title: 'Shop', text: 'Lamp 39,90 EUR. Chair 120 EUR.', elements: [{ i: 1, role: 'link', label: 'Chair', go: 'https://shop.example/chair' }] },
  'https://shop.example/chair': { title: 'Chair', text: 'Chair: 120 EUR, in stock.', elements: [] },
};

function fakeBrowser(start = START) {
  let at = start;
  return {
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { at = PAGES[url] ? url : at; },
    async snapshot() { const p = PAGES[at]; return { url: at, title: p.title, elements: p.elements, text: p.text, shortTexts: [], more: false }; },
    async click(i) { const el = PAGES[at].elements.find((e) => e.i === i); if (el && el.go) at = el.go; return {}; },
    async focusInfo() { return { kind: '' }; },
    async type() { return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async read() { return PAGES[at].text; },
  };
}

// replies: a string is plain text, an array is a tool call [name, args]
function script(...replies) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const r = replies.shift();
    if (r === undefined) return { content: '' };
    return typeof r === 'string' ? { content: r } : { tool_calls: [{ function: { name: r[0], arguments: r[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');

test('plain text once: sent back with the note, and the model goes on and finishes properly', async () => {
  const events = [];
  const llm = script(
    'Let me look at the chair first.',
    ['click', { element: 1 }],
    ['finish', { answer: 'The chair costs 120 EUR.' }],
  );
  const r = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm, ask: async () => ({ ok: false }), emit: (e) => events.push(e) });
  assert.strictEqual(r.status, 'done');
  assert.strictEqual(r.answer, 'The chair costs 120 EUR.');
  assert.ok(!r.facts || !r.facts.answer, 'a proper finish is not marked incomplete');
  assert.ok(said(llm.seen[1]).includes(PLAIN_TEXT_NOTE), 'the second call tells the model to choose an action or call finish');
  assert.strictEqual(llm.seen.length, 3);
});

test('plain text twice in a row: the task ends with the text, marked as an incomplete answer', async () => {
  const events = [];
  const llm = script('The chair is probably about 100 EUR.', 'As I said, about 100 EUR.');
  const r = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm, ask: async () => ({ ok: false }), emit: (e) => events.push(e) });
  assert.strictEqual(r.status, 'incomplete');
  assert.strictEqual(r.answer, 'As I said, about 100 EUR.');
  assert.strictEqual(r.facts.answer, 'incomplete');
  const answer = events.find((e) => e.type === 'answer');
  assert.strictEqual(answer.facts.answer, 'incomplete', 'the app gets the fact and shows "incomplete answer" above the text');
  assert.strictEqual(llm.seen.length, 2);
});

test('plain text, an action, plain text again: sent back again, the second note is not a strike', async () => {
  const llm = script('Hmm.', ['click', { element: 1 }], 'Looking at it now.', ['finish', { answer: 'The chair costs 120 EUR.' }]);
  const r = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm, ask: async () => ({ ok: false }) });
  assert.strictEqual(r.status, 'done');
  assert.ok(said(llm.seen[3]).includes(PLAIN_TEXT_NOTE));
});

test('a scheduled task does not count an incomplete answer as an answer (no change alert from it)', async () => {
  const s = require('../schedule-core');
  const llm = script('About 100 EUR.', 'About 100 EUR, I think.');
  const r = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm, ask: s.lookingOnlyAsk, lookOnly: true });
  let x = s.makeSchedule({ task: 'What does the chair cost?', rule: { every: 'day', time: '08:00' } }, 1000, 's1');
  x = s.recordRun(x, { status: 'done', answer: 'The chair costs 120 EUR.' }, 2000);
  x = s.recordRun(x, { status: r.status, answer: r.answer }, 3000);
  assert.strictEqual(x.isChange, false);
  assert.strictEqual(x.lastAnswer, 'The chair costs 120 EUR.');
});

test('the small-model path with tools (compact vocabulary) does the same', async () => {
  const model = { json: false, small: true, plan: false };
  const once = script('Let me check.', ['finish', { answer: 'The chair costs 120 EUR.' }]); // finish keeps its full arguments (#569)
  const r1 = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm: once, ask: async () => ({ ok: false }), model });
  assert.strictEqual(r1.status, 'done');
  assert.match(said(once.seen[1]), /was not taken as the answer/);
  const twice = script('About 100 EUR.', 'About 100 EUR.');
  const r2 = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm: twice, ask: async () => ({ ok: false }), model });
  assert.strictEqual(r2.status, 'incomplete');
  assert.strictEqual(r2.facts.answer, 'incomplete');
});

test('the last step: plain text is not sent back when no step is left, it ends as incomplete', async () => {
  const llm = script(['click', { element: 1 }], 'The chair costs 120 EUR.');
  const r = await runTask({ task: 'What does the chair cost?', browser: fakeBrowser(), llm, ask: async () => ({ ok: false }), maxSteps: 2 });
  assert.strictEqual(r.status, 'incomplete');
  assert.strictEqual(r.answer, 'The chair costs 120 EUR.');
});
