// node --test test/  (no Electron needed: app, dialog, shell and net are fakes)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { EventEmitter } = require('events');
const { createUpdater, startInstaller, startRelauncher, RELAUNCH_SCRIPT, isNewer, parseVersion, decide, backupDatabase, withTimeout, DOWNLOAD_PAGE, AUTO_MIN_RELEASE_AGE_MS } = require('../updates');

test('version comparison', () => {
  assert.deepStrictEqual(parseVersion('v2.0.3'), [2, 0, 3]);
  assert.strictEqual(parseVersion('latest'), null);
  assert.ok(isNewer('2.0.10', '2.0.9'));
  assert.ok(isNewer('v2.1.0', '2.0.3'));
  assert.ok(!isNewer('2.0.3', '2.0.3'));
  assert.ok(!isNewer('2.0.2', '2.0.3'));
  assert.ok(!isNewer('garbage', '2.0.3'));
});

test('drafts, pre-releases and skipped versions are not offered', () => {
  assert.strictEqual(decide({ tag_name: 'v9.0.0', prerelease: true }, '2.0.3', {}).show, false);
  assert.strictEqual(decide({ tag_name: 'v9.0.0', draft: true }, '2.0.3', {}).show, false);
  assert.strictEqual(decide({ tag_name: 'v2.0.4' }, '2.0.3', { skipVersion: '2.0.4' }).show, false);
  assert.strictEqual(decide({ tag_name: 'v2.0.5' }, '2.0.3', { skipVersion: '2.0.4' }).show, true);
});

test('a release younger than the minimum age is held back, then offered', () => {
  const published = '2026-11-11T17:00:00Z';
  const release = { tag_name: 'v2.0.15', published_at: published };
  const hour = 60 * 60 * 1000;
  const early = decide(release, '2.0.14', {}, { now: Date.parse(published) + 3 * hour, minAgeMs: AUTO_MIN_RELEASE_AGE_MS });
  assert.strictEqual(early.show, false);
  assert.ok(early.tooNew);
  assert.strictEqual(early.offerAfter, '2026-11-12T17:00:00.000Z');
  assert.strictEqual(decide(release, '2.0.14', {}, { now: Date.parse(published) + 25 * hour, minAgeMs: AUTO_MIN_RELEASE_AGE_MS }).show, true);
  assert.strictEqual(decide(release, '2.0.14', {}, { now: Date.parse(published) + 3 * hour }).show, true, 'no minimum age: offered at once');
  assert.strictEqual(decide({ tag_name: 'v2.0.15' }, '2.0.14', {}, { now: 0, minAgeMs: AUTO_MIN_RELEASE_AGE_MS }).show, true, 'no publish date: offered');
});

function harness({ answers = [], release = { tag_name: 'v2.1.0' }, fail = false, version = '2.0.3', packaged = false, autoUpdater = null, onStatus, spawn, platform = 'win32', more = {} } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-upd-'));
  const calls = { fetch: 0, dialogs: [], opened: [], quit: 0 };
  const deps = {
    app: { getPath: () => dir, getVersion: () => version, isPackaged: packaged },
    dialog: {
      showMessageBox: async (_w, opts) => {
        calls.dialogs.push(opts.message);
        return { response: answers.length ? answers.shift() : 1 };
      }
    },
    shell: { openExternal: (u) => calls.opened.push(u) },
    net: {
      fetch: async (url, opts) => {
        calls.fetch++;
        calls.url = url;
        calls.headers = opts.headers;
        if (fail) throw new Error('offline');
        return { ok: true, status: 200, json: async () => release };
      }
    },
    getWindow: () => null,
    ...more,
    autoUpdater,
    onStatus,
    spawn,
    platform, // Windows on every system the tests run on
    quit: () => { calls.quit++; }
  };
  return { u: createUpdater(deps), calls, dir };
}

test('first start asks; declining means GitHub is never contacted', async () => {
  const { u, calls, dir } = harness({ answers: [1] });
  await u.onStart();
  assert.strictEqual(calls.dialogs.length, 1);
  assert.match(calls.dialogs[0], /Check for new StarkLLM versions/);
  assert.strictEqual(calls.fetch, 0);
  assert.strictEqual(JSON.parse(fs.readFileSync(path.join(dir, 'settings.json'))).updateCheck, false);
  await u.onStart();
  assert.strictEqual(calls.dialogs.length, 1, 'the question is asked only once');
  assert.strictEqual(calls.fetch, 0);
});

test('agreeing checks and offers the download page for a newer version', async () => {
  const { u, calls } = harness({ answers: [0, 0] });
  await u.onStart();
  assert.strictEqual(calls.fetch, 1);
  assert.match(calls.url, /api\.github\.com\/repos\/StarkChristian\/StarkLLM\/releases\/latest/);
  assert.match(calls.headers['User-Agent'], /^StarkLLM-Desktop\/2\.0\.3$/, 'no personal data in the request');
  assert.match(calls.dialogs[1], /2\.1\.0 is available/);
  assert.deepStrictEqual(calls.opened, [DOWNLOAD_PAGE]);
});

test('no dialog when up to date, and a failed check stays silent on start', async () => {
  const a = harness({ answers: [0], release: { tag_name: 'v2.0.3' } });
  await a.u.onStart();
  assert.strictEqual(a.calls.dialogs.length, 1);
  const b = harness({ answers: [0], fail: true });
  await b.u.onStart();
  assert.strictEqual(b.calls.dialogs.length, 1);
});

test('a release published an hour ago: no offer on start, but "Check for updates" offers it', async () => {
  const release = { tag_name: 'v2.1.0', published_at: new Date(Date.now() - 60 * 60 * 1000).toISOString() };
  const { u, calls } = harness({ answers: [0, 1], release });
  await u.onStart();
  assert.strictEqual(calls.fetch, 1);
  assert.strictEqual(calls.dialogs.length, 1, 'only the first-start question, no update offer');
  await u.check({ manual: true });
  assert.match(calls.dialogs[1], /2\.1\.0 is available/);
});

test('skip this version is remembered; the manual check still reports it', async () => {
  const { u, calls } = harness({ answers: [0, 2] });
  await u.onStart();
  await u.onStart();
  assert.strictEqual(calls.dialogs.length, 2, 'skipped version is not offered again on start');
  await u.check({ manual: true });
  assert.strictEqual(calls.dialogs.length, 3);
});

