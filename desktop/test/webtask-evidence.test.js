// Web tasks: a "done" of a task that creates or saves something needs evidence on the page (webtask-evidence.js).
// On the n8n test PC (8 Dec 2026) a 27b model (qwen3) answered "Workflow angelegt und gespeichert ... inaktiv" for "create the workflow
// 'daily news to Telegram', do not activate", and n8n had saved nothing. The model is a scripted stand-in here, the
// site a fake one with the addresses n8n uses.
const test = require('node:test');
const assert = require('node:assert');
const { runTask } = require('../webtask-core');
const { createEvidence, isWriteTask, savedSign, namesIn, newId } = require('../webtask-evidence');

const BASE = 'https://flows.example';
const LIST = `${BASE}/home/workflows`;
const NEW = `${BASE}/workflow/Q7xY2abc?new=true`; // n8n 3.5 gives the id at once and marks the workflow as new
const SAVED = `${BASE}/workflow/Q7xY2abc`;
const PAGES = () => ({
  [LIST]: { title: 'Overview - n8n', text: 'Overview Create workflow Prod. executions 0 Time saved -- Workflows', shortTexts: ['Overview', 'Create workflow', 'Time saved', '--', 'Workflows'],
    elements: [{ i: 1, role: 'button', label: 'Create workflow', go: NEW }] },
  [NEW]: { title: 'My workflow - n8n', text: 'Personal / My workflow Publish Add first step', shortTexts: ['Personal', 'My workflow', 'Publish', 'Add first step'],
    elements: [{ i: 1, role: 'textbox', label: 'Workflow name' }, { i: 2, role: 'button', label: 'Save', go: SAVED }, { i: 3, role: 'button', label: 'Publish' }, { i: 4, role: 'link', label: 'Overview', go: LIST }] },
  [SAVED]: { title: 'daily news to Telegram - n8n', text: 'Personal / daily news to Telegram Publish', shortTexts: ['Personal', 'daily news to Telegram', 'Publish'],
    elements: [{ i: 1, role: 'textbox', label: 'Workflow name' }, { i: 3, role: 'button', label: 'Publish' }, { i: 4, role: 'link', label: 'Overview', go: LIST }] },
});

function fakeBrowser(pages, start) {
  let at = start;
  const typed = {};
  const looks = [];
  return {
    looks,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { at = pages[url] ? url : '404'; },
    async snapshot() {
      looks.push(at);
      const p = pages[at] || { title: 'Not found', elements: [], text: 'Not found' };
      return { url: at, title: p.title, elements: p.elements.map((e) => (typed[e.i] && e.role === 'textbox' ? { ...e, value: typed[e.i] } : e)), text: p.text || '', shortTexts: p.shortTexts || [], more: false };
    },
    async click(i) { const el = pages[at].elements.find((e) => e.i === i); if (el && el.go) at = el.go; return {}; },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: '', label: el.label }; },
    async type(i, text) { typed[i] = text; return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async read() { return pages[at].text || ''; },
  };
}

function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const c = calls.shift();
    if (!c) return { content: 'no more steps' };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
const TASK = "Erstelle in n8n den Workflow 'daily news to Telegram', nicht aktivieren";
const CLAIM = 'Workflow angelegt und gespeichert. Er ist inaktiv.';

test('the false success on the test PC: a name typed, nothing saved, "created and saved" -> not confirmed', async () => {
  const browser = fakeBrowser(PAGES(), LIST);
  const events = [];
  const llm = script(
    ['click', { element: 1 }], // Create workflow
    ['type_text', { element: 1, text: 'daily news to Telegram' }],
    ['finish', { answer: CLAIM }],
    ['finish', { answer: CLAIM }], // the model says it again after it was told
  );
  const r = await runTask({ task: TASK, browser, llm, ask: async () => ({ ok: true }), emit: (e) => events.push(e) });
  assert.strictEqual(r.status, 'unconfirmed');
  assert.strictEqual(r.facts.saved, 'unconfirmed');
  const answer = events.find((e) => e.type === 'answer');
  assert.strictEqual(answer.facts.saved, 'unconfirmed', 'the app gets the fact and shows "not confirmed" above the answer');
  // the first "done" was not taken: the page was read again and the model told what is missing
  assert.match(said(llm.seen[3]), /found no sign that anything was saved or created/);
  assert.match(said(llm.seen[3]), /saving is NOT confirmed/);
  // read again at each finish, after the last step
  assert.ok(browser.looks.length >= 5);
});

test('saved with the user\'s yes, and the address lost its "new" mark: done', async () => {
  const browser = fakeBrowser(PAGES(), LIST);
  const asked = [];
  const r = await runTask({
    task: TASK, browser,
    llm: script(['click', { element: 1 }], ['type_text', { element: 1, text: 'daily news to Telegram' }], ['click', { element: 2 }], ['finish', { answer: CLAIM }]),
    ask: async (q) => { asked.push(q); return { ok: true }; },
  });
  assert.strictEqual(asked.length, 1, 'Save waited for the user');
  assert.strictEqual(r.status, 'done');
  assert.strictEqual(r.answer, CLAIM);
  assert.ok(!r.facts || !r.facts.saved);
});

