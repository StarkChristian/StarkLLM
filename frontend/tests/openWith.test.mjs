// "Open with" in Explorer (docs/open-with.md): what the page does with a file the desktop app hands over.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { problemText, readOpened, addTo, askAbout } from '../src/utils/openWith.js';
import { isUploadable } from '../src/utils/uploadTypes.js';
import { appSource } from './appSource.mjs';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test('every type the desktop app takes can be added to a workspace', () => {
  const list = /const EXTENSIONS = \[([^\]]+)\]/.exec(read('../../desktop/open-with.js'))[1].match(/\w+/g);
  assert.ok(list.length >= 10 && list.every((e) => isUploadable(`a.${e}`)));
  const engine = /EXTENSIONS = \(([^)]+)\)/.exec(read('../../backend/app/services/file_question.py'))[1].match(/\w+/g);
  assert.deepEqual(engine, list);
});

test('the content is asked for by its token; a problem has a sentence in every language', async () => {
  const asked = [];
  const file = await readOpened({ read: async (tok) => { asked.push(tok); return { name: 'a.pdf', bytes: new Uint8Array([1, 2]) }; } }, 'tok');
  assert.deepEqual([asked, file.name, file.size, file.type], [['tok'], 'a.pdf', 2, 'application/pdf']);
  await assert.rejects(readOpened({ read: async () => ({ error: 'missing' }) }, 'x'), (e) => e.code === 'missing');
  const codes = ['network', 'missing', 'not-a-file', 'empty', 'too-large', 'unsupported', 'unreadable', 'failed'];
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const texts = JSON.parse(read(`../src/i18n/${lang}.json`));
    for (const c of codes) assert.ok(texts[problemText(c)], `${lang}: ${c}`);
  }
});

test('"Add and ask" uploads to the chosen workspace, "Only ask" never does', async () => {
  const calls = [];
  const answer = (headers = {}) => async (url, opts) => { calls.push([url, opts]); return new Response('{"id":1}', { headers }); };
  const file = new File(['x'], 'a.txt');
  await addTo(7, file, { A: 'b' }, answer());
  assert.equal(calls[0][0], '/api/v1/documents/7/upload');
  const r = await askAbout(file, { question: 'q', previous: { question: 'p', answer: 'a' }, headers: {} }, answer({ 'X-File-Whole': '0', 'X-File-Warnings': '[{"kind":"hidden_text"}]' }));
  assert.equal(calls[1][0], '/api/v1/chat/file-question');
  assert.equal(calls[1][1].body.get('previous_answer'), 'a');
  assert.deepEqual([r.whole, r.warnings.length], [false, 1]);
  await assert.rejects(askAbout(file, { question: 'q' }, async () => new Response('{"detail":{"code":"unreadable"}}', { status: 422 })), (e) => e.code === 'unreadable');
});

test('the dialog reads nothing before a click', () => {
  const src = read('../src/components/OpenWith.jsx');
  assert.equal(src.match(/readOpened\(/g).length, 1);
  assert.ok(src.indexOf('readOpened(bridge') > src.indexOf('const withFile = async'));
  const effect = src.slice(src.indexOf('if (!bridge) return undefined;'), src.indexOf('}, [bridge]);'));
  assert.ok(!/withFile|add\(/.test(effect));
  assert.match(appSource(), /<OpenWith token=\{token\}/);
});
