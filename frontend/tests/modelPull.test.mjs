// A failed model download must never look like a finished one (2.7.0 said "installed successfully").
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { readPull, PULL_UNFINISHED, OLLAMA_TOO_OLD } from '../src/utils/modelPull.js';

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

test('Ollama\u2019s "requires a newer version" arrives with its code, so the app can say it in the user\u2019s language', async () => {
  const error = await readPull(reader('{"error":"this model requires a newer version of Ollama","code":"ollama_too_old","need":"0.32.12","have":"0.30.1"}\n'))
    .then(() => null, (e) => e);
  assert.equal(error.code, OLLAMA_TOO_OLD);
  assert.deepEqual([error.need, error.have], ['0.32.12', '0.30.1']);
});
