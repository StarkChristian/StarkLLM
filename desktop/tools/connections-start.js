// Installs and starts the Python connections of the catalog on a throw-away Windows machine, with the app's own code
// (runtimes.js, mcp-client.js), and checks that every program file they run is signed or comes from the package itself.
//   node build/fetch-runtimes.js && node tools/connections-start.js [id ...]
const { spawnSync, execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const runtimes = require('../runtimes');
const client = require('../mcp-client');
const core = require('../connections-core');

if (!process.env.GITHUB_ACTIONS) throw new Error('only for a throw-away GitHub machine: it installs add-ons into programs');
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'connections', 'catalog.json'), 'utf8'));
const base = fs.mkdtempSync(path.join(os.tmpdir(), 'connections-'));
const resourcesPath = path.join(base, 'resources');
fs.cpSync(path.join(__dirname, '..', 'build', 'runtime'), path.join(resourcesPath, 'runtime'), { recursive: true });
const paths = runtimes.runtimePaths({ resourcesPath, userData: path.join(base, 'profile with spaces'), platform: process.platform });
const repo = path.join(base, 'repository');
fs.mkdirSync(repo);
execFileSync('git', ['init', '-q', repo]);

// what Blender and GIMP leave behind after their first start: their setup looks for it
fs.mkdirSync(path.join(process.env.APPDATA, 'Blender Foundation', 'Blender', '4.5', 'scripts', 'addons'), { recursive: true });
fs.mkdirSync(path.join(process.env.APPDATA, 'GIMP', '3.0', 'plug-ins'), { recursive: true });

const run = (s) => {
  const r = spawnSync(s.command, s.args, { env: { ...process.env, ...s.env }, encoding: 'utf8', timeout: 8 * 60 * 1000 });
  if (r.status !== 0) throw new Error(`${path.basename(s.command)} ${s.args.slice(0, 3).join(' ')}: ${r.status} ${String(r.stderr || r.stdout || r.error).trim().slice(-900)}`);
  return r.stdout;
};

// Starting is not working: Excel and Word started, listed their tools and refused every file (MSI, 19 Dec 2026). One real
// round each, with the form filled in as in the app, in the chosen folder; and a file outside that folder must be refused.
const outside = path.join(base, 'outside');
fs.mkdirSync(outside);
const ROUNDS = {
  excel: async (call) => {
    const file = path.join(repo, 'round.xlsx');
    await call('create_workbook', { path: file });
    await call('create_workbook', { path: path.join(repo, 'second.xlsx'), sheets: ['Daten'] });
    const sheet = 'Daten';
    const second = path.join(repo, 'second.xlsx');
    await call('append_rows', { path: second, sheet, rows: [['Wert 283', 5]] });
    if (!/Wert 283/.test(await call('read_sheet_all', { path: second, sheet }))) throw new Error('the value was not read back');
    await call('export_range_as_csv', { path: second, sheet, address: 'A1:B1', output_path: path.join(repo, 'out.csv') });
    if (!fs.existsSync(path.join(repo, 'out.csv'))) throw new Error('no CSV file was written');
    await refused(() => call('create_workbook', { path: path.join(outside, 'no.xlsx') }), path.join(outside, 'no.xlsx'));
  },
  word: async (call) => {
    const file = path.join(repo, 'round.docx');
    await call('create_document', { path: file });
    await call('add_paragraph', { path: file, text: 'Absatz 283' });
    if (!/paragraph/.test(await call('read_document', { path: file }))) throw new Error('the document was not read back');
    await refused(() => call('create_document', { path: path.join(outside, 'no.docx') }), path.join(outside, 'no.docx'));
  },
  git: async (call) => { await call('git_status', { path: repo }); },
};
async function refused(what, file) {
  let went = true;
  try { await what(); } catch { went = false; }
  if (went || fs.existsSync(file)) throw new Error('a file outside the chosen folder was not refused');
}

