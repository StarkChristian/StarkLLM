// MSI, 2.7.1-t1, round 2, S04: opening a new chat while an answer ran killed that answer without a hint.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createAnswers, questionTurn, withRunningAnswer } from '../src/utils/chatTurn.js';

const make = () => {
  const stops = [];
  let changes = 0;
  const answers = createAnswers({ stop: (a) => { stops.push(a.turnId); return new Promise((r) => { a.done = r; }); }, onStopped: () => {}, onChange: () => { changes += 1; } });
  return { answers, stops, changes: () => changes };
};

test('two chats write at once; Stop ends only the answer on the screen', async () => {
  const { answers, stops } = make();
  const one = answers.begin({ chatId: 1, view: 1 });
  const two = answers.begin({ chatId: 2, view: 2 });
  assert.equal(answers.here({ chatId: 1, view: 5 }), one);
  assert.equal(answers.here({ chatId: 2, view: 5 }), two);
  assert.equal(answers.here({ chatId: 3, view: 5 }), null);
  answers.stop(answers.here({ chatId: 2, view: 5 }));
  assert.deepEqual(stops, [two.turnId]);
  assert.equal(answers.all().length, 1);
  assert.equal(one.stopped, false);
  await answers.settled({ chatId: 1 });                    // chat 1 does not wait for chat 2
});

test('a question of a chat waits only for the stopped answer of that chat', async () => {
  const { answers } = make();
  const one = answers.begin({ chatId: 1 });
  answers.stop(one);
  let ready = false;
  const wait = answers.settled({ chatId: 1 }).then(() => { ready = true; });
  await answers.settled({ chatId: 2 });
  assert.equal(ready, false);
  one.done(null);
  await wait;
});

test('an answer in a chat that is not created yet belongs to its view', () => {
  const { answers } = make();
  const a = answers.begin({ chatId: null, view: 4 });
  assert.equal(answers.here({ chatId: null, view: 4 }), a);
  assert.equal(answers.here({ chatId: null, view: 5 }), null); // another new chat
  assert.equal(answers.here({ chatId: 9, view: 4 }), a);       // its id was just set
  a.chatId = 9;
  assert.equal(answers.here({ chatId: 9, view: 7 }), a);       // the user came back
  assert.equal(answers.here({ chatId: 8, view: 4 }), null);
});

test('the page is told when an answer begins and ends, and an answer ends once', () => {
  const { answers, changes } = make();
  const a = answers.begin({ chatId: 1 });
  assert.equal(answers.end(a), true);
  assert.equal(answers.end(a), false);
  assert.equal(answers.stop(a), null);
  assert.equal(changes(), 2);
});

test('back in the chat, the stored part is the live answer again', () => {
  const answer = { turnId: 't', questionId: 5, text: 'live text so far', fields: { kbUsed: true } };
  const stored = [{ id: 5, role: 'user', content: 'q' }, { id: 6, role: 'assistant', content: 'live te', status: 'generating', question_id: 5 }];
  const shown = withRunningAnswer(stored, answer);
  assert.equal(shown.length, 2);
  assert.deepEqual([shown[1].content, shown[1].turnId, shown[1].status, shown[1].kbUsed], ['live text so far', 't', undefined, true]);
  assert.equal(shown[0].turnId, questionTurn('t'));
  const noPart = withRunningAnswer([{ id: 5, role: 'user' }, { id: 7, role: 'user' }], answer);
  assert.deepEqual(noPart.map((m) => m.role), ['user', 'assistant', 'user']);
  const note = withRunningAnswer([{ id: 5, role: 'user' }, { role: 'assistant', isError: true, interrupted: true, content: 'no answer' }], answer);
  assert.equal(note.length, 2);
  assert.equal(note[1].content, 'live text so far');
  assert.equal(note[1].isError, undefined);
  assert.equal(withRunningAnswer(stored, null), stored);
  assert.equal(withRunningAnswer(stored, { ...answer, questionId: 99 }), stored); // another chat
});

test('no way to another chat stops an answer', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  for (const name of ['const loadChat =', 'const handleNewChat =', 'const handleSelectWorkspace =']) {
    const body = app.slice(app.indexOf(name), app.indexOf('\n  };', app.indexOf(name)));
    assert.doesNotMatch(body, /stopAnswer|answers\.stop/, name);
    assert.match(body, /leaveChat\(\)/, name);
  }
  const out = app.slice(app.indexOf('const handleLogout ='), app.indexOf('\n  };', app.indexOf('const handleLogout =')));
  assert.match(out, /answers\.all\(\)\.forEach/);              // signing out does
});
