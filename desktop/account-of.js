// Which account a session of the window belongs to, as the engine says (its own engine only): { id, name } or null.
const { localFetch } = require('./engine-trust');

function createAccountOf({ trust, guard, apiUrl, fetchImpl = localFetch }) {
  return async (token, purpose) => {
    if (!token || !(await trust.current(apiUrl()))) return null;
    try {
      const res = await guard.wrapFetch(fetchImpl, 'local_engine', purpose)(`${apiUrl()}/api/v1/auth/me`, { headers: { authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(8000) });
      if (!res.ok) return null;
      const me = await res.json();
      return typeof me.username === 'string' && me.username ? { id: Number(me.id), name: me.username } : null;
    } catch {
      return null;
    }
  };
}

module.exports = { createAccountOf };
