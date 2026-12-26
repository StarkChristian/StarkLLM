// Web tasks with small local models (webtask-small.js, docs/web-tasks.md "Small models"): JSON actions for a model
// without tools, the loop guard, what a step did, and the sampling. The model is a scripted stand-in: no real model runs.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { runTask, buildMessages, systemPrompt, toolsFor } = require('../webtask-core');
const small = require('../webtask-small');
const { profileOf, readModelSettings } = require('../webtask-model');
const { todayLine } = require('../webtask-dates');

// A fake site: pages with elements; click(i) follows `go`, type stores values.
function fakeBrowser(pages, start = null) {
  let at = start;
  const typed = {};
  const clicks = [];
  const opened = [];
  return {
    typed, clicks, opened,
    hasPage: () => Boolean(at),
    async open(url) { opened.push(url); at = pages[url] ? url : '404'; },
    async snapshot() {
      const p = pages[at] || { title: 'Not found', elements: [], text: 'Not found' };
      return { url: at, title: p.title, elements: p.elements.map((e) => (typed[e.i] && e.role === 'textbox' ? { ...e, value: typed[e.i] } : e)), text: p.text || '', more: false };
    },
    async click(i) { clicks.push(i); const el = pages[at].elements.find((e) => e.i === i); if (el && el.go) at = el.go; return {}; },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label, search: el.search }; },
    async type(i, text) { typed[i] = text; return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async leave() { at = null; },
    async read() { return pages[at].text || ''; },
  };
}

