// 2.7.0 rc1 test (§50): a web task that waited for the user went on "running" after its browser window was closed
// (a paused task waited for "Resume" for ever), and only a restart of StarkLLM ended it. webtask.js needs Electron,
// so its source is checked here.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8').replace(/\r\n/g, '\n'); // a Windows checkout has CRLF

test('closing the window ends a paused task too and tells the chat', () => {
  const closed = src.slice(src.indexOf("win.on('closed'"), src.indexOf("win.on('closed'") + 1200);
  assert.match(closed, /current\.signal\.stopped = true/);
  assert.match(closed, /current\.signal\.resume\(\)/);
  assert.match(closed, /type: 'window-closed'/);
});

test('a second stop after the grace time lets a run go that does not end', () => {
  const stop = src.slice(src.indexOf("ipcMain.handle('webtask:stop'"), src.indexOf("ipcMain.handle('webtask:show'"));
  assert.match(stop, /Date\.now\(\) - current\.stopAsked >= STOP_GRACE_MS/);
  assert.match(stop, /current = null/);
  assert.match(stop, /type: 'ended'/);
});

test('the end of a run that was let go leaves the next task alone', () => {
  const fin = src.slice(src.indexOf('.finally(() => {\n        // a run that was let go'), src.indexOf("log(`web task ${id} ended`)"));
  assert.match(fin, /const mine = !current \|\| current\.id === id;/);
  assert.match(fin, /if \(mine\) \{[\s\S]*current = null;[\s\S]*pending\.clear\(\);[\s\S]*\}/);
});

// 2.7.0 rc2 test (§51): closing the main window left the web-task window open, which kept StarkLLM running, and
// starting StarkLLM again then opened no main window.
test('closing the main window closes the web-task window too (and ends its task)', () => {
  const fn = src.slice(src.indexOf('function shutdown()'), src.indexOf('function startScheduler'));
  assert.match(fn, /current\.signal\.stopped = true/);
  assert.match(fn, /if \(win && !win\.isDestroyed\(\)\) win\.close\(\);/);
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8').replace(/\r\n/g, '\n');
  assert.match(main, /mainWindow\.on\('closed', \(\) => webtask\.shutdown\(\)\);/);
});

test('starting StarkLLM again while it runs without a main window brings the main window back', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8').replace(/\r\n/g, '\n');
  const handler = main.slice(main.indexOf("app.on('second-instance'"), main.indexOf('app.whenReady().then(initApp)'));
  assert.match(handler, /if \(app\.isReady\(\)\) openMainWindow\(\);/);
  const open = main.slice(main.indexOf('function openMainWindow()'), main.indexOf('function refreshMacMenu()'));
  assert.match(open, /if \(!mainWindow \|\| mainWindow\.isDestroyed\(\)\) return createMainWindow\(\);/);
  assert.match(open, /mainWindow\.show\(\);/);
  // the window is there before a file is handed to it
  assert.ok(handler.indexOf('openMainWindow()') < handler.indexOf('openWith.take('));
});
