import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL('../../' + p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');  // the same with CRLF line ends (a Windows checkout)

// The codes of the search index when no backup could be made (backend: core/index_space.py).
test('both backup pages and the plain .zip say in every language why the search index stopped a backup', () => {
  const codes = [...read('backend/app/core/index_space.py').matchAll(/^    code = "(\w+)"/gm)].map((m) => m[1]);
  assert.deepEqual(codes, ['index_busy', 'index_not_whole']);
  codes.push('index_left_out');                              // in the report of the backup (backup_without_index.py)
  const texts = new Set();
  for (const page of ['EncryptedBackupSettings', 'AutomaticBackupSettings']) {
    const src = read(`frontend/src/components/${page}.jsx`);
    for (const code of codes) {
      const m = src.match(new RegExp(`^  ${code}: t\\('([^']+)'\\),$`, 'm'));
      assert.ok(m, `${page}: ${code}`);
      texts.add(m[1]);
    }
  }
  assert.equal(texts.size, 4);
  const engine = read('frontend/src/utils/engineTexts.js');
  assert.equal([...texts].filter((x) => engine.includes(`'${x}': t(`) || engine.includes(`'${x}':\n    t(`)).length, 2);
  const noZip = read('backend/app/core/index_space.py').match(/"(The search index is damaged and [^"]*)"\s*"([^"]*)"/);
  texts.add(noZip[1] + noZip[2]);
  assert.ok(engine.includes(`'${noZip[1] + noZip[2]}':\n    t(`), 'the plain .zip of an index that cannot be repaired');
  for (const page of ['EncryptedBackupSettings', 'AutomaticBackupSettings']) {
    assert.match(read(`frontend/src/components/${page}.jsx`), /eport\.index_left_out && <div>\{MESSAGES\.index_left_out\}/);
  }
  const files = fs.readdirSync(new URL('../src/i18n/', import.meta.url)).filter((f) => f.endsWith('.json'));
  assert.equal(files.length, 14);
  for (const f of files) {
    const dict = JSON.parse(read(`frontend/src/i18n/${f}`));
    for (const x of texts) assert.ok(dict[x] && dict[x] !== x, `${f}: ${x}`);
  }
});
