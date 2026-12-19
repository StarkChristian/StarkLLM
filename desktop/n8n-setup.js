// The first steps with the user's own n8n (docs/connections.md, "First steps"): what is done already, for the checklist
// in Settings › Local Tools › Your own n8n (frontend/src/components/N8nSetupSteps.jsx). It only looks: two requests
// without a token to the address the user entered, and it opens pages of that n8n in the user's browser. The account,
// the switch for MCP, the sign-in and the yes for the local address stay the user's own.
//   /rest/settings       n8n's public settings: "showSetupOnFirstLoad" is true while n8n has no account yet
//   HEAD <MCP address>   404 while "Instance level MCP" is off, 401 (a token is missing) when it is on
// (both read in n8n's source, 2.49.9 and 3.5.4: frontend.service.ts, mcp-server-middleware.service.ts)
const { isConnectionError } = require('./n8n-errors');

const TIMEOUT_MS = 8000;

// the pages a step may open, below the address of n8n; nothing else can be opened from here
const PAGES = { account: '/setup', mcp: '/settings/mcp' };
const pageFor = (step, base) => (Object.prototype.hasOwnProperty.call(PAGES, step) ? `${base}${PAGES[step]}` : '');

// -> { running, account, mcp }: true, false, or null when this n8n does not say
async function look({ base, endpoint, fetchFn, timeoutMs = TIMEOUT_MS }) {
  const ask = async (url, method) => {
    try {
      return await fetchFn(url, { method, headers: { Accept: 'application/json' }, redirect: 'error', signal: AbortSignal.timeout(timeoutMs) });
    } catch (e) { return isConnectionError(e) || /offline/i.test(String(e && e.message)) ? null : { status: 0, ok: false }; } // 0: something is there (a redirect, a broken answer)
  };
  const settings = await ask(`${base}/rest/settings`, 'GET');
  // no answer, or n8n is still starting (503)
  if (!settings || settings.status >= 500) return { running: false, account: null, mcp: null };
  let account = null;
  if (settings.ok) {
    try {
      const j = JSON.parse(await settings.text());
      const u = ((j && j.data) || j || {}).userManagement;
      if (u && typeof u.showSetupOnFirstLoad === 'boolean') account = !u.showSetupOnFirstLoad;
    } catch { /* not said */ }
  }
  const head = await ask(endpoint, 'HEAD');
  const mcp = head && head.status === 401 ? true : head && head.status === 404 ? false : null;
  return { running: true, account, mcp };
}

// the same address under the other names of this PC (127.0.0.1, localhost, [::1])
function otherNames(base) {
  const u = new URL(base);
  const names = ['127.0.0.1', 'localhost', '[::1]'];
  if (!names.includes(u.hostname)) return [];
  return names.filter((n) => n !== u.hostname).map((n) => { const x = new URL(base); x.hostname = n; return x.href.replace(/\/$/, ''); });
}

module.exports = { look, pageFor, otherNames };