// The stand-in model: its replies in order. A string is the text of the reply (a JSON action); an array is a tool call.
function script(...replies) {
  const seen = [];
  const llm = async (messages, tools, call) => {
    seen.push({ messages, tools, call });
    const c = replies.shift();
    if (c === undefined) return { content: JSON.stringify({ action: 'finish', ref: 0, text: 'no more steps', reason: '' }) };
    if (typeof c === 'string') return { content: c };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const act = (action, ref = 0, text = '', reason = 'because') => JSON.stringify({ action, ref, text, reason });
// the full vocabulary, without the short page view and the plan of small models (test/webtask-small-pages.test.js)
const JSON_MODEL = { json: true, small: true, compact: false, plan: false };

const SHOP = {
  'https://shop.example/': {
    title: 'Shop',
    text: 'Coffee beans 500 g for 9.90 EUR.',
    elements: [
      { i: 1, role: 'button', label: 'Book now', go: 'https://shop.example/paid' },
      { i: 2, role: 'textbox', label: 'Password', kind: 'password' },
      { i: 3, role: 'textbox', label: 'E-mail address' },
      { i: 4, role: 'link', label: 'Details', nav: true, go: 'https://shop.example/details' },
      { i: 5, role: 'textbox', label: 'Search the shop', search: true },
      { i: 6, role: 'textbox', label: 'Your message' },
    ],
  },
  'https://shop.example/details': { title: 'Details', text: 'Arabica, roasted in Hamburg.', elements: [{ i: 1, role: 'link', label: 'Back to the shop', nav: true, go: 'https://shop.example/' }] },
  'https://shop.example/paid': { title: 'Paid', text: 'Thank you for your order', elements: [] },
};

// ── 1. JSON actions ──

test('the schema is flat: action (an enum of the task\'s actions), ref, text, reason, all required', () => {
  const actions = small.actionsFor(toolsFor({ browserOn: true }));
  assert.deepStrictEqual(actions, ['open', 'search', 'click', 'type', 'type_enter', 'select', 'scroll', 'back', 'read', 'ask', 'finish']);
  const schema = small.actionSchema(actions);
  assert.deepStrictEqual(Object.keys(schema.properties), ['action', 'ref', 'text', 'reason']);
  assert.deepStrictEqual(schema.properties.action, { type: 'string', enum: actions });
  assert.strictEqual(schema.properties.ref.type, 'integer');
  assert.strictEqual(schema.properties.text.type, 'string');
  assert.strictEqual(schema.properties.reason.type, 'string');
  assert.deepStrictEqual(schema.required, ['action', 'ref', 'text', 'reason']);
  // nothing nested: every property is a plain value
  for (const p of Object.values(schema.properties)) assert.ok(!p.properties && !p.items);
  // fully offline there is no browser: only asking and finishing are left
  assert.deepStrictEqual(small.actionsFor(toolsFor({ browserOn: false })), ['ask', 'finish']);
});

test('a JSON reply becomes the same tool call a larger model makes', () => {
  const all = Object.keys(small.ACTIONS);
  const call = (text) => small.parseAction({ content: text }, all);
  assert.deepStrictEqual(call(act('open', 0, 'https://a.example/')), { name: 'open_url', args: { url: 'https://a.example/' }, reason: 'because', action: 'open' });
  assert.deepStrictEqual(call(act('search', 0, 'coffee')).args, { query: 'coffee' });
  assert.deepStrictEqual(call(act('click', 4)).args, { element: 4 });
  assert.deepStrictEqual(call(act('type', 3, 'hello')).args, { element: 3, text: 'hello' });
  assert.deepStrictEqual(call(act('type_enter', 5, 'beans')).args, { element: 5, text: 'beans', press_enter: true });
  assert.deepStrictEqual(call(act('select', 2, 'Red')).args, { element: 2, option: 'Red' });
  assert.deepStrictEqual(call(act('scroll', 0, 'up')).args, { direction: 'up' });
  assert.deepStrictEqual(call(act('scroll', 0, '')).args, { direction: 'down' });
  assert.strictEqual(call(act('back')).name, 'go_back');
  assert.strictEqual(call(act('read')).name, 'read_page');
  assert.deepStrictEqual(call(act('ask', 0, 'Which size?')), { name: 'ask_user', args: { question: 'Which size?' }, reason: 'because', action: 'ask' });
  assert.deepStrictEqual(call(act('finish', 0, '9.90 EUR')).args, { answer: '9.90 EUR' });
  assert.deepStrictEqual(call(act('paste', 0, 'daily-news-telegram')).args, { template: 'daily-news-telegram' });
});

test('what is not one JSON object with an action of this task is no step, and never an answer', () => {
  const actions = ['click', 'finish'];
  assert.strictEqual(small.parseAction({ content: 'The price is 9.90 EUR.' }, actions), null);
  assert.strictEqual(small.parseAction({ content: '' }, actions), null);
  assert.strictEqual(small.parseAction({ content: '[1, 2]' }, actions), null);
  assert.strictEqual(small.parseAction({ content: act('open', 0, 'https://a.example/') }, actions), null, 'an action the task does not have');
  assert.strictEqual(small.parseAction({ content: '{"action": "click", "ref": 1' }, actions), null, 'cut off');
  assert.strictEqual(small.parseAction(null, actions), null);
  // thinking in front, words around it, a number as text, braces inside a text: the object is still found
  assert.deepStrictEqual(small.parseAction({ content: `<think>hm {"action":"finish"}</think> Here: ${act('click', '4')} Done.` }, actions).args, { element: 4 });
  assert.deepStrictEqual(small.parseAction({ content: act('finish', 0, 'use {braces} and "quotes"') }, actions).args, { answer: 'use {braces} and "quotes"' });
  assert.deepStrictEqual(small.parseAction({ content: '{"action":"FINISH","text":7}' }, actions).args, { answer: '7' });
});

test('a model without tools gets no tools: the schema as format, and the schema again in the system prompt', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const llm = script(act('click', 4), act('finish', 0, 'Arabica.'));
  const result = await runTask({ task: 'What coffee is it?', browser, llm, ask: async () => ({ ok: false }), model: JSON_MODEL });
  assert.strictEqual(result.status, 'done');
  assert.strictEqual(result.answer, 'Arabica.');
  assert.deepStrictEqual(browser.clicks, [4]);
  for (const { messages, tools, call } of llm.seen) {
    assert.strictEqual(tools, null, 'no tools are sent');
    assert.deepStrictEqual(Object.keys(call.format.properties), ['action', 'ref', 'text', 'reason']);
    assert.ok(call.format.properties.action.enum.includes('click') && !call.format.properties.action.enum.includes('paste'));
    const [system, user] = messages;
    assert.match(system.content, /reply with exactly ONE JSON object/);
    assert.match(system.content, /\{"action": one of "open", "search", "click"/);
    assert.match(system.content, /"ref": integer, "text": string, "reason": string\}/);
    assert.match(system.content, /Never put data about the user into "text"/);
    // the rules name the actions, not tools the model does not have
    assert.doesNotMatch(system.content, /ask_user|open_url|search_web|Call exactly one tool/);
    assert.match(system.content, /use the action "ask" so the user does it in the window/);
    assert.match(user.content, /Reply with one JSON object now\.$/m);
    // the page is still marked as data
    assert.match(user.content, /<(untrusted_web_page_text_[0-9a-f]{8})>[\s\S]*<\/\1>/);
  }
});

test('a model with tools is asked as before: tools, no format, the same prompt', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const llm = script(['finish', { answer: 'ok' }]);
  const at = Date.UTC(2026, 11, 16, 17, 5);
  await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), now: () => at, timeZone: 'Europe/Berlin' });
  const { messages, tools, call } = llm.seen[0];
  assert.ok(Array.isArray(tools) && tools.length >= 10);
  assert.strictEqual(call.format, undefined);
  assert.match(messages[0].content, /Call exactly one tool per turn/);
  assert.match(messages[1].content, /Call one tool now\./);
  // no cookie choice stored yet: the prompt says that StarkLLM asks at the first banner (webtask-cookies.test.js)
  // with the rules for note and plan (webtask-context.js): the model has those tools
  // and today's date, computed when the task starts (webtask-dates.js)
  assert.strictEqual(systemPrompt('English', { cookies: '', notes: true, today: todayLine('English', at, 'Europe/Berlin') }), messages[0].content);
});

