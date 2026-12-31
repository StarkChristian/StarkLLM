// A chat model without tools: the app says which model a web task, a project folder or a connection needs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { toolModelOf } from '../src/utils/toolModel.js';
import { appSource } from './appSource.mjs';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const answer = (body, ok = true) => async (url, options) => { answer.last = { url, options }; return { ok, json: async () => body }; };

test('the model that can use tools, or nothing; an engine that does not answer stops nothing', async () => {
  const found = { name: 'qwen3:4b-instruct', installed: false, size_bytes: 2.5e9 };
  assert.deepEqual(await toolModelOf('gemma3:4b', 'key', answer({ tool_model: found })), found);
  assert.equal(answer.last.url, '/api/v1/chat/models/tools?model=gemma3%3A4b');
  assert.equal(await toolModelOf('qwen3:8b', 'key', answer({ tool_model: null })), null);
  assert.equal(await toolModelOf('gemma3:4b', 'key', answer({}, false)), null);
  assert.equal(await toolModelOf('gemma3:4b', 'key', async () => { throw new Error('off'); }), null);
});

test('the chat asks for web tasks, project folders and connections, and a refused folder task names the model', () => {
  const app = appSource();
  assert.match(app, /<ToolModelHint [^\n]*needed=\{\(useWebTask && !offline\) \|\| Boolean\(useTerminal && terminalFolder\)\}/);
  assert.match(app, /'model-no-tools' \? await toolModelOf\(taskModel, token\)/);
  const hint = read('../src/components/ToolModelHint.jsx');
  assert.match(hint, /enabledTools\(\{ model \}\)/);
  assert.match(hint, /toolModel\.installed \? onUse\(toolModel\.name\) : onOpenHub\(\)/);
  assert.doesNotMatch(hint, /pull|download\(/);
});

test('both sentences are translated in nine languages', () => {
  for (const [key, ...names] of [
    ['For this, StarkLLM needs the AI model {model}, because {other} cannot use tools.', '{model}', '{other}'],
    ['For web tasks, project folders and n8n, StarkLLM needs a second AI model, {model} ({size}). It offers it when you ask for such a task and never downloads it by itself.', '{model}', '{size}'],
  ]) {
    assert.ok(read('../src/utils/modelLanguageText.js').includes(key));
    for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
      const text = JSON.parse(read(`../src/i18n/${code}.json`))[key];
      assert.ok(text && names.every((name) => text.includes(name)), code);
    }
  }
});
