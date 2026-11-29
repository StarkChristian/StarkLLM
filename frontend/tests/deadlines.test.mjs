// The deadlines tab: it follows the open workspace, and every kind of date the engine lists has a label (§49)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { scopeQuery } from '../src/utils/deadlineScope.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the list follows the open workspace, with the knowledge base only when it is switched on', () => {
  assert.equal(scopeQuery(3, false), 'workspace_id=3');
  assert.equal(scopeQuery(3, true), 'workspace_id=3&include_kb=true');
  assert.equal(scopeQuery(0, false), 'workspace_id=0');
  assert.equal(scopeQuery(null, true), '');
  assert.equal(scopeQuery(undefined, false), '');
});

test('the inbox hands the open workspace and the knowledge-base switch to the deadlines list', () => {
  const app = read('../src/App.jsx');
  const inbox = read('../src/components/Inbox.jsx');
  const list = read('../src/components/Deadlines.jsx');
  assert.match(app, /<Inbox [^>]*workspace=\{activeWorkspace\}[^>]*includeKb=\{useKb\}/);
  assert.match(inbox, /<Deadlines [^>]*workspaceId=\{workspace\?\.id \?\? null\}[^>]*includeKb=\{includeKb\}/);
  assert.match(list, /\/api\/v1\/dashboard\/deadlines\$\{scope \? `\?\$\{scope\}` : ''\}/);
  assert.match(list, /saveCalendar\(headers, list, scope\)/);
});

test('every kind of deadline the engine lists has a label, and an objection deadline is translated', () => {
  const engine = read('../../backend/app/services/deadlines_service.py');
  const kinds = engine.match(/DEADLINE_KINDS = \(([^)]*)\)/)[1].match(/"(\w+)"/g).map((k) => k.replace(/"/g, ''));
  assert.ok(kinds.includes('objection'));
  const list = read('../src/components/Deadlines.jsx');
  const inbox = read('../src/components/Inbox.jsx');
  for (const kind of kinds) {
    assert.match(list, new RegExp(`\\b${kind}: t\\(`), `deadlines list names ${kind}`);
    assert.match(inbox, new RegExp(`\\b${kind}: t\\(`), `inbox names ${kind}`);
  }
  for (const lang of ['de', 'es', 'fr', 'it', 'tr']) {
    const dict = JSON.parse(read(`../src/i18n/${lang}.json`));
    assert.ok(dict['Objection deadline'], lang);
    assert.ok(dict['Letters of the workspace {name}'].includes('{name}'), lang);
  }
});

test('the last day to opt out of a renewal is labelled as the last day to give notice, never as a payment', () => {
  const list = read('../src/components/Deadlines.jsx');
  assert.match(list, /d\.notice \|\| d\.cancel \? t\('Last day to give notice'\)/);
});
