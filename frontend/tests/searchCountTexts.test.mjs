// The count under the search window was English in every language ("3 results found"): one text for one result, one
// for several, in all nine other languages, and the number only in the second.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const LANGUAGES = ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa'];
for (const lang of LANGUAGES) {
  test(`the search count is translated in ${lang}`, () => {
    const dict = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    const one = dict['1 result found'];
    const many = dict['{count} results found'];
    assert.ok(one && many && one !== '1 result found' && many !== '{count} results found');
    assert.ok(many.includes('{count}') && !one.includes('{count}'));
    assert.notEqual(one, many);
    assert.ok(!/ found/.test(one + many));
  });
}

test('the component shows one text for one result and the counted text for several', () => {
  const src = fs.readFileSync(new URL('../src/components/GlobalSearch.jsx', import.meta.url), 'utf8');
  assert.match(src, /totalResultsCount === 1 \? t\('1 result found'\) : t\('\{count\} results found'/);
  assert.ok(!/result\{totalResultsCount/.test(src));
});
