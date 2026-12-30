// A command of the terminal runs only after the yes in the dialog of the main process. The whole way: a local model asks for
// a command, the page answers, the main process asks, the command runs or not.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const http = require('http');
const Module = require('module');
const os = require('os');
const path = require('path');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-webtask-'));
const project = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-project-'));
let steps = [];
const model = http.createServer((q, r) => {
  q.resume();
  q.on('end', () => {
    // where the model runs (model-host.js): on this PC
    if (q.url === '/api/show' || q.url === '/api/ps') { r.setHeader('content-type', 'application/json'); return r.end('{}'); }
    const next = steps.shift();
    const message = next ? { role: 'assistant', content: '', tool_calls: [{ function: typeof next === 'string' ? { name: 'run_command', arguments: { command: next } } : { name: 'write_file', arguments: next } }] }
      : { role: 'assistant', content: '', tool_calls: [{ function: { name: 'finish', arguments: { answer: 'done' } } }] };
    r.setHeader('content-type', 'application/json');
    r.end(JSON.stringify({ message }));
  });
});

function loadWebtask(port) {
  process.env.STARKLLM_OLLAMA_URL = `http://127.0.0.1:${port}`;
  const real = Module._load;
  Module._load = function load(request, ...rest) {
    if (request === 'electron') return { app: { getPath: () => userData, on() {} }, dialog: {}, BrowserWindow: { getAllWindows: () => [], fromWebContents: () => null }, session: {}, Notification: {}, shell: {} };
    return real.call(this, request, ...rest);
  };
  require('../netguard').initShared(userData).setOffline(true); // no browser window: the folder only
  return require('../webtask');
}

// These features are off on macOS (platform-features.js); the rules are tested as on the systems where they are on.
const onAMac = process.platform === 'darwin';
const asLinux = () => { const real = Object.getOwnPropertyDescriptor(process, 'platform'); Object.defineProperty(process, 'platform', { ...real, value: 'linux' }); return () => Object.defineProperty(process, 'platform', real); };

