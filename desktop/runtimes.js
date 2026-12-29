// The runtimes StarkLLM brings for connections, so the user installs nothing (docs/connections.md):
//  * uv (Astral) installs Python servers into StarkLLM's own folder; on Windows with the Python of the Python Software
//    Foundation that StarkLLM brings (signed: Smart App Control lets it run), elsewhere with one that uv manages there;
//  * Node.js (with npm) installs and runs Node servers.
// Both are put into the installer by build/fetch-runtimes.js (pinned versions, SHA-256 checked) under resources/runtime.
// This module only builds the commands; connections.js runs them through the network layer. No Electron here.
const fs = require('fs');
const path = require('path');

// where the package downloads go: shown in docs/privacy-network.md, announced to netguard before each step
const HOSTS = {
  npm: 'https://registry.npmjs.org/',
  pypi: 'https://pypi.org/simple/',
  python: 'https://github.com/astral-sh/python-build-standalone/releases',
  // the models a connection fetches in its setup (Docling: reading the layout and the tables of a page)
  huggingface: 'https://huggingface.co/',
};

function runtimePaths({ resourcesPath, userData, platform = process.platform }) {
  const exe = platform === 'win32' ? '.exe' : '';
  const rt = path.join(resourcesPath || '', 'runtime');
  const base = path.join(userData, 'connections');
  return {
    platform,
    exe,
    uv: path.join(rt, 'uv', `uv${exe}`),
    node: platform === 'win32' ? path.join(rt, 'node', 'node.exe') : path.join(rt, 'node', 'bin', 'node'),
    npmCli: platform === 'win32' ? path.join(rt, 'node', 'node_modules', 'npm', 'bin', 'npm-cli.js') : path.join(rt, 'node', 'lib', 'node_modules', 'npm', 'bin', 'npm-cli.js'),
    base,
    // { '3.12': <python.exe>, '3.14': ... } on Windows
    python: platform === 'win32' ? Object.fromEntries(['3.12', '3.14'].map((v) => [v, path.join(rt, `python${v}`, 'python.exe')])) : {},
    pycache: path.join(base, 'pycache'),
    uvTools: path.join(base, 'uv', 'tools'),
    uvBin: path.join(base, 'uv', 'bin'),
    uvPython: path.join(base, 'uv', 'python'),
    uvCache: path.join(base, 'uv', 'cache'),
    npmRoot: path.join(base, 'npm'),
    npmCache: path.join(base, 'npm-cache'),
    mcpb: path.join(base, 'mcpb'),
  };
}

// Every Python connection has an environment of its own (uv/t/<entry>): Excel and Word are one package, and installing the
// second one in a shared folder deleted the files under the running first one. One that an earlier version installed
// (uv/tools/<package>) stays in use until it is installed again.
const toolName = (pkg) => pkg.name.replace(/\[.*\]$/, '');
const ownTools = (p, entryId) => ({ ...p, uvTools: path.join(p.base, 'uv', 't', entryId), uvBin: path.join(p.base, 'uv', 'b', entryId) });
function toolsOf(entry, p) {
  const own = ownTools(p, entry.id);
  const name = toolName(entry.package);
  return !fs.existsSync(path.join(own.uvTools, name)) && fs.existsSync(path.join(p.uvTools, name)) ? p : own;
}

// uv works only inside StarkLLM's folder: its own tools, Python and cache; the user's uv settings are not read
function uvEnv(p) {
  return {
    ...pyEnv(p),
    UV_TOOL_DIR: p.uvTools,
    UV_TOOL_BIN_DIR: p.uvBin,
    UV_PYTHON_INSTALL_DIR: p.uvPython,
    UV_CACHE_DIR: p.uvCache,
    ...pythonChoice(p),
    UV_NO_CONFIG: '1',
    UV_NO_PROGRESS: '1',
  };
}

// UTF-8 for every Python server and its setup (Blender's add-on setup ended with UnicodeEncodeError: it prints an arrow,
// and a pipe on Windows has the old code page); the compiled files never go into the program folder
const pyEnv = (p) => ({ PYTHONUTF8: '1', PYTHONPYCACHEPREFIX: p.pycache });

// with StarkLLM's own Python uv downloads none; the user's own Pythons are not used either way (the path is given)
const pythonChoice = (p) => (Object.keys(p.python).length ? { UV_PYTHON_PREFERENCE: 'only-system', UV_PYTHON_DOWNLOADS: 'never' } : { UV_PYTHON_PREFERENCE: 'only-managed' });
const pythonFor = (p, version) => p.python[version] || version;
// the step that fetches a Python: none when StarkLLM brings it
const pythonSteps = (p, version, forWhat) => (p.python[version] ? [] : [{ command: p.uv, args: ['python', 'install', version], env: uvEnv(p), host: HOSTS.python, purpose: `Python ${version} for ${forWhat}` }]);

