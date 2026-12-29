// The wall around a terminal command (design: owner decisions of 26 Dec 2026): the command may read and write only the
// project folder and a private temp folder, read the tools it needs, and use the internet only when the user said yes
// to exactly this command. Here only what can be decided without the operating system: which runner, the request for
// the Windows helper (desktop/native/box), the profile for macOS (sandbox-exec) and the arguments for Linux
// (bubblewrap). No Electron, no process is started: desktop/test/sandbox-core.test.js tests it.
const path = require('path');

const MAGIC = 'starkllm-box';
const LIMITS = { read: 32, args: 64, text: 32767, seconds: [1, 3600], memoryMB: [256, 65536], processes: [1, 1024] };
// the helper's own exit codes; any other code is the command's
const EXIT = { timeout: 124, box: 125 };

const bad = (why) => { const e = new Error(why); e.code = 'BOX_REQUEST'; throw e; };
const plainText = (s) => typeof s === 'string' && s.length > 0 && s.length <= LIMITS.text && !/[\0\r\n]/.test(s);
const inRange = (n, [lo, hi]) => Number.isInteger(n) && n >= lo && n <= hi;

// a folder the wall may never open for writing: a drive or file-system root, the system folders, the home folder itself
function unsafeFolder(folder, { platform = process.platform, home = '', windir = 'C:\\Windows' } = {}) {
  const p = platform === 'win32' ? path.win32 : path.posix;
  const norm = (x) => { const r = p.resolve(String(x || '')).replace(/[\\/]+$/, ''); return platform === 'win32' || platform === 'darwin' ? r.toLowerCase() : r; };
  const f = norm(folder);
  if (!p.isAbsolute(String(folder || '')) || f === '' || p.parse(p.resolve(String(folder))).root.replace(/[\\/]+$/, '').toLowerCase() === f) return 'root';
  const homes = home ? [norm(home)] : [];
  // refused with everything inside them, and refused only themselves (they hold the users' own folders)
  const whole = (platform === 'win32' ? [windir, 'C:\\Program Files', 'C:\\Program Files (x86)', 'C:\\ProgramData']
    : ['/bin', '/sbin', '/usr', '/etc', '/system', '/library', '/applications', '/opt', '/dev', '/proc', '/sys', '/boot']).map(norm);
  const exact = (platform === 'win32' ? ['C:\\Users'] : ['/home', '/users', '/root', '/var', '/private', '/tmp', '/private/tmp', '/mnt', '/media', '/volumes']).map(norm);
  if (homes.includes(f)) return 'home';
  if (exact.includes(f) || whole.some((s) => f === s || f.startsWith(`${s}${p.sep}`))) return 'system';
  return '';
}

// the request for the Windows helper: fields separated by NUL, lists with their length first. Paths never hold NUL, so
// nothing needs escaping, and the helper reads exactly these fields (desktop/native/box/src/request.rs).
// action: 'open' (at the start of a task: the container and its rights on the folders), 'run' (one command), 'close' (at
// the end of the task: the rights taken back, the container removed); task: letters and digits, names the container
function encodeRequest({ action = 'run', task, folder, temp, cmd, args = [], network = false, seconds = 600, memoryMB = 4096, processes = 64, read = [] }) {
  if (!['open', 'run', 'close'].includes(action)) bad('bad action');
  if (!/^[A-Za-z0-9]{1,32}$/.test(String(task || ''))) bad('task must be 1 to 32 letters or digits');
  if (action !== 'run') { cmd = cmd || 'C:\\none'; args = []; }
  for (const [name, v] of [['folder', folder], ['temp', temp], ['cmd', cmd]]) {
    if (!plainText(v) || !path.win32.isAbsolute(v)) bad(`${name} must be an absolute path`);
  }
  if (!Array.isArray(read) || read.length > LIMITS.read || !read.every((r) => plainText(r) && path.win32.isAbsolute(r))) bad('read must be absolute paths');
  if (!Array.isArray(args) || args.length > LIMITS.args || !args.every((a) => typeof a === 'string' && a.length <= LIMITS.text && !a.includes('\0'))) bad('bad arguments');
  if (!inRange(seconds, LIMITS.seconds) || !inRange(memoryMB, LIMITS.memoryMB) || !inRange(processes, LIMITS.processes)) bad('limits out of range');
  const fields = [MAGIC, '1', action, task, folder, temp, network === true ? '1' : '0', String(seconds), String(memoryMB), String(processes),
    String(read.length), ...read, String(args.length + 1), cmd, ...args];
  return Buffer.from(`${fields.join('\0')}\0`, 'utf8');
}

