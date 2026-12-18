// The pages of a web task (webtask.js): passkeys and security keys are never used there (MSI 17 Dec, zh W13: the
// sign-in page of amazon.de opened the Windows dialog "Hauptschluessel fuer amazon.de", which stayed open after the app
// had stopped). A sign-in is the user's step; the AI never takes part in one. Before the page's own scripts run, the
// Web Authentication calls of the page answer "not allowed" at once, so the system dialog never opens; the page gets the
// mark data-starkllm-passkey, which the page reader (webtask-page.js) reports, so the task hands the step to the user.
// The response header Permissions-Policy (webtask-passkey.js) blocks the same calls in every frame, also in a frame
// this file does not reach.
const { contextBridge, webFrame } = require('electron');

function noPasskeys() {
  const C = window.CredentialsContainer;
  if (!C || !navigator.credentials) return;
  const refuse = (options) => {
    if (options && options.publicKey) try { document.documentElement.setAttribute('data-starkllm-passkey', '1'); } catch { /* no page yet */ }
    return Promise.reject(new DOMException('The StarkLLM web task does not sign in: the user does this step himself.', 'NotAllowedError'));
  };
  for (const name of ['get', 'create', 'store']) Object.defineProperty(C.prototype, name, { value: function (options) { return refuse(options); }, writable: false, configurable: false });
  const P = window.PublicKeyCredential;
  if (P) for (const name of ['isUserVerifyingPlatformAuthenticatorAvailable', 'isConditionalMediationAvailable']) Object.defineProperty(P, name, { value: () => Promise.resolve(false), writable: false, configurable: false });
}

if (contextBridge && typeof contextBridge.executeInMainWorld === 'function') contextBridge.executeInMainWorld({ func: noPasskeys });
else if (webFrame) webFrame.executeJavaScript(`(${noPasskeys.toString()})()`).catch(() => {});

if (typeof module !== 'undefined' && module.exports) module.exports = { noPasskeys };
