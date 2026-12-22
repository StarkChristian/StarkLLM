import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { freeWorkspaceName, sameName, workspaceNamed } from '../src/utils/workspaceNames.js';

test('the same name in other letters and spaces is the same', () => {
  assert.ok(sameName('Steuer 2026', ' steuer  2026 '));
  assert.ok(sameName('\uff34ax', 'Tax'));                 // full-width letters
  assert.ok(sameName('Mu\u0308ller', 'M\u00fcller'));     // two ways to write an umlaut
  assert.ok(!sameName('Steuer 2026', 'Steuer 2025'));
  assert.ok(!sameName('', ''));                          // nothing typed yet: no hint
});

test('the workspace that has the name is found', () => {
  const list = [{ id: 1, name: 'Meine Dokumente' }, { id: 2, name: '\u0645\u062f\u0627\u0631\u06a9 \u0645\u0646' }];
  assert.equal(workspaceNamed('meine dokumente', list).id, 1);
  assert.equal(workspaceNamed('\u0645\u062f\u0627\u0631\u06a9 \u0645\u0646', list).id, 2);
  assert.equal(workspaceNamed('New', list), null);
  assert.equal(workspaceNamed('New', null), null);
});

test('the name of an unnamed workspace is free', () => {
  assert.equal(freeWorkspaceName([{ name: 'a' }]), 'Workspace 2');
  assert.equal(freeWorkspaceName([{ name: 'a' }, { name: 'Workspace 3' }]), 'Workspace 4');
});

test('the dialog shows the hint and the app gives it the list', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  const dialog = readFileSync(new URL('../src/components/WorkspaceNameModal.jsx', import.meta.url), 'utf8');
  assert.match(dialog, /workspaceNamed\(value, workspaces\)/);
  assert.match(app, /<WorkspaceNameModal[^>]*\n\s*workspaces=\{workspaces\}/);
});
