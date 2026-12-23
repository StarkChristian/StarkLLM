// Passkeys and security keys in the task's pages (MSI 17 Dec, zh W13): every answer of a page says, in the header
// Permissions-Policy, that Web Authentication is not allowed in it, in all its frames. The browser then refuses the
// calls itself, before any system dialog ("Hauptschluessel fuer ..."). The first wall is webtask-page-preload.js.
const POLICY = 'publickey-credentials-get=(), publickey-credentials-create=()';

// the response headers of an answer, with the policy added to one the page sent (or as the only one)
function withoutPasskeys(headers) {
  const out = { ...headers };
  const key = Object.keys(out).find((k) => k.toLowerCase() === 'permissions-policy');
  const had = key ? [].concat(out[key]).map(String).filter((v) => v.trim()) : [];
  if (key) delete out[key];
  // a page's own entry for the same feature is dropped: the first one of a feature counts
  const own = had.join(', ').split(',').map((v) => v.trim()).filter((v) => v && !/^publickey-credentials-(get|create)\s*=/i.test(v));
  out['Permissions-Policy'] = [[POLICY, ...own].join(', ')];
  return out;
}

module.exports = { POLICY, withoutPasskeys };
