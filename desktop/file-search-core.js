// "Which file contains the word X?" in the folders of a Files connection. The server of that connection
// (@modelcontextprotocol/server-filesystem) finds files by name only, and a local model then rarely reads every file
// (MSI, 2.8.3, qwen3.8:27b: wrong in 5 of 15 such questions, 6 of 15 in the run before). StarkLLM therefore adds one
// reading tool of its own to the connection: it looks inside the plain text files of the chosen folders, on this PC, and
// returns the places. It only reads, it follows no links, it stays inside the folders, and its limits are below. When not
// everything could be looked at, the result says so: "not found" must not sound more certain than it is.
// No Electron here: desktop/test/file-search.test.js tests it.
const fsp = require('fs/promises');
const safePath = require('./safe-path');
const path = require('path');

const NAME = 'search_file_contents';
const LIMITS = { files: 3000, entries: 30000, fileBytes: 2 * 1024 * 1024, totalBytes: 64 * 1024 * 1024, ms: 20000, depth: 15, hits: 30, lines: 3, lineChars: 200, skippedNames: 10 };
const SKIP_FOLDERS = new Set(['.git', 'node_modules', '$recycle.bin', 'system volume information']);

const TOOL = {
  name: NAME,
  own: true,
  description: 'Finds the files whose TEXT contains a word or phrase, in the chosen folders and the folders inside them. Use it for '
    + 'questions like "which file contains the word X?" or "where is X mentioned?". Returns the files with the matching lines. '
    + 'Plain text files only (not PDF or Word); upper and lower case are the same.',
  parameters: {
    type: 'object',
    properties: {
      text: { type: 'string', minLength: 1, maxLength: 200, description: 'the word or phrase to find, exactly as it would stand in the file' },
      path: { type: 'string', description: 'optional: a folder to search in; without it all chosen folders are searched' },
    },
    required: ['text'],
  },
};
// said in front of the description of the server's own search_files
const NAMES_ONLY = 'Finds files and folders by their NAME only, it never looks inside files.';

// the connections that get the tool: the Files entry of the catalog
const hasSearch = (server) => Boolean(server) && server.kind === 'catalog' && server.catalogId === 'files';
const isSearch = (server, tool) => hasSearch(server) && tool === NAME;
// the tools of a server with ours; a server that has a tool of this name keeps its own
const withSearch = (server, tools) => (hasSearch(server) && !tools.some((t) => t.name === NAME) ? [...tools, TOOL] : tools);

// The tool reads what the server's reading tools read, so it is on together with them until the user switches it
// (searchChosen: the switch was used). Connections installed before it was there get it the same way.
const READS_TEXT = /^read_(text_)?files?$|^read_multiple_files$/;
function enabledNames(server) {
  const on = server.enabledTools || [];
  if (!hasSearch(server) || server.searchChosen || on.includes(NAME)) return on;
  return on.some((n) => READS_TEXT.test(n)) ? [...on, NAME] : on;
}

// One form for comparing: case, full-width letters, Arabic and Persian letter forms and digits, invisible joiners
function fold(text) {
  return String(text).normalize('NFKC').toLowerCase()
    .replace(/[\u0307\u0640\u064b-\u0652\u200b-\u200f\u2060\ufeff\u00ad]/g, '')
    .replace(/\u0131/g, 'i').replace(/[\u064a\u0649]/g, '\u06cc').replace(/\u0643/g, '\u06a9')
    .replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x660)).replace(/[\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) - 0x6f0))
    .replace(/\s+/g, ' ');
}