function npmEnv(p) {
  return {
    npm_config_cache: p.npmCache,
    npm_config_update_notifier: 'false',
    npm_config_fund: 'false',
    npm_config_audit: 'false',
    npm_config_registry: HOSTS.npm,
    npm_config_userconfig: path.join(p.base, 'npmrc-none'),
  };
}

const npmDir = (p, entryId) => path.join(p.npmRoot, entryId);

// The steps that install a catalog entry: [{ command, args, env, host, purpose, capture? }]
// host: the address the step downloads from (announced to netguard; refused while fully offline).
function installSteps(entry, p) {
  const pkg = entry.package || {};
  const steps = [];
  if (pkg.runtime === 'uv') {
    const spec = `${pkg.name}==${pkg.version}`;
    steps.push(...pythonSteps(p, pkg.python, entry.id));
    steps.push({ command: p.uv, args: ['tool', 'install', '--force', '--python', pythonFor(p, pkg.python), spec], env: uvEnv(ownTools(p, entry.id)), host: HOSTS.pypi, purpose: spec });
  } else if (pkg.runtime === 'npm') {
    const spec = `${pkg.name}@${pkg.version}`;
    if (pkg.python) {
      steps.push(...pythonSteps(p, pkg.python, entry.id));
      steps.push({ command: p.uv, args: ['python', 'find', pythonFor(p, pkg.python)], env: uvEnv(p), capture: 'python' });
    }
    // --ignore-scripts: no install script of the package (or of its dependencies) runs
    steps.push({ command: p.node, args: [p.npmCli, 'install', '--prefix', npmDir(p, entry.id), '--no-audit', '--no-fund', '--ignore-scripts', '--omit=dev', '--no-save', spec], env: npmEnv(p), host: HOSTS.npm, purpose: spec });
  }
  return steps;
}

// the program a stdio entry starts (after installation): { command, args } before the entry's own arguments
function launchCommand(entry, p, { connectorsDir = path.join(__dirname, 'connectors') } = {}) {
  const pkg = entry.package || {};
  if (pkg.runtime === 'uv') return uvLaunch(pkg, toolsOf(entry, p));
  if (pkg.runtime === 'npm') return { command: p.node, args: [npmBinPath(npmDir(p, entry.id), pkg.name, pkg.bin)], ...(pkg.python ? { env: pyEnv(p) } : {}) };
  if (pkg.runtime === 'builtin') {
    // the bundled Node runs the connector, which is unpacked next to app.asar (package.json asarUnpack)
    const script = path.join(connectorsDir, pkg.script).replace(/app\.asar([\\/])/, 'app.asar.unpacked$1');
    return { command: p.node, args: [script] };
  }
  return null;
}

// The program that runs a connection's JavaScript: the bundled Node (build/runtime, in every release build). Only a run
// from source without it (npm start, before build/fetch-runtimes.js) lets the development Electron run as Node; the
// release build cannot do that (package.json "electronFuses"), so there a missing Node is an error (null).
function nodeCommand(p, { packaged, exists = fs.existsSync, electronPath = process.execPath } = {}) {
  if (exists(p.node)) return { command: p.node, env: {} };
  if (packaged) return null;
  return { command: electronPath, env: { ELECTRON_RUN_AS_NODE: '1' } };
}

// Windows: the launcher uv writes (wordmcp.exe) is a new, unsigned program on every PC, and Smart App Control blocks it. The
// signed python.exe of the tool's environment calls the same entry point instead (its entry_points.txt). -P: no module is
// taken from the folder it starts in.
function uvLaunch(pkg, p) {
  const launcher = { command: path.join(p.uvBin, `${pkg.bin}${p.exe}`), args: [], env: pyEnv(p) };
  if (p.platform !== 'win32') return launcher;
  const env = path.join(p.uvTools, toolName(pkg));
  const python = path.join(env, 'Scripts', 'python.exe');
  const point = fs.existsSync(python) ? entryPoint(path.join(env, 'Lib', 'site-packages'), pkg.bin) : null;
  if (!point) return launcher;
  const code = `import sys; sys.argv[0] = '${pkg.bin}'; from ${point.module} import ${point.attr.split('.')[0]}; sys.exit(${point.attr}())`;
  return { command: python, args: ['-P', '-c', code], env: pyEnv(p) };
}

