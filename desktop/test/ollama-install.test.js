// "Install Ollama for me": the installer only runs when Windows confirms a valid signature by Ollama.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { installOllama, trusted, powershell, signature, SIGNATURE_SCRIPT } = require('../ollama-install');
const { buildErrorPage } = require('../diagnostics');

function deps(sig) {
  const calls = [];
  return {
    calls,
    deps: {
      tmpdir: () => fs.mkdtempSync(path.join(os.tmpdir(), 'ollama-')),
      download: async (url, target, onProgress) => { calls.push('download ' + url); fs.writeFileSync(target, 'x'); onProgress(1, 2); onProgress(2, 2); return { bytes: 2, total: 2 }; },
      signature: async () => sig,
      runInstaller: async (file) => { calls.push('install ' + path.basename(file)); },
    },
  };
}

test('only a valid signature by Ollama counts', () => {
  assert.ok(trusted({ status: 'Valid', subject: 'CN=Ollama Inc., O=Ollama Inc., L=Palo Alto, S=California, C=US' }));
  assert.ok(!trusted({ status: 'NotSigned', subject: '' }));
  assert.ok(!trusted({ status: 'Valid', subject: 'CN=Someone Else, O=Someone Else' }));
  // the subject of today's Ollama releases, and names that only contain the company's
  assert.ok(trusted({ status: 'Valid', subject: 'CN=Ollama Inc., O=Ollama Inc., L=Toronto, S=Ontario, C=CA, SERIALNUMBER=2713355, OID.2.5.4.15=Private Organization, OID.1.3.6.1.4.1.311.60.2.1.2=Ontario' }));
  for (const subject of ['CN=Ollama, O=Ollama', 'CN=Ollama Fan Club, O=Ollama Fan Club', 'CN=Someone, O=Ollama Inc.', 'CN=Ollama Inc., O=Someone', 'CN=Someone, O="x, CN=Ollama Inc., O=Ollama Inc."', 'O="Ollama Inc., evil", CN="Ollama Inc., evil"', 'CN=ollama inc., O=ollama inc.']) {
    assert.ok(!trusted({ status: 'Valid', subject }), subject);
  }
  assert.ok(!trusted({ status: 'HashMismatch', subject: 'CN=Ollama Inc.' }));
});

test('a signed installer is downloaded from ollama.com and run, with progress', async () => {
  const { calls, deps: d } = deps({ status: 'Valid', subject: 'CN=Ollama Inc., O=Ollama Inc.' });
  const shown = [];
  await installOllama({ onStatus: (t, f) => shown.push([t, f]), deps: d });
  assert.match(calls[0], /^download https:\/\/ollama\.com\/download\/OllamaSetup\.exe$/);
  assert.match(calls[1], /^install OllamaSetup-\d+\.exe$/);
  assert.ok(shown.some(([t, f]) => /Downloading Ollama: 100 %/.test(t) && f === 1));
});

test('an unsigned or foreign installer is not run', async () => {
  const { calls, deps: d } = deps({ status: 'NotSigned', subject: '' });
  await assert.rejects(installOllama({ deps: d }), /not validly signed by Ollama/);
  assert.strictEqual(calls.filter((c) => c.startsWith('install')).length, 0);
});

test('the start page offers "Install Ollama for me" only when Ollama is not installed', () => {
  const base = { docker: 'running', ollama: false, missingModels: [], backend: true, engine: { ok: true, logFile: 'engine.log' } };
  assert.match(buildErrorPage({ ...base, ollamaInstalled: false }), /href="starkllm-install-ollama:">Install Ollama for me</);
  assert.doesNotMatch(buildErrorPage({ ...base, ollamaInstalled: true }), /starkllm-install-ollama/);
});

test('the signature check runs plain PowerShell, never an encoded command', async () => {
  let seen;
  const run = (file, args, opts, cb) => { seen = { file, args, opts }; cb(null, 'Valid|CN=Ollama Inc., O=Ollama Inc.\r\n', ''); };
  const sig = await signature('C:\\Users\\a b\\AppData\\Local\\Temp\\O\'Setup.exe', (script, env) => powershell(script, env, run));
  assert.deepStrictEqual(sig, { status: 'Valid', subject: 'CN=Ollama Inc., O=Ollama Inc.' });
  assert.match(seen.file, /^[A-Z]:\\.+\\System32\\WindowsPowerShell\\v1\.0\\powershell\.exe$/i);
  assert.deepStrictEqual(seen.args, ['-NoProfile', '-NonInteractive', '-Command', SIGNATURE_SCRIPT]);
  assert.ok(!seen.args.some((a) => /encoded/i.test(a)));
  // the path (with a space and a quote) reaches PowerShell only through the environment
  assert.strictEqual(seen.opts.env.STARKLLM_SIGNED_FILE, "C:\\Users\\a b\\AppData\\Local\\Temp\\O'Setup.exe");
  assert.ok(!SIGNATURE_SCRIPT.includes('"'));
  await assert.rejects(powershell('Write-Output "x"', {}, run), /double quotes/);
});