// a path inside a macOS profile: a string literal of the sandbox language
const sbString = (s) => { if (!plainText(s)) bad('bad path'); return `"${s.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`; };

// every folder above these paths (the command needs to see that they exist, for realpath and the like; not what else
// they hold)
const above = (paths) => {
  const out = new Set(['/', '/private', '/var', '/tmp', '/etc']);
  for (const p of paths) for (let d = path.posix.dirname(p); d !== '/' && !out.has(d); d = path.posix.dirname(d)) out.add(d);
  return [...out];
};

function macProfile({ project, temp, read = [], network = false }) {
  const reads = read.slice(0, LIMITS.read);
  const lines = [
    '(version 1)',
    '(deny default)',
    '(allow process-fork process-exec)',
    // signals only to the command and what it started, never to StarkLLM or other programs of the user
    '(allow signal (target same-sandbox))',
    '(allow sysctl-read)',
    '(allow mach-lookup (global-name "com.apple.system.logger"))',
    `(allow file-read-metadata ${above([project, temp, ...reads]).map((d) => `(literal ${sbString(d)})`).join(' ')})`,
    `(allow file-read* (subpath "/usr") (subpath "/bin") (subpath "/sbin") (subpath "/Library") (subpath "/System") (subpath "/opt/homebrew") (subpath "/private/etc") (subpath "/private/var/db/timezone") (literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random") (literal "/dev/tty"))`,
    '(allow file-write* (literal "/dev/null"))',
    `(allow file-read* file-write* (subpath ${sbString(project)}) (subpath ${sbString(temp)}))`,
  ];
  for (const r of reads) lines.push(`(allow file-read* (subpath ${sbString(r)}))`);
  if (network === true) lines.push('(allow system-socket)', '(allow network-outbound (remote ip "*:80") (remote ip "*:443") (remote unix-socket (path-literal "/private/var/run/mDNSResponder")))');
  return `${lines.join('\n')}\n`;
}

function linuxArgs({ project, temp, read = [], network = false }) {
  for (const [name, v] of [['project', project], ['temp', temp]]) if (!plainText(v) || !path.posix.isAbsolute(v)) bad(`${name} must be an absolute path`);
  const tools = read.slice(0, LIMITS.read).filter((r) => plainText(r) && path.posix.isAbsolute(r)).flatMap((r) => ['--ro-bind-try', r, r]);
  const ro = ['/usr', '/etc', '/opt'].flatMap((d) => ['--ro-bind-try', d, d]);
  const links = [['usr/bin', '/bin'], ['usr/sbin', '/sbin'], ['usr/lib', '/lib'], ['usr/lib64', '/lib64']].flatMap(([t, l]) => ['--symlink', t, l]);
  return [...ro, ...links, '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', ...tools, '--bind', temp, temp, '--bind', project, project,
    '--chdir', project, '--unshare-all', ...(network === true ? ['--share-net'] : []), '--die-with-parent', '--new-session',
    '--setenv', 'TMPDIR', temp, '--setenv', 'HOME', temp];
}