test('JSON actions keep every rule: a risky click waits for the yes, and a no holds', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const asked = [];
  const result = await runTask({ task: 'How much is the coffee?', browser, llm: script(act('click', 1), act('finish', 0, '9.90 EUR')), ask: async (q) => { asked.push(q.type); return { ok: false }; }, model: JSON_MODEL });
  assert.deepStrictEqual(asked, ['confirm']);
  assert.deepStrictEqual(browser.clicks, []);
  assert.strictEqual(result.answer, '9.90 EUR');
  const yes = fakeBrowser(SHOP, 'https://shop.example/');
  await runTask({ task: 'Buy the coffee', browser: yes, llm: script(act('click', 1), act('finish', 0, 'Bought.')), ask: async () => ({ ok: true }), model: JSON_MODEL });
  assert.deepStrictEqual(yes.clicks, [1]);
});

test('JSON actions never type a password, and never data about the user that the user did not give', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const asked = [];
  await runTask({
    task: 'Sign me up for the newsletter', browser,
    llm: script(act('type', 2, 'hunter2'), act('type', 3, 'alex.muster@example.com'), act('type', 6, 'write to max@example.org'), act('finish', 0, 'ok')),
    ask: async (q) => { asked.push(q.type); return { ok: false }; }, model: JSON_MODEL,
  });
  assert.deepStrictEqual(browser.typed, {}, 'nothing was typed');
  assert.deepStrictEqual(asked, ['handoff', 'handoff', 'handoff']);
  // what the user gave in the task is typed
  const given = fakeBrowser(SHOP, 'https://shop.example/');
  await runTask({ task: 'Put my address anna@example.org into the e-mail field', browser: given, llm: script(act('type', 3, 'anna@example.org'), act('finish', 0, 'ok')), ask: async () => ({ ok: true }), model: JSON_MODEL });
  assert.deepStrictEqual(given.typed, { 3: 'anna@example.org' });
});

test('JSON actions: Enter outside a search asks first, in a search it does not; a CAPTCHA goes to the user', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const asked = [];
  await runTask({ task: 'Send the message hello', browser, llm: script(act('type_enter', 6, 'hello'), act('type_enter', 5, 'beans'), act('finish', 0, 'ok')), ask: async (q) => { asked.push(q.extra && q.extra.how); return { ok: false }; }, model: JSON_MODEL });
  assert.deepStrictEqual(asked, ['enter']);
  assert.deepStrictEqual(browser.typed, { 5: 'beans' });
  const check = fakeBrowser({ 'https://s.example/': { title: 'Check', text: 'Please confirm you are not a robot.', elements: [{ i: 1, role: 'button', label: 'Submit' }] } }, 'https://s.example/');
  const llm = script(act('click', 1));
  const types = [];
  const r = await runTask({ task: 'x', browser: check, llm, ask: async (q) => { types.push(q.type); return { ok: false }; }, model: JSON_MODEL });
  assert.deepStrictEqual(types, ['handoff']);
  assert.strictEqual(llm.seen.length, 0);
  assert.strictEqual(r.status, 'error');
});

