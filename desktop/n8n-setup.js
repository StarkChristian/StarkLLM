// The first steps with the user's own n8n (docs/connections.md, "First steps"): what is done already, for the checklist
// in Settings › Local Tools › Your own n8n (frontend/src/components/N8nSetupSteps.jsx). It only looks: up to three requests
// without a token to the address the user entered, and it opens pages of that n8n in the user's browser. The account,
// the switch for MCP, the sign-in and the yes for the local address stay the user's own.
//   /rest/settings       n8n's public settings: "showSetupOnFirstLoad" is true while n8n has no account yet
//   /healthz             asked only when the two others do not tell whether it is n8n: { "status": "ok" }
//   HEAD <MCP address>   404 while "Instance level MCP" is off, 401 (a token is missing) when it is on
// (both read in n8n's source, 2.49.9 and 3.5.4: frontend.service.ts, mcp-server-middleware.service.ts)
const { isConnectionError } = require('./n8n-errors');

const TIMEOUT_MS = 8000;

// the pages a step may open, below the address of n8n; nothing else can be opened from here
const PAGES = { account: '/setup', mcp: '/settings/mcp' };
const pageFor = (step, base) => (Object.prototype.hasOwnProperty.call(PAGES, step) ? `${base}${PAGES[step]}` : '');

// the usual ports of n8n on this PC: 5678, and the next two when that one is taken (Docker, a second n8n)
const USUAL = ['http://localhost:5678', 'http://localhost:5679', 'http://localhost:5680'];

// -> { found, running, account, mcp }; account and mcp: true, false, or null when this n8n does not say
// found (real case, 19 Dec 2026: the field had port 5678, the user's n8n was on 5679): 'n8n'; 'none': nothing answers;
// 'starting': it answers that it is not ready; 'other': it answers as something else than n8n; 'unknown': it does not tell
async function look({ base, endpoint, fetchFn, timeoutMs = TIMEOUT_MS }) {
  const ask = async (url, method) => {
    try {
      return await fetchFn(url, { method, headers: { Accept: 'application/json' }, redirect: 'error', signal: AbortSignal.timeout(timeoutMs) });
    } catch (e) { return isConnectionError(e) || /offline/i.test(String(e && e.message)) ? null : { status: 0, ok: false }; } // 0: something is there (a redirect, a broken answer)
  };
  const settings = await ask(`${base}/rest/settings`, 'GET');
  const not = (found) => ({ found, running: false, account: null, mcp: null });
  if (!settings) return not('none');
  if (settings.status >= 500) return not('starting'); // n8n answers 503 while it starts
  let isN8n = false;
  let account = null;
  if (settings.ok) {
    try {
      const j = JSON.parse(await settings.text());
      const d = (j && j.data) || j || {};
      const u = d.userManagement;
      isN8n = Boolean(u && typeof u === 'object') || typeof d.settingsMode === 'string';
      if (u && typeof u.showSetupOnFirstLoad === 'boolean') account = !u.showSetupOnFirstLoad;
    } catch { /* not said */ }
  }
  const head = await ask(endpoint, 'HEAD');
  const mcp = head && head.status === 401 ? true : head && head.status === 404 ? false : null;
  if (isN8n) return { found: 'n8n', running: true, account, mcp };
  // an n8n behind a sign-in of its own (401, 403), or with another name for /rest: not called "something else"
  let maybe = mcp === true || settings.status === 401 || settings.status === 403;
  if (!maybe) {
    const health = await ask(`${base}/healthz`, 'GET');
    try { maybe = Boolean(health && health.ok && JSON.parse(await health.text()).status === 'ok'); } catch { /* not n8n's answer */ }
  }
  return maybe ? { found: 'unknown', running: true, account, mcp } : not('other');
}

// the same address under the other names of this PC (127.0.0.1, localhost, [::1])
function otherNames(base) {
  const u = new URL(base);
  const names = ['127.0.0.1', 'localhost', '[::1]'];
  if (!names.includes(u.hostname)) return [];
  return names.filter((n) => n !== u.hostname).map((n) => { const x = new URL(base); x.hostname = n; return x.href.replace(/\/$/, ''); });
}

module.exports = { USUAL, look, pageFor, otherNames };
