// The unsent text and image of a chat (utils/drafts.js).
import { useCallback, useLayoutEffect, useRef, useSyncExternalStore } from 'react';
import { draftKey, drafts } from '../utils/drafts';

// For the message box. The setters belong to the chat they were made for: a dictation that ends after the user went to
// another chat is written into the chat it was spoken in.
export function useDraft(workspaceId, chatId) {
  const key = draftKey(workspaceId, chatId);
  const { text, image } = useSyncExternalStore(drafts.subscribe, () => drafts.get(key));
  const setText = useCallback((next) => drafts.setText(key, next), [key]);
  const typeText = useCallback((next) => drafts.typeText(key, next), [key]);
  const textNow = useCallback(() => drafts.get(key).text, [key]); // also what was typed since the page was drawn
  const setImage = useCallback((next) => drafts.setImage(key, next), [key]);
  return { text, setText, typeText, textNow, image, setImage };
}

// For the app, whatever page is open: a new chat that gets its number keeps what is typed, and nothing is left for
// whoever signs in next.
export function useDraftKeeper({ token, username, workspaceId, chatId }) {
  const before = useRef({ username, workspaceId, chatId });
  useLayoutEffect(() => {
    const b = before.current;
    before.current = { username, workspaceId, chatId };
    if (!token || (b.username && b.username !== username)) drafts.clear();
    else if (b.workspaceId === workspaceId && b.chatId == null && chatId != null) drafts.move(draftKey(workspaceId, null), draftKey(workspaceId, chatId));
  }, [token, username, workspaceId, chatId]);
}