test('a reply that is no JSON action is asked for again, and three in a row end the task; text is never taken as the answer', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const llm = script('I think the price is 9.90 EUR.', act('finish', 0, '9.90 EUR'));
  const r = await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), model: JSON_MODEL });
  assert.strictEqual(r.answer, '9.90 EUR');
  assert.match(llm.seen[1].messages[1].content, /Note: Your last reply was not one JSON object/);
  const bad = await runTask({ task: 'x', browser: fakeBrowser(SHOP, 'https://shop.example/'), llm: script('a', 'b', 'c', act('finish', 0, 'late')), ask: async () => ({ ok: false }), model: JSON_MODEL });
  assert.strictEqual(bad.status, 'error');
  assert.match(bad.error, /did not choose a step three times/);
});

test('a task in a project folder is never run with JSON actions (its file tools need tool calls)', async () => {
  const terminal = { folderName: 'p', shell: 'sh', tools: [], overview: () => '', has: () => false, changedFiles: () => [], memory: () => '' };
  const llm = script(['finish', { answer: 'ok' }]);
  await runTask({ task: 'x', browser: fakeBrowser(SHOP), llm, ask: async () => ({ ok: false }), model: JSON_MODEL, terminal, browserOn: false });
  assert.ok(Array.isArray(llm.seen[0].tools));
  assert.strictEqual(llm.seen[0].call.format, undefined);
});

test('which models answer with JSON actions: no tools always; small ones with tools by family or by the setting', () => {
  const caps = (list, size) => ({ capabilities: list, details: { parameter_size: size } });
  // dolphin3 (8B) has no tools capability
  assert.deepStrictEqual(profileOf(caps(['completion'], '8.0B'), 'dolphin3:8b'), { verdict: 'no-tools', size: '8B', json: true, small: true });
  // a large model without tools: JSON actions, but not the sampling of a small one
  assert.deepStrictEqual(profileOf(caps(['completion', 'vision'], '27.4B'), 'gemma3:27b'), { verdict: 'no-tools', size: '27.4B', json: true, small: false });
  // no tools and no size known: handled as small
  assert.strictEqual(profileOf({ capabilities: ['completion'] }, 'my-model').small, true);
  // tools and small: tool calls, the sampling of a small model
  assert.deepStrictEqual(profileOf(caps(['completion', 'tools'], '8.2B'), 'qwen3:8b'), { verdict: 'small', size: '8.2B', json: false, small: true });
  // qwen3.5 up to 9B: its tool-call template is not trusted
  assert.strictEqual(profileOf(caps(['completion', 'tools'], '9.1B'), 'qwen3.5:9b').json, true);
  assert.strictEqual(profileOf(caps(['completion', 'tools'], '9.1B'), 'hf.co/someone/qwen3.5:9b').json, true);
  assert.strictEqual(profileOf(caps(['completion', 'tools'], '27B'), 'qwen3.5:27b').json, false);
  // 14B and more: as before
  assert.deepStrictEqual(profileOf(caps(['completion', 'tools', 'thinking'], '14.8B'), 'qwen3:14b'), { verdict: 'ok', size: '14.8B', json: false, small: false });
  assert.deepStrictEqual(profileOf(caps(['completion', 'tools'], '12.2B'), 'x:12b'), { verdict: 'small', size: '12.2B', json: false, small: false });
  // the setting: every small model with tools, or none of them; a model without tools has no other way
  assert.strictEqual(profileOf(caps(['completion', 'tools'], '8.2B'), 'qwen3:8b', { jsonActions: 'small' }).json, true);
  assert.strictEqual(profileOf(caps(['completion', 'tools'], '14.8B'), 'qwen3:14b', { jsonActions: 'small' }).json, false);
  assert.strictEqual(profileOf(caps(['completion', 'tools'], '9.1B'), 'qwen3.5:9b', { jsonActions: 'off' }).json, false);
  assert.strictEqual(profileOf(caps(['completion'], '8.0B'), 'dolphin3:8b', { jsonActions: 'off' }).json, true);
  // an Ollama that names nothing: nothing changes
  assert.deepStrictEqual(profileOf({}, 'my-model'), { verdict: 'unknown', size: '', json: false, small: false });
  // the settings file: missing or broken is the default
  const files = { 'ok.json': '{"jsonActions":"small"}', 'bad.json': '[1]', 'broken.json': '{' };
  const fake = { readFileSync: (f) => { if (!(f in files)) throw new Error('none'); return files[f]; } };
  assert.deepStrictEqual(readModelSettings('ok.json', fake), { jsonActions: 'small' });
  for (const f of ['bad.json', 'broken.json', 'none.json']) assert.deepStrictEqual(readModelSettings(f, fake), {});
});

