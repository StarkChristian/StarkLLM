import { useEffect, useRef, useState, useCallback } from 'react';
import { createCardTrigger, cardSummary } from '../utils/memoryCard';

// The end-of-chat card (memory step 3): asks the engine for the suggestions of a chat when the user leaves it or has been
// quiet for a while, and keeps the answer until the user has dealt with it. Never a modal; never for a chat without messages.
export function useMemoryCard({ token, workspaceId, chatId, messageCount }) {
  const [card, setCard] = useState(null);       // { chatId, workspaceId, items, more }
  const authRef = useRef(token);
  authRef.current = token;
  const triggerRef = useRef(null);
  if (!triggerRef.current) {
    triggerRef.current = createCardTrigger({
      due: async (cid, wid) => {
        try {
          const res = await fetch(`/api/v1/chat/memory/${wid}/card/${cid}`, { method: 'POST', headers: { Authorization: `Bearer ${authRef.current}` } });
          if (!res.ok) return;
          const s = cardSummary(await res.json());
          if (s.count > 0) setCard({ chatId: cid, workspaceId: wid, items: s.items, more: s.more });
        } catch { /* the card is a nicety: no card, no message */ }
      },
    });
  }
  useEffect(() => {
    if (token) triggerRef.current.visit(workspaceId, chatId || null, messageCount || 0);
  }, [token, workspaceId, chatId, messageCount]);
  useEffect(() => () => triggerRef.current.stop(), []);
  const close = useCallback(() => setCard(null), []);
  const drop = useCallback((id) => setCard((c) => {
    if (!c) return c;
    const items = c.items.filter((i) => i.id !== id);
    return items.length ? { ...c, items } : null;
  }), []);
  return { card, close, drop };
}