test('STARKLLM_UPDATE_CHECK=0 turns the automatic check off', async () => {
  process.env.STARKLLM_UPDATE_CHECK = '0';
  try {
    const { u, calls } = harness();
    await u.onStart();
    assert.strictEqual(calls.dialogs.length + calls.fetch, 0);
  } finally {
    delete process.env.STARKLLM_UPDATE_CHECK;
  }
});

// A stand-in for electron-updater's autoUpdater.
function fakeUpdater({ version = '2.1.0', failDownload = false } = {}) {
  const f = { calls: [], listeners: {} };
  f.on = (ev, cb) => { f.listeners[ev] = cb; };
  f.removeListener = (ev) => { delete f.listeners[ev]; };
  f.checkForUpdates = async () => { f.calls.push('check'); return { updateInfo: { version } }; };
  f.downloadUpdate = async () => {
    f.calls.push('download');
    if (f.listeners['download-progress']) f.listeners['download-progress']({ percent: 50 });
    if (failDownload) throw new Error('404 latest.yml');
  };
  f.quitAndInstall = () => { f.calls.push('quitAndInstall'); };
  f.installerPath = 'C:\\Users\\u\\AppData\\Local\\starkllm-desktop-updater\\pending\\StarkLLM-v2.1.0-Setup.exe';
  return f;
}

test('closing the privacy switch ends the download of an update, and asks nothing', async () => {
  const { createGuard } = require('../netguard');
  const guard = createGuard({ dir: null });
  const f = fakeUpdater();
  let cancelled = 0;
  let stop = null;
  f.downloadUpdate = (token) => new Promise((resolve, reject) => { assert.ok(token); stop = reject; guard.setLevel('offline'); });
  const { u, calls } = harness({ answers: [0, 0, 0], packaged: true, autoUpdater: f, more: { guard, cancellation: () => ({ cancel: () => { cancelled++; stop(new Error('cancelled')); } }) } });
  await u.onStart();
  assert.strictEqual(cancelled, 1);
  assert.ok(!calls.dialogs.some((m) => /could not be downloaded/.test(m)), 'the user ended it: nothing is asked');
  assert.deepStrictEqual(calls.opened, []);
  assert.deepStrictEqual(guard.lastStopped(), ['update_download']);
  assert.strictEqual(guard.list()[0].outcome, 'cut');
});

// A stand-in for child_process.spawn: Windows starts the file, or refuses it like Smart App Control did
// ("spawn UNKNOWN", error code UNKNOWN).
function fakeSpawn({ refuse = false } = {}) {
  const runs = [];
  const spawn = (file, args, opts) => {
    runs.push({ file, args, opts });
    const p = new EventEmitter();
    p.unref = () => { p.unrefed = true; };
    process.nextTick(() => {
      if (refuse) p.emit('error', Object.assign(new Error('spawn UNKNOWN'), { code: 'UNKNOWN' }));
      else p.emit('spawn');
    });
    return p;
  };
  return { spawn, runs };
}
const flush = () => new Promise((r) => setImmediate(r));

test('the installed app downloads and installs the update after the user agrees, with a database backup', async () => {
  const au = fakeUpdater();
  const sp = fakeSpawn();
  const { u, calls, dir } = harness({ answers: [0, 0, 0], packaged: true, autoUpdater: au, spawn: sp.spawn });
  fs.mkdirSync(path.join(dir, 'data'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'data', 'starkllm.db'), 'db');
  await u.onStart();
  await flush();
  assert.match(calls.dialogs[1], /2\.1\.0 is available/);
  assert.match(calls.dialogs[2], /ready to install/);
  assert.deepStrictEqual(au.calls, ['check', 'download'], 'StarkLLM starts the installer itself, not quitAndInstall');
  assert.strictEqual(sp.runs.length, 2, 'the installer, then the helper that starts StarkLLM again');
  assert.strictEqual(sp.runs[0].file, au.installerPath);
  assert.deepStrictEqual(sp.runs[0].args, ['--updated', '/S', '--force-run']);
  assert.strictEqual(sp.runs[0].opts.detached, true, 'the installer outlives the app');
  assert.match(sp.runs[1].file, /powershell\.exe$/i);
  assert.strictEqual(sp.runs[1].opts.detached, true, 'the helper outlives the app');
  assert.strictEqual(calls.quit, 1, 'the app quits so the installer can replace it');
  assert.deepStrictEqual(calls.opened, [], 'no website needed');
  assert.strictEqual(au.autoDownload, false, 'nothing is downloaded without the click');
  const backups = fs.readdirSync(path.join(dir, 'backups'));
  assert.strictEqual(backups.length, 1);
  assert.match(backups[0], /^starkllm-2\.0\.3-.*\.db$/);
});

test('"Later" downloads nothing', async () => {
  const au = fakeUpdater();
  const { u } = harness({ answers: [0, 1], packaged: true, autoUpdater: au });
  await u.onStart();
  assert.deepStrictEqual(au.calls, []);
});

test('a failed download offers the download page instead', async () => {
  const au = fakeUpdater({ failDownload: true });
  const { u, calls } = harness({ answers: [0, 0, 1], packaged: true, autoUpdater: au });
  await u.onStart();
  assert.match(calls.dialogs[2], /could not be downloaded/);
  assert.deepStrictEqual(calls.opened, [DOWNLOAD_PAGE]);
});

test('the portable exe keeps the download page (it cannot replace itself)', async () => {
  process.env.PORTABLE_EXECUTABLE_DIR = 'C:\\Tools';
  try {
    const au = fakeUpdater();
    const { u, calls } = harness({ answers: [0, 0], packaged: true, autoUpdater: au });
    await u.onStart();
    assert.deepStrictEqual(au.calls, []);
    assert.deepStrictEqual(calls.opened, [DOWNLOAD_PAGE]);
  } finally {
    delete process.env.PORTABLE_EXECUTABLE_DIR;
  }
});

test('the page hears the download progress and its end (Settings showed "Checking..." for the whole download)', async () => {
  const au = fakeUpdater();
  const seen = [];
  const { u } = harness({ answers: [0, 0, 1], packaged: true, autoUpdater: au, onStatus: (st) => seen.push(st) });
  await u.onStart();
  assert.deepStrictEqual(seen, [{ phase: 'available', version: '2.1.0' }, { phase: 'downloading', percent: 0 }, { phase: 'downloading', percent: 50 }, { phase: 'done' }]);
});