test('the app: a model without tools starts a web task with JSON actions, not a task in a project folder; nothing is downloaded', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  const check = main.slice(main.indexOf('async function modelCheck'), main.indexOf('// ── Scheduled web tasks'));
  assert.match(check, /fit\.verdict === 'no-tools' && folder\) return \{ error: 'model-no-tools'/);
  assert.doesNotMatch(check, /api\/pull|pull\(/);
  const chat = main.slice(main.indexOf('function ollamaChat'), main.indexOf('async function modelNotAllowed'));
  // tools only when there are some, the format of the reply when the step has one, and never a repeat penalty
  assert.match(chat, /\.\.\.\(Array\.isArray\(tools\) && tools\.length \? \{ tools \} : \{\}\)/);
  assert.match(chat, /\.\.\.\(call\.format \? \{ format: call\.format \} : \{\}\)/);
  assert.match(chat, /think: call\.think === true/);
  const code = (main + fs.readFileSync(path.join(__dirname, '..', 'webtask-small.js'), 'utf8')).replace(/^\s*\/\/.*$/gm, '');
  assert.doesNotMatch(code, /repeat_penalty|presence_penalty|frequency_penalty/);
  const start = main.slice(main.indexOf("ipcMain.handle('webtask:start'"), main.indexOf("ipcMain.handle('webtask:reply'"));
  assert.match(start, /modelCheck\(model, \{ smallOk: opts\.smallOk === true, folder: Boolean\(opts\.folder\) \}\)/);
  assert.match(start, /localTool: local, model: profile,/);
});

// ── 2. The loop guard ──

const LOOP = {
  'https://a.example/': { title: 'A', text: 'a', elements: [{ i: 1, role: 'link', label: 'More', nav: true, go: 'https://a.example/' }, { i: 2, role: 'link', label: 'Other', nav: true, go: 'https://a.example/b' }] },
  'https://a.example/b': { title: 'B', text: 'b', elements: [{ i: 1, role: 'link', label: 'Home', nav: true, go: 'https://a.example/' }] },
};

test('the fingerprint of a step: action, element, address and the page as it is', () => {
  const snap = { url: 'https://a.example/', title: 'A', text: 'a', elements: [{ i: 1, role: 'link', label: 'More' }] };
  const fp = small.fingerprint({ name: 'click', args: { element: 1 } }, snap);
  assert.strictEqual(fp, small.fingerprint({ name: 'click', args: { element: 1 } }, { ...snap }));
  assert.notStrictEqual(fp, small.fingerprint({ name: 'click', args: { element: 2 } }, snap), 'another element');
  assert.notStrictEqual(fp, small.fingerprint({ name: 'type_text', args: { element: 1 } }, snap), 'another action');
  assert.notStrictEqual(fp, small.fingerprint({ name: 'click', args: { element: 1 } }, { ...snap, url: 'https://a.example/x' }), 'another address');
  assert.notStrictEqual(fp, small.fingerprint({ name: 'click', args: { element: 1 } }, { ...snap, text: 'a!' }), 'another text');
  assert.notStrictEqual(fp, small.fingerprint({ name: 'click', args: { element: 1 } }, { ...snap, scroll: 400 }), 'another place');
  assert.notStrictEqual(fp, small.fingerprint({ name: 'click', args: { element: 1 } }, { ...snap, elements: [{ i: 1, role: 'link', label: 'More', value: 'x' }] }), 'another value');
  assert.strictEqual(small.pageHash(null), '');
  const guard = small.createLoopGuard();
  assert.deepStrictEqual([guard.see('a'), guard.see('a'), guard.see('b'), guard.see('a')], [1, 2, 1, 3]);
  guard.unsee('a');
  assert.strictEqual(guard.see('a'), 3);
  guard.reset();
  assert.strictEqual(guard.see('a'), 1);
});

