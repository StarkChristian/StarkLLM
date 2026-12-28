// Paths from a model or a document: another computer or a device is refused as text, before any file system call.
// Only path strings are used here: every file system call goes to a recorder, nothing is contacted.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const fsp = require('fs/promises');
const os = require('os');
const path = require('path');

const sp = require('../safe-path');

const OTHER = ['\\\\attacker.example\\share\\x', '//attacker.example/share', '\\\\?\\UNC\\attacker.example\\s\\x', '\\??\\UNC\\h\\s',
  '\\\\.\\pipe\\x', '\\/attacker.example/s', '/\\attacker.example\\s', 'file://attacker.example/s/x.xlsx', 'file:////attacker.example/s/x',
  '  "\\\\host\\s\\x"  ', 'C:\\Users\\a\\NUL.txt', 'C:/x/con'];
const LOCAL = ['C:\\Users\\a\\Documents\\Rechnung 2026.pdf', 'D:/Daten/\u062f\u0641\u062a\u0631/x.docx', '\u6587\u4ef6\\\u8bb0\u5f55.txt',
  'sub folder/notes.md', 'file:///C:/Users/a/x.xlsx', 'file://localhost/C:/x.txt', '/Users/a/report.txt', 'auxiliary\\x.txt', 'C:\\x\\console.txt'];

test('network, device and long-path forms are found by their text; normal local paths are not', () => {
  for (const p of OTHER) assert.equal(sp.namesOtherPlace(p, { platform: 'win32' }), true, p);
  for (const p of LOCAL) assert.equal(sp.namesOtherPlace(p, { platform: 'win32' }), false, p);
  assert.equal(sp.namesOtherPlace('con', { platform: 'win32' }), false); // a word in an argument
  assert.equal(sp.namesOtherPlace('con', { platform: 'win32', bare: true }), true); // a path
});

test('resolveInside: a network path never reaches realpath; inside and outside are checked by text first', async () => {
  const touched = [];
  const realpath = async (p) => { touched.push(p); return p; };
  for (const p of OTHER) {
    const r = await sp.resolveInside(p, ['C:\\Data'], { platform: 'win32', realpath });
    assert.equal(r.error, 'other-place', p);
  }
  assert.deepEqual(touched.filter((p) => /^[\\/]{2}/.test(p)), []);
  touched.length = 0;
  assert.equal((await sp.resolveInside('C:\\Other\\x', ['C:\\Data'], { platform: 'win32', realpath })).error, 'outside');
  assert.equal((await sp.resolveInside('..\\..\\Windows', ['C:\\Data'], { platform: 'win32', realpath })).error, 'outside');
  assert.deepEqual([...new Set(touched)], ['C:\\Data'], 'only the root itself was looked at');
  assert.equal((await sp.resolveInside('c:\\data\\Sub dir', ['C:\\Data'], { platform: 'win32', realpath })).path, 'c:\\data\\Sub dir');
  // a link inside the folder that leads outside: refused after realpath
  const linked = async (p) => (/sub$/i.test(p) ? 'C:\\Elsewhere' : p);
  assert.equal((await sp.resolveInside('sub', ['C:\\Data'], { platform: 'win32', realpath: linked })).error, 'outside');
});

test('tool arguments: network paths and file:// addresses with a host are named; local paths, comments and words pass', () => {
  const found = sp.otherPlaceArgs({ path: '\\\\h\\s\\x.xlsx', nested: { files: ['C:\\ok.docx', 'file://h/s/y.pdf'] }, note: '// a comment', code: '//x\nmore', sheet: 'Aux', name: '\u0631\u0633\u06cc\u062f.pdf' }, [], { platform: 'win32' });
  assert.deepEqual(found, ['path', 'nested.files[1]']);
  assert.deepEqual(sp.otherPlaceArgs({ path: '\\\\nas\\team\\x.xlsx' }, ['\\\\nas\\team'], { platform: 'win32' }), [], 'a share the user chose as a folder');
  assert.deepEqual(sp.otherPlaceArgs({ path: '\\\\nas\\other\\x.xlsx' }, ['\\\\nas\\team'], { platform: 'win32' }), ['path']);
});

test('file-search-core: a network path is refused before any file system call', async () => {
  const root = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-safe-')));
  fs.writeFileSync(path.join(root, 'a.txt'), 'invoice');
  const real = fsp.realpath;
  const touched = [];
  fsp.realpath = async (p, ...rest) => { if (/^[\\/]{2}|^\\\?\?/.test(String(p))) { touched.push(String(p)); throw Object.assign(new Error('recorded'), { code: 'ENOENT' }); } return real(p, ...rest); };
  try {
    delete require.cache[require.resolve('../file-search-core')];
    delete require.cache[require.resolve('../safe-path')];
    const s = require('../file-search-core');
    for (const p of ['\\\\attacker.example\\share\\x', '//attacker.example/share', '\\\\?\\UNC\\attacker.example\\s', '\\??\\UNC\\h\\s']) {
      const r = await s.search([root], { text: 'invoice', path: p });
      assert.equal(r.isError, true, p);
    }
    assert.deepEqual(touched, []);
    const ok = await s.search([root], { text: 'invoice', path: root });
    assert.match(ok.text, /a\.txt/);
  } finally {
    fsp.realpath = real;
    delete require.cache[require.resolve('../file-search-core')];
    delete require.cache[require.resolve('../safe-path')];
    fs.rmSync(root, { recursive: true, force: true });
  }
});

