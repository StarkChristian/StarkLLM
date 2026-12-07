import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const src = fs.readFileSync(new URL('../src/utils/pagesLeftOut.js', import.meta.url), 'utf8').replace("import { t } from '../i18n';", "const t = (x, v) => x.replace('{pages}', v.pages);");
const { pagesLeftOut } = await import('data:text/javascript,' + encodeURIComponent(src));

test('a ready document names the pages that were left out', () => {
  assert.equal(pagesLeftOut({ status: 'indexed', error_message: 'Pages could not be read and were left out: 2, 5' }), 'Page(s) 2, 5 could not be read and were left out.');
});

test('no other document does', () => {
  for (const d of [null, {}, { status: 'indexed' }, { status: 'indexed', error_message: 'other' }, { status: 'failed', error_message: 'Pages could not be read and were left out: 2' }])
    assert.equal(pagesLeftOut(d), null);
});
