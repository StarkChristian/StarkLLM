// One way to talk to the engine (review of the frontend, 5 Dec 2026, item 2): the token from one place, one path for
// "signed out" (401), errors as ApiError with the engine's own detail. New code uses it; the ~180 older fetch calls
// move to it file by file, one area per PR (chats, documents, settings, ...), each with its tests.
//
//   import { api } from '../api/client';
//   const state = await api.get(`/api/v1/chat/session/${id}/context`);
//   await api.post('/api/v1/...', { model });
//
// A 401 sends the window event "starkllm:unauthorized" (App.jsx logs out) and throws, so the caller stops.

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail || `Server error ${status}`);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail || '';
  }
}

export const UNAUTHORIZED_EVENT = 'starkllm:unauthorized';

const storedToken = () => {
  try { return globalThis.localStorage ? globalThis.localStorage.getItem('token') : null; } catch (e) { return null; }
};

const signalUnauthorized = () => {
  try { if (globalThis.window && typeof globalThis.window.dispatchEvent === 'function') globalThis.window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)); } catch (e) { /* no window (tests) */ }
};

// The engine's error text: FastAPI's {"detail": "..."} or a list of validation errors, else the status.
async function detailOf(res) {
  try {
    const body = await res.json();
    if (typeof body.detail === 'string') return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d) => d && d.msg).filter(Boolean).join('; ');
  } catch (e) { /* not JSON */ }
  return '';
}

// deps: fetch, getToken() and onUnauthorized() can be given for tests or another app shell
export function createApi({ fetchImpl = (...a) => globalThis.fetch(...a), getToken = storedToken, onUnauthorized = signalUnauthorized } = {}) {
  async function request(method, path, { body, token, headers = {}, signal, raw = false } = {}) {
    const auth = token || getToken();
    const init = {
      method,
      headers: { ...(auth ? { Authorization: `Bearer ${auth}` } : {}), ...(body !== undefined && !(body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...headers },
      ...(body !== undefined ? { body: body instanceof FormData ? body : JSON.stringify(body) } : {}),
      ...(signal ? { signal } : {}),
    };
    const res = await fetchImpl(path, init);
    if (res.status === 401) {
      onUnauthorized();
      throw new ApiError(401, 'Signed out');
    }
    if (!res.ok) throw new ApiError(res.status, await detailOf(res));
    // raw: the response itself (a stream, a file)
    if (raw) return res;
    if (res.status === 204) return null;
    const type = (res.headers && typeof res.headers.get === 'function' && res.headers.get('content-type')) || '';
    return type.includes('application/json') ? res.json() : res.text();
  }
  return {
    request,
    get: (path, opts) => request('GET', path, opts),
    post: (path, body, opts) => request('POST', path, { ...(opts || {}), body: body === undefined ? {} : body }),
    put: (path, body, opts) => request('PUT', path, { ...(opts || {}), body: body === undefined ? {} : body }),
    del: (path, opts) => request('DELETE', path, opts),
    // a streamed answer: the response, to read with res.body.getReader()
    stream: (path, body, opts) => request('POST', path, { ...(opts || {}), body, raw: true }),
  };
}

export const api = createApi();
