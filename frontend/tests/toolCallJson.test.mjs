// The JSON of a tool call as small models write it (utils/toolCallJson.js; real n8n, 16 Dec 2026, S04/S05: the retry
// after a refused template had a trailing comma or code fences, the card said "Malformed" and the model was never told)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseToolCallJson, brokenCallText, brokenCallName } from '../src/utils/toolCallJson.js';

const CALL = { name: 'ext__n8n__create_workflow_simple', arguments: { steps: [{ type: 'schedule_trigger', params: { every: 'hours', hours: 6 } }], name: 'Ping, every 6 hours}' } };

test('valid JSON is read as it is; near-misses with one clear meaning are mended', () => {
  const json = JSON.stringify(CALL);
  assert.deepEqual(parseToolCallJson(json), { value: CALL });
  for (const raw of [
    json.replace(/\]\}$/, ',]}').replace('}],', '},],'), // commas before ] and }
    '```json\n' + json + '\n```', // fences
    json.slice(0, -1), // the last } missing
    json.slice(0, -2), // two missing
    json + '}', // one too many
    json.replace(/(\]),/, '$1 ,\n'),
  ]) {
    const r = parseToolCallJson(raw);
    assert.deepEqual(r.value, CALL, raw);
  }
  // inside strings nothing changes
  assert.equal(parseToolCallJson('{"name":"x","arguments":{"t":"a,}"},}').value.arguments.t, 'a,}');
});

test('anything else stays broken, and the model is told how to send it again', () => {
  for (const raw of ['', 'call the tool', '{"name": "x", "arguments": {"a": 1]}', "{'name': 'x'}", '{"name":"x","arguments":{"a":"open']) {
    assert.ok(parseToolCallJson(raw).error, raw);
  }
  assert.match(brokenCallText('Unexpected token'), /^Error: your tool call was not valid JSON \(Unexpected token\)\. Nothing ran\. Send the call again as ONE JSON object/);
  assert.equal(brokenCallName('{"name": "ext__n8n__create_workflow_simple", "arguments": {'), 'create_workflow_simple');
  assert.equal(brokenCallName('nonsense'), 'tool_call');
});

test('the chat reads tool calls with the mending parser, and a broken one is sent back to the model once', () => {
  const chat = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(chat, /parseToolCallJson\(rawJson\)/);
  const card = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /if \(!isBrokenJson \|\| !isLatest \|\| !fresh \|\| !onSendToolResult \|\| sentRef\.current \|\| toolRuns >= MAX_AUTO_RUNS\) return;/);
  assert.match(card, /brokenCallText\(read\.error/);
});

test('a Windows path with single backslashes is read as the path it is', () => {
  const path = (raw) => parseToolCallJson(raw).value.arguments.path;
  assert.equal(path('{"name":"x","arguments":{"path":"C:\\Users\\me\\list.txt"}}'), 'C:\\Users\\me\\list.txt');
  assert.equal(path('{"name":"x","arguments":{"path":"C:\\test\\new\\a.txt"}}'), 'C:\\test\\new\\a.txt'); // not a tab, not a line
  assert.equal(path('{"name":"x","arguments":{"path":"C:\\docs\\"}}'), 'C:\\docs\\');
  assert.equal(path('{"name":"x","arguments":{"path":"C:\\\\test\\\\a.txt"}}'), 'C:\\test\\a.txt'); // right already
  assert.deepEqual(parseToolCallJson('{"name":"x","arguments":{"paths":["C:\\Users\\a.txt"]}}').value.arguments.paths, ['C:\\Users\\a.txt']);
  // a text that only looks like the start of a path keeps its line break
  assert.equal(parseToolCallJson('{"name":"x","arguments":{"path":"C:\\test\\a.txt","content":"A:\\nfirst"}}').value.arguments.content, 'A:\nfirst');
});
