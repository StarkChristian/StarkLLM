// The mark of an AI-made file (docs/design/ai-notices.md, section 4): the same fields in every format, whatever the model.
import test from 'node:test';
import assert from 'node:assert/strict';
import { aiMark, markFrontMatter, markMetaTags, markTextLines } from '../src/utils/aiMark.js';
import { buildChatExport } from '../src/utils/chatExport.js';
import { printableHtml } from '../src/utils/exportDocs.js';

const NOW = new Date('2026-12-26T10:30:00Z');
const MESSAGES = [
  { role: 'user', content: 'What does the letter want?' },
  { role: 'assistant', content: 'It is a **bill**.' },
];
const WORDS = { user: 'You', assistant: 'StarkLLM', sources: 'Sources', exported: 'Exported' };

test('the mark: five fields, no personal data, a model name that cannot break a header', () => {
  const mark = aiMark({ model: 'qwen3:8b', kind: 'letter', now: NOW });
  assert.deepEqual(mark, { ai_generated: true, generator: 'StarkLLM', model: 'qwen3:8b', created: '2026-12-26T10:30:00.000Z', kind: 'letter' });
  assert.equal(aiMark({ now: NOW }).model, undefined);
  assert.equal(aiMark({ kind: 'unknown', now: NOW }).kind, 'chat');
  const evil = aiMark({ model: 'x"\n---\nai_generated: false', now: NOW });
  assert.ok(!/[\n"]/.test(evil.model));
});

// every format that a page or the engine writes carries the mark, and a switch of the model changes nothing else
const FORMATS = {
  md: (c) => assert.ok(c.startsWith('---\ntitle: "T"\ngenerator: StarkLLM\nai_generated: true\nmodel: "MODEL"\ncreated: "2026-12-26T10:30:00.000Z"\nkind: "chat"\n---\n')),
  json: (c) => {
    const d = JSON.parse(c);
    assert.deepEqual([d.ai_generated, d.generator, d.model, d.created, d.kind], [true, 'StarkLLM', 'MODEL', '2026-12-26T10:30:00.000Z', 'chat']);
  },
  html: (c) => {
    for (const name of ['starkllm-model', 'starkllm-created', 'starkllm-kind']) assert.ok(c.includes(`<meta name="${name}"`), name);
    assert.ok(c.includes('<meta name="starkllm-model" content="MODEL">'));
    assert.match(c, /<meta name="ai-generated" content="true">/);
  },
  txt: (c) => assert.ok(c.includes('ai_generated: true\nmodel: MODEL\ncreated: 2026-12-26T10:30:00.000Z\nkind: chat\n')),
};

for (const [format, check] of Object.entries(FORMATS)) {
  test(`chat export ${format}: carries the mark and the visible line, whichever model wrote`, () => {
    for (const model of ['qwen3:8b', 'gemma3:12b']) {
      const { content } = buildChatExport(MESSAGES, 'T', format, { now: NOW, model, aiNote: 'Created with AI assistance (StarkLLM)' });
      check(content.replaceAll(model, 'MODEL'));
      assert.ok(content.includes('Created with AI assistance (StarkLLM)'), `${format}: visible line`);
    }
  });
}

test('the page for the PDF: meta tags with model, time and kind, the visible line at the foot', () => {
  const html = printableHtml('T', [{ role: 'assistant', content: 'Hi', sources: [] }], { ...WORDS, model: 'qwen3:8b', kind: 'chat-answer', now: NOW }, '26.12.2026');
  assert.match(html, /<meta name="starkllm-model" content="qwen3:8b">/);
  assert.match(html, /<meta name="starkllm-created" content="2026-12-26T10:30:00.000Z">/);
  assert.match(html, /<meta name="starkllm-kind" content="chat-answer">/);
  assert.match(html, /<footer class="ai-note">Created with AI assistance \(StarkLLM\)<\/footer>/);
  const letter = printableHtml('T', [{ role: 'assistant', content: 'Dear Sir', sources: [] }], { ...WORDS, now: NOW }, '', 'en', 'ltr', true);
  assert.match(letter, /<meta name="starkllm-kind" content="letter">/);
  assert.ok(!letter.includes('starkllm-model'));
});

test('helpers: front matter and tags escape what they are given', () => {
  const mark = aiMark({ model: 'a', now: NOW });
  assert.match(markFrontMatter(mark), /^generator: StarkLLM\nai_generated: true\nmodel: "a"/);
  assert.match(markMetaTags(mark, (s) => String(s).replace(/</g, '&lt;')), /starkllm-kind/);
  assert.equal(markTextLines(aiMark({ now: NOW })), 'created: 2026-12-26T10:30:00.000Z\nkind: chat');
});
