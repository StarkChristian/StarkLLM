// Before a task: the chosen local model is asked about at Ollama on this PC (webtask-model.js). A model without tools
// does a task on websites with JSON actions (test/webtask-small.test.js) and does not start in a project folder, a
// small one is told once, and nothing is ever downloaded.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { modelFit, judge, sizeOf, billionsOf, suitableInstalled, readToldSmall, rememberToldSmall } = require('../webtask-model');
const { LOCAL_TOOLS, templateOf } = require('../webtask-knowledge');

// Ollama on this PC: show[name] is the answer of /api/show, tags the list of /api/tags
function ollama({ show = {}, tags = [] } = {}) {
  const calls = [];
  const post = async (url, options = {}) => {
    calls.push(`${options.method || 'GET'} ${url}`);
    if (url.endsWith('/api/tags')) return { ok: true, json: async () => ({ models: tags }) };
    const name = JSON.parse(options.body).model;
    return show[name] ? { ok: true, json: async () => show[name] } : { ok: false, json: async () => ({}) };
  };
  post.calls = calls;
  return post;
}
const caps = (list, size) => ({ capabilities: list, details: { parameter_size: size } });

test('the size of a model: what Ollama names, else the tag of the name', () => {
  assert.strictEqual(billionsOf('14.8B'), 14.8);
  assert.strictEqual(billionsOf('770M'), 0.77);
  assert.strictEqual(billionsOf('latest'), null);
  assert.strictEqual(sizeOf({ details: { parameter_size: '7.6B' } }, 'qwen2.5:14b'), 7.6);
  assert.strictEqual(sizeOf({}, 'qwen2.5:7b-instruct-q4_K_M'), 7);
  assert.strictEqual(sizeOf({}, 'hf.co/someone/qwen3:14b'), 14);
  assert.strictEqual(sizeOf({}, 'llama3.2:latest'), null);
  assert.strictEqual(sizeOf(null, 'mistral'), null);
});

test('no tools: cannot do a task; tools under about 14B: small; 14B and more: fine', () => {
  assert.deepStrictEqual(judge(caps(['completion', 'vision'], '27.4B'), 'gemma3:27b'), { verdict: 'no-tools', size: '27.4B' });
  assert.deepStrictEqual(judge(caps(['completion'], '3.2B'), 'x:3b'), { verdict: 'no-tools', size: '3.2B' });
  assert.deepStrictEqual(judge(caps(['completion', 'tools'], '7.6B'), 'qwen2.5:7b'), { verdict: 'small', size: '7.6B' });
  assert.deepStrictEqual(judge(caps(['completion', 'tools'], '12.2B'), 'x:12b'), { verdict: 'small', size: '12.2B' });
  assert.deepStrictEqual(judge(caps(['completion', 'tools', 'thinking'], '14.8B'), 'qwen3:14b'), { verdict: 'ok', size: '14.8B' });
  assert.deepStrictEqual(judge(caps(['Tools'], '32.8B'), 'qwen3:32b'), { verdict: 'ok', size: '32.8B' });
  assert.strictEqual(judge(caps(['tools'], '770M'), 'tiny').size, '770M');
});

test('an Ollama that names no capabilities holds only the size against a model, and without a size nothing', () => {
  assert.strictEqual(judge({ details: { parameter_size: '7.6B' } }, 'qwen2.5:7b').verdict, 'small');
  assert.strictEqual(judge({ details: {} }, 'qwen3:14b').verdict, 'ok');
  assert.strictEqual(judge({}, 'my-model').verdict, 'unknown');
  assert.strictEqual(judge(null, 'my-model').verdict, 'unknown');
  // tools, but no size anywhere: nothing against it
  assert.strictEqual(judge({ capabilities: ['tools'] }, 'my-model').verdict, 'ok');
});

test('Ollama is asked with /api/show only; no answer is "unknown", never a refusal', async () => {
  const post = ollama({ show: { 'gemma3:4b': caps(['completion', 'vision'], '4.3B'), 'qwen3:14b': caps(['completion', 'tools'], '14.8B') } });
  assert.strictEqual((await modelFit({ model: 'gemma3:4b', post, baseUrl: 'http://o' })).verdict, 'no-tools');
  assert.strictEqual((await modelFit({ model: 'qwen3:14b', post, baseUrl: 'http://o' })).verdict, 'ok');
  assert.strictEqual((await modelFit({ model: 'gone', post, baseUrl: 'http://o' })).verdict, 'unknown');
  assert.deepStrictEqual(await modelFit({ model: 'x', post: async () => { throw new Error('refused'); }, baseUrl: 'http://o' }), { verdict: 'unknown', size: '' });
  assert.deepStrictEqual([...new Set(post.calls)], ['POST http://o/api/show']);
});

