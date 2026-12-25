const http = require('http');
const path = require('path');
const { execFile } = require('child_process');
const { onThisPc } = require('./local-address');
const { findProgram } = require('./programs');

const OLLAMA_URL = onThisPc(process.env.STARKLLM_OLLAMA_URL || 'http://127.0.0.1:11434', { ipv6: false }) + '/api/tags';
const HEALTH_URL = `http://127.0.0.1:${process.env.STARKLLM_API_PORT || 8000}/health`;

const LINKS = {
  docker: 'https://www.docker.com/products/docker-desktop/',
  ollama: 'https://ollama.com/download',
  guide: 'https://www.starkllm.com/download'
};

function probe(url) {
  // The engine and Docker's ports are on 127.0.0.1; 'localhost' may resolve to ::1 first on Windows.
  url = onThisPc(url, { ipv6: false });
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: 4000 }, (res) => {
      let body = '';
      res.on('data', (chunk) => {
        if (body.length < 65536) body += chunk;
      });
      res.on('end', () => resolve({ ok: res.statusCode >= 200 && res.statusCode < 400, body }));
    });
    req.on('timeout', () => req.destroy());
    req.on('error', () => resolve({ ok: false, body: '' }));
  });
}

function dockerState() {
  const docker = findProgram('docker');
  if (!docker) return Promise.resolve('missing');
  return new Promise((resolve) => {
    execFile(docker, ['info', '--format', '{{.ServerVersion}}'], { timeout: 10000, windowsHide: true }, (err) => {
      if (!err) return resolve('running');
      resolve(err.code === 'ENOENT' ? 'missing' : 'stopped');
    });
  });
}

async function diagnose(engine = {}) {
  let [docker, ollama, backend] = await Promise.all([dockerState(), probe(OLLAMA_URL), probe(HEALTH_URL)]);
  // The engine start knows better (it also finds docker.exe when it is not on PATH yet).
  if (engine.native) docker = 'not-needed'; // the engine without Docker (native-engine.js)
  else if (engine.stage === 'docker-missing') docker = 'missing';
  else if (engine.stage === 'docker-stopped') docker = 'stopped';
  else if (engine.stage === 'docker-windows-containers') docker = 'windows-containers';
  else if (engine.stage) docker = 'running';
  let models = [];
  try {
    models = (JSON.parse(ollama.body).models || []).map((m) => m.name);
  } catch {
    // Ollama not reachable or not JSON: handled via ollama.ok below
  }
  // The same two models the engine start downloads (DEFAULT_TEXT_MODEL / DEFAULT_EMBEDDING_MODEL).
  const norm = (n) => (n.includes(':') ? n : n + ':latest');
  const installed = models.map(norm);
  const missingModels = ollama.ok
    ? [process.env.DEFAULT_EMBEDDING_MODEL || 'nomic-embed-text', process.env.DEFAULT_TEXT_MODEL || 'qwen2.5:7b'].filter((m) => !installed.includes(norm(m)))
    : [];
  // Ollama's own per-user install location on Windows: if it is not there, the page offers to install it
  const ollamaApp = path.join(process.env.LOCALAPPDATA || path.join(require('os').homedir(), 'AppData', 'Local'), 'Programs', 'Ollama', 'ollama app.exe');
  let ollamaInstalled = process.platform !== 'win32' || require('fs').existsSync(ollamaApp);
  if (process.platform === 'darwin') ollamaInstalled = Boolean(require('./ollama-mac').findOllama());
  // "Install Ollama for me" (ollama-install.js) is for Windows; elsewhere the page links to ollama.com
  return { docker, ollama: ollama.ok, ollamaInstalled, ollamaInstaller: process.platform === 'win32', missingModels, backend: backend.ok, engine };
}

const { t, language, direction } = require('./i18n');