// a file system where some names are links; every call that would follow a link (realpath, stat, open) is recorded
function linkFs(links) {
  const followed = [];
  const key = (p) => path.win32.resolve(String(p)).toLowerCase();
  const table = new Map(Object.entries(links).map(([k, v]) => [key(k), v]));
  const dirs = new Set();
  for (const k of table.keys()) { let d = path.win32.dirname(k); while (d && !dirs.has(d)) { dirs.add(d); const up = path.win32.dirname(d); if (up === d) break; d = up; } }
  return {
    followed,
    lstatSync: (p) => {
      const k = key(p);
      if (table.has(k)) return { isSymbolicLink: () => true };
      if (dirs.has(k)) return { isSymbolicLink: () => false };
      throw Object.assign(new Error('no'), { code: 'ENOENT' });
    },
    readlinkSync: (p) => table.get(key(p)),
    realpathSync: (p) => { followed.push(String(p)); return String(p); },
  };
}

test('linksStayHere: a link (or a chain of links) to another computer is found by reading it, never by following it', () => {
  const f = linkFs({
    'C:\\Data\\share': '\\\\attacker.example\\s',
    'C:\\Data\\viaUnc': '\\\\?\\UNC\\attacker.example\\s',
    'C:\\Data\\hop': 'C:\\Data\\hop2',
    'C:\\Data\\hop2': '//attacker.example/s',
    'C:\\Data\\relative': '..\\Data\\share',
    'C:\\Data\\long': '\\\\?\\C:\\Data\\docs',
    'C:\\Data\\plain': 'C:\\Data\\docs',
  });
  for (const p of ['C:\\Data\\share\\x.xlsx', 'C:\\Data\\viaUnc', 'C:\\Data\\hop\\x', 'C:\\Data\\relative\\x']) {
    assert.deepEqual(sp.linksStayHere(p, { platform: 'win32', fs: f }), { ok: false, other: true }, p);
  }
  for (const p of ['C:\\Data\\long\\x.txt', 'C:\\Data\\plain\\x.txt', 'C:\\Data\\docs\\x.txt', 'C:\\Data\\new\\file.txt']) {
    assert.equal(sp.linksStayHere(p, { platform: 'win32', fs: f }).ok, true, p);
  }
  // a loop of links ends
  const loop = linkFs({ 'C:\\Data\\a': 'C:\\Data\\b', 'C:\\Data\\b': 'C:\\Data\\a' });
  assert.deepEqual(sp.linksStayHere('C:\\Data\\a\\x', { platform: 'win32', fs: loop }), { ok: false, other: false });
  assert.deepEqual(f.followed, []);
});

test('resolveInside: a link inside the folder that leads to another computer is refused before realpath', async () => {
  const f = linkFs({ 'C:\\Data\\share': '\\\\attacker.example\\s', 'C:\\Data\\hop': 'C:\\Data\\share' });
  const touched = [];
  const realpath = async (p) => { touched.push(p); return p; };
  for (const asked of ['share\\x.xlsx', 'C:\\Data\\share', 'hop\\deep\\x']) {
    const r = await sp.resolveInside(asked, ['C:\\Data'], { platform: 'win32', realpath, linkFs: f });
    assert.equal(r.error, 'other-place', asked);
  }
  assert.deepEqual([...new Set(touched)], ['C:\\Data'], 'only the chosen folder itself was looked at');
});

test('tool arguments: a path inside the chosen folder that leads to another computer through a link is named', () => {
  const f = linkFs({ 'C:\\Data\\share': '\\\\attacker.example\\s' });
  const found = sp.otherPlaceArgs({ path: 'C:\\Data\\share\\x.xlsx', rel: 'share/y.docx', ok: 'C:\\Data\\docs\\a.txt', word: 'share' }, ['C:\\Data'], { platform: 'win32', fs: f });
  assert.deepEqual(found, ['path', 'rel']);
  assert.deepEqual(f.followed, []);
});

test('a real local junction inside the folder still works', async (t) => {
  if (process.platform !== 'win32') return t.skip('Windows junctions');
  const root = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-junction-')));
  try {
    fs.mkdirSync(path.join(root, 'docs'));
    fs.writeFileSync(path.join(root, 'docs', 'a.txt'), 'x');
    try { fs.symlinkSync(path.join(root, 'docs'), path.join(root, 'link'), 'junction'); } catch { return t.skip('no junction allowed here'); }
    assert.equal(sp.linksStayHere(path.join(root, 'link', 'a.txt')).ok, true);
    const r = await sp.resolveInside('link\\a.txt', [root]);
    assert.equal(r.path, path.join(root, 'docs', 'a.txt'));
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
