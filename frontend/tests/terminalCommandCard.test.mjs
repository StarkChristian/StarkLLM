// The terminal's command card (WebTaskCard.jsx): the command is shown with characters that cannot be seen written out
// (desktop/terminal-core.js visibleCommand), a chained command lists its parts, and "Allow this command for the task" is
// offered only when the desktop says the command may be allowed for the task (only looking commands such as git status).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), 'utf8');
const card = read('components/WebTaskCard.jsx');
const MARK = 'Characters that cannot be seen are shown as {mark}.';
const PARTS = 'This command has {count} parts:';

test('the card shows the visible command, its parts, and offers "for the task" only when allowed', () => {
  assert.ok(card.includes('<pre className={styles.command}>{x.shown || ask.text}</pre>'));
  assert.ok(card.includes(`t('${MARK}'`) && card.includes(`t('${PARTS}'`));
  assert.match(card, /x\.canRemember === true && !x\.deletes && \(\s*<button[\s\S]{0,200}?remember: true[\s\S]{0,40}?\{t\('Allow this command for the task'\)\}/);
});

test('both texts are in every language with their placeholder', () => {
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const d = JSON.parse(read(`i18n/${code}.json`));
    assert.ok(d[MARK] && d[MARK] !== MARK && d[MARK].includes('{mark}'), `${code}: mark`);
    assert.ok(d[PARTS] && d[PARTS] !== PARTS && d[PARTS].includes('{count}'), `${code}: parts`);
  }
});
