// 2.7.0 rc4 test (§53), chat and agent findings:
// 1. the result of a confirmed tool was shown as "You wrote: Result of the tool …", a bubble of the user;
// 2. a terminal task that waited for "Apply" was shown as a web task in the bar, and every web task was refused;
// 5. Terminal, Compare models and Web task stayed on in a new chat.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { toolResultOf, toolResultMessage } from '../src/utils/toolResult.js';
import { webTaskElsewhere, isTerminalTask, NEW_CHAT_MODES } from '../src/utils/webTask.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');
const app = read('App.jsx');
const chat = read('components', 'ChatArea.jsx');
const banner = read('components', 'WebTaskBanner.jsx');
const note = read('components', 'ToolResultNote.jsx');
const HEADINGS = ['Result of the tool {tool}:', ...['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']
  .map((l) => JSON.parse(read('i18n', `${l}.json`))['Result of the tool {tool}:'])];
const CALL = { role: 'assistant', content: '```tool_call\n{"name": "list_directory", "arguments": {"path": "C:\\\\watch"}}\n```' };

test('1: a tool result after the tool call is known in every UI language, with its tool and its text', () => {
  for (const heading of HEADINGS) {
    const label = heading.replace('{tool}', 'list_directory');
    const r = toolResultOf({ role: 'user', content: toolResultMessage(label, '[FILE] a.pdf\n[FILE] b.png') }, CALL, HEADINGS);
    assert.deepEqual(r, { tool: 'list_directory', body: '[FILE] a.pdf\n[FILE] b.png' }, heading);
  }
  // a JSON result: shown without the code fence
  const json = toolResultOf({ role: 'user', content: toolResultMessage('Result of the tool Files: read_file:', { n: 1 }) }, CALL, HEADINGS);
  assert.deepEqual(json, { tool: 'Files: read_file', body: '{\n  "n": 1\n}' });
});

test('1: the user\'s own words stay the user\'s, also when they start like a result', () => {
  assert.equal(toolResultOf({ role: 'user', content: 'Result of the tool x:\n\ny' }, { role: 'assistant', content: 'Hello' }, HEADINGS), null,
    'no tool call before it');
  assert.equal(toolResultOf({ role: 'user', content: 'Which files are in the folder?' }, CALL, HEADINGS), null);
  assert.equal(toolResultOf({ role: 'assistant', content: 'Result of the tool x:\n\ny' }, CALL, HEADINGS), null);
  assert.equal(toolResultOf({ role: 'user', content: 'Result of the tool x:\n\ny' }, undefined, HEADINGS), null, 'the first message');
});

test('1: the chat shows it as a tool result card, not as "You wrote:"; the stored message is unchanged', () => {
  assert.match(chat, /toolResult=\{toolResultAt\(messages, i\)\}/);
  assert.match(chat, /if \(toolResult\) return <ToolResultNote/);
  assert.match(readFileSync(new URL('../src/utils/toolTurns.js', import.meta.url), 'utf8'), /translationsOf\('Result of the tool \{tool\}:'\)/);
  assert.ok(!note.includes("t('You wrote:')"));
  assert.match(note, /<details/);
  assert.match(note, /t\('StarkLLM sent this tool result to the assistant:'\)/);
});

test('2: a task with the terminal is a terminal task; the bar names it with its own way back and stop', () => {
  assert.equal(isTerminalTask({ useTerminal: true, terminalFolder: { folder: 'C:\\p' } }), true);
  assert.equal(isTerminalTask({ useTerminal: true, terminalFolder: null }), false);
  assert.equal(isTerminalTask({ useTerminal: false, terminalFolder: { folder: 'C:\\p' } }), false);
  assert.deepEqual(webTaskElsewhere({ task: { chatId: 4, waiting: true, terminal: true }, activeChatId: 9 }),
    { waiting: true, chatId: 4, stray: false, terminal: true });
  for (const text of ['A terminal task in another chat is waiting for your answer.', 'A terminal task is running in another chat.',
    'Go to the terminal task', 'Stop the terminal task']) {
    assert.ok(banner.includes(`t('${text}')`), text);
  }
  assert.match(app, /setWebTaskBusy\(\{ chatId: taskChatId, terminal: terminalTask \}\)/);
  assert.match(app, /webTaskRunningRef\.current === 'terminal' \? t\('A terminal task is already running/);
});

test('5: a new chat starts with every mode switch off (the handler itself: tests/chatModes54.test.mjs)', () => {
  assert.deepEqual({ ...NEW_CHAT_MODES }, { useWebTask: false, useTerminal: false, compareModel: '', comparePicking: false });
  const start = app.indexOf('const handleNewChat = async');
  const body = app.slice(start, app.indexOf('const handleDeleteChat', start));
  for (const call of ['useWebTask: setUseWebTask', 'useTerminal: setUseTerminal', 'compareModel: setCompareModel', 'comparePicking: setComparePicking']) {
    assert.ok(body.includes(call), call);
  }
});
