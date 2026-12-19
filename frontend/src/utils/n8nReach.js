// A step in the chat could not reach n8n (owner's demo, 17 Dec 2026: n8n was down, then its MCP access was off, and
// the card showed only a red error). The card opens the page of n8n the user needs, once, in the newest answer only
// (desktop/n8n.js openPage: n8n itself, its MCP settings, or StarkLLM's sign-in at n8n), says in one sentence what to do
// there, and checks again when the user comes back to StarkLLM. The user types any password in n8n's page himself.

// the answers of the desktop app that mean "n8n is not reachable now" (n8n.js errorCode; 'not-running': no connection)
export const N8N_REACH_CODES = new Set(['not-running', 'unreachable', 'no-mcp', 'signin-needed', 'unauthorized', 'token-cleared', 'unexpected']);

export const n8nPages = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.n8n) || null;

// the code of a failed check or call: why (r.error) or n8n's code (r.code)
export function reachCode(r) {
  if (!r) return '';
  if (r.error === 'not-running') return 'not-running';
  if (r.error === 'failed' && N8N_REACH_CODES.has(r.code)) return r.code;
  return '';
}

// the page the desktop app will open for a code (the sentence shows at once; openPage's answer then confirms it)
export function guessPage(code) {
  if (code === 'signin-needed') return { page: 'signin' };
  if (code === 'no-mcp') return { page: 'mcp', why: 'no-mcp' };
  if (code === 'unexpected') return { page: '', why: code };
  if (code === 'unauthorized' || code === 'token-cleared') return { page: 'mcp', why: code };
  return { page: 'n8n' };
}

// the one sentence for the page that opened (opened: openPage's answer)
export function reachText(t, opened) {
  const o = opened || {};
  if (o.page === 'signin') return t('The sign-in to n8n has ended. StarkLLM opened the sign-in of n8n in your browser: sign in there and allow access. StarkLLM checks again when you come back.');
  if (o.page === 'mcp' && o.why === 'no-mcp') return t('The MCP access of n8n is off. StarkLLM opened its MCP settings in your browser: sign in if n8n asks, then switch the MCP access on. StarkLLM checks again when you come back.');
  if (o.why === 'unexpected') return t('StarkLLM could not finish the request to n8n. n8n may be running: this is not a missing answer. Please try again; the log of StarkLLM has the kind of error.');
  if (o.why === 'bad-token') return t('This cannot be an access token of n8n: it has spaces, line breaks or other characters that do not belong in it. Copy it again from n8n.');
  if (o.page === 'mcp') return t('n8n refused the access token. StarkLLM opened the MCP settings of n8n in your browser: create a new token there and paste it in Settings › Local Tools › Your own n8n.');
  if (o.page === 'n8n') return t('n8n does not answer. StarkLLM opened n8n in your browser: if the page does not load, start n8n first; sign in there if n8n asks. StarkLLM checks again when you come back.');
  return '';
}
