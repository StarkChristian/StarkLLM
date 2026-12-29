'use strict';
// Rules for single arguments of a connection's tools (catalog field "argRules", docs/connections.md). A tool whose one
// argument can name a file or a web address (MarkItDown's convert_to_markdown "uri") gets only a file inside the folders
// chosen for the connection: the argument is checked before the call, and handed over as the real path that was checked
// (as a path or a file: address), so the server opens exactly that file. No Electron here: desktop/test/arg-rules.test.js.
const path = require('path');
const url = require('url');
const { namesOtherPlace, resolveInside } = require('./safe-path');

const ALLOW = ['file-in-folders'];
const AS = ['path', 'file-uri'];
const SNIFF = ['no-audio-video'];
const ENDING = /^\.[a-z0-9]{1,10}$/;
const glob = (pattern) => new RegExp(`^${String(pattern).replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*')}$`);

// the rules of an entry, checked with the catalog (connections-core.js validateCatalog) -> messages
function checkRules(entry) {
  const errors = [];
  const rules = entry.argRules;
  if (rules == null) return errors;
  if (!Array.isArray(rules) || !rules.length) return ['argRules must be a list of rules'];
  const hasFolder = (entry.fields || []).some((f) => f.kind === 'folder');
  for (const r of rules) {
    const at = `argRules ${r && r.tool}.${r && r.arg}`;
    if (!r || typeof r.tool !== 'string' || !/^[\w*.-]{1,64}$/.test(r.tool)) { errors.push('argRules: a rule names its tool'); continue; }
    if (typeof r.arg !== 'string' || !/^[A-Za-z_][\w-]{0,63}$/.test(r.arg)) errors.push(`${at}: arg`);
    if (!ALLOW.includes(r.allow)) errors.push(`${at}: allow must be one of ${ALLOW.join(', ')}`);
    if (!AS.includes(r.as)) errors.push(`${at}: as must be one of ${AS.join(', ')}`);
    for (const k of ['refuseTypes', 'onlyTypes']) {
      if (r[k] != null && (!Array.isArray(r[k]) || !r[k].length || r[k].some((x) => !ENDING.test(x)))) errors.push(`${at}: ${k} are endings such as .pdf`);
    }
    if (r.sniff != null && !SNIFF.includes(r.sniff)) errors.push(`${at}: sniff must be one of ${SNIFF.join(', ')}`);
    if (r.allow === 'file-in-folders' && !hasFolder) errors.push(`${at}: file-in-folders needs a folder field`);
  }
  return errors;
}

const rulesFor = (rules, tool) => (Array.isArray(rules) ? rules : []).filter((r) => r && typeof r.tool === 'string' && glob(r.tool).test(String(tool)));