test('Windows refuses the new installer: no admin prompt, the app keeps running and says why', async () => {
  const au = fakeUpdater();
  const sp = fakeSpawn({ refuse: true });
  const { u, calls } = harness({ answers: [0, 0, 0, 0], packaged: true, autoUpdater: au, spawn: sp.spawn });
  await u.onStart();
  assert.strictEqual(sp.runs.length, 1, 'tried once');
  assert.ok(!sp.runs.some((r) => /elevate\.exe$/i.test(r.file)), 'never retried through elevate.exe');
  assert.ok(!au.calls.includes('quitAndInstall'));
  assert.strictEqual(calls.quit, 0, 'StarkLLM stays open');
  assert.match(calls.dialogs[3], /Windows has not started the StarkLLM 2\.1\.0 installer yet/);
  assert.strictEqual(au.autoInstallOnAppQuit, false, 'electron-updater does not try again on quit');
  // quitting later tries once more (Windows may trust the file by then), again without admin rights
  u.installOnQuit();
  assert.strictEqual(sp.runs.length, 2);
  assert.deepStrictEqual(sp.runs[1].args, ['--updated', '/S']);
  assert.ok(!/elevate\.exe$/i.test(sp.runs[1].file));
});

test('"When I quit" starts the installer while the app closes, without restarting it', async () => {
  const au = fakeUpdater();
  const sp = fakeSpawn();
  const { u, calls } = harness({ answers: [0, 0, 1], packaged: true, autoUpdater: au, spawn: sp.spawn });
  await u.onStart();
  assert.strictEqual(sp.runs.length, 0, 'nothing starts before the user quits');
  u.installOnQuit();
  assert.strictEqual(sp.runs.length, 1, 'the start happens at once, before the app is gone');
  assert.deepStrictEqual(sp.runs[0].args, ['--updated', '/S']);
  u.installOnQuit();
  assert.strictEqual(sp.runs.length, 1, 'only once');
  assert.strictEqual(calls.quit, 0, 'the app was already quitting');
});

test('startInstaller reports a start and a refusal', async () => {
  assert.strictEqual((await startInstaller('a.exe', [], fakeSpawn().spawn)).ok, true);
  const r = await startInstaller('a.exe', [], fakeSpawn({ refuse: true }).spawn);
  assert.strictEqual(r.ok, false);
  assert.strictEqual(r.error.code, 'UNKNOWN');
  const thrown = await startInstaller('a.exe', [], () => { throw new Error('EINVAL'); });
  assert.strictEqual(thrown.ok, false);
});

// 2.5.0 acceptance test: "Check for updates" in Settings > About left a hidden "newest version" message box. The page
// shows that result itself; only the tray menu gets a message box. A newer version is still offered.
test('a check from Settings shows no message box for "up to date" or a failure; the tray menu does', async () => {
  const page = harness({ release: { tag_name: 'v2.0.3' } });
  const r = await page.u.check({ manual: true, inPage: true });
  assert.strictEqual(r.show, false);
  assert.strictEqual(page.calls.dialogs.length, 0);
  const failed = harness({ fail: true });
  assert.ok((await failed.u.check({ manual: true, inPage: true })).error);
  assert.strictEqual(failed.calls.dialogs.length, 0);
  const tray = harness({ release: { tag_name: 'v2.0.3' } });
  await tray.u.check({ manual: true });
  assert.strictEqual(tray.calls.dialogs.length, 1);
  assert.match(tray.calls.dialogs[0], /2\.0\.3 is the newest version/);
  const newer = harness({ answers: [1] });
  await newer.u.check({ manual: true, inPage: true });
  assert.match(newer.calls.dialogs[0], /2\.1\.0 is available/);
});

test('a version newer than the latest release (a test build) is offered nothing, never the older release', () => {
  const d = decide({ tag_name: 'v2.6.1', published_at: '2026-11-20T10:00:00Z' }, '2.7.0', {}, { now: Date.parse('2026-11-29T10:00:00Z'), minAgeMs: AUTO_MIN_RELEASE_AGE_MS });
  assert.strictEqual(d.show, false);
  assert.strictEqual(d.ahead, true);
  assert.strictEqual(d.latest, '2.6.1');
  assert.strictEqual(decide({ tag_name: 'v2.6.1' }, '2.7.0', {}).show, false, 'the manual check too');
  assert.ok(!decide({ tag_name: 'v2.7.0' }, '2.7.0', {}).ahead, 'the same version is not ahead');
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'updates.js'), 'utf8');
  assert.doesNotMatch(src, /allowDowngrade\s*=\s*true/, 'electron-updater must never install an older version');
});

// ── macOS: told about a new version, installs nothing ──
const MAC_RELEASE = { tag_name: 'v2.1.0', assets: [{ name: 'StarkLLM-Setup-2.1.0.exe' }, { name: 'StarkLLM-v2.1.0-mac-arm64.dmg' }] };

test('a Mac is told about a new version and sent to the download page; nothing is loaded or started', async () => {
  const au = fakeUpdater();
  const sp = fakeSpawn();
  const { u, calls, dir } = harness({ answers: [0, 0], packaged: true, autoUpdater: au, spawn: sp.spawn, platform: 'darwin', release: MAC_RELEASE });
  u.setEnabled(true);
  await u.onStart();
  assert.strictEqual(calls.dialogs.length, 1);
  assert.match(calls.dialogs[0], /2\.1\.0 is available/);
  assert.deepStrictEqual(calls.opened, [DOWNLOAD_PAGE]);
  u.installOnQuit();
  await flush();
  assert.deepStrictEqual(au.calls, [], 'electron-updater is not used');
  assert.deepStrictEqual(sp.runs, [], 'no installer');
  assert.ok(!fs.existsSync(path.join(dir, 'backups')));
});

