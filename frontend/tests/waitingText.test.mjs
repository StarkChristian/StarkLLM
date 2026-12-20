// Why the first word of an answer takes long: the model loads, or it thinks before every answer (qwen3:4b, 20 Dec 2026).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (file) => readFileSync(new URL(`../src/${file}`, import.meta.url), 'utf8');
const source = read('utils/waitingText.js').replace("import { t } from '../i18n';", 'const t = (x, v = {}) => x.replace(/\\{(\\w+)\\}/g, (_, k) => v[k]);');
const { waitingText } = await import(`data:text/javascript,${encodeURIComponent(source)}`);

test('the sentence for each status of the engine', () => {
  assert.equal(waitingText('model_loading'), 'The model is loading…');
  assert.match(waitingText('faster_model:qwen3:4b-instruct'), /^This AI model thinks before every answer.* qwen3:4b-instruct answers at once/);
  for (const nothing of [null, undefined, '', 'faster_model:', 'something else']) assert.equal(waitingText(nothing), '');
});

test('the waiting dots show it, in every language with the name of the model', () => {
  assert.match(read('components/ChatArea.jsx'), /waitingText\(msg\.streamStatus\)/);
  const key = /t\('(This AI model thinks[^']+)'/.exec(read('utils/waitingText.js'))[1];
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) assert.match(JSON.parse(read(`i18n/${code}.json`))[key] || '', /\{model\}/, code);
});
