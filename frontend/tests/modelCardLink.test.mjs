// The Model Hub: the recommendation names a model by its id, so every card shows that id and the id in the sentence
// leads to its card. Leading there never chooses the model.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { sentenceParts, cardPlace, namedModels } from '../src/utils/modelCardLink.js';
import { isolate } from '../src/utils/bidi.js';

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const HUB = read('../src/components/ModelHubModal.jsx');
const CSS = read('../src/components/ModelHubModal.module.css');

test('the sentence is cut at the model ids, and the invisible isolation marks leave with the id', () => {
  const text = `StarkLLM recommends ${isolate('qwen3:4b-instruct')}: better than ${isolate('gemma3:4b')}.`;
  assert.deepEqual(sentenceParts(text, ['gemma3:4b', 'qwen3:4b-instruct']), [
    { text: 'StarkLLM recommends ' }, { model: 'qwen3:4b-instruct' }, { text: ': better than ' }, { model: 'gemma3:4b' }, { text: '.' },
  ]);
  assert.deepEqual(sentenceParts('For questions about images: gemma3:4b', ['gemma3:4b']), [{ text: 'For questions about images: ' }, { model: 'gemma3:4b' }]);
  assert.deepEqual(sentenceParts('gemma3:4b.', ['gemma3:4b']), [{ model: 'gemma3:4b' }, { text: '.' }]);
});

test('an id is not found inside a longer id, and a sentence without ids stays one piece', () => {
  assert.deepEqual(sentenceParts('Use qwen3:4b-instruct now', ['qwen3:4b']), [{ text: 'Use qwen3:4b-instruct now' }]);
  assert.deepEqual(sentenceParts('Use someone/qwen3:4b now', ['qwen3:4b']), [{ text: 'Use someone/qwen3:4b now' }]);
  assert.deepEqual(sentenceParts('Use qwen3:4b and qwen3:4b-instruct', ['qwen3:4b', 'qwen3:4b-instruct']),
    [{ text: 'Use ' }, { model: 'qwen3:4b' }, { text: ' and ' }, { model: 'qwen3:4b-instruct' }]);
  assert.deepEqual(sentenceParts('No model here.', ['gemma3:4b']), [{ text: 'No model here.' }]);
  assert.deepEqual(sentenceParts('', ['gemma3:4b']), []);
  assert.deepEqual(sentenceParts('gemma3:4b', []), [{ text: 'gemma3:4b' }]);
});

test('in every language each sentence about a model gives a link for every model it names', () => {
  const en = read('../src/utils/modelFitText.js') + read('../src/utils/modelLanguageText.js') + HUB;
  const KEYS = [...new Set([...en.matchAll(/t\('((?:StarkLLM recommends|Keep your model|No AI model that fits on this computer writes \{language\} well|For web tasks, project folders|For questions about images)[^']*)'/g)].map((m) => m[1]))];
  assert.equal(KEYS.length, 9, KEYS.join('\n'));
  const values = { model: isolate('qwen3:4b-instruct'), suggestion: isolate('gemma3:4b'), other: isolate('phi3.5:3.8b') };
  const names = ['qwen3:4b-instruct', 'gemma3:4b', 'phi3.5:3.8b', 'qwen3:4b'];
  for (const lang of ['en', 'de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const texts = lang === 'en' ? null : JSON.parse(read(`../src/i18n/${lang}.json`));
    for (const key of KEYS) {
      const pattern = texts ? texts[key] : key;
      assert.ok(pattern, `${lang}: ${key}`);
      const wanted = Object.keys(values).filter((k) => pattern.includes(`{${k}}`));
      const sentence = pattern.replace(/\{(model|suggestion|other)\}/g, (_, k) => values[k]);
      const found = sentenceParts(sentence, names).filter((p) => p.model).map((p) => p.model).sort();
      assert.deepEqual(found, wanted.map((k) => values[k].slice(1, -1)).sort(), `${lang}: ${key}`);
      assert.equal(sentenceParts(sentence, names).some((p) => p.text && /[\u2068\u2069]/.test(p.text)), false, `${lang}: ${key}`);
    }
  }
});

test('the card of a model: the offered list first, then the installed ones, none for an unknown model', () => {
  const catalog = [{ name: 'gemma3:4b', title: 'Gemma 3 (4B)' }, { name: 'nomic-embed-text:latest' }];
  const installed = [{ name: 'gemma3:4b' }, { name: 'mine:7b' }];
  assert.deepEqual(cardPlace('gemma3:4b', catalog, installed), { tab: 'explore', name: 'gemma3:4b' });
  assert.deepEqual(cardPlace('nomic-embed-text', catalog, installed), { tab: 'explore', name: 'nomic-embed-text:latest' });
  assert.deepEqual(cardPlace('mine:7b', catalog, installed), { tab: 'installed', name: 'mine:7b' });
  assert.equal(cardPlace('gone:1b', catalog, installed), null);
  assert.equal(cardPlace('gemma3:12b', catalog, installed), null);
});

test('the ids a recommendation may name', () => {
  assert.deepEqual(namedModels({ text: { name: 'a:1', instead_of: 'b:2', tool_model: { name: 'c:3' } }, vision: { name: 'd:4' } }, { name: 'e:5' }), ['a:1', 'b:2', 'c:3', 'd:4', 'e:5']);
  assert.deepEqual(namedModels(null), []);
});

test('the Model Hub shows the id on each card and links both sentences to the cards', () => {
  assert.match(HUB, /<code className=\{styles\.cardId\} dir="ltr">\{model\.name\}<\/code>/);
  assert.match(HUB, /data-model-id=\{model\.name\}/);
  assert.match(HUB, /data-model-id=\{m\.name\}/);
  assert.match(HUB, /withCardLinks\(recommendedText\)/);
  assert.match(HUB, /withCardLinks\(t\('For questions about images: \{model\}', \{ model: isolate\(/);
  for (const cls of ['cardId', 'cardLink', 'pointedCard']) assert.match(CSS, new RegExp(`\\.${cls}\\b`), cls);
});

test('the link only shows the card: it never chooses the model or closes the window', () => {
  const show = HUB.slice(HUB.indexOf('const showCard'), HUB.indexOf('const isPointed'));
  assert.ok(show.length > 100);
  assert.doesNotMatch(show, /onModelSelect|onClose|handlePullModel|toast/);
  assert.match(show, /type="button"[^>]*onClick=\{\(\) => showCard\(part\.model\)\}>\{part\.model\}</);
});