function buildRows(d) {
  const rows = [];

  if (d.docker === 'not-needed') {
    rows.push({ ok: true, title: t('StarkLLM runs without Docker on this PC') });
  } else if (d.docker === 'running') {
    rows.push({ ok: true, title: t('Docker is running') });
  } else if (d.docker === 'windows-containers') {
    rows.push({
      ok: false,
      title: t('Docker Desktop is set to Windows containers'),
      detail: t('StarkLLM needs Linux containers. Right-click the Docker icon in the taskbar, choose "Switch to Linux containers...", wait until Docker Desktop says "Engine running", then press Retry. Or run this in PowerShell:'),
      code: ['& "$Env:ProgramFiles\\Docker\\Docker\\DockerCli.exe" -SwitchLinuxEngine']
    });
  } else if (d.docker === 'missing') {
    rows.push({
      ok: false,
      title: t('Docker Desktop is not installed'),
      detail: t('StarkLLM runs its services in Docker. Install Docker Desktop (with WSL2), start it, then press Retry.'),
      link: { href: LINKS.docker, label: t('Download Docker Desktop') }
    });
  } else {
    rows.push({
      ok: false,
      title: t('Docker Desktop is not running'),
      detail: t('StarkLLM tried to start Docker Desktop but its engine did not come up. Open Docker Desktop, wait until it says "Engine running" (on a new PC it may ask to finish its setup or to enable WSL2 and restart), then press Retry.')
    });
  }

  if (!d.ollama && d.ollamaInstalled === false && d.ollamaInstaller === false) {
    rows.push({
      ok: false,
      title: t('Ollama is not installed'),
      detail: t('Install and start Ollama on this PC. StarkLLM expects it at 127.0.0.1:11434.'),
      link: { href: LINKS.ollama, label: t('Download Ollama') }
    });
  } else if (!d.ollama && d.ollamaInstalled === false) {
    rows.push({
      ok: false,
      title: t('Ollama is not installed'),
      detail: t('StarkLLM runs its AI models with Ollama (free). It can download the official installer from ollama.com (about 2 GB), check its signature and install it for you; no administrator rights are needed.')
        // the one figure before anything is downloaded: Ollama and the models chosen for this PC (first-download.js)
        + (d.engine && d.engine.firstDownload ? ' ' + t('With the AI models for this PC, the first start downloads about {size} in all.', { size: d.engine.firstDownload }) : ''),
      action: { href: 'starkllm-install-ollama:', label: t('Install Ollama for me') },
      link: { href: LINKS.ollama, label: t('or download it yourself') }
    });
  } else if (!d.ollama) {
    rows.push({
      ok: false,
      title: t('Ollama is not running'),
      detail: t('Install and start Ollama on this PC. StarkLLM expects it at 127.0.0.1:11434.'),
      link: { href: LINKS.ollama, label: t('Download Ollama') }
    });
  } else if (d.missingModels.length) {
    rows.push({
      ok: false,
      title: t('An AI model is missing'),
      detail: t('StarkLLM could not download it automatically (see the reason below). Check the internet connection and press Retry, or open a terminal and run:'),
      code: d.missingModels.map((m) => 'ollama pull ' + m)
    });
  } else {
    rows.push({ ok: true, title: t('Ollama is running with models') });
  }

  if (d.engine.ok) {
    rows.push({ ok: true, title: t('StarkLLM engine is running') });
  } else if (d.docker === 'running' || d.docker === 'not-needed') {
    // the engine without Docker names its own log (engine-native.log) in its detail
    rows.push({
      ok: false,
      title: t('The StarkLLM engine could not be started'),
      detail: d.engine.native ? (d.engine.detail || t('The StarkLLM engine did not start. Its log is in {log}.', { log: d.engine.logFile }))
        : (d.engine.detail || t('The engine containers did not start.')) + ' ' + t('The full log is in {file}.', { file: d.engine.logFile }),
      code: d.engine.log && d.engine.log.length ? d.engine.log : null
    });
  }
  // a warning is a text (a model download failed) or { title, detail }
  for (const w of d.engine.warnings || []) rows.push(typeof w === 'string' ? { ok: false, title: t('Download failed'), detail: w } : { ok: false, ...w });

  return rows;
}

function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

// Warnings that are notes, not something missing (e.g. StarkLLM went back to the previous engine).
const isNote = (w) => typeof w !== 'string';
const onlyNotes = (d) => d.engine.ok && d.ollama && (d.engine.warnings || []).length > 0 && d.engine.warnings.every(isNote);

function heading(d) {
  if (!d.engine.ok) return t('StarkLLM could not start');
  if (!d.ollama) return t('StarkLLM is running without its AI runtime');
  const notes = (d.engine.warnings || []).filter(isNote);
  if (onlyNotes(d)) return notes.length === 1 ? notes[0].title : t('StarkLLM is running');
  return t('StarkLLM is running, but an AI model is missing');
}

