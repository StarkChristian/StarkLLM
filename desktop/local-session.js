// Single user on this PC: the backend signs in a "local" user for a request only this app can make (engine-trust.js,
// backend/app/api/auth.py, desktop-session). Refused (409) once other accounts exist.
// ask(body): makes that request. token: the session a page gets. withPassword: the session of "local" that was signed in
// with its password in this window, for backups and the phones of that account while it is signed in. It is never given to
// a page (desktop:local-token): after signing out, the password is asked for.
function createLocalSession({ ask, log = () => {} }) {
  let renewing = null;
  const local = {
    token: null,
    withPassword: null,
    current: () => local.withPassword || local.token,

    // again: the app runs already and the engine refused the session of "local" (a restored backup has another account
    // "local"). The engine gives a new one only when that account has no password; else the login asks for it.
    // Returns '' or what is wrong. The session there is stays, whatever goes wrong: it may still work, and if not, the
    // page says what to do. Only the question without "again" ends it, when the engine says that the login is used (409).
    async obtain({ again = false } = {}) {
      try {
        const res = await ask(again ? { again: true } : undefined);
        if (!res.ok) {
          if (res.status === 409 && !again) local.token = null;
          log(`local session not used (${res.status}): ${res.status === 409 ? 'accounts exist, the login is shown' : 'the engine gave none'}`);
          return res.status === 409 ? 'refused' : 'failed';
        }
        const token = (await res.json()).access_token;
        if (!token) return 'failed';
        local.token = token;
        if (again) local.withPassword = null;   // the account has no password now
        log('signed in as the local user');
        return '';
      } catch (e) {
        log(`local session failed: ${e.message}`);
        return 'failed';
      }
    },

    // The window's session was refused. Only a window of "local" gets a new one: a window of another account does not
    // change to it. The name is read without a check: the page may ask for the session of "local" anyway.
    async renew(refused) {
      let who = null;
      try { who = JSON.parse(Buffer.from(String(refused).split('.')[1], 'base64url').toString('utf8')); } catch { /* not a session */ }
      if (!who || who.sub !== 'local' || who.kind) return { error: 'not-local' };
      renewing = renewing || local.obtain({ again: true }).finally(() => { renewing = null; });
      const problem = await renewing;
      return problem ? { error: problem } : { token: local.token };
    },
  };
  return local;
}

module.exports = { createLocalSession };
