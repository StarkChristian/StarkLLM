// Errors of the n8n connection, named honestly (19 Dec 2026: a request that never left the PC was shown as "n8n does
// not answer", while n8n answered at the same address). And what may be an access token at all. Pure.

// no answer from the address: refused, reset, no route, no such name, timeout (Node's and undici's own codes)
const NET = ['ECONNREFUSED', 'ECONNRESET', 'ECONNABORTED', 'ETIMEDOUT', 'ENOTFOUND', 'EAI_AGAIN', 'EAI_FAIL', 'EHOSTUNREACH', 'EHOSTDOWN', 'ENETUNREACH', 'ENETDOWN', 'ENETRESET', 'EADDRNOTAVAIL', 'EPIPE',
  'UND_ERR_CONNECT_TIMEOUT', 'UND_ERR_HEADERS_TIMEOUT', 'UND_ERR_BODY_TIMEOUT', 'UND_ERR_SOCKET'];
const NET_SET = new Set(NET);
const NET_RE = new RegExp(`\\b(?:${NET.join('|')})\\b`);

function isConnectionError(e, depth = 0) {
  if (!e || depth > 4) return false;
  if (NET_SET.has(e.code) || e.name === 'AbortError' || e.name === 'TimeoutError') return true;
  // "localhost" is tried as ::1 and as 127.0.0.1: one error for both
  if (Array.isArray(e.errors) && e.errors.some((x) => isConnectionError(x, depth + 1))) return true;
  return NET_RE.test(String(e.message || '')) || isConnectionError(e.cause, depth + 1);
}

// for the log: the class of the error and its code, never its message (the message of a refused header holds the token)
function errorName(e) {
  const word = (s) => String(s || '').replace(/[^A-Za-z0-9_]/g, '').slice(0, 40);
  const cause = e && e.cause;
  const why = word((e && typeof e.code === 'string' && e.code) || (cause && (cause.code || cause.name)));
  return `${word(e && (e.constructor && e.constructor.name !== 'Object' ? e.constructor.name : e.name)) || 'Error'}${why ? ` ${why}` : ''}`;
}

// an access token as HTTP sends it (RFC 6750): no spaces, line breaks, quotes, dots of a shortened display ("\u2026")
const TOKEN_RE = /^[A-Za-z0-9._~+/-]+=*$/;
const isToken = (s) => typeof s === 'string' && s.length <= 4000 && TOKEN_RE.test(s);

module.exports = { isConnectionError, errorName, isToken };
