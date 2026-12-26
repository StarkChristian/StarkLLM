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
  for (const k of ['kbSources', 'wsSources', 'webSources', 'kbUsed', 'sourcesUsed', 'webService', 'memorySources']) assert.match(app, new RegExp(`\\b${k}:`), k);
});

test('a chat of only the user and the assistant is not marked', () => {
  const chat = [{ role: 'user', content: 'make a workflow' }, { role: 'assistant', content: 'ok', sources: [] }, { role: 'assistant', content: 'ok', sources: {} }, { role: 'system', content: 'Uploading a.pdf…' }];
  assert.equal(chatHasOutsideData(chat), false);
  assert.equal(chatHasOutsideData([...chat, { role: 'assistant', content: 'y', sources: [{ title: 'mail' }] }]), true);
  assert.equal(chatHasOutsideData(null), false);
});

// the sources object api/chat.py saves with every answer, here for an answer that read nothing (App.jsx keeps it in
// m.sources when a chat is opened again)
const plainSaved = () => ({ mode: 'none', kb_used: false, kb: [], ws: [], evidence: [], warnings: [], waiting_warnings: [],
  web: [], cloud: null, memory: [], language: 'de', speed: { tokens: 42, seconds: 1.5 }, prompt_tokens: 812 });

test('a saved answer that read nothing is not outside data, whatever else it keeps', () => {
  assert.equal(messageHasOutsideData({ role: 'assistant', content: 'Alles Gute!', sources: plainSaved() }), false);
  // written by rule (chat_pipeline/answer_text.py _rule_answer), with its own notices and a cut answer
  assert.equal(messageHasOutsideData({ role: 'assistant', content: 'x', sources: { ...plainSaved(), cut: true, unverified_quotes: [] } }), false);
  assert.equal(messageHasOutsideData({ role: 'assistant', content: 'x', sources: { ...plainSaved(), web_service: { service: 's', reason: 'no key', found: 0 } } }), false);
  const reopened = [{ role: 'user', content: 'Schreib einen Gruß' }, { role: 'assistant', content: 'Alles Gute!', sources: plainSaved() }];
  assert.equal(chatHasOutsideData(reopened), false);
});

test('a saved answer that read documents, the web or a web task is outside data', () => {
  const read = [{ ws: [{ file: 'a.pdf' }] }, { kb: ['b.pdf'] }, { web: [{ title: 't', url: 'https://a.test' }] },
    { evidence: [{ file: 'a.pdf', label: '1' }] }, { searched: { ws: ['a.pdf'] } }, { kb_used: true }, { used: true },
    { web_service: { service: 's', reason: '', found: 3 } }, { photo_check: [{ value: '12,00' }] }, { something_new: ['x'] }];
  for (const extra of read) {
    assert.equal(messageHasOutsideData({ role: 'assistant', content: 'x', sources: { ...plainSaved(), ...extra } }), true, JSON.stringify(extra));
  }
  assert.equal(messageHasOutsideData({ role: 'assistant', content: 'x', sources: { web_task: true, answer: 'done' } }), true);
});

test('the chat page uses this rule for the tool cards', () => {
  const src = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(src, /const hasContent = chatHasOutsideData;/);
});

// a chat opened again: App.jsx keeps the saved sources in m.sources; a saved message has no webTask, image or imageName
test('a chat opened again that ran a web task or was about a picture is still marked', () => {
  const ask = { role: 'user', content: 'Wie teuer ist das Ticket?' };
  // record_web_task (api/web_task_schema.py web_task_sources), also a task that found nothing
  assert.equal(chatHasOutsideData([ask, { role: 'assistant', content: 'Es kostet 49 EUR.', sources: { web_task: true, answer: 'Es kostet 49 EUR.', findings: ['49 EUR'] } }]), true);
  assert.equal(chatHasOutsideData([ask, { role: 'assistant', content: 'Nichts gefunden.', sources: { web_task: true, answer: '' } }]), true);
  // image_question (api/chat.py): the question ends with the picture's name, the answer keeps photo_check, also empty
  const picture = { role: 'user', content: 'Was steht auf der Rechnung?\n\n\u{1F5BC} rechnung.jpg' };
  const answer = { role: 'assistant', content: 'Der Betrag ist 12,00 EUR.', sources: { language: 'de', photo_check: [] } };
  assert.equal(chatHasOutsideData([picture, answer]), true);
  assert.equal(chatHasOutsideData([picture]), true, 'the question alone (an answer that was stopped is saved without sources)');
  assert.equal(chatHasOutsideData([ask, answer]), true, 'the answer alone');
  assert.equal(chatHasOutsideData([{ role: 'user', content: 'Was steht auf der Rechnung?\n\n\u{1F5BC}\uFE0F rechnung.jpg' }]), true);
  assert.equal(chatHasOutsideData([{ role: 'user', content: 'Ein Bild \u{1F5BC} von gestern' }, { role: 'assistant', content: 'ok', sources: { language: 'de' } }]), false);
});

test('a web search that found nothing is not outside data, one that found pages is', () => {
  const live = { role: 'assistant', content: 'x', webService: { service: 'brave', reason: '', found: 0 } };
  assert.equal(messageHasOutsideData(live), false);
  assert.equal(messageHasOutsideData({ ...live, webService: { service: 'brave', reason: '', found: 2 } }), true);
  assert.equal(messageHasOutsideData({ ...live, webService: { service: 'brave' } }), true, 'no count: counted as found');
  const saved = (ws) => ({ role: 'assistant', content: 'x', sources: { mode: 'none', web: [], language: 'de', web_service: ws } });
  assert.equal(messageHasOutsideData(saved({ service: 's', reason: '', found: 0 })), false);
  assert.equal(messageHasOutsideData(saved({ service: 's', reason: '', found: 4 })), true);
});

test('text quoted from an earlier chat is outside data, the user\'s own memories are not', () => {
  const quoted = { kind: 'chat', id: 'c1', chat_id: 7, title: 'Stromvertrag', date: '2026-12-01', text: 'Die Kündigungsfrist ist ...' };
  const own = { id: 'm1', text: 'Ich wohne in Köln.', pinned: true };
  const saved = (memory) => ({ role: 'assistant', content: 'x', sources: { mode: 'none', kb: [], ws: [], web: [], language: 'de', memory } });
  assert.equal(messageHasOutsideData(saved([own])), false);
  assert.equal(messageHasOutsideData(saved([own, quoted])), true);
  const live = { role: 'assistant', content: 'x', memorySources: [{ id: 'm1', text: 'Ich wohne in Köln.', pinned: true }] };
  assert.equal(messageHasOutsideData(live), false);
  assert.equal(messageHasOutsideData({ ...live, memorySources: [{ kind: 'chat', id: 'c1', chatId: 7, title: 'Stromvertrag', date: '', text: '...' }] }), true);
  assert.equal(messageHasOutsideData({ ...live, memorySources: [{ kind: 'recall_offer', id: 'o1' }] }), false, 'only the offer to look');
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