test('after the reminder the model saves, then the answer is done', async () => {
  const browser = fakeBrowser(PAGES(), LIST);
  const r = await runTask({
    task: TASK, browser,
    llm: script(['click', { element: 1 }], ['type_text', { element: 1, text: 'daily news to Telegram' }], ['finish', { answer: CLAIM }], ['click', { element: 2 }], ['finish', { answer: CLAIM }]),
    ask: async () => ({ ok: true }),
  });
  assert.strictEqual(r.status, 'done');
});

test('a "no" to Save: the answer cannot be a success', async () => {
  const browser = fakeBrowser(PAGES(), LIST);
  const r = await runTask({
    task: TASK, browser,
    llm: script(['click', { element: 1 }], ['type_text', { element: 1, text: 'daily news to Telegram' }], ['click', { element: 2 }], ['finish', { answer: CLAIM }], ['finish', { answer: CLAIM }]),
    ask: async () => ({ ok: false }),
  });
  assert.strictEqual(r.status, 'unconfirmed');
});

test('a task that only reads is not held to evidence', async () => {
  const browser = fakeBrowser(PAGES(), SAVED);
  const r = await runTask({ task: "Explain the workflow 'daily news to Telegram'", browser, llm: script(['finish', { answer: 'It has no steps yet.' }]), ask: async () => ({ ok: false }) });
  assert.strictEqual(r.status, 'done');
  assert.ok(!r.facts);
});

test('which tasks create or save something', () => {
  for (const t of [TASK, "Create workflow 'daily news to Telegram', do not activate", 'Lege einen neuen Workflow an', 'Speichere den Entwurf', 'Crea un flujo nuevo y guárdalo', 'Crée le workflow « news »',
    'Salva il flusso', "'haber' adlı iş akışını oluştur", '\u06cc\u06a9 \u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0628\u0633\u0627\u0632', '\u0623\u0646\u0634\u0626 \u0633\u064a\u0631 \u0639\u0645\u0644', '创建一个工作流', 'ワークフローを作成して']) {
    assert.ok(isWriteTask(t), t);
  }
  for (const t of ["Explain the workflow 'daily news to Telegram'", 'Erkläre mir, wie man einen Workflow erstellt', 'How do I create a workflow?', 'What does this workflow do?', 'Add the kettle to the basket', 'Find the opening hours']) {
    assert.ok(!isWriteTask(t), t);
  }
});

test('what counts as a saved state: a short text of its own, compared whole', () => {
  assert.strictEqual(savedSign({ shortTexts: ['Personal', 'Saved'] }), 'Saved');
  assert.strictEqual(savedSign({ shortTexts: ['All changes saved.'] }), 'All changes saved.');
  assert.strictEqual(savedSign({ shortTexts: ['Gespeichert'] }), 'Gespeichert');
  assert.strictEqual(savedSign({ elements: [{ label: '✓ Saved' }] }), '✓ Saved');
  assert.strictEqual(savedSign({ shortTexts: ['\u0630\u062e\u06cc\u0631\u0647 \u0634\u062f'] }), '\u0630\u062e\u06cc\u0631\u0647 \u0634\u062f');
  assert.strictEqual(savedSign({ shortTexts: ['保存しました'] }), '保存しました');
  // not: a word inside other words, or the opposite
  for (const x of ['Time saved', 'Unsaved changes', 'Not saved', 'Save', 'Nicht gespeichert']) assert.strictEqual(savedSign({ shortTexts: [x] }), '', x);
  assert.strictEqual(savedSign({ text: 'Saved', shortTexts: [] }), '', 'the running text alone is not enough');
});

test('the names in a task, and the address of a thing that was saved', () => {
  assert.deepStrictEqual(namesIn(TASK), ['daily news to Telegram']);
  assert.deepStrictEqual(namesIn('Erstelle „Tägliche News“ und «Резюме»'), ['Tägliche News', 'Резюме']);
  assert.ok(newId(`${BASE}/workflow/new`, `${BASE}/workflow/AbC123`), 'n8n 1.x: a new id');
  assert.ok(newId(NEW, SAVED), 'n8n 3.5: ?new=true went away');
  assert.ok(!newId(SAVED, `${BASE}/workflow/Q7xY2abc#settings`));
  assert.ok(!newId(NEW, NEW));
  assert.ok(!newId(`${BASE}/workflow/AbC123`, `${BASE}/home/workflows`), 'going to the list is no save');
  assert.ok(!newId(NEW, `https://other.example/workflow/Zz9`), 'another site');
});

test('the name listed on another page counts only when that page did not show it before', () => {
  const pageWith = (url, text) => ({ url, title: '', text, elements: [], shortTexts: [] });
  const ev = createEvidence(TASK);
  ev.look(pageWith(LIST, 'Workflows Time saved'));
  ev.wrote(`${BASE}/workflow/edit1`);
  assert.strictEqual(ev.check(pageWith(`${BASE}/workflow/edit1`, 'daily news to Telegram')).ok, false, 'the editor shows the typed name before any save');
  assert.strictEqual(ev.check(pageWith(LIST, 'Workflows daily news to Telegram Last updated just now')).ok, true);
  const again = createEvidence(TASK);
  again.look(pageWith(LIST, 'Workflows daily news to Telegram')); // there already before the task
  again.wrote(`${BASE}/workflow/edit1`);
  assert.strictEqual(again.check(pageWith(LIST, 'Workflows daily news to Telegram')).ok, false);
  // nothing written at all is no evidence either
  assert.strictEqual(createEvidence(TASK).check(pageWith(SAVED, 'Saved')).ok, false);
});
