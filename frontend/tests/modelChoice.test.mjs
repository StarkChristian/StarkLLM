// The chosen chat model when it is not installed: the best installed one (named by the engine), never simply the first.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { installedChoice } from '../src/utils/modelChoice.js';

const names = ['dolphin3:8b', 'llava:latest', 'llama3.1:latest', 'qwen3.5:9b'];

test('a chosen model that is installed is never replaced', () => {
  for (const n of names) assert.deepEqual(installedChoice(n, names, 'qwen3.5:9b'), { model: n, replaced: false });
  // a name without a tag is the same model; the list shows its full name
  assert.deepEqual(installedChoice('llama3.1', names, 'qwen3.5:9b'), { model: 'llama3.1:latest', replaced: false });
});

test('a missing model is replaced by the best installed one', () => {
  assert.deepEqual(installedChoice('qwen2.5:7b', names, 'qwen3.5:9b'), { model: 'qwen3.5:9b', replaced: true });
  assert.deepEqual(installedChoice('qwen3.5:27b', names, 'qwen3.5:9b'), { model: 'qwen3.5:9b', replaced: true });
});

test('nothing is replaced without a list, without a suitable model, or for the default model of the engine', () => {
  assert.deepEqual(installedChoice('qwen2.5:7b', [], 'qwen3.5:9b'), { model: 'qwen2.5:7b', replaced: false });
  assert.deepEqual(installedChoice('qwen2.5:7b', ['llava:latest'], null), { model: 'qwen2.5:7b', replaced: false });
  assert.deepEqual(installedChoice('', names, 'qwen3.5:9b'), { model: '', replaced: false });
});

test('Settings does not choose a model by itself', () => {
  const settings = ['hooks/useGeneration.js', 'components/SettingsAnswers.jsx'].map((f) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8')).join('\n');
  assert.doesNotMatch(settings, /chatModelOf|models\[0\]/);
  assert.match(settings, /installedChoice\(/);
});
