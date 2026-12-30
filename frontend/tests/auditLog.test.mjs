// The activity log (owner 29 Nov): the page reports only its own kinds of events, with a short code, never text
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { reportEvent, auditQuery, AUDIT_EVENTS } from '../src/utils/auditLog.js';

test('only settings, exports and permissions, only a short code', () => {
  const sent = [];
  globalThis.fetch = (url, opts) => { sent.push([url, JSON.parse(opts.body)]); return Promise.resolve({}); };
  assert.deepEqual(reportEvent('tok', 'settings_changed', 'appearance'), { event: 'settings_changed', target: 'appearance' });
  assert.deepEqual(reportEvent('tok', 'export', 'Mein Brief an das Finanzamt.pdf'), { event: 'export', target: null });
  assert.equal(reportEvent('tok', 'tool_used', 'x'), undefined);
  assert.deepEqual(reportEvent('tok', 'grant_changed', 'site.read'), { event: 'grant_changed', target: 'site.read' });
  assert.equal(reportEvent('', 'export', 'x'), undefined);
  assert.deepEqual(sent.map((s) => s[0]), ['/api/v1/audit/events', '/api/v1/audit/events', '/api/v1/audit/events']);
});

test('the query has only the filters that are set', () => {
  assert.equal(auditQuery({}), '');
  assert.equal(auditQuery({ event: 'export', actor: '' }), 'event=export');
  assert.equal(auditQuery({ actor: 'ai', since: '2026-12-01' }), 'actor=ai&since=2026-12-01');
  assert.equal(AUDIT_EVENTS.length, 11);
});

test('Privacy and permissions shows the activity log, with times in the user\'s calendar', () => {
  const settings = readFileSync(new URL('../src/components/PrivacyPanel.jsx', import.meta.url), 'utf8');
  assert.match(settings, /<AuditLogSettings token=\{token\} \/>/);
  const page = readFileSync(new URL('../src/components/AuditLogSettings.jsx', import.meta.url), 'utf8');
  assert.match(page, /import \{ day \} from '\.\.\/utils\/locale'/);
  assert.match(page, /export\.csv/);
});