test('a Mac asks before the first check, as Windows does, and asks nothing after a no, offline or at the most private level', async () => {
  const no = harness({ answers: [1], platform: 'darwin', release: MAC_RELEASE });
  await no.u.onStart();
  assert.match(no.calls.dialogs[0], /Check for new StarkLLM versions/);
  assert.strictEqual(no.calls.fetch, 0);
  const { createGuard } = require('../netguard');
  for (const level of ['offline', 'confidential']) {
    const guard = createGuard({ dir: null });
    guard.setLevel(level);
    assert.strictEqual(guard.getLevel(), level);
    const { u, calls } = harness({ answers: [0, 0], platform: 'darwin', release: MAC_RELEASE, more: { guard } });
    u.setEnabled(true);
    await u.onStart();
    assert.strictEqual((await u.check({ manual: true, inPage: true })).error, 'offline');
    assert.strictEqual(calls.fetch, 0);
    assert.strictEqual(calls.dialogs.length, 0);
  }
});

test('a release without a file for the Mac is not offered to a Mac; a check says that there are no Mac updates', async () => {
  const au = fakeUpdater();
  const sp = fakeSpawn();
  const { u, calls, dir } = harness({ answers: [0, 0, 0, 0], packaged: true, autoUpdater: au, spawn: sp.spawn, platform: 'darwin' });
  u.setEnabled(true); // even when the check on start is on
  await u.onStart();
  assert.strictEqual(calls.dialogs.length, 0, 'no question and no offer on start');
  // Settings > About: the page shows the sentence itself
  const page = await u.check({ manual: true, inPage: true });
  assert.deepStrictEqual(page, { show: false, latest: '2.1.0', note: 'There are no StarkLLM updates for Mac yet.' });
  assert.strictEqual(calls.dialogs.length, 0);
  await u.check({ manual: true });
  assert.deepStrictEqual(calls.dialogs, ['There are no StarkLLM updates for Mac yet.']);
  u.installOnQuit();
  await flush();
  assert.deepStrictEqual(au.calls, [], 'electron-updater is not used');
  assert.deepStrictEqual(sp.runs, [], 'no installer');
  assert.deepStrictEqual(calls.opened, [], 'no download page');
  assert.ok(!fs.existsSync(path.join(dir, 'backups')));
});

test('the page and the menus of a Mac follow the updater', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /note: r && r\.note,\s+upToDate: Boolean\(r && !r\.error && !r\.note && !r\.show\)/, '"no Mac updates" is not "up to date"');
  assert.match(main, /!updater\.available \? \[\] : \[\{\s+label: t\('Check for Updates\.\.\.'\)/, 'the tray menu has the update entries');
  assert.strictEqual(harness({ platform: 'darwin' }).u.available, true);
  assert.strictEqual(harness({ platform: 'win32' }).u.available, true);
});

test('the installer is checked again right before it starts: a file changed after the download is not started', async () => {
  const crypto = require('crypto');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-inst-'));
  for (const changed of [false, true]) {
    const au = fakeUpdater();
    au.installerPath = path.join(dir, 'Setup.exe');
    fs.writeFileSync(au.installerPath, 'the installer');
    const sha512 = crypto.createHash('sha512').update('the installer').digest('base64');
    au.checkForUpdates = async () => ({ updateInfo: { version: '2.1.0', files: [{ url: 'Setup.exe', sha512 }], sha512 } });
    const sp = fakeSpawn();
    const logged = [];
    const { u } = harness({ answers: [0, 0, 1], packaged: true, autoUpdater: au, spawn: sp.spawn, more: { log: (m) => logged.push(m) } });
    await u.onStart(); // "When I quit"
    if (changed) fs.writeFileSync(au.installerPath, 'another program');
    u.installOnQuit();
    // until it has decided, however slow the disk is: the file is read first
    const refused = () => logged.includes('the installer is not the file that was downloaded; not started');
    for (const end = Date.now() + 10000; !sp.runs.length && !refused() && Date.now() < end;) await new Promise((r) => setTimeout(r, 10));
    await flush();
    assert.deepStrictEqual([sp.runs.length, refused()], changed ? [0, true] : [1, false]);
  }
  fs.rmSync(dir, { recursive: true, force: true });
});

// ── the database copy before an update ──
function dataDir() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-bak-'));
  fs.mkdirSync(path.join(dir, 'data'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'data', 'starkllm.db'), 'the database');
  return dir;
}
const backupsOf = (dir) => fs.readdirSync(path.join(dir, 'backups')).sort();

test('the newest five database copies are kept by time, and the copy just made is never removed (2.9.x -> 2.10.x)', () => {
  const dir = dataDir();
  // five updates within 2.9.x, then the first one to 2.10.0: by name "starkllm-2.10.0-..." sorts before every 2.9 copy
  const made = [];
  ['2.9.5', '2.9.6', '2.9.7', '2.9.8', '2.9.9', '2.10.0', '2.10.1'].forEach((version, i) => {
    const r = backupDatabase(dir, version, () => {}, { now: new Date(Date.UTC(2027, 2, 1 + i, 10, 0, 0)) });
    assert.strictEqual(r.ok, true);
    assert.ok(fs.existsSync(r.file), `the copy made before the update from ${version} is there`);
    assert.strictEqual(fs.readFileSync(r.file, 'utf8'), 'the database');
    made.push(path.basename(r.file));
  });
  assert.deepStrictEqual(backupsOf(dir), made.slice(-5).sort(), 'the five newest by time stay, the two oldest are gone');
  assert.ok(backupsOf(dir).includes('starkllm-2.10.1-2027-03-07T10-00-00-000Z.db'));
  assert.ok(!backupsOf(dir).includes('starkllm-2.9.5-2027-03-01T10-00-00-000Z.db'));
});

test('a copy whose name carries no time is ordered by the time of the file, and other files are left alone', () => {
  const dir = dataDir();
  const backups = path.join(dir, 'backups');
  fs.mkdirSync(backups);
  fs.writeFileSync(path.join(backups, 'starkllm-manual.db'), 'old');
  fs.utimesSync(path.join(backups, 'starkllm-manual.db'), new Date('2020-01-01T00:00:00Z'), new Date('2020-01-01T00:00:00Z'));
  fs.writeFileSync(path.join(backups, 'notes.txt'), 'mine');
  for (let i = 0; i < 5; i++) backupDatabase(dir, '2.9.9', () => {}, { now: new Date(Date.UTC(2027, 2, 1 + i)) });
  const left = backupsOf(dir);
  assert.ok(!left.includes('starkllm-manual.db'), 'the oldest copy by file time went');
  assert.ok(left.includes('notes.txt'));
  assert.strictEqual(left.filter((f) => f.endsWith('.db')).length, 5);
});