// the text of a file, or null when it is no plain text (PDF, Word, a picture ...)
function decode(buf) {
  if (buf[0] === 0xff && buf[1] === 0xfe) return new TextDecoder('utf-16le').decode(buf);
  if (buf[0] === 0xfe && buf[1] === 0xff) return new TextDecoder('utf-16be').decode(buf);
  if (buf.subarray(0, 5).toString('latin1') === '%PDF-' || buf.subarray(0, 8192).includes(0)) return null;
  try { return new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch { return new TextDecoder('windows-1252').decode(buf); }
}

const inside = (file, root) => {
  const rel = path.relative(root, file);
  return rel === '' || (!path.isAbsolute(rel) && rel !== '..' && !rel.startsWith(`..${path.sep}`));
};

// a file of a synced folder that is only online (its size is known, nothing of it is on the disk): reading it would download it
const onlineOnly = (stat, platform = process.platform) => platform === 'win32' && stat.blocks === 0 && stat.size > 4096;

// the lines of a text with the phrase, each cut to the part around it; a phrase over a line break counts with its first line
function places(text, needle, limits) {
  const lines = text.split(/\r\n|\r|\n/);
  const found = [];
  let count = 0;
  lines.forEach((line, i) => {
    const at = fold(line).indexOf(needle);
    if (at < 0) return;
    count += 1;
    if (found.length >= limits.lines) return;
    const start = Math.max(0, at - Math.floor(limits.lineChars / 3));
    const part = line.slice(start, start + limits.lineChars).trim();
    found.push({ line: i + 1, text: `${start ? '…' : ''}${part}${start + limits.lineChars < line.length ? '…' : ''}` });
  });
  if (!count && fold(text).includes(needle)) return { count: 1, found: [] };
  return { count, found };
}

// -> { text, isError }: the result as the model reads it. roots: the folders chosen for the connection
async function search(roots, args, { limits = {}, now = Date.now } = {}) {
  const max = { ...LIMITS, ...limits };
  const wanted = String((args && args.text) || '').trim();
  const needle = fold(wanted).trim();
  if (!needle) return { isError: true, text: 'The word or phrase to find ("text") is empty.' };
  const real = [];
  for (const r of roots || []) { try { real.push(await fsp.realpath(r)); } catch { /* the folder is gone */ } }
  if (!real.length) return { isError: true, text: 'The folder of this connection was not found.' };
  let start = real;
  const asked = String((args && args.path) || '').trim();
  if (asked) {
    // checked as text first: a network path is never touched, and nothing outside the folders is looked at (safe-path.js)
    const found = await safePath.resolveInside(asked, real);
    const folder = found.path || '';
    if (!folder || !real.some((r) => inside(folder, r))) {
      return { isError: true, text: `The path is not inside the folders this tool may read: ${roots.join('; ')}. Nothing was searched.` };
    }
    start = [folder];
  }
  const began = now();
  const hits = [];
  const skipped = [];
  let [searched, bytes, entries, more] = [0, 0, 0, 0];
  let stopped = false;

  async function file(p) {
    if (searched >= max.files || bytes >= max.totalBytes || now() - began > max.ms) { stopped = true; return; }
    let text = null;
    try {
      const stat = await fsp.lstat(p);
      if (!stat.isFile()) return;
      if (stat.size <= max.fileBytes && !onlineOnly(stat)) {
        const buf = await fsp.readFile(p);
        bytes += buf.length;
        text = decode(buf);
      }
    } catch { /* in use or not allowed: not searched */ }
    if (text === null) { skipped.push(p); return; }
    searched += 1;
    const r = places(text, needle, max);
    if (!r.count) return;
    if (hits.length >= max.hits) more += 1; else hits.push({ file: p, ...r });
  }
  async function folder(dir, depth) {
    let list;
    try { list = await fsp.readdir(dir, { withFileTypes: true }); } catch { skipped.push(dir); return; }
    list.sort((a, b) => (a.name < b.name ? -1 : 1));
    for (const e of list) {
      entries += 1;
      if (entries > max.entries) stopped = true;
      if (stopped) return;
      const p = path.join(dir, e.name);
      if (e.isFile()) await file(p);
      else if (e.isDirectory() && !SKIP_FOLDERS.has(e.name.toLowerCase())) { // a link is neither
        if (depth >= max.depth) stopped = true; else await folder(p, depth + 1);
      }
    }
  }
  for (const p of start) {
    const stat = await fsp.lstat(p);
    if (stat.isFile()) await file(p); else await folder(p, 0);
  }

  const where = start.join('; ');
  const out = [];
  const notAll = stopped || skipped.length > 0;
  if (hits.length) {
    out.push(`"${wanted}" is in ${hits.length + more} ${hits.length + more === 1 ? 'file' : 'files'} (${searched} text files searched in ${where}):`);
    for (const h of hits) {
      out.push(h.file);
      for (const l of h.found) out.push(`  line ${l.line}: ${l.text}`);
      if (h.count > h.found.length) out.push(`  (${h.count - h.found.length} more ${h.count - h.found.length === 1 ? 'place' : 'places'} in this file)`);
    }
    if (more) out.push(`(${more} more files are not listed)`);
  } else {
    out.push(`No text file contains "${wanted}" (${searched} text files searched in ${where}).`);
  }
  if (stopped) out.push('The search stopped early because the folder is very large: tell the user that not every file was searched, or search in a smaller folder ("path").');
  if (skipped.length) {
    const names = skipped.slice(0, max.skippedNames).map((p) => path.basename(p)).join(', ');
    out.push(`Not searched, because they are no plain text, too large or not readable (${skipped.length}): ${names}${skipped.length > max.skippedNames ? ', …' : ''}`);
  }
  if (!hits.length && notAll) out.push('So the word may still be in a file that was not searched. Say that to the user.');
  return { isError: false, text: out.join('\n') };
}

module.exports = { NAME, TOOL, NAMES_ONLY, LIMITS, hasSearch, isSearch, withSearch, enabledNames, fold, decode, inside, onlineOnly, places, search };