// the tool folders inside the home folder (nvm, a Python in the profile, .cargo ...): the wall lets the command read
// them, nothing else of the home folder
function toolFolders(pathVar, { home = '', platform = process.platform, project = '' } = {}) {
  if (!home) return [];
  const p = platform === 'win32' ? path.win32 : path.posix;
  const low = (x) => (platform === 'win32' || platform === 'darwin' ? x.toLowerCase() : x);
  const h = low(p.resolve(home));
  const out = [];
  for (const raw of String(pathVar || '').split(platform === 'win32' ? ';' : ':')) {
    const d = raw.trim().replace(/^"|"$/g, '');
    if (!d || !p.isAbsolute(d) || /[\0\r\n]/.test(d)) continue;
    const r = p.resolve(d);
    if (!low(r).startsWith(`${h}${p.sep}`) || (project && low(r).startsWith(low(p.resolve(project))))) continue;
    if (!out.some((x) => low(x) === low(r))) out.push(r);
    if (out.length >= LIMITS.read) break;
  }
  return out;
}

// which wall this computer has: 'windows' (the helper is there), 'mac' (sandbox-exec), 'linux' (bubblewrap) or ''
function runnerOf({ platform = process.platform, helper = '', sandboxExec = '', bwrap = '' } = {}) {
  if (platform === 'win32') return helper ? 'windows' : '';
  if (platform === 'darwin') return sandboxExec ? 'mac' : '';
  if (platform === 'linux') return bwrap ? 'linux' : '';
  return '';
}

// Windows: only a command that is one plain program call (python x.py, npm test, git clone x, pip install y) runs
// walled off: started directly, without PowerShell, the program and all it starts run in the restricted container
// (desktop/native/box). Plain: a name and words without quotes, variables, pipes or other signs PowerShell would read,
// the name found on PATH as an .exe before any script of that name; npm and npx are started as node with their own
// script, as their .cmd and .ps1 do. Everything else returns null: it is not walled off, runs in PowerShell with the
// user's rights, and its question says so before the yes (terminal-box.js walledFor).
const PS_NAMES = new Set(['curl', 'wget', 'sc', 'where', 'sort', 'tee', 'diff', 'start', 'kill', 'ps', 'echo', 'type', 'cat', 'ls', 'dir', 'cp',
  'mv', 'rm', 'del', 'md', 'rd', 'cd', 'cls', 'copy', 'move', 'ren', 'set', 'man', 'mount', 'write', 'compare', 'fc', 'gc', 'gl', 'gp', 'ni', 'si']);
const NODE_TOOLS = { npm: 'npm-cli.js', npx: 'npx-cli.js' };
function directCall(command, { pathVar = '', exists = () => false } = {}) {
  const words = String(command || '').trim().split(/ +/);
  const [name, ...args] = words;
  if (!/^[A-Za-z][\w.-]{0,63}$/.test(name || '') || !args.every((a) => /^[\w@./\\:=+^~-]+$/.test(a))) return null;
  const base = name.toLowerCase().replace(/\.exe$/, '');
  if (PS_NAMES.has(base) || /\.(cmd|bat|ps1|com)$/i.test(name)) return null;
  for (const raw of String(pathVar).split(';')) {
    const dir = raw.trim().replace(/^"|"$/g, '');
    if (!dir || !path.win32.isAbsolute(dir) || /[\0\r\n]/.test(dir)) continue;
    const at = (ext) => path.win32.join(dir, `${base}${ext}`);
    if (exists(at('.exe'))) return { cmd: at('.exe'), args };
    if (['.ps1', '.cmd', '.bat', '.com'].some((e) => exists(at(e)))) {
      const script = NODE_TOOLS[base] && path.win32.join(dir, 'node_modules', 'npm', 'bin', NODE_TOOLS[base]);
      if (script && exists(path.win32.join(dir, 'node.exe')) && exists(script)) return { cmd: path.win32.join(dir, 'node.exe'), args: [script, ...args] };
      return null;
    }
  }
  return null;
}