test('no database yet is not a failure; a copy that cannot be written is one', () => {
  const empty = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-bak-'));
  assert.deepStrictEqual(backupDatabase(empty, '2.7.2'), { ok: true, file: null });
  const dir = dataDir();
  fs.writeFileSync(path.join(dir, 'backups'), 'a file where the folder should be');
  const logged = [];
  const r = backupDatabase(dir, '2.7.2', (m) => logged.push(m));
  assert.strictEqual(r.ok, false);
  assert.ok(r.error instanceof Error);
  assert.match(logged.join('\n'), /backup before the update failed/);
});

test('the database copy fails: the update stops, the user is told, and no installer starts now or on quit', async () => {
  const au = fakeUpdater();
  const sp = fakeSpawn();
  const { u, calls, dir } = harness({ answers: [0, 0, 0, 0], packaged: true, autoUpdater: au, spawn: sp.spawn });
  fs.mkdirSync(path.join(dir, 'data'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'data', 'starkllm.db'), 'db');
  fs.writeFileSync(path.join(dir, 'backups'), 'a file where the folder should be');
  await u.onStart();
  await flush();
  assert.deepStrictEqual(au.calls, ['check', 'download']);
  assert.match(calls.dialogs[2], /could not be backed up, so the update was not installed/);
  assert.strictEqual(calls.dialogs.length, 3, 'no "ready to install" question after the failed copy');
  u.installOnQuit();
  await flush();
  assert.strictEqual(sp.runs.length, 0, 'the installer is not started');
  assert.strictEqual(calls.quit, 0, 'the app keeps running');
  assert.strictEqual(fs.readFileSync(path.join(dir, 'data', 'starkllm.db'), 'utf8'), 'db');
});

test('a test build with the same number is offered the final version, never the other way round', () => {
  assert.ok(isNewer('2.7.2', '2.7.2-rc.1'), 'final after its release candidate');
  assert.ok(!isNewer('2.7.2-rc.1', '2.7.2'), 'no way back to the candidate');
  assert.ok(isNewer('2.7.2-rc.2', '2.7.2-rc.1'));
  assert.ok(isNewer('2.7.2-rc.10', '2.7.2-rc.9'), 'numbers, not letters');
  assert.ok(isNewer('2.7.2-rc.1', '2.7.2-beta.3'));
  assert.ok(!isNewer('2.7.2-rc.1', '2.7.2-rc.1'));
  assert.ok(isNewer('2.7.3-rc.1', '2.7.2'), 'the three numbers decide first');
  assert.ok(!isNewer('2.7.1', '2.7.2-rc.1'));
  assert.strictEqual(decide({ tag_name: 'v2.7.2' }, '2.7.2-rc.1', {}).show, true);
  const back = decide({ tag_name: 'v2.7.1' }, '2.7.2-rc.1', {});
  assert.strictEqual(back.show, false);
  assert.strictEqual(back.ahead, true);
  assert.strictEqual(decide({ tag_name: 'v2.7.2' }, '2.7.2', {}).show, false);
});

// ---- 2.8.1: every update error is shown, nothing waits for good, test builds update to the final release ----
// 8 Dec 2026, a 2.8.0-rc4 test build on a test PC: our check offered 2.8.0, electron-updater answered "No published
// versions on GitHub", and Settings > About stayed on "Checking..." and "Downloading update: 0 %".

// statuses and message boxes in the order they happened
test('a failed download tells the page before its message box, and the page is never left on a percent', async () => {
  const events = [];
  const answers = [0, 2]; // download and install, then "Close"
  const dialog = { showMessageBox: async (_w, opts) => { events.push(opts.message); return { response: answers.shift() ?? 1 }; } };
  const { u } = harness({ packaged: true, autoUpdater: fakeUpdater({ failDownload: true }), onStatus: (st) => events.push(st), more: { dialog } });
  await u.check({ manual: true, inPage: true });
  const failedBox = events.indexOf('The update could not be downloaded.');
  const errorStatus = events.findIndex((e) => e && e.phase === 'error');
  assert.ok(errorStatus >= 0 && failedBox > errorStatus, 'the page hears the error before the box opens');
  assert.deepStrictEqual(events[errorStatus], { phase: 'error', stage: 'download', error: '404 latest.yml' });
  assert.ok(!events.slice(errorStatus).some((e) => e && (e.phase === 'downloading' || e.phase === 'done')), 'no percent and no "done" after the error');
});

test('"Try again" in the failed-download box downloads again; the check from Settings gets the stage of a failure', async () => {
  const au = fakeUpdater();
  let tries = 0;
  au.downloadUpdate = async () => { au.calls.push('download'); tries++; if (tries === 1) throw new Error('socket hang up'); };
  const seen = [];
  const { u, calls } = harness({ answers: [0, 0, 1], packaged: true, autoUpdater: au, onStatus: (st) => seen.push(st) });
  // answers: download and install, try again, then "When I quit"
  await u.check({ manual: true, inPage: true });
  assert.deepStrictEqual(au.calls, ['check', 'download', 'check', 'download']);
  assert.match(calls.dialogs[1], /could not be downloaded/);
  assert.match(calls.dialogs[2], /ready to install/);
  assert.deepStrictEqual(seen.filter((s) => s.phase === 'error'), [{ phase: 'error', stage: 'download', error: 'socket hang up' }]);
  assert.deepStrictEqual(seen[seen.length - 1], { phase: 'done' });

  const failing = harness({ answers: [0, 2], packaged: true, autoUpdater: fakeUpdater({ failDownload: true }) });
  const r = await failing.u.check({ manual: true, inPage: true });
  assert.strictEqual(r.stage, 'download');
  assert.strictEqual(r.error, '404 latest.yml');
  assert.deepStrictEqual(failing.calls.opened, [], '"Close" opens nothing');
});

test('electron-updater\'s own check cannot hang: it ends after its time limit with an error and "Try again"', async () => {
  const au = fakeUpdater();
  au.checkForUpdates = () => new Promise(() => {}); // never answers
  const seen = [];
  const { u, calls } = harness({ answers: [0, 2], packaged: true, autoUpdater: au, onStatus: (st) => seen.push(st), more: { checkTimeoutMs: 20 } });
  const r = await u.check({ manual: true, inPage: true });
  assert.strictEqual(r.stage, 'download');
  assert.match(r.error, /no answer from GitHub within/);
  assert.match(calls.dialogs[1], /could not be downloaded/);
  assert.strictEqual(seen.filter((s) => s.phase === 'error').length, 1);
});

