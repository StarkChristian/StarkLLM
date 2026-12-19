// Which program file the desktop app starts: always a full path. Programs of Windows are named with their path in
// %SystemRoot%\System32; docker and nvidia-smi are looked up in the folders of PATH only, never in the current folder.
// No Electron here.
const fs = require('fs');
const path = require('path');

const win = path.win32;

function systemRoot(env = process.env) {
  const root = env.SystemRoot || env.SYSTEMROOT || env.windir || env.WINDIR || '';
  return /^[a-z]:[\\/]/i.test(root) ? root : 'C:\\Windows';
}

// powershell, cmd, reg, taskkill, tar ... of Windows
function system32(name, env = process.env) {
  const exe = /\.exe$/i.test(name) ? name : `${name}.exe`;
  const dir = win.join(systemRoot(env), 'System32');
  return /^powershell\.exe$/i.test(exe) ? win.join(dir, 'WindowsPowerShell', 'v1.0', exe) : win.join(dir, exe);
}

// the folders of PATH that are full paths (an empty entry, "." or "node_modules\.bin" means the current folder)
function pathFolders(value, platform = process.platform) {
  return String(value || '').split(platform === 'win32' ? ';' : ':')
    .map((d) => d.trim().replace(/^"(.*)"$/, '$1'))
    .filter((d) => d && (platform === 'win32' ? /^([a-z]:[\\/]|\\\\)/i.test(d) : path.posix.isAbsolute(d)));
}

const pathKey = (env) => Object.keys(env).find((k) => k.toUpperCase() === 'PATH') || 'PATH';

// the program's full path from PATH, or null. Other systems search PATH themselves and never the current folder.
function findProgram(name, { env = process.env, platform = process.platform, exists = (f) => fs.existsSync(f) } = {}) {
  if (platform !== 'win32') return name;
  for (const dir of pathFolders(env[pathKey(env)], platform)) {
    const file = win.join(dir, `${name}.exe`);
    if (exists(file)) return file;
  }
  return null;
}

// an environment whose PATH has no relative folders and nothing inside `folder` (a project the terminal works in)
function withoutFolderInPath(env, folder, platform = process.platform) {
  const p = platform === 'win32' ? win : path.posix;
  const low = (s) => (platform === 'win32' ? s.toLowerCase() : s);
  const real = (d) => { try { return fs.realpathSync(d); } catch (e) { return d; } };
  const roots = [...new Set([p.resolve(folder), real(folder)])].map(low);
  const inside = (d) => roots.some((root) => {
    const r = p.relative(root, low(d));
    return r === '' || (!r.startsWith('..') && !p.isAbsolute(r));
  });
  const key = pathKey(env);
  const dirs = pathFolders(env[key], platform).filter((d) => !inside(p.resolve(d)) && !inside(real(d)));
  return { ...env, [key]: dirs.join(platform === 'win32' ? ';' : ':') };
}

// Windows (Smart App Control, application control) or macOS refused a program file: what their messages say
const APP_CONTROL = /Anwendungssteuerungsrichtlinie|Application Control policy|application control|WinError 4551|code signature (invalid|in <|not valid)|library load (denied|disallowed) by system policy/i;

module.exports = { APP_CONTROL, system32, systemRoot, findProgram, pathFolders, withoutFolderInPath };
