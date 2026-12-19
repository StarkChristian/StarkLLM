// Topol film v3, 17 Dec 2026: the model left out the fields of an n8n create, then sent a malformed retry. The card
// passes the user's latest question to the desktop app, which fills what the call left out (desktop/n8n-fill.js); a
// malformed create_workflow_simple is built by the app from that question when it can, else the model is told.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const card = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');

test('the card sends the user\'s latest question with an external call; only the newest answer gets it', () => {
  assert.match(card, /bridge\.call\(toolName, argsObj, \{ confirmed: auto !== true, checked, chatId, content, asked \}\)/);
  assert.match(area, /asked=\{i === messages\.length - 1 \? asked : ''\}/);
  assert.match(area, /function lastAskedOf\(messages\)[\s\S]*?toolResultAt\(messages, k\)/, 'a tool result is no question');
});

test('a malformed create_workflow_simple: the app builds it only when the desktop reports a verified, filled create', () => {
  assert.match(card, /brokenCallName\(rawCallText\) === 'create_workflow_simple' && asked && bridge && bridge\.call/);
  assert.match(card, /r && r\.ok && r\.n8n && r\.n8n\.verified && r\.n8n\.filled \? r\.result : broken/);
  assert.match(card, /confirmed: false, checked: false, chatId, content, asked/, 'never confirmed on the user\'s behalf');
});
