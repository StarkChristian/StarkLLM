const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { BackupScheduler, BACKUP_NAME } = require('../backup-schedule');
const { createMemoryKeyStore } = require('../data-key');

const PASS = 'correct horse battery staple';
const DAY = 24 * 3600 * 1000;

function tmp(prefix) {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

// A stand-in for the engine's three backup endpoints.
function fakeEngine({ createError, verifyError, leftOut, blob = Buffer.from('SLLMBKP-fake-encrypted-bytes') } = {}) {
  const calls = [];
  const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
  const fetchImpl = async (url, opts = {}) => {
    calls.push({ url, opts });
    assert.match(opts.headers.Authorization, /^Bearer /);
    if (url.endsWith('/create')) {
      assert.strictEqual(JSON.parse(opts.body).passphrase, PASS);
      return createError ? json(createError.status, { detail: createError.detail }) : json(200, { id: 'a'.repeat(32), filename: 'x.starkbackup', report: { ok: true, index_left_out: Boolean(typeof leftOut === 'function' ? leftOut() : leftOut) } });
    }
    if (url.includes('/download/')) return new Response(blob, { status: 200 });
    if (url.endsWith('/verify')) {
      assert.strictEqual(opts.body.get('passphrase'), PASS);
      const sent = Buffer.from(await opts.body.get('file').arrayBuffer());
      assert.ok(sent.equals(blob), 'the copy from the folder is what gets verified');
      return verifyError ? json(400, { detail: verifyError }) : json(200, { ok: true, documents: 3, rows: 40, protected: true, size: blob.length, index_left_out: Boolean(typeof leftOut === 'function' ? leftOut() : leftOut) });
    }
    throw new Error('unexpected ' + url);
  };
  return { fetchImpl, calls };
}

function setup({ engine = fakeEngine(), start = Date.UTC(2026, 10, 15, 10, 30), keyStore = createMemoryKeyStore(), api = { url: 'http://127.0.0.1:8000', token: 't' } } = {}) {
  const dir = tmp('sched-');
  const folder = tmp('backups-');
  const clock = { t: start };
  const notes = [];
  const s = new BackupScheduler({ dir, keyStore, getApi: () => api, fetchImpl: engine.fetchImpl, now: () => clock.t, notify: (a, b) => notes.push([a, b]) });
  return { s, dir, folder, clock, notes, engine, keyStore };
}

test('a backup is made, saved under a safe name, tested again from the folder and reported', async () => {
  const { s, folder, engine } = setup();
  await s.configure({ folder, passphrase: PASS });
  const r = await s.runNow();
  assert.strictEqual(r.ok, true);
  const files = fs.readdirSync(folder);
  assert.strictEqual(files.length, 1);
  assert.match(files[0], BACKUP_NAME);
  assert.deepStrictEqual(engine.calls.map((c) => c.url.split('/').pop().replace(/[0-9a-f]{32}/, 'ID')), ['create', 'ID', 'verify']);
  const st = s.status();
  assert.strictEqual(st.lastError, null);
  assert.strictEqual(st.lastFile, files[0]);
  assert.deepStrictEqual(st.lastReport, { documents: 3, rows: 40, protected: true, size: 28 });
});

test('the passphrase is stored wrapped, never in plain text', async () => {
  const { s, dir, folder } = setup();
  await s.configure({ folder, passphrase: PASS });
  for (const f of fs.readdirSync(dir)) assert.ok(!fs.readFileSync(path.join(dir, f)).includes(PASS), f);
  assert.strictEqual(s.status().hasPassphrase, true);
  // another Windows account cannot read it
  const other = new BackupScheduler({ dir, keyStore: createMemoryKeyStore(), getApi: () => null });
  assert.strictEqual(await other.passphrase(), null);
});

test('only the newest N copies of this program are kept; other files are never touched', async () => {
  const { s, folder, clock } = setup();
  await s.configure({ folder, passphrase: PASS, keep: 3 });
  const foreign = ['notes.txt', 'starkllm-old.zip', 'starkllm-2020-01-01_00-00.starkbackup.part', 'holiday.starkbackup', 'starkllm-2020-01-01.starkbackup'];
  for (const f of foreign) fs.writeFileSync(path.join(folder, f), 'mine');
  fs.mkdirSync(path.join(folder, 'starkllm-2020-01-01_00-00.starkbackup-folder'));
  for (let i = 0; i < 5; i++) {
    clock.t += 7 * DAY;
    assert.strictEqual((await s.runNow()).ok, true);
  }
  const ours = fs.readdirSync(folder).filter((n) => BACKUP_NAME.test(n));
  assert.strictEqual(ours.length, 3);
  assert.deepStrictEqual(ours, [...ours].sort());
  assert.ok(ours.includes(s.status().lastFile));
  for (const f of foreign) assert.ok(fs.existsSync(path.join(folder, f)), `${f} must still be there`);
  assert.ok(fs.existsSync(path.join(folder, 'starkllm-2020-01-01_00-00.starkbackup-folder')));
});

test('keep = 1 keeps only the new copy', async () => {
  const { s, folder, clock } = setup();
  await s.configure({ folder, passphrase: PASS, keep: 1 });
  for (let i = 0; i < 3; i++) { clock.t += DAY; await s.runNow(); }
  assert.strictEqual(fs.readdirSync(folder).length, 1);
});

test('a copy that fails the restore test is removed, older copies stay, the user is told', async () => {
  const good = setup();
  await good.s.configure({ folder: good.folder, passphrase: PASS });
  await good.s.runNow();
  const before = fs.readdirSync(good.folder);
  const bad = new BackupScheduler({
    dir: good.dir, keyStore: good.keyStore, getApi: () => ({ url: 'u', token: 't' }), now: () => good.clock.t + 8 * DAY,
    fetchImpl: fakeEngine({ verifyError: { code: 'damaged', message: 'damaged' } }).fetchImpl, notify: (a, b) => good.notes.push([a, b])
  });
  const r = await bad.runNow();
  assert.strictEqual(r.ok, false);
  assert.strictEqual(r.code, 'copy-failed');
  assert.deepStrictEqual(fs.readdirSync(good.folder), before);
  assert.match(bad.status().lastError.message, /restore test/);
  assert.strictEqual(good.notes.length, 1);
});

test('folder problems are reported before anything is made', async () => {
  const { s, folder, engine } = setup();
  await s.configure({ folder, passphrase: PASS });
  fs.rmSync(folder, { recursive: true });
  const r = await s.runNow();
  assert.strictEqual(r.code, 'folder-missing');
  assert.match(r.message, /USB drive or network folder/);
  assert.strictEqual(engine.calls.length, 0);
});

test('engine refusals give clear messages and a later retry, not a notification storm', async () => {
  for (const [detail, status, code] of [[{ code: 'busy' }, 409, 'busy'], [{ code: 'locked' }, 423, 'locked']]) {
    const { s, folder, notes, clock } = setup({ engine: fakeEngine({ createError: { status, detail } }) });
    await s.configure({ folder, passphrase: PASS });
    const r = await s.runNow();
    assert.strictEqual(r.code, code);
    assert.deepStrictEqual(fs.readdirSync(folder), []);
    assert.ok(s.nextDue() > clock.t);
    if (code === 'busy') assert.strictEqual(notes.length, 0);
  }
});

test('a backup without the damaged search index is told', async () => {
  const { s, folder, notes } = setup({ engine: fakeEngine({ leftOut: true }) });
  await s.configure({ folder, passphrase: PASS });
  assert.strictEqual((await s.runNow()).ok, true);
  assert.strictEqual(s.status().lastReport.index_left_out, true);
  assert.match(JSON.stringify(notes), /made without it/);
});

// --- copies without the search index: the newest complete one is never removed for them ------------------------------

const copy = (day, mark = '') => `starkllm-2026-10-${day}_10-00${mark}.starkbackup`;
const put = (folder, names, bytes = 'SLLMBKP-old') => names.forEach((n) => fs.writeFileSync(path.join(folder, n), bytes));

test('copies without the index: the newest complete one stays beyond the number, until there is a new complete one', async () => {
  for (const keep of [1, 2, 3]) {
    let leftOut = true;
    const { s, folder, clock } = setup({ engine: fakeEngine({ leftOut: () => leftOut }) });
    await s.configure({ folder, passphrase: PASS, keep });
    put(folder, [copy('01'), copy('08'), copy('15')]);             // made before the mark existed: complete
    for (let i = 0; i < 6; i++) { clock.t += 7 * DAY; assert.strictEqual((await s.runNow()).ok, true); }
    const files = fs.readdirSync(folder);
    assert.deepStrictEqual(files.filter((n) => !n.includes('-no-index')), [copy('15')]);
    assert.strictEqual(files.length, keep + 1);                    // the number itself still holds for the others
    leftOut = false;
    clock.t += 7 * DAY;
    const r = await s.runNow();
    assert.ok(!r.file.includes('-no-index'));
    assert.strictEqual(fs.readdirSync(folder).length, keep);
    assert.ok(!fs.existsSync(path.join(folder, copy('15'))));
  }
});

test('a complete copy among the newest is enough: nothing is kept beyond the number', async () => {
  const { s, folder } = setup({ engine: fakeEngine({ leftOut: true }) });
  await s.configure({ folder, passphrase: PASS, keep: 3 });
  put(folder, [copy('01'), copy('08'), copy('15'), copy('22', '-no-index')]);
  await s.runNow();
  assert.deepStrictEqual(fs.readdirSync(folder).slice(0, 2), [copy('15'), copy('22', '-no-index')]);
  assert.strictEqual(fs.readdirSync(folder).length, 3);
});

test('a copy that cannot be read does not count as complete and is kept, and so is the complete one behind it', async () => {
  const { s, folder } = setup({ engine: fakeEngine({ leftOut: true }) });
  await s.configure({ folder, passphrase: PASS, keep: 1 });
  put(folder, [copy('01'), copy('08')]);
  put(folder, [copy('15')], '');                                   // empty
  put(folder, [copy('22', '-no-index')]);
  put(folder, [copy('29')]);                                       // cannot be opened
  const open = (f, ...a) => (f.endsWith(copy('29')) ? Promise.reject(Object.assign(new Error('x'), { code: 'EIO' })) : fs.promises.open(f, ...a));
  s.fs = Object.create(fs, { promises: { value: Object.create(fs.promises, { open: { value: open } }) } });
  const r = await s.runNow();
  assert.deepStrictEqual(fs.readdirSync(folder), [copy('08'), copy('15'), copy('29'), r.file]);
});

test('a complete copy that still waits for its test does not replace the tested one', async () => {
  const { s, folder } = setup({ engine: fakeEngine({ leftOut: true }) });
  await s.configure({ folder, passphrase: PASS, keep: 1 });
  put(folder, [copy('01'), copy('08'), copy('15')]);
  s.record({ untested: { folder, file: copy('15') } });
  const r = await s.runNow();
  assert.deepStrictEqual(fs.readdirSync(folder), [copy('08'), copy('15'), r.file]);
});

test('a search index in use is a quiet retry, a damaged one is told with what to do', async () => {
  for (const [code, told] of [['index_busy', 0], ['index_not_whole', 1]]) {
    const { s, folder, notes } = setup({ engine: fakeEngine({ createError: { status: 409, detail: { code, message: 'x' } } }) });
    await s.configure({ folder, passphrase: PASS });
    const r = await s.runNow();
    assert.deepStrictEqual([r.code, notes.length], [code, told]);
    assert.match(r.message, told ? /open it again/ : /tried again later/);
  }
});

test('the engine not being ready (no token, no connection) is a quiet retry', async () => {
  const { s, folder, notes } = setup({ api: { url: 'u', token: null } });
  await s.configure({ folder, passphrase: PASS });
  assert.strictEqual((await s.runNow()).code, 'engine-not-ready');
  assert.strictEqual(notes.length, 0);
});

test('due logic: weekly, retry after a failure, nothing when off', async () => {
  const { s, folder, clock } = setup();
  assert.strictEqual(await s.tick(), null);                      // not configured
  await s.configure({ folder, passphrase: PASS });
  assert.strictEqual((await s.tick()).ok, true);                 // first backup is due at once
  assert.strictEqual(await s.tick(), null);
  clock.t += 6 * DAY;
  assert.strictEqual(await s.tick(), null);
  clock.t += 1.1 * DAY;
  assert.strictEqual((await s.tick()).ok, true);
  fs.rmSync(folder, { recursive: true });
  clock.t += 8 * DAY;
  assert.strictEqual((await s.tick()).code, 'folder-missing');
  assert.strictEqual(await s.tick(), null);                      // waits an hour before trying again
  clock.t += 1.1 * 3600 * 1000;
  fs.mkdirSync(folder);
  assert.strictEqual((await s.tick()).ok, true);
  s.disable();
  clock.t += 30 * DAY;
  assert.strictEqual(await s.tick(), null);
  assert.strictEqual(s.status().hasPassphrase, false);           // the passphrase is forgotten when it is switched off
});

test('two runs at the same time make one backup', async () => {
  const { s, folder, engine } = setup();
  await s.configure({ folder, passphrase: PASS });
  const [a, b] = await Promise.all([s.runNow(), s.runNow()]);
  assert.deepStrictEqual([a.ok, b.code], [true, 'running']);
  assert.strictEqual(engine.calls.filter((c) => c.url.endsWith('/create')).length, 1);
});

test('settings are checked: short passphrase, no folder, no key store, limits', async () => {
  const { s, folder } = setup();
  await assert.rejects(s.configure({ folder, passphrase: 'short' }), (e) => e.code === 'weak-passphrase');
  await assert.rejects(s.configure({ passphrase: PASS }), (e) => e.code === 'no-folder');
  await assert.rejects(s.configure({ folder, keep: 4 }), (e) => e.code === 'no-passphrase');
  const none = setup({ keyStore: createMemoryKeyStore({ available: false }) });
  await assert.rejects(none.s.configure({ folder: none.folder, passphrase: PASS }), (e) => e.code === 'no-key-store');
  const st = await s.configure({ folder, passphrase: PASS, keep: 500, intervalDays: 0 });
  assert.deepStrictEqual([st.keep, st.intervalDays], [52, 7]);
  assert.strictEqual(s.status().enabled, true);
});

test('a cloud-synced folder is recognised so the page can say it is fine', async () => {
  const { s } = setup();
  await s.configure({ folder: tmp('OneDrive-'), passphrase: PASS });
  assert.strictEqual(s.status().cloud, null);                    // the name alone is not enough
  const od = path.join(tmp('home-'), 'OneDrive', 'Backups');
  fs.mkdirSync(od, { recursive: true });
  await s.configure({ folder: od });
  assert.strictEqual(s.status().cloud, 'OneDrive');
});

test('a write error while saving leaves no partial file', async () => {
  const { s, folder } = setup({ engine: fakeEngine({ blob: Buffer.alloc(10) }) });
  await s.configure({ folder, passphrase: PASS });
  const real = s.fs.createWriteStream;
  s.fs = Object.create(fs, { createWriteStream: { value: () => { const e = new Error('full'); e.code = 'ENOSPC'; const w = new (require('stream').Writable)({ write(c, enc, cb) { cb(e); } }); return w; } } });
  const r = await s.runNow();
  assert.strictEqual(r.code, 'disk-full');
  assert.deepStrictEqual(fs.readdirSync(folder), []);
  s.fs = fs;
  assert.ok(real);
});

// --- settings changed during a run, and a test that says nothing about the copy ------------------------------------

function heldEngine(inner = fakeEngine()) {
  let open, arrive;
  const gate = new Promise((r) => { open = r; });
  const reached = new Promise((r) => { arrive = r; });
  return { ...inner, reached, open: () => open(), fetchImpl: async (url, opts) => { if (url.endsWith('/create')) { arrive(); await gate; } return inner.fetchImpl(url, opts); } };
}

test('switched off while a backup runs: it stays off', async () => {
  const engine = heldEngine();
  const { s, folder } = setup({ engine });
  await s.configure({ folder, passphrase: PASS });
  const run = s.runNow();
  await engine.reached;
  s.disable();
  engine.open();
  assert.strictEqual((await run).ok, true);
  assert.deepStrictEqual([s.load().enabled, s.status().hasPassphrase, s.nextDue()], [false, false, null]);
  assert.strictEqual(s.status().lastFile, fs.readdirSync(folder)[0]);   // what the run did is still recorded
});

test('a folder and a number of copies chosen while a backup runs are kept, also when the run fails', async () => {
  for (const createError of [undefined, { status: 500, detail: 'broken' }]) {
    const engine = heldEngine(fakeEngine({ createError }));
    const { s, folder, clock } = setup({ engine });
    await s.configure({ folder, passphrase: PASS, keep: 2 });
    const next = tmp('next-');
    const run = s.runNow();
    await engine.reached;
    await s.configure({ folder: next, keep: 9, intervalDays: 3 });
    engine.open();
    await run;
    const c = s.load();
    assert.deepStrictEqual([c.enabled, c.folder, c.keep, c.intervalDays], [true, next, 9, 3]);
    if (createError) assert.deepStrictEqual([c.lastError, s.nextDue() <= clock.t], [null, true]);   // the new settings are tried at once
  }
});

test('more copies to keep, chosen while a backup runs: none of them is removed', async () => {
  const engine = heldEngine();
  const { s, folder } = setup({ engine });
  for (const d of ['01', '02', '03']) fs.writeFileSync(path.join(folder, `starkllm-2026-10-${d}_10-00.starkbackup`), 'x');
  await s.configure({ folder, passphrase: PASS, keep: 1 });
  const run = s.runNow();
  await engine.reached;
  await s.configure({ keep: 9 });
  engine.open();
  await run;
  assert.strictEqual(fs.readdirSync(folder).length, 4);
});

function verifyAnswers(answers) {
  const inner = fakeEngine();
  return { ...inner, fetchImpl: async (url, opts) => {
    if (!url.endsWith('/verify')) return inner.fetchImpl(url, opts);
    inner.calls.push({ url, opts });
    const a = answers.shift();
    if (a === 'gone') throw new Error('ECONNREFUSED');
    if (a && a.status) return new Response(JSON.stringify({ detail: a.detail }), { status: a.status });
    return new Response(JSON.stringify({ ok: true, documents: 3, rows: 40, protected: true, size: 28 }), { status: 200 });
  } };
}

test('the engine is away when the copy is tested: the copy stays and is tested later, no second backup is made', async () => {
  for (const answer of ['gone', { status: 401, detail: 'Not authenticated' }, { status: 500, detail: { code: 'locked_files' } }]) {
    const engine = verifyAnswers([answer, null]);
    const { s, folder, notes, clock } = setup({ engine });
    await s.configure({ folder, passphrase: PASS });
    const r = await s.tick();
    assert.deepStrictEqual([r.ok, r.code], [false, 'copy-not-tested']);
    const files = fs.readdirSync(folder);
    assert.strictEqual(files.length, 1);
    assert.strictEqual(notes.length, 0);
    assert.strictEqual(s.status().lastSuccess, null);             // not counted as a backup yet
    assert.strictEqual(await s.tick(), null);
    clock.t += 1.1 * 3600 * 1000;
    const again = await s.tick();
    assert.deepStrictEqual([again.ok, again.file], [true, files[0]]);
    assert.deepStrictEqual(fs.readdirSync(folder), files);
    assert.strictEqual(engine.calls.filter((c) => c.url.endsWith('/create')).length, 1);
    assert.deepStrictEqual([s.status().lastError, s.load().untested], [null, null]);
  }
});

test('the copy turns out to be damaged at the later test: it goes and a new one is made', async () => {
  const engine = verifyAnswers(['gone', { status: 400, detail: { code: 'mismatch' } }, null]);
  const { s, folder, clock } = setup({ engine });
  await s.configure({ folder, passphrase: PASS });
  await s.tick();
  const [first] = fs.readdirSync(folder);
  clock.t += 2 * 3600 * 1000;
  assert.strictEqual((await s.tick()).ok, true);
  const files = fs.readdirSync(folder);
  assert.strictEqual(files.length, 1);
  assert.notStrictEqual(files[0], first);
});

test('a passphrase changed in between does not make the earlier copy bad: it is left alone', async () => {
  const engine = verifyAnswers(['gone', { status: 403, detail: { code: 'wrong_passphrase' } }, null]);
  const { s, folder, clock } = setup({ engine });
  await s.configure({ folder, passphrase: PASS });
  await s.tick();
  clock.t += 2 * 3600 * 1000;
  assert.strictEqual((await s.tick()).ok, true);
  assert.strictEqual(fs.readdirSync(folder).length, 2);
});

test('"Back up now" makes a backup at once, whatever waits for its test', async () => {
  const engine = verifyAnswers(['gone', null]);
  const { s, folder, clock } = setup({ engine });
  await s.configure({ folder, passphrase: PASS });
  await s.tick();
  clock.t += 60 * 1000;
  assert.strictEqual((await s.runNow()).ok, true);
  assert.strictEqual(fs.readdirSync(folder).length, 2);
});

test('a copy with the wrong passphrase or that is no backup is still removed right after it was made', async () => {
  for (const code of ['damaged', 'mismatch', 'wrong_passphrase', 'not_a_backup']) {
    const { s, folder, notes } = setup({ engine: fakeEngine({ verifyError: { code } }) });
    await s.configure({ folder, passphrase: PASS });
    assert.strictEqual((await s.runNow()).code, 'copy-failed');
    assert.deepStrictEqual([fs.readdirSync(folder), notes.length], [[], 1]);
  }
});

// --- the notifications are in the language of the app --------------------------------------------------------------------

test('every notification text of the automatic backup is translated in all languages, and is not the English one', async () => {
  const i18n = require('../i18n');
  const { MESSAGES } = require('../backup-schedule');
  const english = {};
  for (const k of Object.keys(MESSAGES)) english[k] = MESSAGES[k];
  const titles = (code) => [i18n.tIn(code, 'StarkLLM backup'), i18n.tIn(code, 'StarkLLM backup failed')];
  try {
    for (const code of i18n.LANGUAGES.filter((c) => c !== 'en')) {
      i18n.setLanguage(code);
      for (const k of Object.keys(english)) assert.notStrictEqual(MESSAGES[k], english[k], `${code}: ${k} is English`);
      assert.deepStrictEqual(titles(code).filter((x) => x.startsWith('StarkLLM backup')), [], `${code}: title is English`);
      const { s, folder, notes } = setup({ engine: fakeEngine({ leftOut: true }) });
      await s.configure({ folder, passphrase: PASS });
      await s.runNow();
      assert.strictEqual(notes[0][1], MESSAGES.index_left_out);
      assert.notStrictEqual(notes[0][0], 'StarkLLM backup', `${code}: notification title is English`);
    }
  } finally {
    i18n.setLanguage('en');
  }
});

// a backup made by hand (until 2.8.4 the page tried to write it and left a file of 0 bytes)
function handEngine(answer) {
  const calls = [];
  return { calls, fetchImpl: async (url, opts = {}) => {
    calls.push([opts.method || 'GET', url.replace(/^.*backup/, ''), opts.headers.Authorization]);
    return opts.method === 'DELETE' ? new Response('{}', { status: 200 }) : answer();
  } };
}
const ID = 'b'.repeat(32);

test('a backup made by hand is written whole, and only then the engine forgets its copy', async () => {
  const bytes = Buffer.concat([Buffer.from('SLLMBKP'), Buffer.alloc(300000, 7)]);
  const engine = handEngine(() => new Response(bytes, { status: 200, headers: { 'Content-Length': String(bytes.length) } }));
  const { s, folder } = setup({ engine });
  const file = path.join(folder, 'mine.starkbackup');
  fs.writeFileSync(file, 'older backup');
  assert.deepStrictEqual(await s.saveByHand(ID, file, 'page'), { ok: true, name: 'mine.starkbackup', size: bytes.length });
  assert.ok(fs.readFileSync(file).equals(bytes));
  assert.deepStrictEqual(fs.readdirSync(folder), ['mine.starkbackup']);
  assert.deepStrictEqual(engine.calls, [['GET', `/download/${ID}?keep=true`, 'Bearer page'], ['DELETE', `/download/${ID}`, 'Bearer page']]);
});

test('a backup that cannot be saved whole leaves no empty file, keeps the older one and can be tried again', async () => {
  const cases = {
    empty: () => new Response('', { status: 200 }),
    cut: () => new Response('SLLMBKP12', { status: 200, headers: { 'Content-Length': '900' } }),
    'something else': () => new Response('<html>', { status: 200 }),
    gone: () => new Response(JSON.stringify({ detail: 'x' }), { status: 404 }),
  };
  for (const [what, answer] of Object.entries(cases)) {
    const engine = handEngine(answer);
    const { s, folder } = setup({ engine });
    const file = path.join(folder, 'mine.starkbackup');
    fs.writeFileSync(file, 'older backup');
    fs.writeFileSync(`${file}.part`, 'a file of the user');
    await assert.rejects(s.saveByHand(ID, file, 'page'), (e) => e.code === (what === 'gone' ? 'gone' : 'failed'), what);
    assert.deepStrictEqual(fs.readdirSync(folder).sort(), ['mine.starkbackup', 'mine.starkbackup.part'], what);
    assert.strictEqual(fs.readFileSync(file, 'utf8'), 'older backup', what);
    assert.ok(!engine.calls.some((c) => c[0] === 'DELETE'), what);
  }
  const { s, folder } = setup({ engine: handEngine(() => new Response('SLLMBKP', { status: 200 })) });
  await assert.rejects(s.saveByHand(ID, path.join(folder, 'no such folder', 'x.starkbackup'), 'page'), (e) => e.code === 'folder-not-writable');
  await assert.rejects(s.saveByHand('../../etc', path.join(folder, 'x.starkbackup'), 'page'));
  assert.deepStrictEqual(fs.readdirSync(folder), []);
});
