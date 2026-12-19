// "Open with" in Explorer (docs/open-with.md): which arguments are taken, what the page gets, what the installer writes.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const ow = require('../open-with');

const win = { platform: 'win32' };
const base = 'C:\\Users\\a\\Documents';
const desktop = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n');

test('a file of this PC is taken, also with a relative path and spaces', () => {
  assert.deepEqual(ow.readArgument('C:\\x\\Brief vom Amt.PDF', base, win), { name: 'Brief vom Amt.PDF', file: 'C:\\x\\Brief vom Amt.PDF' });
  assert.equal(ow.readArgument('letter.docx', base, win).file, `${base}\\letter.docx`);
  assert.equal(ow.readArgument('d:/scan.tiff', base, win).file, 'd:\\scan.tiff');
});

test('web addresses, programs, switches and streams are not files for us', () => {
  for (const arg of ['https://example.com/a.pdf', 'http:a.pdf', 'file:///C:/a.pdf', 'ms-settings:a.txt', 'javascript:a.txt', '--user-data-dir=C:\\a.txt', '-a.pdf',
    'C:\\Windows\\System32\\cmd.exe', 'a.lnk', 'a.url', 'a.bat', 'a.ps1', 'a.html', 'a.pdf.exe', 'C:\\x\\a.exe:b.pdf', 'C:\\x\\a.pdf:b.txt', 'a\nb.pdf', 'a\0.pdf', 'C:\\x', '', null, 7, 'a'.repeat(5000) + '.pdf']) {
    assert.equal(ow.readArgument(arg, base, win), null, String(arg).slice(0, 60));
  }
});

test('a file on another computer or a device path is refused before it is looked at', () => {
  for (const arg of ['\\\\server\\share\\a.pdf', '//server/share/a.pdf', '\\\\.\\pipe\\a.txt', '\\\\server@SSL\\x\\a.pdf']) {
    const r = ow.readArgument(arg, base, win);
    assert.equal(r.problem, 'network', arg);
    assert.equal(r.file, undefined);
  }
  assert.equal(ow.readArgument('\\\\?\\C:\\a.pdf', base, win), null);
  // also when StarkLLM is started in a folder of a network share
  assert.equal(ow.readArgument('a.pdf', '\\\\server\\share', win).problem, 'network');
});

test('only a regular file with content and up to 100 MB', () => {
  const stat = (isFile, size) => ({ lstat: () => ({ isFile: () => isFile, size }) });
  assert.deepEqual(ow.check('x', stat(true, 5)), { size: 5 });
  assert.equal(ow.check('x', stat(false, 5)).problem, 'not-a-file'); // a folder; a link too: lstat does not follow it
  assert.equal(ow.check('x', stat(true, 0)).problem, 'empty');
  assert.equal(ow.check('x', stat(true, ow.MAX_BYTES + 1)).problem, 'too-large');
  assert.equal(ow.check('x', { lstat: () => { throw new Error('ENOENT'); } }).problem, 'missing');
});

function handlers() {
  const map = {};
  const bundles = [];
  const lines = [];
  ow.register({ handle: (name, fn) => { map[name] = fn; } }, { fromApp: (e) => e === 'app', log: (l) => lines.push(l), openBundle: (f) => bundles.push(f) });
  return { map, bundles, lines };
}

test('the page gets a name and a token, and the content only by that token', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'open-with-'));
  t.after(() => { for (const f of ow.files()) ow.dismiss(f.token); fs.rmSync(dir, { recursive: true, force: true }); });
  fs.writeFileSync(path.join(dir, 'note.txt'), 'hello');
  const { map, bundles, lines } = handlers();
  const sent = [];
  const window = { isDestroyed: () => false, webContents: { send: (c) => sent.push(c) } };
  assert.equal(ow.take(['StarkLLM.exe', '--allow-file-access', 'note.txt', 'https://example.com/a.pdf', 'tools.mcpb'], dir, window), 1);
  assert.deepEqual(sent, ['open-with:file']);
  assert.deepEqual(bundles, [path.resolve(dir, 'tools.mcpb')]); // as before: Settings › Connections
  const [f] = map['open-with:files']('app');
  assert.equal(f.name, 'note.txt');
  assert.ok(!JSON.stringify(f).includes(path.basename(dir)), 'the page does not learn the path');
  assert.ok(!lines.join().includes('note.txt'), 'the log has no file name');
  ow.take(['StarkLLM.exe', 'note.txt'], dir, window);
  assert.equal(ow.files().length, 1); // opened twice: asked once

  assert.deepEqual(map['open-with:files']('other'), { error: 'not allowed' });
  assert.deepEqual(map['open-with:read']('other', f.token), { error: 'not allowed' });
  assert.deepEqual(await map['open-with:read']('app', path.join(dir, 'note.txt')), { error: 'unknown' });
  const r = await map['open-with:read']('app', f.token);
  assert.equal(r.name, 'note.txt');
  assert.equal(Buffer.from(r.bytes).toString(), 'hello');

  fs.rmSync(path.join(dir, 'note.txt')); // changed after it was shown: checked again
  assert.deepEqual(await map['open-with:read']('app', f.token), { error: 'missing' });
  map['open-with:dismiss']('app', f.token);
  assert.deepEqual(await map['open-with:read']('app', f.token), { error: 'unknown' });
  assert.deepEqual(ow.files(), []);
});

