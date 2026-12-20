// §52 (2.7.0 rc3): after "Confirm and run" the user had to press "Send the result to the assistant" before the model
// answered, and a tool call without its path ran as it was. The result now goes on by itself, and a path the desktop
// app filled in is shown on the card before the user confirms.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { toolResultMessage, shouldSendResult, filledArguments, cancelledResult, isFailedResult } from '../src/utils/toolResult.js';

test('the result message: the heading in the user\'s language, then the text or the JSON', () => {
  assert.equal(toolResultMessage('Ergebnis des Werkzeugs list_directory:', '[FILE] a.pdf'), 'Ergebnis des Werkzeugs list_directory:\n\n[FILE] a.pdf');
  assert.equal(toolResultMessage('Result of the tool x:', { n: 1 }), 'Result of the tool x:\n\n```json\n{\n  "n": 1\n}\n```');
});

test('the result goes to the assistant once, after a run, when the chat can take it', () => {
  assert.equal(shouldSendResult({ executed: true, hasResult: true, canSend: true, alreadySent: false }), true);
  assert.equal(shouldSendResult({ executed: true, hasResult: true, canSend: true, alreadySent: true }), false);
  assert.equal(shouldSendResult({ executed: false, hasResult: true, canSend: true, alreadySent: false }), false);
  assert.equal(shouldSendResult({ executed: true, hasResult: false, canSend: true, alreadySent: false }), false);
  assert.equal(shouldSendResult({ executed: true, hasResult: true, canSend: false, alreadySent: false }), false);
});

test('a path filled in by the desktop app is shown on the card with its folder', () => {
  const check = { ok: true, roots: ['C:\\StarkLLM-test\\watch'], fill: { args: { path: 'C:\\StarkLLM-test\\watch' }, filled: ['path'], missing: [] } };
  assert.deepEqual(filledArguments(check), { text: '{\n  "path": "C:\\\\StarkLLM-test\\\\watch"\n}', filled: ['path'], folder: 'C:\\StarkLLM-test\\watch' });
  assert.equal(filledArguments({ ok: true, fill: { args: { path: '.' }, filled: [], missing: [] } }), null);
  assert.equal(filledArguments({ ok: true }), null);
  assert.equal(filledArguments(null), null);
});

test('the card sends the result after the confirmed run itself and keeps it visible; the approval stays', () => {
  const card = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
  const run = card.slice(card.indexOf('const handleConfirmRun'), card.indexOf('runRef.current = handleConfirmRun'));
  // both ways a tool runs (a tool of an MCP server, a built-in tool) send the result once it is there
  assert.equal(run.split('sendResult(').length - 1, 2);
  assert.ok(run.indexOf("setStatus('executed')") < run.indexOf('sendResult(r.result)'));
  assert.ok(run.indexOf('sendResult(data.result)') > run.indexOf('setExecResult(data.result)'));
  // the result stays in the card; the second button is only there when sending did not work
  assert.match(card, /status === 'executed' && execResult[\s\S]*resultBox/);
  assert.match(card, /onSendToolResult && !sent &&/);
  assert.match(card, /The result was sent to the assistant\./);
  // the yes is still needed: Confirm and run, and the desktop app's own approval rules
  assert.match(card, /onClick=\{\(\) => handleConfirmRun\(false\)\}/);
  assert.match(card, /confirmed: auto !== true/);
  // the arguments the desktop app filled in are what the card shows (and runs)
  assert.match(card, /b\.check\(toolName, chatId, \(parsedCall && parsedCall\.arguments\) \|\| \{\}, content\)/);
  assert.match(card, /setEditedArgs\(filled\.text\)/);
});

test('the new card texts are translated', () => {
  for (const lang of ['de', 'es', 'fr', 'it', 'tr']) {
    const texts = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const key of ['The result was sent to the assistant.', 'The assistant gave no folder. StarkLLM filled in the folder of this connection: {folder}',
      'The assistant left out {args}. StarkLLM filled it in.']) {
      assert.ok(texts[key], `${lang}: ${key}`);
      for (const ph of key.match(/\{\w+\}/g) || []) assert.ok(texts[key].includes(ph), `${lang}: ${ph} in ${key}`);
    }
  }
});

// 2.8.0 rc1: after Cancel the chat stayed silent. The card sends a "cancelled" result (the backend knows it by
// "cancelled_by_user", services/refused_calls.py), so the assistant answers without the tool.
test("Cancel sends a cancelled result, as a tool result the chat knows", () => {
  const msg = toolResultMessage("Result of the tool fetch_cited_chunk:", cancelledResult());
  assert.ok(msg.startsWith("Result of the tool fetch_cited_chunk:\n\n```json\n"));
  assert.ok(msg.includes("\"status\": \"cancelled_by_user\""));
  const card = readFileSync(new URL("../src/components/ToolCallCard.jsx", import.meta.url), "utf8");
  const cancel = card.slice(card.indexOf("const handleCancel"), card.indexOf("const handleConfirmRun"));
  assert.match(cancel, /onSendToolResult\(toolResultMessage\(t\('Result of the tool \{tool\}:'/);
  assert.match(cancel, /cancelledResult\(\)/);
});

// 2.8.3: a tool that reported an error (result.isError) was shown as "Executed", in green
test('a result that says the tool did not do it is known by the desktop app\'s own words', async () => {
  const { createRequire } = await import('node:module');
  const require = createRequire(import.meta.url);
  const { TOOL_ERROR } = require('../../desktop/mcp-client.js');
  const { note } = require('../../desktop/tool-args.js');
  const { missingArgsText } = require('../../desktop/connections-core.js');
  const { brokenCallText } = await import('../src/utils/toolCallJson.js');
  const { unknownToolText } = await import('../src/utils/toolRoute.js');
  for (const bad of [`${TOOL_ERROR}\nno such file`, note('ext__c1__x', ['argument "a" is missing']), missingArgsText('x', ['path'], []), brokenCallText('x'), unknownToolText('x'), 'a\n(the tool reported an error)']) {
    assert.equal(isFailedResult(bad), true, bad);
  }
  for (const good of ['Error: disk full\n(a log file that was read)', '[FILE] a.txt', '', null, { error: 'x' }]) assert.equal(isFailedResult(good), false);
});

test('the card and the folded result never show a failed tool as done', () => {
  const card = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /const didNot = Boolean\(r\.toolError \|\| r\.invalid\) \|\| isFailedResult\(r\.result\);\s*setFailed\(didNot\);/);
  assert.match(card, /status === 'executed' && !failed && \([\s\S]{0,160}t\('Executed'\)/);
  assert.match(card, /\(status === 'error' \|\| \(status === 'executed' && failed\)\) && \([\s\S]{0,160}t\('Execution Error'\)/);
  const folded = readFileSync(new URL('../src/components/ToolResultNote.jsx', import.meta.url), 'utf8');
  assert.match(folded, /failed && <strong[^>]*>\{t\('Execution Error'\)\}/);
});
