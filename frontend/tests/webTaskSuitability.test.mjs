// How well a model suits web tasks (desktop/webtask-model.js: suitability): the badge in the model list, the line that
// offers a stronger model that is already on this PC, and after a task that stopped "Continue yourself" and "Retry
// with {model}". Nothing is ever downloaded for it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { appSource } from './appSource.mjs';

const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
const load = (name, swaps) => {
  let src = readFileSync(new URL(`../src/utils/${name}`, import.meta.url), 'utf8');
  for (const [from, to] of swaps) { assert.ok(src.includes(from), from); src = src.replace(from, to); }
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
};
const { webTaskFitText, webTaskModelHint } = await load('webTaskText.js', [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]);
const { modelAdviceOf, retryModelOf } = await import('../src/utils/webTask.js');
const source = (file) => readFileSync(new URL(`../src/${file}`, import.meta.url), 'utf8');

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const CODES = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
const TEXTS = [
  'Web tasks: good', 'Web tasks: limited', 'Web tasks: not suitable',
  'This model can use tools and is large enough for web tasks.',
  'This model is small or cannot use tools: it can do simple web tasks and may stop early on longer ones.',
  'This model is too small for web tasks, or it is not a chat model.',
  '{model} can do only simple web tasks.', '{model} is not suitable for web tasks.',
  '{model} is already on this computer and suits web tasks better.',
  'Use {model}', 'Continue yourself in the window', 'Retry with {model}',
];

test('the badge: good, limited or not suitable, each with its reason; nothing known, no badge', () => {
  assert.deepEqual(webTaskFitText('good'), { label: 'Web tasks: good', reason: 'This model can use tools and is large enough for web tasks.' });
  assert.equal(webTaskFitText('limited').label, 'Web tasks: limited');
  assert.match(webTaskFitText('limited').reason, /small or cannot use tools/);
  assert.equal(webTaskFitText('unsuitable').label, 'Web tasks: not suitable');
  for (const fit of ['', undefined, null, 'tight', 'ok']) assert.equal(webTaskFitText(fit), null);
});

test('the line for a weak model names the stronger one that is already on this PC; a good model gets no line', () => {
  assert.equal(webTaskModelHint({ model: 'qwen3:8b', fit: 'limited', stronger: 'qwen3:14b' }), 'qwen3:8b can do only simple web tasks. qwen3:14b is already on this computer and suits web tasks better.');
  assert.equal(webTaskModelHint({ model: 'qwen3:8b', fit: 'limited', stronger: '' }), 'qwen3:8b can do only simple web tasks.');
  assert.equal(webTaskModelHint({ model: 'nomic-embed-text', fit: 'unsuitable', stronger: 'qwen3:14b' }), 'nomic-embed-text is not suitable for web tasks. qwen3:14b is already on this computer and suits web tasks better.');
  assert.equal(webTaskModelHint({ model: 'qwen3:14b', fit: 'good', stronger: 'qwen3:32b' }), '');
  assert.equal(webTaskModelHint({ model: 'x', fit: '' }), '');
  assert.equal(webTaskModelHint({ model: '', fit: 'limited' }), '');
  assert.equal(webTaskModelHint(), '');
});

test('the desktop app is asked about a model once a minute at most; an older app or a failure knows nothing', async () => {
  const asked = [];
  const bridge = { modelAdvice: async (m) => { asked.push(m); return { fit: 'limited', stronger: 'qwen3:14b' }; } };
  assert.deepEqual(await modelAdviceOf(bridge, 'a:8b', 1000), { fit: 'limited', stronger: 'qwen3:14b' });
  assert.deepEqual(await modelAdviceOf(bridge, ' a:8b ', 30000), { fit: 'limited', stronger: 'qwen3:14b' });
  assert.deepEqual(asked, ['a:8b']);
  await modelAdviceOf(bridge, 'a:8b', 62000);
  assert.deepEqual(asked, ['a:8b', 'a:8b']);
  const NOTHING = { fit: '', stronger: '' };
  assert.deepEqual(await modelAdviceOf({}, 'b:8b'), NOTHING, 'an older desktop app');
  assert.deepEqual(await modelAdviceOf(null, 'b:8b'), NOTHING, 'the browser');
  assert.deepEqual(await modelAdviceOf(bridge, ''), NOTHING);
  assert.deepEqual(await modelAdviceOf({ modelAdvice: async () => { throw new Error('gone'); } }, 'c:8b'), NOTHING);
  assert.deepEqual(await modelAdviceOf({ modelAdvice: () => { throw new Error('gone'); } }, 'd:8b'), NOTHING);
  // only what the app can mean: a known verdict, a stronger model only for a weak one, never the model itself
  assert.deepEqual(await modelAdviceOf({ modelAdvice: async () => ({ fit: 'great', stronger: 'x' }) }, 'e:8b'), NOTHING);
  assert.deepEqual(await modelAdviceOf({ modelAdvice: async () => ({ fit: 'good', stronger: 'x' }) }, 'f:14b'), { fit: 'good', stronger: '' });
  assert.deepEqual(await modelAdviceOf({ modelAdvice: async () => ({ fit: 'limited', stronger: 'g:8b' }) }, 'g:8b'), { fit: 'limited', stronger: '' });
  assert.deepEqual(await modelAdviceOf({ modelAdvice: async () => ({ fit: 'limited', stronger: 7 }) }, 'h:8b'), { fit: 'limited', stronger: '' });
});