function buildErrorPage(d) {
  const rows = buildRows(d)
    .map((r) => {
      const code = r.code ? '<pre>' + r.code.map(esc).join('\n') + '</pre>' : '';
      const link = r.link ? '<a class="link" href="' + esc(r.link.href) + '" target="_blank">' + esc(r.link.label) + '</a>' : '';
      const action = r.action ? '<a class="btn inline" href="' + esc(r.action.href) + '">' + esc(r.action.label) + '</a> ' : '';
      return (
        '<li class="' + (r.ok ? 'ok' : 'fail') + '"><span class="mark">' + (r.ok ? '&#10003;' : '&#10007;') + '</span>' +
        '<div><strong>' + esc(r.title) + '</strong>' +
        (r.detail ? '<p>' + esc(r.detail) + '</p>' : '') + code + '<div class="row-actions">' + action + link + '</div></div></li>'
      );
    })
    .join('');

  return `<!DOCTYPE html>
<html lang="${language()}" dir="${direction()}">
<head>
<meta charset="UTF-8">
<title>StarkLLM</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #05070a; color: #f1f5f9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; display: flex; align-items: center; justify-content: center; min-height: 100vh; padding: 1.5rem; }
  .card { width: 560px; max-width: 100%; padding: 2rem; border-radius: 20px; background: rgba(18, 22, 34, 0.7); border: 1px solid rgba(255, 255, 255, 0.08); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6); }
  h1 { font-size: 1.4rem; margin-bottom: 0.3rem; }
  .sub { font-size: 0.85rem; color: #94a3b8; margin-bottom: 1.4rem; }
  ul { list-style: none; display: flex; flex-direction: column; gap: 0.9rem; margin-bottom: 1.6rem; }
  li { display: flex; gap: 0.8rem; font-size: 0.88rem; }
  .mark { flex: none; width: 22px; height: 22px; border-radius: 50%; text-align: center; line-height: 22px; font-size: 0.8rem; }
  li.ok .mark { background: rgba(34, 197, 94, 0.15); color: #4ade80; }
  li.fail .mark { background: rgba(248, 113, 113, 0.15); color: #f87171; }
  li > div { min-width: 0; }
  p { color: #cbd5e1; margin-top: 0.2rem; line-height: 1.45; overflow-wrap: anywhere; }
  pre { margin-top: 0.4rem; padding: 0.5rem 0.7rem; border-radius: 8px; background: #0b0f17; color: #d4bbff; font-size: 0.75rem; user-select: text; white-space: pre-wrap; overflow-wrap: anywhere; max-height: 180px; overflow-y: auto; }
  .link { display: inline-block; margin-top: 0.4rem; color: #b78cff; }
  .actions { display: flex; gap: 0.8rem; align-items: center; }
  .btn { padding: 0.55rem 1.1rem; border-radius: 10px; background: #8c14fc; color: #fff; text-decoration: none; font-size: 0.88rem; font-weight: 600; }
  .actions .link { margin: 0; font-size: 0.85rem; }
  .row-actions { display: flex; flex-wrap: wrap; gap: 0.8rem; align-items: center; margin-top: 0.5rem; }
  .row-actions .link { margin: 0; }
  .btn.inline { display: inline-block; padding: 0.4rem 0.9rem; font-size: 0.82rem; }
</style>
</head>
<body>
<div class="card">
  <h1>${esc(heading(d))}</h1>
  <p class="sub">${esc(onlyNotes(d) ? t('StarkLLM works; please note:') : t('Here is what this PC is missing:'))}</p>
  <ul>${rows}</ul>
  <div class="actions">
    <a class="btn" href="starkllm-retry:">${esc(t('Retry'))}</a>
    ${d.engine.ok ? '<a class="link" href="starkllm-continue:">' + esc(t('Open StarkLLM anyway')) + '</a>' : ''}
    ${d.engine.ok ? '<a class="link" href="starkllm-settings:">' + esc(t('Settings')) + '</a>' : ''}
    <a class="link" href="starkllm-update:">${esc(t('Check for updates'))}</a>
    <a class="link" href="${LINKS.guide}" target="_blank">${esc(t('Setup guide'))}</a>
  </div>
</div>
</body>
</html>`;
}

module.exports = { probe, diagnose, buildErrorPage, HEALTH_URL };
