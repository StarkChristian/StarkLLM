// "Save to Obsidian" under an answer and Settings > Notes apps (utils/noteVaults.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { noteTitleFrom, VAULT_ERRORS } from '../src/utils/noteVaults.js';

test('the title of a new note is the first heading, else the first line, without Markdown', () => {
  assert.equal(noteTitleFrom('Intro line\n\n## **Tax** return 2025\nmore'), 'Tax return 2025');
  assert.equal(noteTitleFrom('- see [[Plan|the plan]] and [docs](https://x.example)'), 'see the plan and docs');
  assert.equal(noteTitleFrom('   \n\n'), '');
  const long = noteTitleFrom('word '.repeat(40));
  assert.ok(long.length <= 81 && long.endsWith('…'));
});

test('the page translates every answer of the engine it knows, with the text itself as the key', () => {
  const page = readFileSync(new URL('../src/components/NoteVaults.jsx', import.meta.url), 'utf8');
  for (const sentence of VAULT_ERRORS) {
    const quoted = sentence.includes("'") ? `"${sentence}"` : `'${sentence}'`;
    assert.ok(page.includes(`${quoted}: t(${quoted})`), sentence);
  }
});

test('every engine answer the page translates has a translation in every language', () => {
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const key of [...VAULT_ERRORS, 'Save to Obsidian', 'Notes apps', "Add to today's daily note", 'Save as a new note']) {
      assert.ok(dict[key], `${lang}: ${key}`);
    }
  }
});

test('the engine says the same sentences the page knows', () => {
  const api = readFileSync(new URL('../../backend/app/api/note_vaults.py', import.meta.url), 'utf8');
  const kb = readFileSync(new URL('../../backend/app/api/knowledge_base.py', import.meta.url), 'utf8');
  for (const sentence of VAULT_ERRORS) {
    if (sentence === 'This can only be done in the StarkLLM window on this PC.') continue; // said by the desktop app
    assert.ok(api.includes(sentence) || kb.includes(sentence), sentence);
  }
});