test('not more than ten files wait', (t) => {
  handlers();
  t.after(() => { for (const f of ow.files()) ow.dismiss(f.token); });
  ow.take(['x', ...Array.from({ length: 30 }, (_, i) => `missing-${i}.pdf`)], os.tmpdir(), null);
  assert.equal(ow.files().length, ow.MAX_FILES);
});

test('the main process hands over the first and every later start', () => {
  const main = desktop('main.js');
  assert.match(main, /openWith\.take\(process\.argv, startFolder, null\);/);
  assert.match(main, /openWith\.take\(argv, folder \|\| startFolder, mainWindow\);/);
  assert.ok(main.indexOf('openWith.register(') < main.indexOf('openWith.take(process.argv'));
});

// the registry part cannot run here: what the installer script says
test('the installer lists StarkLLM under "Open with" and changes no default program', () => {
  const nsh = desktop('build/installer.nsh').split('\n').filter((l) => !l.trim().startsWith(';')).join('\n');
  const types = [...nsh.matchAll(/!insertmacro \$\{MACRO\} "(\w+)"/g)].map((m) => m[1]);
  assert.deepEqual(types, ow.EXTENSIONS);
  const writes = nsh.split('\n').filter((l) => /^\s*WriteReg/.test(l));
  assert.ok(writes.length >= 5);
  for (const line of writes) {
    if (line.includes('.${EXT}')) {
      // the only thing written at a type: a value with our own name in its OpenWithProgids
      assert.match(line, /WriteRegNone SHCTX "Software\\Classes\\\.\$\{EXT\}\\OpenWithProgids" "\$\{STARKLLM_OPEN_ID\}"$/);
    } else assert.match(line, /WriteRegStr SHCTX "Software\\Classes\\\$\{STARKLLM_OPEN_ID\}\\/);
  }
  assert.ok(!/UserChoice|FileExts/i.test(nsh));
  assert.match(nsh, /^!define STARKLLM_OPEN_NAME "StarkLLM"$/m); // the name in the list, exactly so
  assert.match(nsh, /'"\$INSTDIR\\\$\{APP_EXECUTABLE_FILENAME\}" "%1"'/); // the path in quotes
});

test('the uninstaller removes our entries and nothing of others', () => {
  const nsh = desktop('build/installer.nsh').split('\n').filter((l) => !l.trim().startsWith(';')).join('\n');
  const macro = (name) => nsh.slice(nsh.indexOf(`!macro ${name}\n`), nsh.indexOf('!macroend', nsh.indexOf(`!macro ${name}\n`)));
  assert.match(macro('customUnInstall'), /!insertmacro starkllmRemoveOpenWith/);
  assert.match(macro('starkllmRemoveOpenWith'), /starkllmEachOpenType starkllmRemoveOpenType/);
  const deletes = nsh.split('\n').filter((l) => /^\s*DeleteReg/.test(l)).map((l) => l.trim());
  assert.deepEqual(deletes, [
    'DeleteRegValue SHCTX "Software\\Classes\\.${EXT}\\OpenWithProgids" "${STARKLLM_OPEN_ID}"',
    'DeleteRegKey SHCTX "Software\\Classes\\${STARKLLM_OPEN_ID}"',
  ]);
});

test('electron-builder does not make StarkLLM the default of these types', () => {
  const { build } = JSON.parse(desktop('package.json'));
  assert.deepEqual(build.fileAssociations.map((a) => a.ext), ['mcpb']);
});
