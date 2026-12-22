// The window for saving the calendar file had the title "blob:http://localhost...": the title is the app's own now.
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const { attach, dialogOptions, fileName } = require('../save-title');

const t = (text) => ({ Save: 'Speichern' }[text] || text);
const downloadsDir = () => path.join('C:', 'Users', 'x', 'Downloads');
const item = (name) => ({ options: null, getFilename: () => name, setSaveDialogOptions(o) { this.options = o; } });

function session() {
  const handlers = [];
  return { on: (event, fn) => { assert.equal(event, 'will-download'); handlers.push(fn); }, fire: (...args) => handlers.forEach((fn) => fn({}, ...args)) };
}

test('a download of the main window gets the translated title and its own file name in the Downloads folder', () => {
  const ses = session();
  const main = {};
  attach(ses, { t, downloadsDir, isAppContents: (c) => c === main });
  const i = item('StarkLLM Dates.ics');
  ses.fire(i, main);
  assert.deepEqual(i.options, { title: 'Speichern', defaultPath: path.join(downloadsDir(), 'StarkLLM Dates.ics') });
  assert.ok(!/blob:|localhost/.test(i.options.title));
});

test('a download of another window (a web task) is left to its own rules', () => {  // counter case
  const ses = session();
  attach(ses, { t, downloadsDir, isAppContents: (c) => c === 'main' });
  const i = item('invoice.pdf');
  ses.fire(i, 'task window');
  assert.equal(i.options, null);
});

test('the file name keeps no sign Windows does not allow, no trailing dots, and is never empty', () => {
  assert.equal(fileName('a<b>:c|d?.ics'), 'abcd.ics');
  assert.equal(fileName('Dates..  '), 'Dates');
  assert.equal(fileName('../../evil.ics'), '....evil.ics');
  assert.equal(fileName(''), 'StarkLLM');
  assert.equal(dialogOptions(item('..\\x.ics'), { t, downloadsDir }).defaultPath, path.join(downloadsDir(), '..x.ics'));
});