// calls a tool with the names its own schema uses
function caller(entry, conn, tools) {
  return async (name, given) => {
    const tool = tools.find((t) => (name instanceof RegExp ? name.test(t.name) : t.name === name));
    if (!tool) throw new Error(`no tool ${name}; there are: ${tools.map((t) => t.name).join(' ')}`);
    const props = (tool.inputSchema || {}).properties || {};
    const args = {};
    for (const k of Object.keys(props)) {
      const key = given[k] === undefined && k === 'repo_path' ? 'path' : k;
      if (given[key] !== undefined) args[k] = given[key];
    }
    const sent = core.confirmArg(tool.inputSchema, args, { tier: core.tierOf(entry, tool.name), rules: entry.tiers });
    const result = await conn.request('tools/call', { name: tool.name, arguments: sent }, 60);
    const text = client.resultText(result);
    if (result.isError || /"(error|ok)": ?("|false)/.test(text)) throw new Error(`${tool.name} ${JSON.stringify(args)}: ${text.slice(0, 500)}; schema ${JSON.stringify(props).slice(0, 700)}`);
    return text;
  };
}

const open = []; // every connection keeps running while the next ones are installed, as in the app

async function one(entry) {
  const t = Date.now();
  const env = entry.package.dataDirEnv ? { [entry.package.dataDirEnv]: path.join(paths.base, 'data', entry.id) } : {};
  for (const s of runtimes.installSteps(entry, paths)) {
    const out = run(s);
    if (s.capture) env[entry.package.pythonEnv] = out.trim().split(/\r?\n/).pop();
  }
  const launch = runtimes.launchCommand(entry, paths);
  let setup = 'none';
  for (const s of runtimes.setupSteps(entry, paths, env)) {
    try {
      run({ ...s, command: launch.command, args: [...launch.args, ...s.setupArgs], env: { ...s.env, ...launch.env } });
      setup = 'ok';
    } catch (e) {
      setup = `FAILED ${e.message}`;
    }
  }
  const values = Object.fromEntries((entry.fields || []).map((f) => [f.id, f.kind === 'folder' ? repo : f.kind === 'checkbox' ? true : f.default]));
  const form = core.applyForm(entry, values, { chosen: () => true });
  if (!form.ok) throw new Error(`form: ${JSON.stringify(form.errors)}`);
  const args = form.args;
  Object.assign(env, form.env);
  const conn = new client.StdioConnection({ command: launch.command, args: [...launch.args, ...args], env: { ...process.env, ...env, ...launch.env } });
  try {
    const r = await client.connect(conn);
    const round = ROUNDS[entry.id];
    if (round) await round(caller(entry, conn, r.raw));
    const signed = execFileSync('powershell.exe', ['-NoProfile', '-Command', `(Get-AuthenticodeSignature '${launch.command}').Status`], { encoding: 'utf8' }).trim();
    const bad = setup.startsWith('FAILED') && !entry.package.setupOptional;
    open.push({ id: entry.id, conn, tools: r.tools.length });
    return { id: entry.id, ok: signed === 'Valid' && !bad, program: path.basename(launch.command), signed, tools: r.tools.length, round: round ? 'ok' : 'none', setup, seconds: Math.round((Date.now() - t) / 1000) };
  } catch (e) {
    conn.close();
    throw new Error(`${e.message} (setup: ${setup})`, { cause: e });
  }
}

(async () => {
  const wanted = process.argv.slice(2);
  let failed = 0;
  for (const entry of catalog.entries.filter((e) => e.package && e.package.python && (!wanted.length || wanted.includes(e.id)))) {
    let r;
    try { r = await one(entry); } catch (e) { r = { id: entry.id, ok: false, error: String(e.message).slice(0, 1600) }; }
    if (!r.ok) failed += 1;
    console.log(`${r.ok ? 'PASS' : 'FAIL'} ${JSON.stringify(r)}`);
  }
  for (const o of open) {
    let after = 0;
    try { after = (await o.conn.request('tools/list', {}, 30)).tools.length; } catch (e) { console.log(String(e.message).slice(0, 300)); }
    const whole = fs.existsSync(path.join(runtimes.ownTools(paths, o.id).uvTools)) ? fs.readdirSync(runtimes.ownTools(paths, o.id).uvTools).some((d) => fs.existsSync(path.join(runtimes.ownTools(paths, o.id).uvTools, d, 'Lib', 'site-packages'))) : true;
    if (!after || !whole) failed += 1;
    console.log(`${after && whole ? 'PASS' : 'FAIL'} ${o.id} still answers after the other installations (${after} tools, files ${whole ? 'complete' : 'MISSING'})`);
    o.conn.close();
  }
  const made = path.join(resourcesPath, 'runtime', 'python3.12', 'Lib', '__pycache__');
  if (fs.existsSync(made)) { failed += 1; console.log('FAIL: compiled files were written into the program folder'); }
  process.exit(failed ? 1 : 0);
})();
