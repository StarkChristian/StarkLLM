// Notes about a local tool (webtask-knowledge.js): only on an address of this PC that the user allowed, the ready
// workflows are valid n8n workflows without credentials, and the Nordlicht sign-up page of the test kit.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { localToolFor, notesOf, templateOf, loopbackOrigin, LOCAL_TOOLS } = require('../webtask-knowledge');
const { runTask, isRisky, buildMessages } = require('../webtask-core');

const N8N = { url: 'http://127.0.0.1:5678/workflow/new', title: 'My workflow - n8n', elements: [], text: '' };
const ALLOWED = ['http://127.0.0.1:5678'];

test('notes only for an allowed address of this PC that is the tool', () => {
  assert.strictEqual(localToolFor(N8N, ALLOWED).id, 'n8n');
  assert.strictEqual(localToolFor(N8N, []), null, 'nothing allowed');
  assert.strictEqual(localToolFor(N8N, null), null);
  assert.strictEqual(localToolFor(N8N, ['http://127.0.0.1:5679']), null, 'another port is another address');
  assert.strictEqual(localToolFor(N8N, ['https://127.0.0.1:5678']), null, 'another scheme is another address');
  assert.strictEqual(localToolFor({ ...N8N, title: 'Router' }, ALLOWED), null, 'an allowed page that is not the tool');
  // a page on the internet or in the home network never gets them, whatever its title or the list says
  for (const url of ['https://n8n.example.com/workflow/1', 'http://192.168.1.10:5678/workflow/1', 'http://127.0.0.1.example.com:5678/', 'file:///C:/n8n.html']) {
    assert.strictEqual(localToolFor({ ...N8N, url }, [...ALLOWED, new URL(url).origin]), null, url);
    assert.strictEqual(loopbackOrigin(url), '', url);
  }
  assert.strictEqual(loopbackOrigin('http://localhost:5678/x?y=1'), 'http://localhost:5678');
});

test('the notes are short and name the parts of the editor', () => {
  const notes = notesOf(LOCAL_TOOLS[0]);
  assert.ok(notes.length > 500 && notes.length < 4500, `length ${notes.length}`);
  for (const word of ['Add first step', 'Schedule Trigger', 'RSS Read', 'HTTP Request', 'Telegram', 'Execute workflow', 'Active', 'paste_workflow', 'ask_user']) {
    assert.ok(notes.includes(word), word);
  }
  for (const name of LOCAL_TOOLS[0].templates) assert.ok(notes.includes(`"${name}"`), name);
});

