// An answer reported, or its report taken back, on the phone while the same chat is open in the app window: the open
// chat follows within one chat-list round (phone test, 31 Dec 2026: it showed the old state until another chat was
// opened). utils/reportSync.js, components/ReportAnswer.jsx, App.jsx.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { withReports, reportKey } from '../src/utils/reportSync.js';

const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const WRONG = { reason: 'wrong', note: 'teste 7', at: '2026-12-31T15:32:34Z' };

test('a report made on the phone reaches the shown answer, and so does taking it back', () => {
  const shown = [{ role: 'user', id: 1, content: 'q' }, { role: 'assistant', id: 2, content: 'a', report: null }, { role: 'assistant', id: 4, content: 'b' }];
  const reported = withReports(shown, [{ id: 1 }, { id: 2, report: WRONG }, { id: 4, report: null }]);
  assert.deepEqual(reported[1].report, WRONG);
  assert.equal(reported[1].content, 'a', 'only the report mark changes');
  assert.equal(reported[0], shown[0]);
  assert.equal(reported[2], shown[2], 'an answer without a report stays the same object');
  const back = withReports(reported, [{ id: 2, report: null }]);
  assert.equal(back[1].report, null);
});

test('nothing changed: the same array (no new drawing every 20 s)', () => {
  const shown = [{ id: 2, report: { ...WRONG } }, { content: 'live answer, not saved yet' }];
  assert.equal(withReports(shown, [{ id: 2, report: WRONG }]), shown);
  assert.equal(withReports(shown, []), shown);
  assert.equal(withReports(shown, null), shown, 'a failed read changes nothing');
  assert.equal(withReports(null, [{ id: 2 }]), null);
});

test('the key changes only when the saved report changes', () => {
  assert.equal(reportKey({ report: WRONG }), reportKey({ report: { ...WRONG } }));
  assert.notEqual(reportKey({ report: WRONG }), reportKey({ report: null }));
  assert.equal(reportKey({}), reportKey({ report: null }));
});

test('the flag follows msg.report, and the open chat reads its reports with the chat list', () => {
  const flag = read('components/ReportAnswer.jsx');
  assert.match(flag, /if \(seen !== reportKey\(msg\)\) \{ setSeen\(reportKey\(msg\)\); setReport\(reportOf\(msg\)\); \}/);
  const app = read('App.jsx');
  assert.match(app, /setMessages\(prev => withReports\(prev, data\.messages\)\)/);
  assert.match(app, /activeChatIdRef\.current === chatId\) setMessages/, 'not into another chat opened meanwhile');
  assert.match(app, /if \(!document\.hidden\) \{ refreshChatList\(activeWorkspace\.id\); refreshReports\(\); \}/);
});