// the first bytes of a sound or video file (MP3, WAV, AVI, MP4/M4A/MOV, FLAC, Ogg, WebM/MKV, AMR, WMA/WMV, AIFF): a file
// is looked at by its content too, not only by its ending
function soundOrVideo(head) {
  const b = head;
  const at = (i, s) => b.length >= i + s.length && b.toString('latin1', i, i + s.length) === s;
  if (at(0, 'ID3') || at(0, 'fLaC') || at(0, 'OggS') || at(0, '#!AMR') || at(0, '.snd')) return true;
  if (at(0, 'RIFF') && (at(8, 'WAVE') || at(8, 'AVI '))) return true;
  if (at(0, 'FORM') && (at(8, 'AIFF') || at(8, 'AIFC'))) return true;
  if (at(4, 'ftyp')) return true; // MP4, M4A, MOV, 3GP
  if (b.length >= 4 && b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return true; // WebM, MKV
  if (b.length >= 4 && b[0] === 0x30 && b[1] === 0x26 && b[2] === 0xb2 && b[3] === 0x75) return true; // WMA, WMV
  if (b.length >= 2 && b[0] === 0xff && (b[1] & 0xe0) === 0xe0 && (b[1] & 0x06) !== 0) return true; // an MPEG audio frame
  return false;
}

function headOf(file, fs) {
  let fd;
  try {
    fd = fs.openSync(file, 'r');
    const buf = Buffer.alloc(16);
    const n = fs.readSync(fd, buf, 0, 16, 0);
    return buf.subarray(0, n);
  } catch {
    return null;
  } finally {
    if (fd !== undefined) try { fs.closeSync(fd); } catch { /* closed */ }
  }
}

// the text of an argument -> { file } (a path of this computer, as written) or { why }
function fileOf(value, platform) {
  if (typeof value !== 'string') return { why: 'not-a-file' };
  const s = value.trim();
  if (!s || /[\r\n]/.test(s) || s.includes('\u0000') || s.length > 4096) return { why: 'not-a-file' };
  if (/^file:/i.test(s)) {
    if (namesOtherPlace(s, { platform })) return { why: 'other-place' };
    try {
      return { file: url.fileURLToPath(new URL(s), { windows: platform === 'win32' }) };
    } catch {
      return { why: 'not-a-file' };
    }
  }
  // a web address, data:, or any other scheme; "C:\..." and "C:/..." are paths
  if (/^[a-z][a-z0-9+.-]+:/i.test(s) && !/^[a-z]:[\\/]/i.test(s)) return { why: 'not-a-file' };
  if (namesOtherPlace(s, { platform, bare: true })) return { why: 'other-place' };
  return { file: s };
}

// args of one call -> { args (with the checked real paths), refused: [{ arg, why }] }
// why: not-a-file (a web address, data: ...), other-place (another computer, a device), outside, missing, type, no-folder
async function applyArgRules(rules, tool, args, roots, { platform = process.platform, realpath, linkFs, fs = require('fs') } = {}) {
  const list = rulesFor(rules, tool);
  const out = args && typeof args === 'object' && !Array.isArray(args) ? { ...args } : {};
  const refused = [];
  const p = platform === 'win32' ? path.win32 : path.posix;
  const opts = { platform, ...(realpath ? { realpath } : {}), ...(linkFs ? { linkFs } : {}) };
  for (const r of list) {
    if (!(r.arg in out) || out[r.arg] === undefined || out[r.arg] === null) continue; // not given: the tool's own check
    if (r.allow !== 'file-in-folders') { refused.push({ arg: r.arg, why: 'not-a-file' }); continue; }
    if (!(roots || []).length) { refused.push({ arg: r.arg, why: 'no-folder' }); continue; }
    const f = fileOf(out[r.arg], platform);
    if (f.why) { refused.push({ arg: r.arg, why: f.why }); continue; }
    const found = await resolveInside(f.file, roots, opts);
    if (found.error) { refused.push({ arg: r.arg, why: found.error === 'other-place' ? 'other-place' : found.error }); continue; }
    const types = (r.refuseTypes || []).map((x) => x.toLowerCase());
    const endings = [p.extname(found.path).toLowerCase(), p.extname(f.file).toLowerCase()];
    if (endings.some((x) => types.includes(x))) { refused.push({ arg: r.arg, why: 'type' }); continue; }
    if (r.onlyTypes && !endings.every((x) => r.onlyTypes.includes(x))) { refused.push({ arg: r.arg, why: 'type' }); continue; }
    if (r.sniff === 'no-audio-video') {
      const head = headOf(found.path, fs);
      if (!head || soundOrVideo(head)) { refused.push({ arg: r.arg, why: 'type' }); continue; }
    }
    out[r.arg] = r.as === 'file-uri' ? url.pathToFileURL(found.path, { windows: platform === 'win32' }).href : found.path;
  }
  return { args: out, refused };
}

const WHY = {
  'not-a-file': 'is not a file on this computer (web addresses and other kinds of addresses are not used)',
  'other-place': 'names another computer or a device',
  outside: 'is not inside the folders chosen for this connection',
  missing: 'names a file that does not exist',
  type: 'is a kind of file this connection does not get',
  'no-folder': 'cannot be used: this connection has no folder chosen',
};

// the result the model gets instead of the tool's: what was wrong and which folders it may use
function refusedText(tool, refused, roots) {
  const parts = refused.map((x) => `"${x.arg}" ${WHY[x.why] || WHY['not-a-file']}`);
  const where = (roots || []).length ? ` Use a file inside: ${roots.join('; ')}.` : '';
  return `Error: ${tool}: ${parts.join('; ')}.${where} Nothing was done.`;
}

module.exports = { ALLOW, AS, SNIFF, checkRules, rulesFor, applyArgRules, refusedText, soundOrVideo };