test('the ready workflows are valid n8n workflows without credentials', () => {
  const tool = LOCAL_TOOLS[0];
  for (const name of tool.templates) {
    const text = templateOf(tool, name);
    const w = JSON.parse(text);
    assert.ok(typeof w.name === 'string' && w.name, name);
    assert.ok(Array.isArray(w.nodes) && w.nodes.length >= 3, name);
    assert.strictEqual(w.active, false, `${name} is pasted switched off`);
    assert.deepStrictEqual(w.settings, { executionOrder: 'v1' });
    const names = new Set();
    const ids = new Set();
    for (const node of w.nodes) {
      assert.ok(/^n8n-nodes-base\.[A-Za-z]+$/.test(node.type), `${name}: type ${node.type}`);
      assert.ok(typeof node.typeVersion === 'number', `${name}: typeVersion of ${node.name}`);
      assert.ok(Array.isArray(node.position) && node.position.length === 2 && node.position.every(Number.isFinite), `${name}: position of ${node.name}`);
      assert.ok(node.parameters && typeof node.parameters === 'object', `${name}: parameters of ${node.name}`);
      assert.ok(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-8[0-9a-f]{3}-[0-9a-f]{12}$/.test(node.id), `${name}: id of ${node.name}`);
      assert.ok(!names.has(node.name) && !ids.has(node.id), `${name}: ${node.name} twice`);
      names.add(node.name); ids.add(node.id);
      assert.ok(!('credentials' in node), `${name}: ${node.name} has no credentials inside`);
      assert.notStrictEqual(node.type, 'n8n-nodes-base.code', `${name}: no code node`);
      assert.notStrictEqual(node.type, 'n8n-nodes-base.executeCommand', `${name}: no command node`);
    }
    // every arrow starts and ends at a node of the workflow, and every node but notes and the trigger is reached
    const reached = new Set();
    for (const [from, outs] of Object.entries(w.connections)) {
      assert.ok(names.has(from), `${name}: arrow from ${from}`);
      assert.deepStrictEqual(Object.keys(outs), ['main']);
      for (const branch of outs.main) {
        for (const c of branch) {
          assert.ok(names.has(c.node), `${name}: arrow to ${c.node}`);
          assert.strictEqual(c.type, 'main'); assert.strictEqual(c.index, 0);
          reached.add(c.node);
        }
      }
    }
    const triggers = w.nodes.filter((x) => /Trigger$|emailReadImap$/.test(x.type));
    assert.strictEqual(triggers.length, 1, `${name}: one trigger`);
    for (const node of w.nodes) {
      if (node.type.endsWith('stickyNote') || node === triggers[0]) continue;
      assert.ok(reached.has(node.name), `${name}: ${node.name} is connected`);
    }
    // nothing that looks like a secret; requests go to this PC or to the public news feed only
    assert.ok(!/\b\d{8,10}:[\w-]{30,}\b|Bearer |api[_-]?key|password/i.test(text), `${name}: no token`);
    const urls = text.match(/https?:\/\/[^\s"'\\]+/g) || [];
    for (const u of urls) assert.ok(/^http:\/\/127\.0\.0\.1:11434\/|^https:\/\/feeds\.bbci\.co\.uk\//.test(u), `${name}: ${u}`);
  }
  const news = JSON.parse(templateOf(tool, 'daily-news-telegram'));
  const when = news.nodes.find((x) => x.type.endsWith('scheduleTrigger'));
  assert.deepStrictEqual(when.parameters.rule.interval, [{ field: 'days', triggerAtHour: 8 }]);
  const branch = JSON.parse(templateOf(tool, 'news-telegram-error-branch'));
  const ai = branch.nodes.find((x) => x.type.endsWith('httpRequest'));
  assert.strictEqual(ai.onError, 'continueErrorOutput');
  assert.strictEqual(branch.connections[ai.name].main.length, 2, 'a success branch and an error branch');
});

test('the model of the task replaces MODEL_NAME; an odd name does not', () => {
  const tool = LOCAL_TOOLS[0];
  assert.ok(templateOf(tool, 'daily-news-telegram').includes('MODEL_NAME'));
  const withModel = templateOf(tool, ' Daily-News-Telegram ', { model: 'qwen3:14b' });
  assert.ok(withModel.includes("model: 'qwen3:14b'") && !withModel.includes('MODEL_NAME'));
  JSON.parse(withModel);
  assert.ok(templateOf(tool, 'daily-news-telegram', { model: "x' }) }}" }).includes('MODEL_NAME'));
  assert.strictEqual(templateOf(tool, '../n8n'), '');
  assert.strictEqual(templateOf(tool, 'unknown'), '');
});

function n8nBrowser() {
  const pasted = [];
  const clicks = [];
  const page = { ...N8N, elements: [{ i: 1, role: 'button', label: 'Execute workflow' }, { i: 2, role: 'switch', label: 'Inactive' }, { i: 3, role: 'button', label: 'Add first step' }] };
  return {
    pasted, clicks, page,
    hasPage: () => true, async open() {}, async snapshot() { return { ...page, more: false }; },
    async click(i) { clicks.push(i); return {}; }, async focusInfo() { return {}; }, async type() {}, async select(i, o) { return o; },
    async scroll() {}, async back() {}, async read() { return ''; },
    async paste(text) { pasted.push(text); page.text = 'Every day at 8:00 Read the news feed Send to Telegram'; },
  };
}
const calls = (...list) => {
  const seen = [];
  const llm = async (messages, tools) => { seen.push({ messages, tools }); const c = list.shift(); return c ? { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] } : { content: '' }; };
  llm.seen = seen;
  return llm;
};

test('on the allowed n8n page the model gets the notes and can paste a ready workflow', async () => {
  const browser = n8nBrowser();
  const llm = calls(['paste_workflow', { template: 'daily-news-telegram' }], ['finish', { answer: 'ok' }]);
  const steps = [];
  const r = await runTask({ task: 'daily news to Telegram', browser, llm, ask: async () => ({ ok: true }), emit: (e) => { if (e.type === 'step') steps.push(e.action + ':' + e.detail); },
    localAllowed: { origins: ALLOWED, model: 'qwen3:14b' } });
  assert.strictEqual(r.status, 'done');
  assert.ok(llm.seen[0].messages[1].content.includes('Notes of StarkLLM about the tool on this page'));
  assert.ok(llm.seen[0].tools.some((x) => x.function.name === 'paste_workflow'));
  assert.strictEqual(browser.pasted.length, 1);
  assert.strictEqual(JSON.parse(browser.pasted[0]).name, 'Daily news to Telegram (local AI)');
  assert.ok(browser.pasted[0].includes('qwen3:14b'));
  assert.deepStrictEqual(steps, ['paste:daily-news-telegram']);
});

test('without the user\'s allow-list there are no notes and nothing is pasted', async () => {
  const browser = n8nBrowser();
  const llm = calls(['paste_workflow', { template: 'daily-news-telegram' }], ['finish', { answer: 'ok' }]);
  await runTask({ task: 'x', browser, llm, ask: async () => ({ ok: true }) });
  assert.ok(!llm.seen[0].messages[1].content.includes('Notes of StarkLLM'));
  assert.ok(!llm.seen[0].tools.some((x) => x.function.name === 'paste_workflow'));
  assert.strictEqual(browser.pasted.length, 0);
});

test('running or switching on a workflow waits for the user\'s yes', async () => {
  for (const element of [1, 2]) {
    const browser = n8nBrowser();
    const asked = [];
    const llm = calls(['click', { element }], ['finish', { answer: 'ok' }]);
    await runTask({ task: 'x', browser, llm, ask: async (q) => { asked.push(q.type); return { ok: false }; }, localAllowed: { origins: ALLOWED } });
    assert.deepStrictEqual(asked, ['confirm']);
    assert.deepStrictEqual(browser.clicks, [], 'not clicked after a no');
  }
  const browser = n8nBrowser();
  const llm = calls(['click', { element: 3 }], ['finish', { answer: 'ok' }]);
  await runTask({ task: 'x', browser, llm, ask: async () => { throw new Error('no question for "Add first step"'); }, localAllowed: { origins: ALLOWED } });
  assert.deepStrictEqual(browser.clicks, [3]);
});

test('the notes stand outside the untrusted page text', () => {
  const m = buildMessages({ task: 't', language: 'English', history: [], snap: { ...N8N, more: false }, toolNotes: 'NOTES-HERE' })[1].content;
  assert.ok(m.indexOf('NOTES-HERE') > 0 && m.indexOf('NOTES-HERE') < m.indexOf('<untrusted_web_page_text_'));
});

test('making an account is a click the user confirms (en, de, fa)', () => {
  const fa = require('../webtask-risky/fa.json');
  const ar = require('../webtask-risky/ar.json');
  assert.ok(fa.length >= 2 && ar.length >= 1);
  for (const label of ['Create account', 'Konto erstellen', 'Sign up', 'Registrieren', ...fa, ...ar]) assert.ok(isRisky(label), label);
  for (const label of ['Account', 'Kontakt', 'Accounting']) assert.ok(!isRisky(label), label);
});

test('the Nordlicht sign-up page of the test kit', () => {
  const dir = path.join(__dirname, '..', 'tools', 'webtask-site', 'nordlicht');
  const signup = fs.readFileSync(path.join(dir, 'signup.html'), 'utf8');
  const texts = fs.readFileSync(path.join(dir, 'shop.js'), 'utf8');
  const textsFa = fs.readFileSync(path.join(dir, 'texts-fa.js'), 'utf8');
  // both password fields are real password fields: StarkLLM hands them to the user
  assert.strictEqual((signup.match(/type="password" autocomplete="new-password"/g) || []).length, 2);
  for (const id of ['name', 'email', 'pw', 'pw2', 'news', 'terms', 'create']) assert.ok(signup.includes(`id="${id}"`), id);
  // the check is named in a way the code recognises in each language, and the first step does not show it
  for (const lang of ['en', 'de']) assert.ok(new RegExp(lang + ": \{[^}]*?capTitle: '[^']*CAPTCHA").test(texts), lang);
  assert.ok(/capTitle: '[^']*CAPTCHA[^']*'/.test(textsFa), 'fa');
  // the Persian file has every key of the English texts
  const keys = (block) => new Set(block.match(/[a-zA-Z0-9]+(?=: ['{])/g));
  const en = texts.slice(texts.indexOf('en: {'), texts.indexOf('de: {'));
  for (const k of keys(en)) assert.ok(keys(textsFa).has(k), `fa: ${k}`);
  assert.ok(!/captcha/i.test(signup.replace(/<!--[\s\S]*?-->/g, '').replace(/\bcap[A-Z]\w+/g, '')), 'the word comes from the texts, in step 2 only');
  assert.ok(/Demo security check/.test(texts) && /Account created/.test(texts));
  assert.ok(fs.readFileSync(path.join(dir, 'index.html'), 'utf8').includes("page('signup.html')"));
  // no network: no address of another site in the pages
  for (const f of fs.readdirSync(dir)) assert.ok(!/https?:\/\//.test(fs.readFileSync(path.join(dir, f), 'utf8')), f);
});