test('"Retry with {model}": only after a web task that stopped or was not finished, and only with another model', () => {
  const advice = { fit: 'limited', stronger: 'qwen3:14b' };
  const task = { status: 'error', task: 'find the fee', model: 'qwen3:8b' };
  assert.equal(retryModelOf(task, advice), 'qwen3:14b');
  assert.equal(retryModelOf({ ...task, status: 'stopped' }, advice), 'qwen3:14b');
  assert.equal(retryModelOf({ ...task, task: '', fullTask: 'find the fee' }, advice), 'qwen3:14b');
  for (const status of ['done', 'running', 'starting']) assert.equal(retryModelOf({ ...task, status }, advice), '');
  assert.equal(retryModelOf({ ...task, folder: 'C:\\project' }, advice), '', 'a task in a project folder');
  assert.equal(retryModelOf({ ...task, task: ' ' }, advice), '');
  assert.equal(retryModelOf({ ...task, model: 'qwen3:14b' }, advice), '');
  assert.equal(retryModelOf(task, { fit: 'limited', stronger: '' }), '');
  assert.equal(retryModelOf(task, null), '');
  assert.equal(retryModelOf(null, advice), '');
});

test('the page: the badge in the model list, the line above the chat, and the two buttons of a stopped task', () => {
  const hub = source('components/ModelHubModal.jsx');
  assert.match(hub, /bridge\.modelFits\(installedNames\.split\('\\n'\)\)/);
  assert.match(hub, /<WebTaskFitBadge fit=\{webTaskFits\[m\.name\]\} \/>/);
  const hint = source('components/WebTaskModelHint.jsx');
  assert.match(hint, /onClick=\{\(\) => onUse\(advice\.stronger\)\}/);
  assert.match(hint, /t\('Use \{model\}', \{ model: advice\.stronger \}\)/);
  const card = source('components/WebTaskCard.jsx');
  assert.match(card, /onClick=\{onShowWindow\}>\s*<Hand size=\{14\} \/> \{t\('Continue yourself in the window'\)\}/);
  assert.match(card, /onClick=\{\(\) => onRetryWith\(task, retryModel\)\}/);
  const app = appSource();
  assert.match(app, /<WebTaskModelHint model=\{currentModel\} onUse=\{chooseModel\}/);
  // the retry runs with the model of the button (not the one chosen before the click), as a web task
  assert.match(app, /onRetryWith: busy \|\| offline \? null : \(task, model\) => \{ chooseModel\(model\); handleWebTask\(task\.fullTask \|\| task\.task, \{ model \}\); \}/);
  assert.match(app, /const taskModel = \(retry && retry\.model\) \|\| currentModel;/);
  assert.match(app, /model: taskModel, language: language\(\), previous, folder: !retry && useTerminal/);
  // nothing here downloads a model
  for (const src of [hint, source('components/WebTaskFitBadge.jsx'), source('utils/webTask.js')]) assert.doesNotMatch(src, /models\/pull|api\/pull|pullModel/);
});

test('the texts are translated in all nine languages, with their placeholders', () => {
  for (const code of CODES) {
    const d = dict(code);
    for (const text of TEXTS) {
      assert.ok(d[text] && d[text] !== text, `${code}: ${text}`);
      for (const p of text.match(/\{\w+\}/g) || []) assert.ok(d[text].includes(p), `${code}: ${p} in ${text}`);
    }
    assert.notEqual(d['Web tasks: limited'], d['Web tasks: not suitable'], code);
  }
  // the Persian word for the PC, without the two forms the owner does not want (written as code points: the repository holds only English and German)
  assert.doesNotMatch(TEXTS.map((x) => dict('fa')[x]).join(' '), /\u0631\u0627\u06cc\u0627\u0646\u0647\u0654|\u0631\u0627\u06cc\u0627\u0646\u0647\u200c\u06cc/);
  assert.match(dict('fa')['{model} is already on this computer and suits web tasks better.'], /\u0631\u0627\u06cc\u0627\u0646\u0647/);
});
