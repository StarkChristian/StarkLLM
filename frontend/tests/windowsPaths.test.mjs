// The path of a file comes from fileURLToPath: new URL(...).pathname is "/C:/..." on Windows (then "C:\C:\...") and
// keeps "%20" for a space everywhere.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

test('no test and no script takes a path on the disk from the pathname of a URL', () => {
  for (const dir of ['../tests/', '../scripts/']) {
    for (const f of readdirSync(new URL(dir, import.meta.url)).filter((x) => /\.m?js$/.test(x))) {
      assert.doesNotMatch(readFileSync(new URL(dir + f, import.meta.url), 'utf8'), /import\.meta\.url\)\.pathname/, f);
    }
  }
});
