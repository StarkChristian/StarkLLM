// The wall around the terminal's commands for one task (sandbox-core.js): opened at the first command, closed when the
// task ends (owner decision 2a), the internet per command only after the user's yes (3a). OFF until the helper is
// built, signed and reviewed (1a): while it is off, run is the plain runCommand and nothing changes. No Electron here;
// spawn and fs are passed in, so desktop/test/terminal-box.test.js runs it with a fake.
const path = require('path');
const box = require('./sandbox-core');

const ON = false;
// open and close walk the whole project tree (a big node_modules takes minutes): no short limit, Stop still ends open
const WALK_MS = 30 * 60 * 1000;
// the walls that are open now, in the app's data folder: a wall left open by a crash is closed at the next start
const RECORD = 'terminal-box-open.json';

// PATH of an environment (Windows writes it as Path)
const pathOf = (env) => (Object.entries(env || {}).find(([k]) => k.toUpperCase() === 'PATH') || [])[1] || '';
const readRecord = (fs, file) => { try { const v = JSON.parse(fs.readFileSync(file, 'utf8')); return Array.isArray(v) ? v : []; } catch { return []; } };
const writeRecord = (fs, file, list) => {
  try { if (list.length) fs.writeFileSync(file, JSON.stringify(list)); else fs.rmSync(file, { force: true }); } catch { /* the next start finds less */ }
};