// how to start one command inside the wall: { file, args, input } for child_process.spawn (input goes to stdin)
// Windows: whether the restricted container can start this plain call: its program (and npm's own script) lies in the
// Windows folder, the project, the task's temp folder or a tool folder of the task. A program elsewhere (Program Files,
// another drive) is not walled off: it runs with the user's rights, and its question says so. real(p) gives the real
// path (links resolved), '' when there is none.
function startsInside(direct, { systemRoot = '', folders = [], real = (p) => p } = {}) {
  if (!direct || !direct.cmd) return false;
  const roots = [systemRoot, ...folders].filter((d) => d && path.win32.isAbsolute(d)).map((d) => path.win32.resolve(d).toLowerCase());
  const files = [direct.cmd, ...(/[\\/](npm|npx)-cli\.js$/i.test(direct.args[0] || '') ? [direct.args[0]] : [])];
  return files.every((f) => {
    const r = real(f);
    const low = r ? path.win32.resolve(r).toLowerCase() : '';
    return Boolean(low) && roots.some((root) => low.startsWith(`${root}\\`));
  });
}

function spawnSpec({ runner, command, project, temp, task = '', network = false, read = [], seconds = 600, helper = '', sandboxExec = '/usr/bin/sandbox-exec', bwrap = '', home = '', direct = null }) {
  const platform = runner === 'windows' ? 'win32' : runner === 'mac' ? 'darwin' : 'linux';
  const why = unsafeFolder(project, { platform, home });
  if (why) bad(`the project folder cannot be walled off (${why})`);
  if (runner === 'windows') {
    // only a plain program call (directCall): the program itself, in the restricted container; a PowerShell never
    if (!direct) bad('only a plain program call can be walled off');
    return { file: helper, args: [], input: encodeRequest({ action: 'run', task, folder: project, temp, cmd: direct.cmd, args: direct.args, network, seconds, read }) };
  }
  if (runner === 'mac') {
    return { file: sandboxExec, args: ['-p', macProfile({ project, temp, read, network }), '/usr/bin/env', `HOME=${temp}`, `TMPDIR=${temp}`, '/bin/bash', '-c', command], input: null };
  }
  if (runner === 'linux') return { file: bwrap, args: [...linuxArgs({ project, temp, read, network }), 'bash', '-c', command], input: null };
  return null;
}

// the environment of a walled command: only what programs need to start and find their tools (the terminal's own
// settings from terminal-core commandEnv included); the helper keeps the Windows part of it (src/request.rs passes_env)
const ENV_EXACT = new Set(['PATH', 'PATHEXT', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'SYSTEMDRIVE', 'OS', 'PROCESSOR_ARCHITECTURE', 'PROCESSOR_IDENTIFIER',
  'NUMBER_OF_PROCESSORS', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMW6432', 'COMMONPROGRAMFILES', 'COMMONPROGRAMFILES(X86)', 'COMMONPROGRAMW6432',
  'PROGRAMDATA', 'LANG', 'TZ', 'NODEFAULTCURRENTDIRECTORYINEXEPATH', 'PAGER', 'CI', 'NO_COLOR', 'FORCE_COLOR',
  'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY', 'NPM_CONFIG_PROXY', 'NPM_CONFIG_HTTPS_PROXY', 'TERM', 'SHELL', 'USER', 'LOGNAME']);
const passesEnv = (name) => { const up = String(name).toUpperCase(); return ENV_EXACT.has(up) || up.startsWith('LC_') || up.startsWith('GIT_'); };
function minimalEnv(env) {
  const out = {};
  for (const [k, v] of Object.entries(env || {})) if (passesEnv(k) && typeof v === 'string') out[k] = v;
  return out;
}

// a line for the command's output when the wall itself stopped it
// the key of the line the app adds for an exit code of the wall (the page shows it translated, frontend WallMark.jsx)
function noteOf(code) {
  return code === EXIT.timeout ? 'timeout' : code === EXIT.box ? 'box' : '';
}

function exitNote(code, runner) {
  if (runner !== 'windows') return '';
  if (code === EXIT.timeout) return 'The command was stopped: it ran too long.';
  if (code === EXIT.box) return 'The command did not start: the wall around it could not be set up. Nothing was run.';
  return '';
}

module.exports = { minimalEnv, passesEnv, encodeRequest, macProfile, linuxArgs, toolFolders, runnerOf, directCall, startsInside, spawnSpec, exitNote, noteOf, unsafeFolder, EXIT, LIMITS, MAGIC };
