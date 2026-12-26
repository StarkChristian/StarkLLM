// Before a task the desktop app checks the chosen model: without tools the task does not start and the user is told
// which kind of model fits; a small model with tools is told once and the user decides. In every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
const load = (name, swaps) => {
  let src = readFileSync(new URL(`../src/utils/${name}`, import.meta.url), 'utf8');
  for (const [from, to] of swaps) { assert.ok(src.includes(from), from); src = src.replace(from, to); }
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
};
const { modelNoToolsText, smallModelQuestion } = await load('webTaskText.js', [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]);

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const CODES = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
const NO_TOOLS = 'The AI model {model} cannot use tools, so it cannot do this task. Please choose a local model that can use tools, with 14B or more, for example qwen3:14b. StarkLLM does not download a model by itself.';
const HAVE = 'Already on this computer and suitable: {models}.';
const SMALL = 'The AI model {model} is small ({size}). Tasks work reliably with 14B or more, for example qwen3:14b; a smaller model may repeat the same steps without finishing. Continue with this model?';

test('a model without tools: said plainly, with the kind of model that fits and the fitting ones already on the PC', () => {
  const text = modelNoToolsText('gemma3:4b');
  assert.match(text, /^The AI model gemma3:4b cannot use tools, so it cannot do this task\./);
  assert.match(text, /14B or more, for example qwen3:14b/);
  assert.match(text, /does not download a model by itself\.$/);
  assert.match(modelNoToolsText('gemma3:4b', ['qwen3:14b', 'qwen3:32b']), /Already on this computer and suitable: qwen3:14b, qwen3:32b\.$/);
  assert.equal(modelNoToolsText('gemma3:4b', []), text);
  assert.equal(modelNoToolsText('gemma3:4b', null), text);
});

test('a small model with tools: one question that says it may repeat steps, with its size', () => {
  const q = smallModelQuestion('qwen2.5:7b', '7.6B');
  assert.match(q, /^The AI model qwen2\.5:7b is small \(7\.6B\)\./);
  assert.match(q, /may repeat the same steps without finishing\. Continue with this model\?$/);
});

test('the texts are translated in all nine languages, with their placeholders and the example model', () => {
  for (const code of CODES) {
    const d = dict(code);
    for (const text of [NO_TOOLS, HAVE, SMALL]) {
      assert.ok(d[text] && d[text] !== text, `${code}: ${text}`);
      for (const p of text.match(/\{\w+\}/g) || []) assert.ok(d[text].includes(p), `${code}: ${p}`);
    }
    for (const text of [NO_TOOLS, SMALL]) assert.ok(d[text].includes('qwen3:14b') && d[text].includes('14B'), `${code}: the example`);
  }
  // Persian: the word for the PC as everywhere in the app
  assert.ok(dict('fa')[HAVE].includes('\u0631\u0627\u06cc\u0627\u0646\u0647'));
});

test('the chat page: no tools ends the start with the text; small asks once and starts again with the user\'s yes', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /r\.error === 'model-no-tools' \? modelNoToolsText\(taskModel, r\.installed\)/);
  const part = app.slice(app.indexOf("r.error === 'model-small'"), app.indexOf("r.error === 'model-small'") + 400);
  assert.match(part, /window\.confirm\(smallModelQuestion\(taskModel, r\.size\)\)/);
  assert.match(part, /bridge\.start\(\{ \.\.\.startWith, smallOk: true \}\)/);
  const scheduled = readFileSync(new URL('../src/components/ScheduledWebTasks.jsx', import.meta.url), 'utf8');
  assert.match(scheduled, /'model-no-tools'\) setRunError\(modelNoToolsText\(r\.model, r\.installed\)\)/);
});
