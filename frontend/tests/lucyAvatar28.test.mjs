// 2.8, owner: the assistant in the chat is Lucy, the app's mascot, not a generic robot icon.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');

test('Lucy answers: her head is the avatar of the assistant, with a translated alt text', () => {
  const svg = read('public/lucy-avatar.svg');
  assert.match(svg, /^<svg [^>]*viewBox=/);
  assert.ok(!/<script|href=/i.test(svg), 'a still picture, nothing loaded');
  const chat = read('src/components/ChatArea.jsx');
  assert.match(chat, /<img src="\/lucy-avatar\.svg" alt=\{t\('Lucy, the StarkLLM robot'\)\}/);
  assert.doesNotMatch(chat, /<Bot\b/);
  assert.doesNotMatch(read('src/components/InputBar.jsx'), /<Bot\b/);
  for (const code of ['zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it']) {
    const d = JSON.parse(read(`src/i18n/${code}.json`));
    assert.ok(d['Lucy, the StarkLLM robot'], `${code}: alt text`);
  }
});