test('the second identical step is not done again and the model is told; the third ends the task and says what, where and why', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const llm = script(...Array.from({ length: 10 }, () => ['click', { element: 1 }]));
  const events = [];
  const result = await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), emit: (e) => events.push(e) });
  assert.deepStrictEqual(browser.clicks, [1], 'the click was done once');
  assert.strictEqual(llm.seen.length, 3, 'three calls of the model, not thirty');
  // the synthetic result of the second try
  const second = llm.seen[2].messages[1].content;
  assert.match(second, /Result of your last step \(click\): not done again: this did not change the page; choose a different action\./);
  assert.match(second, /Note: You chose exactly the same step again \(click \[1\] More\)/);
  // the end: what was done, where it stopped and why
  assert.strictEqual(result.status, 'error');
  assert.match(result.error, /^The AI model chose the same step three times \(click \[1\] More\) and the page did not change, so the task was stopped after 1 steps on a\.example\.$/);
  assert.deepStrictEqual(result.stop, { why: 'loop', action: 'click', detail: '[1] More', steps: 1, site: 'a.example' });
  const end = events.find((e) => e.type === 'error');
  assert.deepStrictEqual(end.stop, result.stop);
  assert.strictEqual(end.steps, 1);
});

test('the same holds with JSON actions and without a page', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const r = await runTask({ task: 'x', browser, llm: script(act('scroll', 0, 'down'), act('scroll', 0, 'down'), act('scroll', 0, 'down')), ask: async () => ({ ok: false }), model: JSON_MODEL });
  assert.deepStrictEqual(r.stop, { why: 'loop', action: 'scroll', detail: 'down', steps: 1, site: 'a.example' });
  const none = fakeBrowser({});
  none.open = async () => { throw new Error('net::ERR_NAME_NOT_RESOLVED'); };
  const r2 = await runTask({ task: 'x', browser: none, llm: script(...[1, 2, 3, 4].map(() => ['open_url', { url: 'https://nowhere.example/' }])), ask: async () => ({ ok: false }) });
  // an address that cannot be opened is no loop of the model (MSI B1): the third failure ends the task with the real error
  assert.strictEqual(r2.stop, undefined);
  assert.match(r2.error, /^The same step failed three times \(open https:\/\/nowhere\.example\/\): net::ERR_NAME_NOT_RESOLVED$/);
});

test('the same step on a page that changed is a new step; going there and back is not a loop at once', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const c = (i) => ['click', { element: i }];
  // A -> B -> A: each click is on another page than the one before
  const r = await runTask({ task: 'x', browser, llm: script(c(2), c(1), ['finish', { answer: 'ok' }]), ask: async () => ({ ok: false }) });
  assert.strictEqual(r.status, 'done');
  assert.deepStrictEqual(browser.clicks, [2, 1]);
  // typing changes the field, so the same typing on the changed page is counted from one again
  const shop = fakeBrowser(SHOP, 'https://shop.example/');
  const t = ['type_text', { element: 5, text: 'beans' }];
  const r2 = await runTask({ task: 'x', browser: shop, llm: script(t, t, ['finish', { answer: 'ok' }]), ask: async () => ({ ok: false }) });
  assert.strictEqual(r2.status, 'done');
});

test('a question and the answer are not steps of the guard; a step the user refused has its own count', async () => {
  const browser = fakeBrowser(SHOP, 'https://shop.example/');
  const q = (k) => ['ask_user', { question: `Which size (${k})?` }];
  const same = ['ask_user', { question: 'Which size?' }];
  const r = await runTask({ task: 'x', browser, llm: script(same, q(1), same, ['finish', { answer: 'ok' }]), ask: async () => ({ ok: true, text: '500 g' }) });
  assert.strictEqual(r.status, 'done');
  // "Book now" refused, then tried again and again: the end names the refusal, as before
  let asked = 0;
  const b = ['click', { element: 1 }];
  const r2 = await runTask({ task: 'x', browser: fakeBrowser(SHOP, 'https://shop.example/'), llm: script(b, b, b, b, b), ask: async () => { asked++; return { ok: false }; } });
  assert.strictEqual(asked, 1);
  assert.strictEqual(r2.status, 'error');
  assert.notStrictEqual((r2.stop || {}).why, 'loop');
  // three different buttons the user refused: the end names the refusal, as before
  const three = { 'https://s.example/': { title: 'S', text: 's', elements: [1, 2, 3].map((i) => ({ i, role: 'button', label: `Book ${i}` })) } };
  const r3 = await runTask({ task: 'x', browser: fakeBrowser(three, 'https://s.example/'), llm: script(...[1, 2, 3].map((i) => ['click', { element: i }])), ask: async () => ({ ok: false }) });
  assert.match(r3.error, /kept trying "Book 3", which the user did not allow/);
});