test('a download that stops moving is ended (its token cancelled) instead of showing 0 % for good', async () => {
  const au = fakeUpdater();
  let cancelled = 0;
  au.downloadUpdate = () => new Promise(() => {}); // no data, ever
  const seen = [];
  const { u } = harness({
    answers: [0, 2], packaged: true, autoUpdater: au, onStatus: (st) => seen.push(st),
    more: { stallMs: 40, cancellation: () => ({ cancel: () => { cancelled++; } }) }
  });
  const r = await u.check({ manual: true, inPage: true });
  assert.strictEqual(cancelled, 1);
  assert.match(r.error, /the download stopped: no data for/);
  assert.strictEqual(seen[seen.length - 1].phase, 'error');
});

test('a failed check from the tray menu offers "Try again" and the download page; from Settings it reports the stage', async () => {
  let fetches = 0;
  // the first try fails, the second one answers
  const net = { fetch: async () => { fetches++; if (fetches === 1) throw new Error('getaddrinfo ENOTFOUND'); return { ok: true, status: 200, json: async () => ({ tag_name: 'v2.1.0' }) }; } };
  const tray = harness({ answers: [0, 1], more: { net } });
  const r = await tray.u.check({ manual: true });
  assert.strictEqual(fetches, 2, '"Try again" checks again');
  assert.match(tray.calls.dialogs[0], /Could not check for updates/);
  assert.match(tray.calls.dialogs[1], /2\.1\.0 is available/);
  assert.strictEqual(r.latest, '2.1.0');

  const seen = [];
  const page = harness({ fail: true, onStatus: (st) => seen.push(st) });
  const p = await page.u.check({ manual: true, inPage: true });
  assert.deepStrictEqual(p, { error: 'offline', stage: 'check' });
  assert.deepStrictEqual(seen, [{ phase: 'error', stage: 'check', error: 'offline' }]);
  assert.strictEqual(page.calls.dialogs.length, 0, 'the page shows it, no message box');

  const silent = [];
  const start = harness({ answers: [0], fail: true, onStatus: (st) => silent.push(st) });
  await start.u.onStart();
  assert.deepStrictEqual(silent, [], 'the automatic check on start stays silent');
});

test('Windows refuses the installer: the page hears it, and "Try again" starts it once more', async () => {
  const au = fakeUpdater();
  let starts = 0;
  const spawn = (file) => {
    if (/powershell\.exe$/i.test(file)) { const h = new EventEmitter(); h.unref = () => {}; process.nextTick(() => h.emit('spawn')); return h; }
    starts++;
    const p = new EventEmitter();
    p.unref = () => {};
    process.nextTick(() => (starts === 1 ? p.emit('error', Object.assign(new Error('spawn UNKNOWN'), { code: 'UNKNOWN' })) : p.emit('spawn')));
    return p;
  };
  const seen = [];
  const { u, calls } = harness({ answers: [0, 0, 2], packaged: true, autoUpdater: au, spawn, onStatus: (st) => seen.push(st) });
  // answers: download and install, restart now, "Try again" in the blocked box
  const r = await u.check({ manual: true, inPage: true });
  assert.strictEqual(starts, 2);
  assert.strictEqual(r.installing, true);
  assert.strictEqual(calls.quit, 1);
  assert.deepStrictEqual(seen.filter((s) => s.phase === 'error'), [{ phase: 'error', stage: 'install', error: 'spawn UNKNOWN' }]);
});

test('the database copy fails: the page hears an install error; "Try again" copies again', async () => {
  const seen = [];
  let dir = null;
  const answers = [0, 1, 1]; // download and install, "Try again" in the backup box, then "When I quit"
  const dialog = {
    showMessageBox: async (_w, opts) => {
      // the user makes room before "Try again": the folder for the copies can be made now
      if (/could not be backed up/.test(opts.message)) fs.rmSync(path.join(dir, 'backups'), { force: true });
      return { response: answers.shift() ?? 1 };
    }
  };
  const h = harness({ packaged: true, autoUpdater: fakeUpdater(), spawn: fakeSpawn().spawn, onStatus: (st) => seen.push(st), more: { dialog } });
  dir = h.dir;
  fs.mkdirSync(path.join(dir, 'data'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'data', 'starkllm.db'), 'db');
  fs.writeFileSync(path.join(dir, 'backups'), 'a file where the folder belongs');
  const r = await h.u.check({ manual: true, inPage: true });
  assert.strictEqual(seen.filter((s) => s.phase === 'error' && s.stage === 'install').length, 1);
  assert.strictEqual(r.downloaded, true);
  assert.ok(!r.backupFailed, 'the second copy worked');
  assert.strictEqual(fs.readdirSync(path.join(dir, 'backups')).length, 1);
});

test('electron-updater only looks at final releases, also in a test build', () => {
  for (const version of ['2.8.0-rc4', '2.8.1-beta.1', '2.8.0']) {
    const au = fakeUpdater();
    au.allowPrerelease = /-/.test(version); // what electron-updater sets for a pre-release version
    harness({ packaged: true, autoUpdater: au, version });
    assert.strictEqual(au.allowPrerelease, false, version);
  }
});

test('test builds named -beta.N (and the old -rcN) are offered the final release, never an older one', () => {
  assert.strictEqual(decide({ tag_name: 'v2.8.1' }, '2.8.1-beta.1', {}).show, true);
  assert.strictEqual(decide({ tag_name: 'v2.8.0' }, '2.8.0-rc4', {}).show, true);
  assert.ok(isNewer('2.8.1-beta.2', '2.8.1-beta.1'));
  assert.ok(isNewer('2.8.1-beta.10', '2.8.1-beta.9'));
  assert.strictEqual(decide({ tag_name: 'v2.8.0' }, '2.8.1-beta.1', {}).ahead, true);
});

test('withTimeout gives the answer, or an error after the time limit', async () => {
  assert.strictEqual(await withTimeout(Promise.resolve(7), 50, 'late'), 7);
  await assert.rejects(withTimeout(new Promise(() => {}), 10, 'late'), /late/);
});

