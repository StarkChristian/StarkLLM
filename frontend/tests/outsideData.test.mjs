// Outside data in a chat (src/utils/outsideData.js): what makes the chat page send content=true to the desktop app.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { chatHasOutsideData, messageHasOutsideData } from '../src/utils/outsideData.js';

test('documents, web pages, web search, web tasks and pictures are outside data', () => {
  assert.equal(messageHasOutsideData({ role: 'assistant', content: 'x', sources: [{ title: 'a.pdf' }] }), true);
  assert.equal(messageHasOutsideData({ role: 'assistant', content: 'x', sources: { web_task: { url: 'https://a.test' } } }), true);
  assert.equal(messageHasOutsideData({ role: 'assistant', content: '', webTask: { status: 'running' } }), true);
  assert.equal(messageHasOutsideData({ role: 'user', content: 'what is this?', image: 'blob:x' }), true);
});

test('an answer of this session counts by the fields the live response fills', () => {
  const live = { role: 'assistant', content: 'x', kbSources: [], wsSources: [], webSources: [], kbUsed: false, sourcesUsed: false, webService: null, memorySources: [] };
  assert.equal(messageHasOutsideData(live), false);
  assert.equal(messageHasOutsideData({ ...live, kbSources: ['a.pdf'] }), true);
  assert.equal(messageHasOutsideData({ ...live, wsSources: ['notes.docx'] }), true);
  assert.equal(messageHasOutsideData({ ...live, webSources: [{ url: 'https://a.test', title: 'a' }] }), true);
  assert.equal(messageHasOutsideData({ ...live, kbUsed: true }), true);
  assert.equal(messageHasOutsideData({ ...live, sourcesUsed: true }), true);
  assert.equal(messageHasOutsideData({ ...live, webService: { service: 'brave', found: 3 } }), true);
  assert.equal(messageHasOutsideData({ ...live, webService: { service: 'brave', reason: 'no-key' } }), false);
  assert.equal(chatHasOutsideData([{ role: 'user', content: 'what does it say?' }, { ...live, kbSources: ['a.pdf'] }]), true);
});

test('the live answer fields this rule reads are the ones the chat page fills', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  for (const k of ['kbSources', 'wsSources', 'webSources', 'kbUsed', 'sourcesUsed', 'webService']) assert.match(app, new RegExp(`\\b${k}:`), k);
});

test('a chat of only the user and the assistant is not marked', () => {
  const chat = [{ role: 'user', content: 'make a workflow' }, { role: 'assistant', content: 'ok', sources: [] }, { role: 'assistant', content: 'ok', sources: {} }, { role: 'system', content: 'Uploading a.pdf…' }];
  assert.equal(chatHasOutsideData(chat), false);
  assert.equal(chatHasOutsideData([...chat, { role: 'assistant', content: 'y', sources: [{ title: 'mail' }] }]), true);
  assert.equal(chatHasOutsideData(null), false);
});

test('the chat page uses this rule for the tool cards', () => {
  const src = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(src, /const hasContent = chatHasOutsideData;/);
});

test('the n8n card says why it asks in every language', () => {
  const keys = ['StarkLLM asks because this chat has read text from outside (web, mail, documents or the result of a workflow). Such text can hide orders for the assistant.',
    'New workflow: “{name}”', 'Steps in it: {types}', 'It can send data to: {hosts}'];
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const d = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const k of keys) {
      assert.ok(d[k] && d[k] !== k, `${lang}: ${k}`);
      for (const v of k.match(/\{\w+\}/g) || []) assert.ok(d[k].includes(v), `${lang}: ${v}`);
    }
  }
});
