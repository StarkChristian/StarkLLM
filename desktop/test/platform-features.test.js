// What is off on macOS is off in the main process, whatever the page asks for (docs/macos-test-plan.md, M6).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { featureOn } = require('../platform-features');

const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n');

test('what is not proven on macOS is off there and on elsewhere', () => {
  for (const f of ['terminal', 'webTasks', 'programConnections', 'appUpdates']) {
    assert.equal(featureOn(f, 'darwin'), false, f);
    assert.equal(featureOn(f, 'win32'), true, f);
    assert.equal(featureOn(f, 'linux'), true, f);
  }
  assert.equal(featureOn('chat', 'darwin'), true);
});

test('each way into a web task or the terminal checks it before it does anything', () => {
  const src = read('webtask.js');
  const startsWith = (head, feature) => {
    const at = src.indexOf(head);
    assert.ok(at > 0, head);
    const gate = src.indexOf(`featureOn('${feature}')`, at);
    assert.ok(gate > 0 && gate - at < 420, `${head} does not check ${feature} first`);
  };
  startsWith("ipcMain.handle('webtask:start'", 'webTasks');
  startsWith("ipcMain.handle('webtask:choose-folder'", 'terminal');
  startsWith("ipcMain.handle('webtask:schedule-add'", 'webTasks');
  startsWith('function openBrowserForUser(', 'webTasks');
  startsWith('async function runScheduled(', 'webTasks');
  startsWith('function startScheduler(', 'webTasks');
  startsWith('function runCommand(', 'terminal');
  const start = src.slice(src.indexOf("ipcMain.handle('webtask:start'"));
  assert.ok(start.indexOf("featureOn('terminal')") < start.indexOf('createTerminal('), 'no terminal object is made where it is off');
});

test('on a Mac the real functions refuse (run on a macOS runner)', { skip: process.platform !== 'darwin' && 'needs macOS' }, () => {
  assert.equal(featureOn('terminal'), false);
  assert.equal(featureOn('webTasks'), false);
});

test('the page learns it from the bridge', () => {
  assert.match(read('preload.js'), /available: process\.platform !== 'darwin'/);
});
