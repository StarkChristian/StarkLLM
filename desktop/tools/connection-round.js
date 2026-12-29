// The frame of a CI round with one catalog entry (markitdown-try.js, docling-try.js): Electron with the app's own
// Settings › Connections code (connections.js, mcp.js) and the installer's runtimes, every question answered yes, a
// folder chosen in the dialog, and small helpers. Only on a throw-away GitHub machine: it downloads and installs.
const { app, dialog } = require('electron');
const fs = require('fs');
const os = require('os');
const path = require('path');

if (!process.env.GITHUB_ACTIONS) throw new Error('only for a throw-away GitHub machine: it downloads and installs a program');
const tmp = (p) => fs.mkdtempSync(path.join(os.tmpdir(), p));
app.setPath('userData', tmp('starkllm-round-'));
app.on('window-all-closed', () => {});
const ok = (cond, what) => { console.log(`${cond ? 'OK  ' : 'FAIL'} ${what}`); if (!cond) process.exitCode = 1; };

// On a Mac, connections that start a program are off in the app until they are shown there (platform-features.js,
// docs/macos-test-plan.md M6). A round switches them on for itself only, to show exactly that.
const features = require('../platform-features');
if (process.platform === 'darwin') {
  console.log('note: programConnections is off on macOS in the app; on for this run only');
  features.featureOn = () => true;
}

// a one-page PDF with one line of text, written by hand (the offsets of the cross-reference table are counted)
function pdf(text) {
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    null,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  const stream = `BT /F1 24 Tf 72 720 Td (${text}) Tj ET`;
  objects[3] = `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`;
  let out = '%PDF-1.4\n';
  const offsets = [];
  objects.forEach((o, i) => { offsets.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.map((n) => `${String(n).padStart(10, '0')} 00000 n \n`).join('')}`;
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, 'latin1');
}

// the start of an MP3 (an ID3 header), saved under another name
const mp3 = () => Buffer.concat([Buffer.from('ID3'), Buffer.from([4, 0, 0, 0, 0, 0]), Buffer.alloc(64, 0xff)]);

// the size of a folder in MB
function sizeMb(dir) {
  let total = 0;
  const walk = (d) => {
    let names = [];
    try { names = fs.readdirSync(d, { withFileTypes: true }); } catch { return; }
    for (const n of names) {
      const p = path.join(d, n.name);
      if (n.isDirectory()) walk(p);
      else if (n.isFile()) { try { total += fs.statSync(p).size; } catch { /* gone */ } }
    }
  };
  walk(dir);
  return Math.round(total / 1048576);
}

// run(async (r) => { ... }): r has h (the handlers), ev, folder, ok, install(id), call(serverId, tool, args), audit()
function run(body) {
  app.whenReady().then(async () => {
    try {
      require('../netguard').initShared(tmp('round-net-'));
      const mcp = require('../mcp');
      const connections = require('../connections');
      const runtimes = require('../runtimes');
      const h = {};
      const ipc = { handle: (n, f) => { h[n] = f; } };
      const ev = { sender: { send: (ch, p) => console.log('  progress', p.step, '/', p.total, p.label) } };
      const yes = async () => true;
      const confirm = { addServer: yes, installBundle: yes, installAdvanced: yes, installEntry: yes, runTool: yes, installWritable: yes, allowReading: yes, acceptTools: yes };
      const auditFile = path.join(app.getPath('userData'), 'connections-audit.jsonl');
      const resourcesPath = path.resolve(process.env.RUNTIME_ROOT || 'build');
      mcp.register(ipc, { confirm, fromApp: () => true, log: (l) => console.log('  log:', l), auditFile });
      connections.register(ipc, { confirm, fromApp: () => true, log: (l) => console.log('  log:', l), resourcesPath });
      const paths = runtimes.runtimePaths({ resourcesPath, userData: app.getPath('userData') });

      const folder = tmp('round-folder-');
      // the dialog without a window (as from the main process): a made-up sender has no window to belong to
      const real = dialog.showOpenDialog;
      dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [folder] });
      let picked;
      try { picked = await h['connections:pick-folder']({}); } finally { dialog.showOpenDialog = real; }
      ok(picked && picked.path === folder, `folder chosen in the dialog ${JSON.stringify(picked)}`);

      const install = async (id) => {
        const t = Date.now();
        const r = await h['connections:install'](ev, id, { folder }, { lang: 'en' });
        ok(r.ok && !r.startError, `installed and started in ${Math.round((Date.now() - t) / 1000)} s ${r.error || ''} ${r.message || ''} ${r.errors ? JSON.stringify(r.errors) : ''} ${r.startError || ''}`);
        const s = r.ok && r.servers.find((x) => x.catalogId === id);
        if (!s) throw new Error('not installed');
        return s;
      };
      const call = (serverId, tool, args) => h['mcp:call'](ev, `ext__${serverId}__${tool}`, args, { confirmed: true, chatId: 'c1' });
      const audit = async () => (await h['mcp:audit'](ev, 50)).entries;
      await body({ h, ev, folder, ok, install, call, audit, mcp, runtimes, paths, tmp, pdf, mp3, sizeMb });

      const stopped = await h['mcp:stop-all'](ev);
      ok(stopped.servers.every((x) => !x.running), 'stopped');
      for (const s of stopped.servers) await h['connections:uninstall'](ev, s.id);
      ok(mcp.readServers().length === 0, 'removed');
    } catch (e) {
      ok(false, String((e && e.stack) || e).slice(0, 1500));
    }
    app.exit(process.exitCode || 0);
  });
}

module.exports = { run, ok, pdf, mp3, sizeMb, tmp };
