// The lock of the document bank (backend/app/services/docbank_store.py): "confirm with this PC each time the bank is
// opened". The confirmation is Windows' own (Windows Hello: fingerprint, face or the Windows PIN) or Touch ID on a
// Mac; StarkLLM never sees a fingerprint or a PIN, only Windows' answer. When it is not clear whether the PC can confirm,
// no ticket is made.
//
// After a yes the desktop app makes a ticket for the engine: a time, a random value and the method, signed with a key
// derived from the secret only the app and the engine know. The engine opens the bank for a fresh ticket once. A PC
// without such a confirmation gets a ticket that says so ("none"); the engine opens a bank with the lock "confirm with
// this PC" only for a "device" ticket, so there the user chooses the protection of the app as the lock instead.
const crypto = require('crypto');
const { execFile } = require('child_process');
const { system32 } = require('./programs');

const TICKET_CONTEXT = 'starkllm-docbank-open';
const METHODS = ['device', 'none'];

// Fixed text, no double quotes and no value from outside in it: the sentence Windows shows goes in through an
// environment variable (as in ollama-install.js), so nothing can change the script.
const WINRT = "$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
  + '$null = [Windows.Security.Credentials.UI.UserConsentVerifier, Windows.Security.Credentials.UI, ContentType = WindowsRuntime]; '
  + "$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1; "
  + 'function Await($op, $type) { $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $task.Wait(110000); $task.Result }; ';
const AVAILABLE_SCRIPT = WINRT
  + '[string](Await ([Windows.Security.Credentials.UI.UserConsentVerifier]::CheckAvailabilityAsync()) ([Windows.Security.Credentials.UI.UserConsentVerifierAvailability]))';
const VERIFY_SCRIPT = WINRT
  + '[string](Await ([Windows.Security.Credentials.UI.UserConsentVerifier]::RequestVerificationAsync($env:STARKLLM_CONFIRM_TEXT)) ([Windows.Security.Credentials.UI.UserConsentVerificationResult]))';

function ticketKey(secret) {
  return crypto.createHmac('sha256', secret).update(TICKET_CONTEXT).digest('hex');
}

// <unix seconds>.<random>.<method>.<signature>; the engine checks the same (docbank_store.ticket_method)
function makeTicket(secret, method, now = Date.now(), nonce = crypto.randomBytes(12).toString('hex')) {
  if (!METHODS.includes(method)) throw new Error('unknown method');
  const body = `${Math.floor(now / 1000)}.${nonce}.${method}`;
  return `${body}.${crypto.createHmac('sha256', ticketKey(secret)).update(body).digest('hex')}`;
}

function powershell(script, extraEnv = {}, run = execFile, timeout = 120000) {
  if (script.includes('"')) return Promise.reject(new Error('PowerShell scripts here must not contain double quotes'));
  return new Promise((resolve, reject) => {
    const env = { ...process.env, ...extraEnv };
    // Without PSModulePath: one inherited from PowerShell 7 stops Windows PowerShell from loading its own modules.
    for (const k of Object.keys(env)) if (k.toLowerCase() === 'psmodulepath') delete env[k];
    run(system32('powershell'), ['-NoProfile', '-NonInteractive', '-Command', script], { windowsHide: true, timeout, env }, (err, stdout) => {
      if (err) reject(new Error(err.message));
      else resolve(String(stdout).trim());
    });
  });
}

// platform: process.platform; runPs(script, env) -> Promise<string>; touchId: Electron's systemPreferences (Mac);
// secret: () => the engine's secret
function createDocbankLock({ platform = process.platform, runPs = powershell, touchId = null, secret }) {
  let known = null;      // whether this PC can confirm: asked once per start (a fingerprint reader does not come and go)

  // true or false; null when the check itself gave no answer (not remembered: asked again the next time)
  async function probe() {
    if (known !== null) return known;
    try {
      if (platform === 'win32') known = (await runPs(AVAILABLE_SCRIPT, {}, undefined, 20000)) === 'Available';
      else if (platform === 'darwin') known = Boolean(touchId && touchId.canPromptTouchID && touchId.canPromptTouchID());
      else known = false;
    } catch (e) {
      return null;
    }
    return known;
  }

  async function available() {
    return (await probe()) === true;
  }

  // text: the sentence Windows shows in its own dialog ("StarkLLM: open the document bank"), in the UI language
  async function confirm(text) {
    const message = String(text || 'StarkLLM').replace(/[\r\n]+/g, ' ').slice(0, 200);
    const can = await probe();
    if (can === null) return { ok: false, reason: 'failed' };        // no answer is no yes: the bank stays closed
    if (!can) return { ok: true, method: 'none', ticket: makeTicket(secret(), 'none') };
    try {
      if (platform === 'win32') {
        const answer = await runPs(VERIFY_SCRIPT, { STARKLLM_CONFIRM_TEXT: message });
        if (answer !== 'Verified') return { ok: false, reason: answer === 'Canceled' ? 'cancelled' : 'refused', detail: answer };
      } else {
        await touchId.promptTouchID(message);     // rejects when the user cancels or the finger is not known
      }
    } catch (e) {
      return { ok: false, reason: platform === 'darwin' ? 'cancelled' : 'failed' };
    }
    return { ok: true, method: 'device', ticket: makeTicket(secret(), 'device') };
  }

  return { available, confirm, info: async () => ({ available: await available(), platform }) };
}

module.exports = { createDocbankLock, makeTicket, ticketKey, powershell, AVAILABLE_SCRIPT, VERIFY_SCRIPT, TICKET_CONTEXT };
