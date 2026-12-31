// "Use this model" in the Model Hub (and in the hints) saves the choice to the account, the same way Settings does, so
// help, letters, file questions and the phone use the model the user chose, not an older one.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { saveChatModel } from '../src/utils/accountModel.js';
import { appSource } from './appSource.mjs';

const src = (f) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('the model alone is sent to the account settings, with the token', async () => {
  const calls = [];
  const ok = await saveChatModel('tok', 'qwen3:8b', async (url, init) => { calls.push({ url, init }); return { ok: true }; });
  assert.equal(ok, true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, '/api/v1/auth/generation-settings');
  assert.equal(calls[0].init.method, 'PUT');
  assert.equal(calls[0].init.headers.Authorization, 'Bearer tok');
  // temperature, top_p and max_tokens are not sent: the engine keeps the saved ones
  assert.deepEqual(JSON.parse(calls[0].init.body), { default_model: 'qwen3:8b' });
});

test('a refused or failed save is reported, nothing is sent without a token or a model', async () => {
  assert.equal(await saveChatModel('tok', 'm', async () => ({ ok: false })), false);
  assert.equal(await saveChatModel('tok', 'm', async () => { throw new Error('offline'); }), false);
  let called = false;
  const spy = async () => { called = true; return { ok: true }; };
  assert.equal(await saveChatModel('', 'm', spy), false);
  assert.equal(await saveChatModel('tok', '', spy), false);
  assert.equal(called, false);
});

test('the app saves every chosen model to the account; Settings, which saves it itself, is not saved twice', () => {
  const app = appSource();
  const choose = app.slice(app.indexOf('const chooseModel = '), app.indexOf('const handleWebTaskReply'));
  assert.match(choose, /saveChatModel\(token, modelName\)/);
  assert.match(app, /onModelSelect=\{chooseModel\}/, 'the Model Hub uses the same choice');
  assert.match(app, /onModel=\{\(m\) => chooseModel\(m, \{ saved: true \}\)\}/);
  // Settings saves the model with the same API
  assert.match(src('hooks/useGeneration.js'), /put\(\{ default_model: name \}\)/);
});