// "name = module:function" of [console_scripts] in one of the installed packages: { module, attr } or null
function entryPoint(sitePackages, bin) {
  let dirs = [];
  try { dirs = fs.readdirSync(sitePackages).filter((d) => d.endsWith('.dist-info')); } catch { return null; }
  for (const d of dirs) {
    let text = '';
    try { text = fs.readFileSync(path.join(sitePackages, d, 'entry_points.txt'), 'utf8'); } catch { continue; }
    const scripts = (text.split(/^\s*\[console_scripts\]\s*$/m)[1] || '').split(/^\s*\[/m)[0];
    for (const line of scripts.split(/\r?\n/)) {
      const m = line.match(/^\s*([\w.-]+)\s*=\s*([A-Za-z_][\w.]*)\s*:\s*([A-Za-z_][\w.]*)\s*(\[.*\])?\s*$/);
      if (m && m[1] === bin) return { module: m[2], attr: m[3] };
    }
  }
  return null;
}

// <prefix>/node_modules/<name>/<the file of its "bin" entry>; the path must stay inside the package
function npmBinPath(prefix, name, bin) {
  const dir = path.join(prefix, 'node_modules', ...name.split('/'));
  let rel = '';
  try {
    const pj = JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8'));
    rel = typeof pj.bin === 'string' ? pj.bin : (pj.bin && (pj.bin[bin] || Object.values(pj.bin)[0])) || '';
  } catch {
    return path.join(dir, 'package.json.missing');
  }
  const full = path.resolve(dir, rel);
  if (!full.startsWith(path.resolve(dir) + path.sep)) throw new Error('the package points outside its folder');
  return full;
}

// the python of a uv entry's own environment (a setup that is Python code of the installed packages, setupPython)
function envPython(entry, p) {
  const dir = path.join(toolsOf(entry, p).uvTools, toolName(entry.package));
  return p.platform === 'win32' ? path.join(dir, 'Scripts', 'python.exe') : path.join(dir, 'bin', 'python');
}

// the variables that name the data folder of an entry (data/<id>, removed with its last connection): one name or a list
const dataDirNames = (pkg) => [].concat((pkg && pkg.dataDirEnv) || []);
const dataDirEnv = (entry, p) => Object.fromEntries(dataDirNames(entry.package).map((n) => [n, path.join(p.base, 'data', entry.id)]));

// after installation: the setup commands of the entry (the Blender add-on, the GIMP plug-in, Docling's models ...)
// python: run by the python of the entry's environment (setupPython), not by the entry's program; setupEnv: variables for
// the setup only (Docling may download there, and nowhere when it runs)
function setupSteps(entry, p, extraEnv = {}) {
  const launch = launchCommand(entry, p);
  if (!launch) return [];
  const pkg = entry.package || {};
  // a setup that downloads itself (DaVinci Resolve's helper builds its Python environment from PyPI; Docling's models)
  const host = HOSTS[pkg.setupDownloads] || '';
  const env = { ...launch.env, ...extraEnv, ...pkg.setupEnv };
  if (pkg.setupPython && pkg.runtime === 'uv') {
    return (pkg.setup || []).map((a) => ({ command: envPython(entry, p), args: a, setupArgs: a, env, host, python: true, purpose: `setup of ${entry.id}` }));
  }
  return (pkg.setup || []).map((a) => ({ command: launch.command, args: [...launch.args, ...a], setupArgs: a, env, host, purpose: `setup of ${entry.id}` }));
}

// the folders of an entry that go with its last connection. others: the entries that are still connected; the shared folder
// of an earlier version stays while one of them runs from it
function installedFolders(entry, p, others = []) {
  const pkg = entry.package || {};
  const dirs = [path.join(p.base, 'data', entry.id)];
  if (pkg.runtime === 'npm') dirs.push(npmDir(p, entry.id));
  if (pkg.runtime === 'uv') {
    const own = ownTools(p, entry.id);
    dirs.push(own.uvTools, own.uvBin);
    const shared = path.join(p.uvTools, toolName(pkg));
    const used = others.some((e) => e.package && e.package.runtime === 'uv' && toolName(e.package) === toolName(pkg) && toolsOf(e, p) === p);
    if (!used) dirs.push(shared);
  }
  return dirs;
}

module.exports = { pyEnv, pythonChoice, pythonFor, pythonSteps, entryPoint, HOSTS, runtimePaths, uvEnv, npmEnv, installSteps, launchCommand, nodeCommand, npmBinPath, setupSteps, envPython, dataDirNames, dataDirEnv, installedFolders, ownTools, npmDir };
