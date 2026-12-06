// Where the user is: the open workspace and chat. A new language reloads the page (i18n, setLanguage); the app then
// opened the first workspace instead of the open one (MSI, 2.7.1-t1). Kept only for this window, until it is closed.
// No imports: the tests run this file in Node.
const KEY = 'starkllm_place';

export function savePlace(place, storage = globalThis.sessionStorage) {
  try {
    if (place) storage.setItem(KEY, JSON.stringify(place));
    else storage.removeItem(KEY);
  } catch { /* private window */ }
}

export function lastPlace(storage = globalThis.sessionStorage) {
  try { return JSON.parse(storage.getItem(KEY) || 'null') || {}; } catch { return {}; }
}

// The workspace to open from a fresh list: the open one, else the one open before the reload, else the first.
export function workspaceToOpen(list, open, place) {
  const find = (id) => list.find((w) => id != null && w.id === id);
  return (open && find(open.id)) || find(place && place.workspaceId) || list[0] || null;
}

// The chat to open in it: the one open before the reload, else the first of the list.
export function chatToOpen(chats, workspaceId, place) {
  if (place && place.workspaceId === workspaceId && chats.some((c) => c.id === place.chatId)) return place.chatId;
  return chats.length ? chats[0].id : null;
}
