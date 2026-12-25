'use strict';
// Paths that come from a model, a document or a page: checked as text before any file system call.
// A path on another computer (\\host\share, //host/share, \\?\UNC\..., file://host/...) or a Windows device (\\.\x, CON,
// NUL, COM1) is never opened: on Windows even looking at such a path (stat, realpath) connects to that computer.
const path = require('path');
const fsp = require('fs/promises');

const DEVICE = /^(con|prn|aux|nul|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3]|conin\$|conout\$|clock\$)(\.[^\\/]*)?$/i;

// a file:// address that names another computer -> true
function otherHostUrl(s) {
  if (!/^file:[\\/]/i.test(s)) return false;
  let u;
  try { u = new URL(s); } catch { return true; }
  const host = (u.hostname || '').toLowerCase();
  if (host && host !== 'localhost') return true;
  let p = u.pathname;
  try { p = decodeURIComponent(p); } catch { /* as it is */ }
  return /^[\\/]{2}/.test(p) || /^[\\/]{2}/.test(s.replace(/^file:(\/\/(localhost)?)?/i, ''));
}

// Does this text name a place that is not a plain file or folder of this computer? (network share, device, long-path
// prefix, NT object path, a file:// address with a host)
function namesOtherPlace(value, { platform = process.platform, bare = false } = {}) {
  const s = String(value == null ? '' : value).trim().replace(/^["']+|["']+$/g, '');
  if (!s) return false;
  if (s.includes('\u0000')) return true;
  if (/^[\\/]{2}/.test(s)) return true; // \\host\share, //host/share, \\?\..., \\.\device, mixed \/ forms
  if (s.startsWith('\\??\\')) return true; // \??\UNC\host
  if (otherHostUrl(s)) return true;
  // a Windows device name as a part of a path (C:\x\NUL.txt); a lone word ("con") only when it is surely a path (bare)
  if ((platform === 'win32' || s.includes('\\')) && (bare || /[\\/]/.test(s))) {
    if (s.split(/[\\/]/).some((part) => DEVICE.test(part.replace(/[ .]+$/, '')))) return true;
  }
  return false;
}

// Is file inside root (or root itself)? Text only; on Windows without regard to case.
function inside(file, root, platform = process.platform) {
  const p = platform === 'win32' ? path.win32 : path.posix;
  const rel = p.relative(root, file);
  return rel === '' || (!p.isAbsolute(rel) && rel !== '..' && !rel.startsWith(`..${p.sep}`));
}

// Follows the links (symbolic links, junctions) on the way to abs one part at a time, by reading each link as text
// (lstat and readlink do not follow it). A link whose target names another computer or a device is never followed:
// realpath, stat or open would connect to that computer. -> { ok: true } or { ok: false, other: true|false }
// abs must be absolute. Parts that do not exist end the walk (nothing further can lead elsewhere).
function linksStayHere(abs, { platform = process.platform, fs = require('fs'), maxLinks = 40 } = {}) {
  const p = platform === 'win32' ? path.win32 : path.posix;
  const splitUp = (x) => { const r = p.parse(x).root; return { root: r, parts: x.slice(r.length).split(/[\\/]+/).filter(Boolean) }; };
  if (namesOtherPlace(abs, { platform })) return { ok: false, other: true };
  let { root: at, parts: queue } = splitUp(p.resolve(abs));
  let links = 0;
  while (queue.length) {
    const part = queue.shift();
    if (part === '.') continue;
    if (part === '..') { at = p.dirname(at); continue; }
    const next = p.join(at, part);
    let st;
    try { st = fs.lstatSync(next); } catch (e) { return e && (e.code === 'ENOENT' || e.code === 'ENOTDIR') ? { ok: true } : { ok: false, other: false }; }
    if (!st.isSymbolicLink()) { at = next; continue; }
    if (++links > maxLinks) return { ok: false, other: false };
    let target;
    try { target = String(fs.readlinkSync(next)); } catch { return { ok: false, other: false }; }
    // \\?\C:\x and \??\C:\x are this computer, written the long way
    const plain = target.replace(/^(\\\\[?.]\\|\\\?\?\\)(?=[a-z]:)/i, '');
    if (namesOtherPlace(plain, { platform })) return { ok: false, other: true };
    const to = p.resolve(at, plain);
    if (namesOtherPlace(to, { platform })) return { ok: false, other: true };
    const t = splitUp(to);
    at = t.root;
    queue = [...t.parts, ...queue];
  }
  return { ok: true };
}

// asked: a path from the model (absolute, or relative to one of the roots). roots: the folders the user chose.
// -> { path } (the real path, inside a root) or { error: 'other-place' | 'outside' | 'missing' }
// Order: the text check, the inside check of the text, the links on the way read as text (linksStayHere), then realpath,
// then the inside check of the real path.
async function resolveInside(asked, roots, { platform = process.platform, realpath = (x) => fsp.realpath(x), linkFs = require('fs') } = {}) {
  const p = platform === 'win32' ? path.win32 : path.posix;
  const text = String(asked == null ? '' : asked).trim();
  if (!text || namesOtherPlace(text, { platform, bare: true })) return { error: 'other-place' };
  const given = (roots || []).map(String).filter(Boolean);
  const real = [];
  for (const r of given) {
    if (namesOtherPlace(r, { platform })) { real.push(p.resolve(r)); continue; } // a share the user chose is used as it is written
    try { real.push(await realpath(r)); } catch { /* the folder is gone */ }
  }
  const bases = [...new Set([...given, ...real])];
  const tries = p.isAbsolute(text) ? [p.resolve(text)] : real.map((r) => p.resolve(r, text));
  let outside = true;
  for (const t of tries) {
    if (namesOtherPlace(t, { platform }) && !given.some((r) => namesOtherPlace(r, { platform }) && inside(t, p.resolve(r), platform))) continue;
    if (!bases.some((b) => inside(t, b, platform))) continue;
    outside = false;
    // links on the way are read as text first: one that leads to another computer is not followed by realpath
    const walk = linksStayHere(t, { platform, fs: linkFs });
    if (!walk.ok) { if (walk.other) return { error: 'other-place' }; continue; }
    let found;
    try { found = await realpath(t); } catch { continue; }
    if (real.some((r) => inside(found, r, platform))) return { path: found };
    outside = true;
  }
  return { error: outside ? 'outside' : 'missing' };
}

// Tool arguments: the names of string arguments that name another computer or a device and are not inside the chosen
// folders. Nested objects and lists are looked at too. Texts with more than one line are not paths.
// A path inside a chosen folder that reaches another computer through a link (symbolic link, junction) counts too: the
// connection would follow the link (linksStayHere reads the links as text, at most 64 paths per call).
function otherPlaceArgs(args, roots = [], { platform = process.platform, fs = require('fs') } = {}) {
  const found = [];
  const p = platform === 'win32' ? path.win32 : path.posix;
  const shares = (roots || []).map(String).filter((r) => namesOtherPlace(r, { platform }));
  const local = (roots || []).map(String).filter((r) => r && !namesOtherPlace(r, { platform }) && p.isAbsolute(r));
  let seen = 0;
  let walked = 0;
  const linkLeadsAway = (s) => {
    if (!local.length || walked >= 64 || s.length > 1024 || /^[a-z][a-z0-9+.-]+:\/\//i.test(s)) return false;
    const tries = p.isAbsolute(s) ? [p.resolve(s)] : (/[\\/]/.test(s) ? local.map((r) => p.resolve(r, s)) : []);
    return tries.some((t) => {
      if (!local.some((r) => inside(t, p.resolve(r), platform))) return false;
      walked += 1;
      return linksStayHere(t, { platform, fs }).other === true;
    });
  };
  const walk = (v, name, depth) => {
    if (seen > 5000 || depth > 8 || found.length >= 10) return;
    seen += 1;
    if (typeof v === 'string') {
      const s = v.trim();
      if (!s || /[\r\n]/.test(s) || s.length > 4096) return;
      if (!namesOtherPlace(s, { platform })) { if (linkLeadsAway(s)) found.push(name || 'argument'); return; }
      if (/^[\\/]{2}/.test(s) && !/^[\\/]{2}[^\\/\s]/.test(s)) return; // "// a comment", not a path
      if (/^[\\/]{2}[^\\/?.]/.test(s) && shares.some((r) => inside(p.resolve(s), p.resolve(r), platform))) return;
      found.push(name || 'argument');
    } else if (Array.isArray(v)) {
      v.forEach((x, i) => walk(x, `${name}[${i}]`, depth + 1));
    } else if (v && typeof v === 'object') {
      for (const [k, x] of Object.entries(v)) walk(x, name ? `${name}.${k}` : k, depth + 1);
    }
  };
  walk(args, '', 0);
  return found;
}

module.exports = { namesOtherPlace, inside, linksStayHere, resolveInside, otherPlaceArgs };
