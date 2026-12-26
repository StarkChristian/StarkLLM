// Talk mode asks for spoken answers (backend services/talk_answers.py): a question said in Talk mode goes to the chat
// with talk: true; a typed question goes as before (talk: false).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const APP = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');

test('a question said in Talk mode is sent with talk: true', () => {
  assert.match(HOOK, /onSendMessage\(pending\.text, \{ talk: true \}\)/);
  assert.doesNotMatch(HOOK, /onSendMessage\(text\)/);
});

test('the chat request carries the flag only when the caller gives it', () => {
  assert.match(APP, /const handleSendMessage = async \(text, given = null\)/);
  assert.match(APP, /talk: !!\(given && given\.talk\)/);
});

test('a spoken follow-up question about a picture is sent with the talk flag too', () => {
  assert.match(APP, /const handleImageQuestion = async \(text, file, followUp = null, talk = false\)/);
  assert.match(APP, /if \(talk\) form\.append\('talk', 'true'\);/);
  assert.match(APP, /await handleImageQuestion\(text, f\.file, \{ question: f\.question, answer: f\.answer \}, Boolean\(given && given\.talk\)\);/);
});