test('a step that failed was not done: the same step may be tried again, and is told as a problem, not as a repeat', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const click = browser.click;
  let fails = 1;
  browser.click = async (i) => { if (fails-- > 0) throw new Error('the place of the element is not in view'); return click(i); };
  const b = ['click', { element: 1 }];
  const llm = script(b, b, ['finish', { answer: 'ok' }]);
  const events = [];
  const r = await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: true }), emit: (e) => events.push(e) });
  assert.strictEqual(r.status, 'done');
  assert.deepStrictEqual(events.filter((e) => e.type === 'step').map((e) => e.action), ['problem', 'click']);
  assert.deepStrictEqual(browser.clicks, [1], 'the second try was done');
  assert.match(llm.seen[1].messages[1].content, /That did not work: the place of the element is not in view/);
  assert.doesNotMatch(llm.seen[2].messages[1].content, /It was not done again/);
  // a step that fails every time is no loop of the model (MSI B1): each failure is told as a problem, and the third ends
  // the task with the real error, not with "the AI model chose the same step three times"
  const broken = fakeBrowser(LOOP, 'https://a.example/');
  broken.click = async () => { throw new Error('the element is no longer on the page'); };
  const again = script(b, b, b, b);
  const r2 = await runTask({ task: 'x', browser: broken, llm: again, ask: async () => ({ ok: true }) });
  assert.strictEqual(again.seen.length, 3);
  assert.doesNotMatch(again.seen[2].messages[1].content, /It was not done again/);
  assert.strictEqual(r2.stop, undefined);
  assert.match(r2.error, /^The same step failed three times \(click \[1\] More\): the element is no longer on the page$/);
});

test('after the user worked in the window, a step may be right again', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const signal = { stopped: false, paused: false, untilResumed: async () => { signal.paused = false; } };
  let n = 0;
  const llm = async () => {
    n++;
    if (n === 2) signal.paused = true;
    return { tool_calls: [{ function: n > 4 ? { name: 'finish', arguments: { answer: 'ok' } } : { name: 'click', arguments: { element: 1 } } }] };
  };
  const r = await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), signal });
  // 1: done; 2: thrown away (the user took over); 3: done again after the pause; 4: the repeat is noticed; 5: finish
  assert.deepStrictEqual(browser.clicks, [1, 1]);
  assert.strictEqual(r.status, 'done');
});

// ── 3. What a step did ──

test('the model is told what its last step did: url_changed and page_changed', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const llm = script(['click', { element: 2 }], ['scroll', { direction: 'down' }], ['read_page', {}], ['finish', { answer: 'ok' }]);
  await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }) });
  const user = (k) => llm.seen[k].messages[1].content;
  assert.doesNotMatch(user(0), /Result of your last step/);
  assert.match(user(1), /Result of your last step \(click\): url_changed: yes, page_changed: yes\.$/m);
  assert.match(user(2), /Result of your last step \(scroll\): url_changed: no, page_changed: no\. It had no effect: this did not change the page; choose a different action\.$/m);
  // reading is no step that changes the page: no result line for it
  assert.doesNotMatch(user(3), /Result of your last step/);
  assert.strictEqual(small.resultLine({ action: 'click', pageChanged: true }), 'Result of your last step (click): url_changed: no, page_changed: yes.');
});

test('a blocked page is final: the result says "blocked" with the reason and not to retry; the third try ends the task', async () => {
  const pages = { 'https://ok.example/': { title: 'Ok', text: 'ok', elements: [] } };
  const browser = fakeBrowser(pages);
  const open = ['open_url', { url: 'https://casino.example/' }];
  const llm = script(open, open, open, ['finish', { answer: 'never' }]);
  const events = [];
  const r = await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), siteRule: (h) => (h === 'casino.example' ? 'block' : ''), emit: (e) => events.push(e) });
  assert.deepStrictEqual(browser.opened, [], 'never opened');
  const told = llm.seen[1].messages[1].content;
  assert.match(told, /Result of your last step \(open_url\): blocked: casino\.example is not allowed by the site rules\. This is blocked by policy, do not retry; ask the user or finish\./);
  assert.match(llm.seen[2].messages[1].content, /blocked by policy, do not retry; ask the user or finish/);
  assert.strictEqual(r.status, 'error');
  assert.strictEqual(r.error, 'casino.example was not opened because you did not allow it.');
  assert.deepStrictEqual(r.stop, { why: 'blocked', site: 'casino.example', steps: 1 });
  assert.strictEqual(events.filter((e) => e.type === 'step' && e.action === 'blocked').length, 1);
});

