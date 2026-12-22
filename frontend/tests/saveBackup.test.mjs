// A backup made by hand: the app writes the file, the page never does (it left an empty file until 2.8.4).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { saveBackup } from '../src/utils/saveBackup.js';

const made = { id: 'a'.repeat(32), filename: 'starkllm-2026-12-20_20-00.starkbackup' };
const never = () => { throw new Error('must not be called'); };

test('in the app the app saves it: no picker and no download of the page', async () => {
  let asked = null;
  const win = { showSaveFilePicker: never, starkllmDesktop: { backup: { save: async (x) => { asked = x; return { ok: true, name: 'mine.starkbackup' }; } } } };
  assert.equal(await saveBackup(made, 'tok', { win, request: never }), 'mine.starkbackup');
  assert.deepEqual(asked, { ...made, token: 'tok' });
});

test('a closed window saves nothing, an error is said', async () => {
  const win = (answer) => ({ starkllmDesktop: { backup: { save: async () => answer } } });
  assert.equal(await saveBackup(made, 'tok', { win: win({ canceled: true }), request: never }), null);
  await assert.rejects(saveBackup(made, 'tok', { win: win({ error: 'disk-full', message: 'English' }), request: never, t: (s) => `<${s}>` }), /<There is not enough free space/);
  await assert.rejects(saveBackup(made, 'tok', { win: win({ error: 'gone', message: 'x (404)' }), request: never }), /no longer here/);
  await assert.rejects(saveBackup(made, 'tok', { win: win(undefined), request: never }));
});

test('a browser that may not write removes the empty file and downloads instead', async () => {
  let removed = 0; let clicked = 0; let size = 0;
  const win = {
    showSaveFilePicker: async () => ({ name: 'x', getFile: async () => ({ size }), createWritable: async () => { throw new Error('not allowed'); }, remove: async () => { removed += 1; } }),
    URL: { createObjectURL: () => 'blob:x', revokeObjectURL: () => {} },
    document: { createElement: () => ({ click: () => { clicked += 1; } }), body: { appendChild: () => {}, removeChild: () => {} } },
  };
  const request = async () => ({ ok: true, blob: async () => new Blob(['SLLMBKP']) });
  assert.equal(await saveBackup(made, 'tok', { win, request }), made.filename);
  assert.deepEqual([removed, clicked], [1, 1]);
  size = 500;                                        // an older backup was chosen: it stays
  await saveBackup(made, 'tok', { win, request });
  assert.deepEqual([removed, clicked], [1, 2]);
});

test('the page has no second way to write a backup', () => {
  const page = fs.readFileSync(new URL('../src/components/EncryptedBackupSettings.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(page, /showSaveFilePicker|createWritable/);
  assert.match(page, /saveBackup\(made, token, /);
  const preload = fs.readFileSync(new URL('../../desktop/preload.js', import.meta.url), 'utf8');
  const main = fs.readFileSync(new URL('../../desktop/main.js', import.meta.url), 'utf8');
  assert.match(preload, /invoke\('backup:save'/);
  assert.match(main, /handle\('backup:save'/);
});