test('the fitting models that are already on this PC are named: tools, 14B or more, of this PC, smallest first', async () => {
  const tags = [
    { name: 'gemma3:27b', details: { parameter_size: '27.4B' } },
    { name: 'qwen3:32b', details: { parameter_size: '32.8B' } },
    { name: 'qwen3:14b', details: { parameter_size: '14.8B' } },
    { name: 'qwen2.5:7b', details: { parameter_size: '7.6B' } },
    { name: 'big:120b-cloud', details: { parameter_size: '120B' } },
    { name: 'renamed', details: { parameter_size: '70B' }, remote_host: 'https://ollama.com' },
    { name: 'broken:14b', details: { parameter_size: '14.8B' } },
  ];
  const show = { 'gemma3:27b': caps(['completion', 'vision'], '27.4B'), 'qwen3:32b': caps(['completion', 'tools'], '32.8B'), 'qwen3:14b': caps(['completion', 'tools'], '14.8B'), 'qwen2.5:7b': caps(['completion', 'tools'], '7.6B') };
  const post = ollama({ show, tags });
  assert.deepStrictEqual(await suitableInstalled({ post, baseUrl: 'http://o', not: 'gemma3:4b' }), ['qwen3:14b', 'qwen3:32b']);
  assert.deepStrictEqual(await suitableInstalled({ post, baseUrl: 'http://o', not: 'qwen3:14b' }), ['qwen3:32b']);
  assert.deepStrictEqual(await suitableInstalled({ post, baseUrl: 'http://o', limit: 1 }), ['qwen3:14b']);
  assert.deepStrictEqual(await suitableInstalled({ post: async () => { throw new Error('refused'); }, baseUrl: 'http://o' }), []);
  // the list of installed models and what Ollama says about them: nothing else is asked for, nothing is fetched
  assert.deepStrictEqual([...new Set(post.calls)].sort(), ['GET http://o/api/tags', 'POST http://o/api/show']);
});

test('nothing here or at the start of a task downloads a model', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  assert.doesNotMatch(read('webtask-model.js'), /api\/pull|api\/create|ollama pull/);
  const main = read('webtask.js');
  assert.doesNotMatch(main.slice(main.indexOf('async function modelCheck'), main.indexOf('// ── Scheduled web tasks')), /api\/pull|pull\(/);
});

test('a small model is told once: the models the user went on with are kept', () => {
  const files = {};
  const fake = { readFileSync: (f) => { if (!(f in files)) throw new Error('none'); return files[f]; }, writeFileSync: (f, t) => { files[f] = t; } };
  assert.deepStrictEqual(readToldSmall('t.json', fake), []);
  assert.deepStrictEqual(rememberToldSmall('t.json', fake, 'qwen2.5:7b'), ['qwen2.5:7b']);
  assert.deepStrictEqual(rememberToldSmall('t.json', fake, 'qwen2.5:7b'), ['qwen2.5:7b']);
  assert.deepStrictEqual(rememberToldSmall('t.json', fake, 'llama3.2:3b'), ['qwen2.5:7b', 'llama3.2:3b']);
  assert.deepStrictEqual(readToldSmall('t.json', fake), ['qwen2.5:7b', 'llama3.2:3b']);
  assert.deepStrictEqual(rememberToldSmall('t.json', fake, ''), ['qwen2.5:7b', 'llama3.2:3b']);
  files['t.json'] = '{"not":"a list"}';
  assert.deepStrictEqual(readToldSmall('t.json', fake), []);
});

test('the app checks the model before a task starts, also for scheduled tasks, and the page can answer "go on"', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const main = read('webtask.js');
  const start = main.slice(main.indexOf("ipcMain.handle('webtask:start'"), main.indexOf("ipcMain.handle('webtask:reply'"));
  // before anything of the task begins
  assert.ok(start.indexOf('modelCheck(model, { smallOk: opts.smallOk === true, folder: Boolean(opts.folder) })') > 0);
  assert.ok(start.indexOf('modelCheck(model') < start.indexOf("send({ type: 'started'"));
  // runTask, or the n8n tutor without a model (n8n-tutor.js)
  assert.ok(start.indexOf('modelCheck(model') < start.indexOf('runTask)({'));
  const check = main.slice(main.indexOf('async function modelCheck'), main.indexOf('// ── Scheduled web tasks'));
  // without tools: only a task in a project folder does not start (a web task runs with JSON actions)
  assert.match(check, /'no-tools' && folder\) return \{ error: 'model-no-tools'/);
  assert.match(check, /if \(!smallOk\) return \{ error: 'model-small'/);
  // a scheduled run: small is not held up, and it runs with what is known about its model
  assert.strictEqual(main.split('modelCheck(s.model, { scheduled: true })').length - 1, 2);
  assert.match(main, /lookOnly: true, model: fit\.profile,/);
  assert.match(read('preload.js'), /smallOk: Boolean\(opts && opts\.smallOk\)/);
});

test('a ready n8n workflow carries the model of the task, and its note on the canvas names it', () => {
  const tool = LOCAL_TOOLS.find((x) => x.id === 'n8n');
  for (const name of ['daily-news-telegram', 'news-telegram-error-branch']) {
    const plain = templateOf(tool, name);
    assert.ok(plain.includes("model: 'MODEL_NAME'"), name);
    const text = templateOf(tool, name, { model: 'qwen3:14b' });
    assert.ok(!text.includes('MODEL_NAME'), name);
    assert.ok(text.includes("model: 'qwen3:14b'"), name);
    assert.doesNotThrow(() => JSON.parse(text), name);
  }
  const note = JSON.parse(templateOf(tool, 'daily-news-telegram', { model: 'qwen3:14b' })).nodes.map((n) => (n.parameters && n.parameters.content) || '').join('\n');
  assert.match(note, /"Summarise with local AI" uses your local AI model qwen3:14b, the one chosen in StarkLLM\./);
  assert.doesNotMatch(note, /replace qwen3:14b/);
  // a name that is not a plain model name is not put anywhere
  assert.ok(templateOf(tool, 'daily-news-telegram', { model: "x' }) }}" }).includes('replace MODEL_NAME by a model'));
  // a workflow without a model stays as it is
  assert.strictEqual(templateOf(tool, 'email-to-sheet', { model: 'qwen3:14b' }), templateOf(tool, 'email-to-sheet'));
});