test('a page that a click reaches and the rules block: left at once, told as blocked, and the third time ends the task', async () => {
  const pages = {
    'https://a.example/': { title: 'A', text: 'a', elements: [{ i: 1, role: 'link', label: 'Partner', nav: true, go: 'https://bad.example/' }] },
    'https://bad.example/': { title: 'Bad', text: 'bad', elements: [] },
  };
  const browser = fakeBrowser(pages, 'https://a.example/');
  const steps = [];
  for (let k = 0; k < 4; k++) steps.push(['click', { element: 1 }], ['open_url', { url: 'https://a.example/' }]);
  const llm = script(...steps);
  const r = await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), siteRule: (h) => (h === 'bad.example' ? 'block' : '') });
  assert.match(llm.seen[1].messages[1].content, /Result of your last step: blocked: bad\.example is not allowed by the site rules\. This is blocked by policy, do not retry; ask the user or finish\./);
  assert.strictEqual(r.status, 'error');
  assert.strictEqual(r.stop.why, 'blocked');
  assert.strictEqual(r.stop.site, 'bad.example');
  assert.ok(browser.clicks.length <= 3);
});

// ── 4. Sampling ──

test('sampling: about 0.3 for a small model, a little more after each noticed repeat, never thinking, never a repeat penalty', () => {
  const s0 = small.sampling({ small: true });
  assert.deepStrictEqual(s0, { think: false, options: { num_ctx: 16384, temperature: 0.3, top_p: 0.9, num_predict: 1024 } });
  assert.deepStrictEqual([1, 2, 3, 9].map((heat) => small.sampling({ small: true, heat }).options.temperature), [0.45, 0.6, 0.7, 0.7]);
  // a larger model: as before, now with an explicit limit of the output
  assert.deepStrictEqual(small.sampling({}), { think: false, options: { num_ctx: 16384, temperature: 0.1, num_predict: 2048 } });
  assert.strictEqual(small.sampling({ small: true, terminal: true }).options.num_predict, 4096);
  for (const s of [s0, small.sampling({}), small.sampling({ small: true, heat: 5 })]) {
    assert.ok(s.options.num_ctx > 0 && s.options.num_predict > 0);
    assert.ok(s.options.temperature > 0, 'never 0: a small model at 0 repeats the same wrong step for ever');
    for (const k of ['repeat_penalty', 'presence_penalty', 'frequency_penalty', 'repeat_last_n']) assert.ok(!(k in s.options), k);
  }
});

test('a task hands the sampling to each call of the model, and raises the temperature after a repeat', async () => {
  const browser = fakeBrowser(LOOP, 'https://a.example/');
  const c = ['click', { element: 1 }];
  const llm = script(c, c, ['click', { element: 2 }], ['finish', { answer: 'ok' }]);
  await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: false }), model: { json: false, small: true, compact: false, plan: false } });
  assert.deepStrictEqual(llm.seen.map((s) => s.call.options.temperature), [0.3, 0.3, 0.45, 0.45]);
  assert.ok(llm.seen.every((s) => s.call.think === false && s.call.options.num_predict === 1024 && s.call.options.num_ctx === 16384));
  // a larger model keeps its low temperature
  const big = script(['finish', { answer: 'ok' }]);
  await runTask({ task: 'x', browser: fakeBrowser(LOOP, 'https://a.example/'), llm: big, ask: async () => ({ ok: false }) });
  assert.strictEqual(big.seen[0].call.options.temperature, 0.1);
});

test('the prompt of a step: the result line stands before the note, outside the page frame', () => {
  const snap = { url: 'https://a.example/', title: 'A', elements: [], text: 'page text' };
  const [, user] = buildMessages({ task: 'x', language: 'English', history: ['click: [1] More'], snap, note: 'a note', result: small.resultLine({ action: 'click' }), nonce: 'abcd1234' });
  assert.ok(user.content.indexOf('Result of your last step (click)') < user.content.indexOf('Note: a note'));
  assert.ok(user.content.indexOf('Note: a note') < user.content.indexOf('<untrusted_web_page_text_abcd1234>'));
});
