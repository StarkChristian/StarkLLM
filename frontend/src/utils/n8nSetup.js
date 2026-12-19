// The checklist of the first steps with n8n (Settings › Local Tools › Your own n8n; desktop/n8n-setup.js looks what is
// done). In this order: n8n runs, it has an account, its MCP access is on, StarkLLM is signed in, and n8n's address is
// allowed for StarkLLM's browser (only for watching a workflow being built; only for an n8n on this PC).
const FOCUS = 'starkllm_privacy_focus';
const FILL = 'starkllm_local_tool_fill';

// setup: the app's answer { origin, running, account, mcp, connected, local }; account and mcp may be null (n8n does
// not say) -> [{ id, state }]: 'done', 'now' (the first one that is missing), 'ask' (n8n does not say, the user
// looks) or 'later'
export function setupSteps(setup) {
  const s = setup || {};
  const known = [
    ['running', Boolean(s.running)],
    // MCP cannot be on without an account
    ['account', s.account === true || s.mcp === true ? true : s.account === false ? false : null],
    ['mcp', s.mcp === true ? true : s.mcp === false ? false : null],
    ['signin', Boolean(s.connected)],
    ...(s.local === 'yes' || s.local === 'no' ? [['local', s.local === 'yes']] : []),
  ];
  let open = false;
  return known.map(([id, done]) => {
    if (done) return { id, state: 'done' };
    if (open) return { id, state: 'later' };
    if (done === null) return { id, state: 'ask' };
    open = true;
    return { id, state: 'now' };
  });
}

// n8n names another address for itself than the one entered (Docker with another port: n8n says http://localhost:5678, the
// user opens http://localhost:5679): both, for the text that says what to set in n8n; null when they agree
export const otherAddress = (r) => (r && (r.reason === 'oauth-other-origin' || r.error === 'oauth-other-origin') && r.named && r.address ? { named: r.named, address: r.address } : null);
export const ltr = (address) => `\u2066${address}\u2069`; // an address stays left to right in Persian and Arabic

// the sign-in (or the token field) is shown only when n8n is there; a saved connection keeps its buttons
export const canSignIn = (setup, configured) => Boolean(configured || (setup && !setup.error && setup.running));

// while typing, only an address of this PC with its port is checked, or the JSON copied from n8n
export const checkWhileTyping = (v) => /^\s*https?:\/\/(127\.\d{1,3}\.\d{1,3}\.\d{1,3}|\[::1\]|localhost):\d{2,5}\/?\s*$/i.test(String(v || '')) || /^\s*\{[\s\S]*\}\s*$/.test(String(v || ''));

export const setupReady = (steps) => steps.every((s) => s.state === 'done');

// the sign-in is offered first; the access token only when this n8n, with its MCP access on, has no sign-in for apps
export const firstMode = ({ configured, auth, oauth, mcp }) => (configured ? auth || 'token' : oauth || mcp !== true ? 'oauth' : 'token');

// "Open Privacy & network": the page opens at the local tools with n8n's address in the field. Nothing is added: the
// user clicks "Add" there and answers the app's own question.
export function askForLocalTool(origin, store = sessionStorage) {
  try { store.setItem(FOCUS, 'local-tools'); store.setItem(FILL, String(origin || '')); } catch { /* the page opens at its top */ }
}
// read once; only an address of this PC
export function takeLocalToolFill(store = sessionStorage) {
  try {
    const v = store.getItem(FILL) || '';
    store.removeItem(FILL);
    return /^https?:\/\/(127\.\d{1,3}\.\d{1,3}\.\d{1,3}|\[::1\]|localhost)(:\d{1,5})?$/.test(v) ? v : '';
  } catch { return ''; }
}