// The real GitHub provider of electron-updater (node_modules/electron-updater/out/providers/GitHubProvider.js), fed a
// releases feed like GitHub's: what a test build finds with allowPrerelease on (electron-updater's default for it) and
// off (StarkLLM's setting).
function provider({ currentVersion, allowPrerelease, tags, latestTag }) {
  const { GitHubProvider } = require('electron-updater/out/providers/GitHubProvider');
  // electron-updater's own copy of semver: AppUpdater keeps currentVersion as one of its SemVer objects, and a SemVer
  // of another copy reads as no version at all
  const semver = require(require.resolve('semver', { paths: [path.dirname(require.resolve('electron-updater'))] }));
  const entries = tags.map((tag) => `<entry><id>tag:github.com,2008:Repository/1/${tag}</id><updated>2026-12-08T16:33:00Z</updated><link rel="alternate" type="text/html" href="https://github.com/StarkChristian/StarkLLM/releases/tag/${tag}"/><title>${tag}</title><content type="html">notes</content></entry>`).join('');
  const feed = `<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom">${entries}</feed>`;
  const requested = [];
  const executor = {
    request: async (opts) => {
      requested.push(opts.path);
      if (opts.path.endsWith('/releases.atom')) return feed;
      if (opts.path.endsWith('/releases/latest')) return JSON.stringify({ tag_name: latestTag });
      const m = opts.path.match(/\/download\/(v?[^/]+)\/latest\.yml$/);
      if (m) {
        const v = m[1].replace(/^v/, '');
        return `version: ${v}\nfiles:\n  - url: StarkLLM-v${v}-Setup.exe\n    sha512: c2hh\n    size: 1\npath: StarkLLM-v${v}-Setup.exe\nsha512: c2hh\nreleaseDate: '2026-12-08T16:33:00.000Z'\n`;
      }
      const err = new Error(`404 ${opts.path}`);
      throw err;
    }
  };
  const updater = { allowPrerelease, channel: null, currentVersion: semver.parse(currentVersion), fullChangelog: false };
  const p = new GitHubProvider({ provider: 'github', owner: 'StarkChristian', repo: 'StarkLLM' }, updater, { executor, platform: 'win32', isUseMultipleRangeRequest: false });
  return { p, requested };
}

test('GitHubProvider: a 2.8.0-rc4 build found "No published versions" with allowPrerelease on; off, it finds 2.8.0', async () => {
  let ok = true;
  try {
    require.resolve('electron-updater/out/providers/GitHubProvider');
  } catch {
    ok = false;
  }
  if (!ok) return; // node_modules not installed
  const tags = ['v2.8.0', 'v2.7.2', 'v2.7.1'];
  const before = provider({ currentVersion: '2.8.0-rc4', allowPrerelease: true, tags, latestTag: 'v2.8.0' });
  await assert.rejects(before.p.getLatestVersion(), (e) => e.code === 'ERR_UPDATER_NO_PUBLISHED_VERSIONS');
  const after = provider({ currentVersion: '2.8.0-rc4', allowPrerelease: false, tags, latestTag: 'v2.8.0' });
  const info = await after.p.getLatestVersion();
  assert.strictEqual(info.version, '2.8.0');
  assert.ok(after.requested.some((p) => p.endsWith('/download/v2.8.0/latest.yml')), 'the stable channel file');
  // a beta test build: also the final release, and never a newer test build that is published as a pre-release
  const beta = provider({ currentVersion: '2.8.1-beta.1', allowPrerelease: false, tags: ['v2.9.0-beta.1', 'v2.8.1', 'v2.8.0'], latestTag: 'v2.8.1' });
  assert.strictEqual((await beta.p.getLatestVersion()).version, '2.8.1');
});

