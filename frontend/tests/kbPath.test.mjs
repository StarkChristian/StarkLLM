import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { crumbs, insideFolder, isOwnFolder, joinPath, lastPart } from '../src/utils/kbPath.js';

const WIN = 'C:\\Users\\Anna M\\Documents\\StarkLLM';
const MAC = '/Users/anna/Documents/StarkLLM';

test('the container folder is told from a folder of this PC', () => {
  assert.equal(isOwnFolder('/kb_data'), false);
  assert.equal(isOwnFolder('/kb_data/'), false);
  assert.equal(isOwnFolder(WIN), true);
  assert.equal(isOwnFolder(MAC), true);
  assert.equal(isOwnFolder(undefined), false);
});

test('the path line has paths the engine understands', () => {
  assert.deepEqual(crumbs(`${WIN}\\Bank\\2026`, [WIN]), [
    { label: 'StarkLLM', path: WIN }, { label: 'Bank', path: `${WIN}\\Bank` }, { label: '2026', path: `${WIN}\\Bank\\2026` }]);
  assert.deepEqual(crumbs('/kb_data/a', ['/kb_data']).map((c) => c.path), ['/kb_data', '/kb_data/a']);
  assert.deepEqual(crumbs(`${MAC}/a b`, [MAC]).map((c) => c.label), ['StarkLLM', 'a b']);
  assert.deepEqual(crumbs(WIN, [WIN]), [{ label: 'StarkLLM', path: WIN }]);
});

test('a sub-folder keeps the slashes of its folder', () => {
  assert.equal(joinPath(WIN, 'Bank'), `${WIN}\\Bank`);
  assert.equal(joinPath('/kb_data', 'a'), '/kb_data/a');
  assert.equal(joinPath('D:\\', 'Bank'), 'D:\\Bank');
  assert.equal(lastPart(`${WIN}\\Bank\\`), 'Bank');
});

test('only folders inside the knowledge base folder', () => {
  assert.ok(insideFolder(`${WIN}\\Bank`, WIN));
  assert.ok(insideFolder('c:/users/anna m/documents/starkllm/bank', WIN));   // as Windows reads it
  assert.ok(insideFolder(WIN, WIN));
  assert.ok(!insideFolder('C:\\Users\\Anna M\\Documents\\StarkLLM-old', WIN));
  assert.ok(!insideFolder(`${WIN}\\..\\Private`, WIN));
  assert.ok(!insideFolder('D:\\Scans', WIN));
  assert.ok(!insideFolder('/Users/Anna/Documents/StarkLLM', MAC));            // told apart on a Mac by the engine
  assert.ok(!insideFolder('', WIN));
});

test('the dialog speaks of the container only in Docker', () => {
  const src = readFileSync(new URL('../src/components/KnowledgeBase.jsx', import.meta.url), 'utf8');
  const dialog = src.slice(src.indexOf('function AddFolderModal'), src.indexOf('export default') > 0 ? undefined : undefined);
  assert.match(dialog, /own = isOwnFolder\(root\)/);
  assert.match(dialog, /isWindowsPath = !own &&/);
  assert.match(src, /root=\{kbConfig && kbConfig\.container_kb_path\}/);
});
