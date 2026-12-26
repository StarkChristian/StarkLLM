// A temporary chat (backend services/temporary_chat.py): a chat that is kept only while it is open. It is in no list,
// search or memory, and closing it (another chat, "+", another workspace, closing the window) removes it for good.
// No imports: the tests run this file in Node.

const API = '/api/v1/chat';

// The open chat changed: the temporary chat to close now (its id), or null when it is still the open one.
export function toClose(temporaryId, activeChatId) {
  if (temporaryId == null) return null;
  return String(temporaryId) === String(activeChatId) ? null : temporaryId;
}

// Removes the temporary chat in the engine. keepalive: the window is closing, the request must outlive the page.
export async function closeTemporary({ fetch: fetchImpl, headers, chatId, keepalive = false }) {
  if (chatId == null) return false;
  try {
    const res = await fetchImpl(`${API}/temporary/${chatId}`, { method: 'DELETE', headers, keepalive });
    return Boolean(res && res.ok);
  } catch {
    return false; // the engine removes it at its next start
  }
}

// The switch on the start page. An empty chat is switched in place; without a chat (the start page of an empty
// workspace) turning it on makes a new temporary chat. Returns { ok, chatId, temporary, chat?, status? }.
export async function switchTemporary({ fetch: fetchImpl, headers, workspaceId, chatId, on }) {
  if (chatId != null) {
    const res = await fetchImpl(`${API}/session/${chatId}/temporary`, {
      method: 'PUT', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify({ temporary: Boolean(on) }),
    });
    if (!res.ok) return { ok: false, status: res.status, chatId, temporary: !on };
    return { ok: true, chatId, temporary: Boolean(on) };
  }
  if (!on) return { ok: true, chatId: null, temporary: false };
  const res = await fetchImpl(`${API}/temporary/${workspaceId}`, { method: 'POST', headers });
  if (!res.ok) return { ok: false, status: res.status, chatId: null, temporary: false };
  const chat = await res.json();
  return { ok: true, chatId: chat.id, chat, temporary: true };
}

// Whether the engine offers temporary chats (STARKLLM_TEMPORARY_CHAT=off turns them off).
export async function temporaryAvailable({ fetch: fetchImpl, headers }) {
  try {
    const res = await fetchImpl(`${API}/temporary`, { headers });
    return Boolean(res.ok && (await res.json()).enabled);
  } catch {
    return false;
  }
}