// 2.7.2 -> 2.8.0 on a Windows test PC (8 Dec 2026): after "Restart now" the update was installed, but StarkLLM did not
// start again. The installer's own start (--force-run) needs an NSIS plugin DLL that Windows may hold back.
test('"Restart now": a window says the update runs, waits for the installer, then starts StarkLLM unless it already runs', async () => {
  // Topol, 8 Dec 2026: the silent install took 2 min 20 s with nothing on screen, and the user started the app by hand
  const sp = fakeSpawn();
  const env = { SystemRoot: 'C:\\Windows', PATH: 'x' };
  const app = 'C:\\Users\\u\\AppData\\Local\\Programs\\StarkLLM\\StarkLLM.exe';
  const r = await startRelauncher(4242, app, sp.spawn, env, { title: 'StarkLLM wird aktualisiert', text: 'Bitte warten', rtl: false });
  assert.deepStrictEqual(r, { ok: true });
  const run = sp.runs[0];
  assert.strictEqual(run.file.replace(/\\/g, '/'), 'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe');
  assert.strictEqual(run.opts.env.STARKLLM_SETUP_PID, '4242');
  assert.strictEqual(run.opts.env.STARKLLM_APP, app);
  assert.strictEqual(run.opts.env.STARKLLM_UPDATE_TITLE, 'StarkLLM wird aktualisiert');
  assert.strictEqual(run.opts.env.STARKLLM_UPDATE_TEXT, 'Bitte warten');
  assert.strictEqual(run.opts.env.STARKLLM_RTL, '0');
  assert.strictEqual(run.opts.windowsHide, true);
  assert.strictEqual(run.opts.detached, true, 'the window outlives the app');
  // plain, readable text: an encoded command or a bypassed execution policy looks like malware to antivirus programs
  assert.deepStrictEqual(run.args.slice(0, -1), ['-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-Command']);
  const script = run.args[run.args.length - 1];
  assert.strictEqual(script, RELAUNCH_SCRIPT);
  assert.ok(!/encoded|bypass|executionpolicy/i.test(run.args.join(' ')));
  assert.ok(!/[\r\n]/.test(script), 'one line, one argument');
  assert.ok(!/Invoke-Expression|\biex\b|Invoke-WebRequest|Invoke-RestMethod|DownloadString|DownloadFile|WebClient|Net\.Http|BitsTransfer|HKLM:|HKCU:|Registry|ItemProperty|Base64|Out-File|Set-Content/i.test(script),
    'no download, no Invoke-Expression, no registry, no files written');
  assert.ok(!script.includes('StarkLLM.exe') && !script.includes('"'), 'paths and texts only in the environment');
  assert.ok(!/ExtractAssociatedIcon|Test-Path/.test(script), 'the program files are not touched while they are copied');
  const wait = script.indexOf('while (Get-Process -Id $setup)');
  const start = script.indexOf('Start-Process');
  assert.ok(script.indexOf('$form.Show()') < wait && wait < start, 'window first, the start only after the installer ended');
  assert.match(script, /if \(-not \(Get-Process -Name \$name\)\) \{ Start-Process/, 'no second StarkLLM when it already runs');
  assert.match(script, /if \(\$setup -gt 0\)/, 'no endless wait on a missing process id');
  assert.match(script, /\$i -lt 300/, 'the window closes after at most a minute');
  const rtl = fakeSpawn();
  await startRelauncher(1, app, rtl.spawn, env, { rtl: true });
  assert.strictEqual(rtl.runs[0].opts.env.STARKLLM_RTL, '1');
  const refused = await startRelauncher(1, 'a.exe', fakeSpawn({ refuse: true }).spawn, env);
  assert.strictEqual(refused.ok, false);
});

test('only "Restart now" leaves the helper; "When I quit" and a refused installer do not', async () => {
  const quitLater = fakeSpawn();
  const a = harness({ answers: [0, 0, 1], packaged: true, autoUpdater: fakeUpdater(), spawn: quitLater.spawn });
  await a.u.onStart();
  a.u.installOnQuit();
  await flush();
  assert.deepStrictEqual(quitLater.runs.map((x) => /powershell/i.test(x.file)), [false]);
  const refused = fakeSpawn({ refuse: true });
  const b = harness({ answers: [0, 0, 0, 0], packaged: true, autoUpdater: fakeUpdater(), spawn: refused.spawn });
  await b.u.onStart();
  assert.ok(!refused.runs.some((x) => /powershell/i.test(x.file)));
  const mac = fakeSpawn();
  const c = harness({ answers: [0, 0, 0], packaged: true, autoUpdater: fakeUpdater(), spawn: mac.spawn, platform: 'linux' });
  await c.u.onStart();
  assert.ok(!mac.runs.some((x) => /powershell/i.test(x.file)), 'Windows only');
});

// #574: Topol saw no update offer on the engine-problem page. A broken engine is when a new version helps most.
test('the engine fails: a version held back as too new is offered at once, a skipped one never', async () => {
  const fresh = { tag_name: 'v2.1.0', published_at: new Date(Date.now() - 60 * 60 * 1000).toISOString() };
  const { u, calls } = harness({ answers: [0, 1], release: fresh });
  await u.onStart(); // the user allows checks; the release is an hour old: no offer yet
  assert.deepStrictEqual(calls.dialogs.map((m) => /available/.test(m)), [false]);
  await u.engineProblem(); // the engine-problem page is shown: checked again, offered now
  assert.strictEqual(calls.fetch, 2);
  assert.match(calls.dialogs[1], /StarkLLM 2\.1\.0 is available/);
  await u.engineProblem(); // once per run
  assert.strictEqual(calls.fetch, 2);

  const again = harness({ release: fresh });
  fs.writeFileSync(path.join(again.dir, 'settings.json'), JSON.stringify({ updateCheck: true, skipVersion: '2.1.0' }));
  await again.u.engineProblem();
  await again.u.onStart();
  assert.strictEqual(again.calls.dialogs.length, 0, 'a skipped version stays skipped');
});

test('the engine fails before the start check: that check offers a fresh release without waiting a day', async () => {
  const fresh = { tag_name: 'v2.1.0', published_at: new Date(Date.now() - 60 * 60 * 1000).toISOString() };
  const { u, calls, dir } = harness({ release: fresh });
  fs.writeFileSync(path.join(dir, 'settings.json'), JSON.stringify({ updateCheck: true }));
  await u.engineProblem();
  assert.strictEqual(calls.fetch, 0, 'nothing before the start check');
  await u.onStart();
  assert.strictEqual(calls.fetch, 1);
  assert.match(calls.dialogs[0], /StarkLLM 2\.1\.0 is available/);
});

test('the engine fails while the start check runs: it checks once more and offers the release', async () => {
  const fresh = { tag_name: 'v2.1.0', published_at: new Date(Date.now() - 60 * 60 * 1000).toISOString() };
  let open;
  const gate = new Promise((r) => { open = r; });
  let fetches = 0;
  const net = { fetch: async () => { fetches++; if (fetches === 1) await gate; return { ok: true, status: 200, json: async () => fresh }; } };
  const { u, calls, dir } = harness({ release: fresh, more: { net } });
  fs.writeFileSync(path.join(dir, 'settings.json'), JSON.stringify({ updateCheck: true }));
  const running = u.onStart();
  await new Promise((r) => setImmediate(r)); // the check waits for GitHub's answer
  await u.engineProblem(); // returns at once: the running check sees it
  open();
  await running;
  assert.ok(fetches >= 1 && fetches <= 2);
  assert.deepStrictEqual(calls.dialogs.filter((m) => /is available/.test(m)), ['StarkLLM 2.1.0 is available.']);
});

test('without the user\'s yes to update checks a failed engine sends nothing', async () => {
  const { u, calls } = harness({ answers: [1] });
  await u.onStart(); // "Don't check"
  await u.engineProblem();
  assert.strictEqual(calls.fetch, 0);
});

test('the engine-problem page has "Check for updates" on every system', () => {
  const { buildErrorPage } = require('../diagnostics');
  const d = { docker: 'running', ollama: false, ollamaInstalled: true, missingModels: [], backend: false, engine: { ok: false, stage: 'engine', logFile: 'engine.log' } };
  assert.match(buildErrorPage(d), /href="starkllm-update:">Check for updates</);
});

test('Windows: the installed app adds the key pin check to the publisher name check of electron-updater', async () => {
  const f = fakeUpdater();
  const original = async () => null;
  f.verifyUpdateCodeSignature = original;
  harness({ packaged: true, autoUpdater: f, platform: 'win32' });
  assert.notStrictEqual(f.verifyUpdateCodeSignature, original);
  assert.strictEqual(typeof f.verifyUpdateCodeSignature, 'function');
  const mac = fakeUpdater();
  mac.verifyUpdateCodeSignature = original;
  harness({ packaged: true, autoUpdater: mac, platform: 'darwin' });
  assert.strictEqual(mac.verifyUpdateCodeSignature, original);
});
