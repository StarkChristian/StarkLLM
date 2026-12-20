// The trash (backend: services/trash.py). A list or a preview only says what is to go: moveToTrash(item). The one
// component Trash (components/Trash.jsx, mounted once in App) does it, offers "Undo" and tells everybody who shows
// that item (onTrashChanged). item: { kind: 'chat' | 'document', id, name, workspaceId }.
import { useEffect, useRef } from 'react';

const ASK = 'starkllm-trash';
const CHANGED = 'starkllm-trash-changed';

const send = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

export const moveToTrash = (item) => send(ASK, { action: 'move', item });
/** asks first, with the name, then deletes without the trash */
export const deleteForGood = (item) => send(ASK, { action: 'forever', item });
export const openTrash = () => send(ASK, { action: 'open' });
/** change: { ...item, gone: true } or { ...item, gone: false } (it is back) */
export const trashChanged = (change) => send(CHANGED, change);

function useWindowEvent(name, fn) {
  const latest = useRef(fn);
  latest.current = fn;
  useEffect(() => {
    const on = (e) => latest.current(e.detail);
    window.addEventListener(name, on);
    return () => window.removeEventListener(name, on);
  }, [name]);
}
export const useTrashRequests = (fn) => useWindowEvent(ASK, fn);
export const useTrashChanged = (fn) => useWindowEvent(CHANGED, fn);

/** where an item is deleted (forever: without the trash) */
export function deleteUrl(item, forever = false) {
  const url = item.kind === 'chat' ? `/api/v1/chat/session/${item.id}` : `/api/v1/documents/${item.workspaceId}/documents/${item.id}`;
  return forever ? `${url}?forever=true` : url;
}

/** the names in a question about several items: the first ones, and how many more there are */
export function namesShown(items, most = 5) {
  return { names: items.slice(0, most).map((i) => i.name), more: Math.max(0, items.length - most) };
}
