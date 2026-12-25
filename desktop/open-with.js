// "Open with" in Explorer (docs/open-with.md): a file the user opened with StarkLLM. Windows starts StarkLLM with the
// path of the file; while StarkLLM runs, the second start hands the path to the running one.
//
// What comes in is not trusted: any program can start StarkLLM with any text. Therefore
//  * only an existing, regular file on a drive of this PC with one of the types below is taken: no web address, no
//    network or device path, no link, no program;
//  * nothing is read, copied or added here. The window shows the name of the file and asks; only then the page gets the
//    content, by a token, once the file was checked again;
//  * the page never learns the path, and it cannot ask for another file.
// .mcpb bundles go to Settings › Connections, as before (connections.js).
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

// Keep equal to the list in build/installer.nsh and EXTENSIONS in backend/app/services/file_question.py.
const EXTENSIONS = ['pdf', 'docx', 'txt', 'md', 'png', 'jpg', 'jpeg', 'webp', 'tif', 'tiff'];
const MAX_BYTES = 100 * 1024 * 1024; // as an upload
const MAX_FILES = 10; // waiting at the same time

let waiting = []; // { token, name, file, size } or { token, name, problem }
let log = () => {};
let openBundle = null;

const isBundle = (arg) => /\.(mcpb|dxt)$/i.test(arg);
const extensionOf = (name) => path.win32.extname(name).slice(1).toLowerCase();

// The argument as a path of this PC, or why not: null = not a file for us (a switch, an address, a program ...).
function readArgument(arg, folder, { platform = process.platform } = {}) {
  const p = platform === 'win32' ? path.win32 : path.posix;
  if (typeof arg !== 'string' || !arg || arg.length > 4096 || arg.startsWith('-')) return null;
  for (const c of arg) if (c.charCodeAt(0) < 32) return null;
  if (!EXTENSIONS.includes(extensionOf(arg))) return null;
  const rest = platform === 'win32' ? arg.replace(/^[a-z]:/i, '') : arg;
  if (/^[a-z][a-z0-9+.-]*:/i.test(rest)) return null; // https:, file:, ms-…: an address
  if (platform === 'win32' && rest.includes(':')) return null; // a hidden stream of a file
  const file = p.resolve(String(folder || ''), arg);
  // \\server\share and \\?\, \\.\ : another computer is asked as soon as the path is looked at
  if (platform === 'win32' && !/^[a-z]:\\/i.test(file)) return { name: p.basename(file), problem: 'network' };
  return { name: p.basename(file), file };
}

// { size } of a file StarkLLM may take, or { problem }
function check(file, { lstat = fs.lstatSync } = {}) {
  let s;
  try {
    s = lstat(file);
  } catch {
    return { problem: 'missing' };
  }
  if (!s.isFile()) return { problem: 'not-a-file' }; // a folder, a link, a device
  if (s.size === 0) return { problem: 'empty' };
  if (s.size > MAX_BYTES) return { problem: 'too-large' };
  return { size: s.size };
}

// The files in the arguments of a start. Chromium may change the order of the arguments, so every one is looked at.
function take(argv, folder, win) {
  let added = 0;
  for (const arg of Array.isArray(argv) ? argv.slice(1) : []) {
    if (typeof arg === 'string' && isBundle(arg) && !arg.startsWith('-')) {
      if (openBundle) openBundle(path.resolve(folder, arg), win);
      continue;
    }
    const found = readArgument(arg, folder);
    if (!found) continue;
    const entry = found.file ? { ...found, ...check(found.file) } : found;
    if (waiting.length >= MAX_FILES || waiting.some((w) => w.file && w.file === entry.file)) continue;
    waiting.push({ ...entry, token: crypto.randomBytes(16).toString('hex') });
    added += 1;
    log(`open with: ${entry.problem ? `a file was refused (${entry.problem})` : 'a file waits for the choice of the user'}`); // never its name
  }
  if (added && win && !win.isDestroyed()) win.webContents.send('open-with:file');
  return added;
}

const files = () => waiting.map(({ token, name, size, problem }) => ({ token, name, size, problem }));

function dismiss(token) {
  waiting = waiting.filter((w) => w.token !== token);
  return { ok: true };
}

// The content, after the choice of the user. The file is checked again: it may have changed since.
async function read(token) {
  const entry = waiting.find((w) => w.token === token && w.file && !w.problem);
  if (!entry) return { error: 'unknown' };
  const again = check(entry.file);
  if (again.problem) return { error: again.problem };
  let handle = null;
  try {
    handle = await fs.promises.open(entry.file, 'r');
    const s = await handle.stat();
    if (!s.isFile() || s.size > MAX_BYTES) return { error: 'too-large' };
    const bytes = Buffer.alloc(s.size);
    let at = 0;
    while (at < s.size) {
      const { bytesRead } = await handle.read(bytes, at, s.size - at, at);
      if (!bytesRead) break;
      at += bytesRead;
    }
    return { name: entry.name, bytes: bytes.subarray(0, at) };
  } catch (e) {
    log(`open with: a file could not be read (${e.code || 'error'})`);
    return { error: 'unreadable' };
  } finally {
    if (handle) await handle.close().catch(() => {});
  }
}

function register(ipcMain, { fromApp, log: logFn = () => {}, openBundle: bundle = null }) {
  log = logFn;
  openBundle = bundle;
  const allowed = (fn) => (event, ...args) => (fromApp(event) ? fn(...args) : { error: 'not allowed' });
  ipcMain.handle('open-with:files', allowed(() => files()));
  ipcMain.handle('open-with:read', allowed((token) => read(String(token || ''))));
  ipcMain.handle('open-with:dismiss', allowed((token) => dismiss(String(token || ''))));
}

module.exports = { register, take, files, read, dismiss, readArgument, check, EXTENSIONS, MAX_BYTES, MAX_FILES };
