import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Memory step 4 in the panel: facts for all workspaces, the Earlier list, "Still true?" (the rules are in memoryCard.test.mjs)
const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8');

test('the panel: globe button with a cap, Earlier list collapsed with dates in the UI calendar, still true only in the panel', () => {
  const panel = read('components', 'MemoryManager.jsx');
  assert.match(panel, /canMoveToGlobal\(memories\)/);
  assert.match(panel, /mem\.still_true && \(/);
  assert.match(panel, /t\('Yes, still true'\)/);
  assert.match(panel, /<MemoryEarlier/);
  const earlier = read('components', 'MemoryEarlier.jsx');
  assert.match(earlier, /useState\(false\)/);                              // collapsed
  assert.match(earlier, /import \{ day \} from '\.\.\/utils\/locale'/);        // Solar Hijri in Persian comes from day()
  assert.ok(!/toLocale(Date|Time)?String|Intl\.DateTimeFormat/.test(earlier));
  assert.match(earlier, /Restore/);
  assert.match(earlier, /Delete/);
  // never in the chat
  for (const f of ['ChatArea.jsx', 'InputBar.jsx']) assert.ok(!/still_true|Still true/.test(read('components', f)), f);
});