test('a yes of the page alone runs nothing', { skip: process.platform === 'win32', timeout: 60000 }, async (t) => {
  if (onAMac) t.after(asLinux());
  await new Promise((r) => model.listen(0, '127.0.0.1', r));
  t.after(() => { model.closeAllConnections(); model.close(); });
  const webtask = loadWebtask(model.address().port);
  t.after(() => webtask.shutdown());
  fs.writeFileSync(path.join(userData, 'webtask-folders.json'), JSON.stringify([project]));
  const h = {};
  const asked = [];
  let native = async () => false;
  const folders = [];
  let folderYes = false;
  const confirm = { runCommand: (x) => { asked.push(x); return native(x); }, changeFile: (x) => { asked.push(x); return native(x); }, useFolder: async (x) => { folders.push(x.folder); return folderYes; } };
  webtask.register({ handle: (n, f) => { h[n] = f; } }, { fromApp: () => true, confirm });
  const ran = (f) => fs.existsSync(path.join(project, f));

  let lastEvents = [];
  // runs the commands; onAsk answers each question of the task the way the page does
  async function run(commands, onAsk) {
    steps = [...commands];
    asked.length = 0;
    let end = null;
    const ended = new Promise((r) => { end = r; });
    const events = [];
    const sender = { isDestroyed: () => false, send: (_c, e) => {
      events.push(e);
      if (e.type === 'ask') onAsk(e);
      if (e.type === 'ended') end();
    } };
    const s = await h['webtask:start']({ sender }, { task: 'run it', model: 'm', folder: project });
    assert.ok(s.ok, JSON.stringify(s));
    await ended;
    lastEvents = events;
    return events;
  }
  const yes = (remember) => (e) => h['webtask:reply']({}, e.qid, { ok: true, remember });

  // a folder of an earlier run is asked once in this run, before anything starts
  const start = (folder) => h['webtask:start']({ sender: { isDestroyed: () => false, send: () => {} } }, { task: 'x', model: 'm', folder });
  assert.deepEqual(await start(project), { error: 'cancelled' });
  assert.deepEqual(await start(path.join(project, '..')), { error: 'folder' }, 'a folder that was never chosen is not asked');
  assert.deepEqual(folders, [project]);
  folderYes = true;

  await run(['touch one.txt'], yes(false));
  assert.deepEqual(folders, [project, project]);
  assert.equal(asked.length, 1);
  assert.deepEqual([asked[0].command, asked[0].folder, asked[0].again], ['touch one.txt', project, false]);
  assert.equal(ran('one.txt'), false, 'the no of the dialog counts');

  native = async () => true;
  await run(['touch two.txt'], yes(false));
  assert.equal(ran('two.txt'), true);

  // "allow for this task": shown in the dialog for a looking git command, for the same command only; any other command
  // is asked every time (terminal-core.js, mayRemember)
  await run(['git status', 'git status', 'touch three.txt', 'touch three.txt'], yes(true));
  assert.deepEqual(asked.map((x) => [x.command, x.again]), [['git status', true], ['touch three.txt', false], ['touch three.txt', false]]);
  assert.equal(ran('three.txt'), true);

  assert.equal(folders.length, 2, 'not asked again in this run');

  // a file that runs: the dialog counts, also after "all changes"; a text does not need it
  const write = (p, content) => ({ path: p, content });
  native = async (x) => x.type === 'command';
  await run([write('a.txt', 'a'), write('run.sh', 'echo'), 'touch after.txt'], yes(true));
  assert.deepEqual([ran('a.txt'), ran('run.sh'), ran('after.txt')], [true, false, true]);
  assert.deepEqual(asked.map((x) => [x.type, x.file || x.command]), [['edit', 'run.sh'], ['command', 'touch after.txt']]);
  // the card knows which questions open a dialog after its yes (the text file a.txt does not)
  assert.deepEqual(lastEvents.filter((e) => e.type === 'ask').map((e) => [e.ask, e.text, Boolean(e.native)]), [['edit', 'a.txt', false], ['edit', 'run.sh', true], ['command', 'touch after.txt', true]]);
  assert.deepEqual(asked[1].changed, ['a.txt']);
  native = async () => true;
  await run([write('run.sh', 'echo')], yes(false));
  assert.equal(ran('run.sh'), true);

  // source files: the first one in the dialog, named; the next one on the card
  native = async () => true;
  await run([write('a.js', '1'), write('b.py', '2')], yes(false));
  assert.deepEqual(asked.map((x) => [x.file, x.source]), [['a.js', true]]);
  assert.deepEqual([ran('a.js'), ran('b.py')], [true, true]);
  native = async () => false;
  await run([write('c.js', '1')], yes(true));
  assert.equal(ran('c.js'), false);

  // another question is open: the answer is "busy" and the question stays
  let busy = true;
  native = async () => { if (busy) { busy = false; throw Object.assign(new Error('x'), { code: 'STARKLLM_BUSY' }); } return true; };
  const replies = [];
  await run(['touch later.txt'], async (e) => {
    replies.push(await h['webtask:reply']({}, e.qid, { ok: true }));
    replies.push(await h['webtask:reply']({}, e.qid, { ok: true }));
  });
  assert.deepEqual(replies, [{ error: 'busy' }, { ok: true }]);
  assert.equal(ran('later.txt'), true);
  native = async () => true;

  // a no of the page needs no dialog
  await run(['touch five.txt'], (e) => h['webtask:reply']({}, e.qid, { ok: false }));
  assert.equal(asked.length, 0);
  assert.equal(ran('five.txt'), false);

  // two answers at once: one dialog; the task is stopped while it is open: its yes comes too late
  let answer = null;
  native = () => new Promise((r) => { answer = r; });
  await run(['touch six.txt'], async (e) => {
    const first = h['webtask:reply']({}, e.qid, { ok: true });
    assert.deepEqual(await h['webtask:reply']({}, e.qid, { ok: true }), { error: 'asking' });
    await h['webtask:stop']({});
    answer(true);
    assert.deepEqual(await first, { error: 'unknown' });
  });
  assert.equal(asked.length, 1);
  assert.equal(ran('six.txt'), false);

  // without the native questions nothing runs
  const h2 = {};
  webtask.register({ handle: (n, f) => { h2[n] = f; } }, { fromApp: () => true });
  native = async () => true;
  await run(['touch seven.txt'], (e) => h2['webtask:reply']({}, e.qid, { ok: true }));
  assert.equal(ran('seven.txt'), false);
});
