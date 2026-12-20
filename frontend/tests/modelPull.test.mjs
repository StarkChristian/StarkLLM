// A failed model download must never look like a finished one (2.7.0 said "installed successfully").
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { readPull, OLLAMA_TOO_OLD, PULL_UNFINISHED } from '../src/utils/modelPull.js';

// a reader that hands out the given pieces, cut anywhere
const reader = (...pieces) => {
  const queue = pieces.map((p) => new TextEncoder().encode(p));
  return { read: async () => (queue.length ? { value: queue.shift(), done: false } : { value: undefined, done: true }) };
};

test('a download that Ollama finishes is a success, and every line is reported', async () => {
  const seen = [];
  await readPull(reader('{"status":"pulling manifest"}\n{"status":"pulling a","digest":"a","total":10,"comp',
    'leted":5}\n{"status":"success"}\n'), (d) => seen.push(d.status));
  assert.deepEqual(seen, ['pulling manifest', 'pulling a', 'success']);
});

test('the success line counts without a line break at the end', async () => {
  await readPull(reader('{"status":"verifying"}\n{"status":"success"}'));
});

test('an error of Ollama is thrown, not logged away', async () => {
  await assert.rejects(readPull(reader('{"status":"pulling manifest"}\n{"error":"pull model manifest: file does not exist"}\n')),
    /file does not exist/);
});

test('an Ollama that is too old for the model is named with both versions, in the language of the user', async () => {
  await assert.rejects(readPull(reader('{"error":"needs Ollama 0.30.9","code":"ollama_too_old","have":"0.17.1","need":"0.30.9"}\n')),
    { code: OLLAMA_TOO_OLD, have: '0.17.1', need: '0.30.9' });
  const src = fs.readFileSync(new URL('../src/components/ModelHubModal.jsx', import.meta.url), 'utf8');
  assert.match(src, /err\.code === OLLAMA_TOO_OLD\) \{\s*toast\.error\(t\('This model needs a newer Ollama/);
});

test('an error in the last line without a line break is thrown too', async () => {
  await assert.rejects(readPull(reader('{"status":"pulling a"}\n{"error":"no space left on device"}')), /no space left/);
});

test('a stream that ends without "success" is an unfinished download', async () => {
  await assert.rejects(readPull(reader('{"status":"pulling a","digest":"a","total":10,"completed":5}\n')), { code: PULL_UNFINISHED });
  await assert.rejects(readPull(reader()), { code: PULL_UNFINISHED });
});

test('a line that is not JSON does not stop the download', async () => {
  await readPull(reader('not json\n\n{"status":"success"}\n'));
});

test('a broken connection while reading fails', async () => {
  const broken = { read: async () => { throw new TypeError('network error'); } };
  await assert.rejects(readPull(broken), /network error/);
});

test('the Model Hub reads downloads this way and selects the model only afterwards', () => {
  const src = fs.readFileSync(new URL('../src/components/ModelHubModal.jsx', import.meta.url), 'utf8');
  const read = src.indexOf('await readPull(');
  assert.ok(read > 0 && read < src.indexOf('onModelSelect(target)'));
  assert.ok(!src.includes('installed successfully'));
});