// the output of one process: { code, output } at its end; killed after `ms` or when the task is stopped
function collect(spawn, spec, { cwd, env, ms, signal }) {
  return new Promise((resolve) => {
    let out = '';
    let timedOut = false;
    let child;
    try {
      child = spawn(spec.file, spec.args, { cwd, env, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
    } catch (e) {
      resolve({ code: -1, output: String(e.message), timedOut: false });
      return;
    }
    const add = (b) => { if (out.length < 400000) out += b.toString('utf8'); };
    child.stdout.on('data', add);
    child.stderr.on('data', add);
    const kill = () => { try { child.kill('SIGKILL'); } catch { /* gone */ } };
    const timer = setTimeout(() => { timedOut = true; kill(); }, ms);
    const watch = setInterval(() => { if (signal && signal.stopped) kill(); }, 300);
    let settled = false;
    const done = (code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      clearInterval(watch);
      resolve({ code: code == null ? -1 : code, output: out, timedOut });
    };
    child.on('error', (e) => { add(Buffer.from(String(e.message))); done(-1); });
    child.on('close', done);
    try { child.stdin.end(spec.input || undefined); } catch { /* the program ended at once */ }
  });
}

// boxFor({ folder, runCommand, ... }) -> { run, close, walled, walledFor }
//  runner: which wall this computer has (sandbox-core runnerOf), helper/bwrap/sandboxExec: their programs
//  tempRoot: where the task's own temp folder is made (it is removed at the end); dir: the app's data folder
//  walled: null while the switch is off (nothing is said), false when this computer has no wall (the card says
//  "not walled off"), true when it has one; walledFor(command): whether this command runs inside it (on Windows only
//  a plain program call does, sandbox-core directCall; any other runs with the user's rights and its card says so)
function boxFor({ folder, runCommand, on = ON, runner = '', helper = '', bwrap = '', sandboxExec = '/usr/bin/sandbox-exec',
  home = '', pathVar = '', tempRoot, dir = '', platform = process.platform, spawn, fs, env: fullEnv = () => ({}) }) {
  if (!on) return { run: runCommand, close: async () => {}, walled: null, walledFor: () => null };
  if (!runner) return { run: runCommand, close: async () => {}, walled: false, walledFor: () => false };
  const record = dir ? path.join(dir, RECORD) : '';
  const env = () => box.minimalEnv(fullEnv());
  const task = `T${Date.now().toString(36)}${Math.floor(Math.random() * 1e6).toString(36)}`;
  // the helper accepts only real paths (no 8.3 names, no links): Windows gets them as the file system has them
  const real = (p) => { try { return runner === 'windows' && fs.realpathSync ? (fs.realpathSync.native || fs.realpathSync)(p) : p; } catch { return ''; } };
  folder = real(folder) || folder;
  tempRoot = real(tempRoot) || tempRoot;
  const temp = (runner === 'windows' ? path.win32 : path.posix).join(tempRoot, `starkllm-box-${task}`);
  const read = box.toolFolders(pathVar, { home, platform, project: folder }).map(real).filter(Boolean);
  let opened = null;
  const helperCall = (action, signal) => collect(spawn,
    { file: helper, args: [], input: box.encodeRequest({ action, task, folder, temp, read }) }, { cwd: folder, env: env(), ms: WALK_MS, signal });

  // the container and its rights are set up once, at the first command; an error here runs nothing
  const open = (signal) => {
    if (!opened) {
      opened = (async () => {
        if (record) writeRecord(fs, record, [...readRecord(fs, record).filter((x) => x.task !== task), { task, runner, folder, temp, read }]);
        // new and empty at every attempt: the helper opens no temp folder that already holds something
        try { fs.rmSync(temp, { recursive: true, force: true }); } catch { /* not there yet */ }
        fs.mkdirSync(temp, { recursive: true });
        if (runner !== 'windows') return true;
        const r = await helperCall('open', signal);
        if (r.code !== 0) {
          // all or nothing: an open that failed or was stopped halfway is undone at once, before anything runs
          const back = await helperCall('close');
          if (record && back.code === 0) writeRecord(fs, record, readRecord(fs, record).filter((x) => x.task !== task));
          throw new Error(box.exitNote(box.EXIT.box, 'windows'));
        }
        return true;
      })();
    }
    return opened;
  };

  // Windows: only a plain program call of a program the container can start goes into the wall (started directly);
  // null for any other command
  const directOf = (command) => {
    if (runner !== 'windows') return null;
    const e = fullEnv();
    const direct = box.directCall(command, { pathVar: pathVar || pathOf(e), exists: (f) => { try { return fs.statSync(f).isFile(); } catch { return false; } } });
    const systemRoot = real(e.SystemRoot || e.SYSTEMROOT || 'C:\\Windows');
    return box.startsInside(direct, { systemRoot, folders: [folder, temp, ...read], real }) ? direct : null;
  };
  const walledFor = (command) => runner !== 'windows' || directOf(command) !== null;

  const run = async (command, opts) => {
    const { cwd, timeoutMs, signal, network = false } = opts;
    const direct = directOf(command);
    if (runner === 'windows' && !direct) {
      // shown inside the wall but no longer a plain call (PATH changed since): it does not start
      if (opts.walled === true) return { code: box.EXIT.box, output: '', note: 'box', noteText: box.exitNote(box.EXIT.box, 'windows'), timedOut: false };
      // not walled off: as without the wall, with the user's rights (its question said so before the yes)
      return runCommand(command, opts);
    }
    try {
      await open(signal);
    } catch (e) {
      opened = null;
      return { code: box.EXIT.box, output: '', note: 'box', noteText: e.message, timedOut: false };
    }
    let spec;
    try {
      spec = box.spawnSpec({ runner, command, project: folder, temp, task, network: network === true, read, home, direct,
        seconds: Math.max(1, Math.min(3600, Math.ceil(timeoutMs / 1000))), helper, bwrap, sandboxExec });
    } catch (e) {
      return { code: box.EXIT.box, output: e.message, note: 'box', noteText: box.exitNote(box.EXIT.box, 'windows'), timedOut: false };
    }
    // the helper ends the command after its time; this timer is only the last line (5 s later)
    const r = await collect(spawn, spec, { cwd: cwd || folder, env: env(), ms: timeoutMs + 5000, signal });
    // the wall's own line: as a key for the step card (shown translated) and in English for the assistant
    const note = box.noteOf(r.code);
    return { code: r.code, output: r.output.replace(/\x1b\[[0-9;]*[A-Za-z]/g, ''), ...(note ? { note, noteText: box.exitNote(r.code, runner) } : {}),
      timedOut: r.timedOut || r.code === box.EXIT.timeout };
  };

  // at the end of the task: the rights are taken back, the container and the temp folder removed
  const close = async () => {
    if (!opened) return;
    const was = opened;
    opened = null;
    try { await was; } catch { /* it never opened; the helper still removes what may be left */ }
    const r = runner === 'windows' ? await helperCall('close') : { code: 0 };
    try { fs.rmSync(temp, { recursive: true, force: true }); } catch { /* removed at the next start */ }
    if (record && r.code === 0) writeRecord(fs, record, readRecord(fs, record).filter((x) => x.task !== task));
  };

  return { run, close, walled: true, walledFor };
}

// at the start of the app: every wall the record still names (the app ended without closing it) is closed now: the
// rights taken back, the container removed, the temp folder deleted. What cannot be closed yet stays in the record.
async function sweep({ dir, tempRoot, fs, spawn, helper = '', env = () => ({}) }) {
  if (!dir) return { closed: 0, left: 0 };
  const file = path.join(dir, RECORD);
  const list = readRecord(fs, file);
  if (!list.length) return { closed: 0, left: 0 };
  // only a temp folder of ours, directly in the temp folder of this computer, is ever deleted. The wall was opened
  // under the real path of that folder (boxFor), which on Windows can differ from the short form TEMP gives (RUNNER~1)
  const roots = new Set();
  if (tempRoot) {
    roots.add(path.resolve(tempRoot).toLowerCase());
    try { if (fs.realpathSync) roots.add(path.resolve((fs.realpathSync.native || fs.realpathSync)(tempRoot)).toLowerCase()); } catch { /* not there */ }
  }
  const ours = (t) => typeof t === 'string' && roots.has(path.dirname(t).toLowerCase())
    && /^starkllm-box-T[a-z0-9]+$/i.test(path.basename(t));
  const left = [];
  let closed = 0;
  for (const x of list) {
    let ok = true;
    if (x && x.runner === 'windows') {
      if (!helper) { left.push(x); continue; }
      let input;
      try { input = box.encodeRequest({ action: 'close', task: x.task, folder: x.folder, temp: x.temp, read: x.read || [] }); } catch { continue; } // not one of ours: dropped
      ok = (await collect(spawn, { file: helper, args: [], input }, { env: env(), ms: WALK_MS })).code === 0;
    }
    if (x && ours(x.temp)) { try { fs.rmSync(x.temp, { recursive: true, force: true }); } catch { /* next time */ } }
    if (ok) closed += 1; else left.push(x);
  }
  writeRecord(fs, file, left);
  return { closed, left: left.length };
}

module.exports = { boxFor, sweep, ON, RECORD };
