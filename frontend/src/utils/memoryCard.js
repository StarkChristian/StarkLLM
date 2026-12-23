// The end-of-chat card of the memory (memory step 3): when it is asked for, and what the card offers. Pure helpers, so node
// can test them. The engine decides what is on the card (only pending suggestions, never with "Use memory" off, never
// twice for a chat); the app only asks at the right moment: when the user leaves a chat, or after a quiet pause.

export const QUIET_MS = 5 * 60 * 1000;      // a pause in a chat this long counts as "the chat is over for now"

/**
 * Watches which chat is open and how many messages it has. due(chatId) is called
 *  - once when the user leaves a chat (switches to another one, starts a new one, changes the workspace) and
 *  - once after QUIET_MS without a new message in the open chat.
 * A chat is asked for at most once per page load; the engine remembers the rest. Chats without any message are never asked.
 */
export function createCardTrigger({ due, quietMs = QUIET_MS, setTimer = setTimeout, clearTimer = clearTimeout }) {
  let current = null;       // { key, chatId, count }
  let timer = null;
  const asked = new Set();
  const ask = (c) => {
    if (!c || !c.chatId || !c.count || asked.has(c.key)) return;
    asked.add(c.key);
    due(c.chatId, c.workspaceId);
  };
  const stop = () => { if (timer !== null) { clearTimer(timer); timer = null; } };
  return {
    /** The open chat (null for none) and its message count; call on every change. */
    visit(workspaceId, chatId, count) {
      const key = chatId ? `${workspaceId}:${chatId}` : null;
      if (current && current.key !== key) { stop(); ask(current); }
      if (!key) { current = null; return; }
      const grew = !current || current.key !== key || current.count !== count;
      current = { key, workspaceId, chatId, count };
      if (grew) {
        stop();
        timer = setTimer(() => { timer = null; ask(current); }, quietMs);
      }
    },
    /** The window is closed or the user signs out: nothing is asked any more. */
    stop,
  };
}

/** What the card says first: how many things, and how many more wait in the panel. */
export function cardSummary(card) {
  const items = card && Array.isArray(card.items) ? card.items.filter((i) => i && typeof i.id === 'string' && typeof i.content === 'string') : [];
  const total = card && Number.isInteger(card.total) ? Math.max(card.total, items.length) : items.length;
  return { items, count: items.length, more: Math.max(0, total - items.length) };
}

/** The question a card item asks: 'keep' (nothing close) or 'replace' (a memory is close: Replace / Keep both / No). */
export function itemKind(item) {
  return item && item.similar && typeof item.similar.id === 'string' && item.similar.content ? 'replace' : 'keep';
}

/** The memories in the panel split by scope: this workspace and all workspaces ("global"). */
export function splitByScope(list) {
  const all = Array.isArray(list) ? list : [];
  return { workspace: all.filter((m) => m.scope !== 'global'), global: all.filter((m) => m.scope === 'global') };
}

export const MAX_GLOBAL = 8;

/** Whether one more memory may be moved to "all my workspaces". */
export function canMoveToGlobal(list) {
  return splitByScope(list).global.length < MAX_GLOBAL;
}

/** The memories that need the gentle "Still true?" question (the engine decides by age and use). */
export function stillTrueList(list) {
  return (Array.isArray(list) ? list : []).filter((m) => m && m.still_true === true && m.status !== 'earlier');
}
