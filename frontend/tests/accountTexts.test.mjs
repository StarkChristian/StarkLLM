import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const root = new URL('../..', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root), 'utf8');

test('the texts of the engine the page translates are the texts of the engine', () => {
  const auth = read('backend/app/api/auth.py');
  const local = read('frontend/src/utils/accountTexts.js').match(/LOCAL_FIRST = '([^']+)'/)[1];
  assert.ok(auth.includes(local.replace(/"/g, '\\"')), local);
  assert.ok(auth.includes('"Accounts are created in the StarkLLM window on this computer.'));
  assert.ok(auth.includes('docker compose exec backend python -m app.create_account NAME'));
  assert.ok(auth.includes('"This engine runs with a published example key'));
  assert.ok(auth.includes('docker compose exec backend python -m app.local_password'));
  assert.ok(auth.includes(read('frontend/src/utils/accountTexts.js').match(/INVISIBLE_NAME = '([^']+)'/)[1]));
  const documents = read('backend/app/api/documents.py').replace(/"\s*\n\s*"/g, '');
  const interrupted = read('frontend/src/utils/indexingError.js').match(/INTERRUPTED = '([^']+)'/)[1];
  assert.ok(documents.includes(interrupted.replace(/"/g, '\\"')), interrupted);
});
