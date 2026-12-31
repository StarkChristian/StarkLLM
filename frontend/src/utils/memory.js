// Long-term memory in the app (2.8): pure helpers, so node can test them without a build tool. The texts are chosen
// in the components (t() needs the build), these helpers only decide which one.

/** The memories an answer used, from the X-Memory-Sources header (URL-encoded JSON). Never throws. */
export function parseMemoryHeader(value) {
  if (!value) return [];
  try {
    return memorySources(JSON.parse(decodeURIComponent(value)), true);
  } catch {
    return [];
  }
}

/** The memories of a saved answer (sources.memory) or of the header, cleaned: [{ id, text, pinned }]; the earlier
 * chats it quoted as { kind: 'chat', id, chatId, title, date, text }; and, only in a live answer (the header), the
 * one-time offer to look into earlier chats as { kind: 'recall_offer', id }. */
export function memorySources(list, live = false) {
  if (!Array.isArray(list)) return [];
  const out = [];
  for (const m of list) {
    if (!m || typeof m.id !== 'string') continue;
    if (m.kind === 'chat') {
      if (Number.isInteger(m.chat_id) && m.chat_id > 0) {
        out.push({ kind: 'chat', id: m.id, chatId: m.chat_id, title: String(m.title || ''), date: String(m.date || ''), text: String(m.text || '') });
      }
    } else if (m.kind === 'recall_offer') {
      if (live) out.push({ kind: 'recall_offer', id: m.id });
    } else if (!m.kind && typeof m.text === 'string' && m.text.trim()) {
      out.push({ id: m.id, text: m.text, pinned: Boolean(m.pinned) });
    }
  }
  return out;
}

/** The sources of an answer split for the chips: { memories, chats, offer }. */
export function splitMemorySources(list) {
  const all = Array.isArray(list) ? list : [];
  return {
    memories: all.filter((m) => m && !m.kind),
    chats: all.filter((m) => m && m.kind === 'chat'),
    offer: all.some((m) => m && m.kind === 'recall_offer'),
  };
}

/** The memory switches of a workspace from the engine, with the defaults for anything missing: memory on, the look into
 * earlier chats off. */
export function memorySwitches(data) {
  const d = data && typeof data === 'object' ? data : {};
  return {
    memory: typeof d.memory === 'boolean' ? d.memory : false,  // off unless the user turned it on (owner's decision)
    recall: typeof d.recall === 'boolean' ? d.recall : false,
    indexed: Number.isInteger(d.indexed) && d.indexed > 0 ? d.indexed : 0,
  };
}

/** What "Remember this" says and does about the workspace's memory switch (docs/design/proactive.md 5.1): off says the
 * fact is kept but used by no answer, and offers to turn memory on; turnOnFirst when the user ticked that offer. Only a
 * switch the engine reported counts: when it could not be read, the dialog says nothing about it. */
export function rememberPlan(data, turnOn = false) {
  const off = !!data && typeof data === 'object' && data.memory === false;
  return { off, turnOnFirst: off && !!turnOn };
}

/** Which provenance line an entry gets. kind: typed | userMessage | answer | chat | deletedChat | accepted |
 * acceptedFrom | suggested | suggestedFrom | legacy. chat: the chat title when the line names it. */
export function provenance(entry) {
  const e = entry || {};
  const chat = e.chat_id && e.chat_exists !== false && e.chat_title ? e.chat_title : null;
  const deleted = Boolean(e.chat_id) && e.chat_exists === false;
  if (e.status === 'suggested') return { kind: chat ? 'suggestedFrom' : 'suggested', chat };
  if (e.origin === 'legacy') return { kind: 'legacy', chat: null };
  if (e.origin === 'suggestion') return { kind: chat ? 'acceptedFrom' : 'accepted', chat };
  if (!e.chat_id) return { kind: 'typed', chat: null };
  if (deleted) return { kind: 'deletedChat', chat: null };
  if (e.from_role === 'user') return { kind: 'userMessage', chat };
  if (e.from_role === 'assistant') return { kind: 'answer', chat };
  return { kind: 'chat', chat };
}

/** The code of a refused memory (422 from the engine): "addresses_ai", "too_long", "empty", "secret", or null. */
export function rejectionCode(body) {
  const d = body && body.detail;
  return d && typeof d === 'object' && typeof d.code === 'string' ? d.code : null;
}

/**
 * Sends a memory text to the engine (add, change, accept). A text that looks like a password, PIN, code, card number
 * or IBAN comes back with the code "secret" and is not saved: then ask() is awaited, and only after a yes the same
 * request goes out once more with confirm_secret. Returns { saved } when it is saved, { cancelled: true } when the
 * user said no, { code } when the engine refused it for another reason (code is null for any other failure, with
 * the HTTP status). Never asks twice and never sends confirm_secret before a yes.
 */
export async function sendMemoryText(doFetch, url, { method = 'POST', headers } = {}, body, ask) {
  const once = async (extra) => {
    const sent = body || extra ? JSON.stringify({ ...(body || {}), ...(extra || {}) }) : undefined;
    const res = await doFetch(url, { method, headers, body: sent });
    if (res.ok) return { saved: await res.json() };
    let data = null;
    try { data = await res.json(); } catch { /* no body */ }
    return { code: rejectionCode(data), status: res.status };
  };
  const first = await once(null);
  if (first.saved || first.code !== 'secret') return first;
  if (!ask || (await ask()) !== true) return { cancelled: true };
  return once({ confirm_secret: true });
}

/** The text "Remember this" offers for a message: without the tool-call blocks, trimmed to the memory limit. */
/**
 * Deleting a memory waits a few seconds, so "Undo" can bring it back with everything it had (where it came from,
 * pinned). schedule(id) starts the wait, undo(id) cancels it (true when it was still waiting), flush() deletes
 * everything still waiting at once (the dialog closes). commit(id) is the real delete.
 */
export function createPendingDeletes({ commit, delayMs = 8000, setTimer = setTimeout, clearTimer = clearTimeout }) {
  const waiting = new Map();
  return {
    schedule(id, onDone) {
      if (waiting.has(id)) return;
      waiting.set(id, setTimer(() => {
        waiting.delete(id);
        commit(id);
        if (onDone) onDone(id);
      }, delayMs));
    },
    undo(id) {
      if (!waiting.has(id)) return false;
      clearTimer(waiting.get(id));
      waiting.delete(id);
      return true;
    },
    flush() {
      for (const [id, timer] of waiting) {
        clearTimer(timer);
        commit(id);
      }
      waiting.clear();
    },
    has: (id) => waiting.has(id),
  };
}

export const MEMORY_MAX_CHARS = 1000;
export function rememberText(content) {
  const text = String(content || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/<\/?tool_call>/g, ' ')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
  return text.length > MEMORY_MAX_CHARS ? text.slice(0, MEMORY_MAX_CHARS).trimEnd() : text;
}

/** Pinned first, then the newest first (the order the engine sends; kept when the list changes in the app). */
export function sortMemories(list) {
  return [...(list || [])].sort((a, b) => (Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)))
    || String(b.created_at || '').localeCompare(String(a.created_at || '')));
}

/** Pinned memories and the others, each newest first: { pinned, other }. */
export function groupMemories(list) {
  const sorted = sortMemories(list);
  return { pinned: sorted.filter((m) => m.pinned), other: sorted.filter((m) => !m.pinned) };
}

/** How often answers used a memory: { used, count, last }. Entries of older versions have no fields: not used yet. */
export function usage(entry) {
  const count = Number(entry && entry.used_count) || 0;
  const last = entry && entry.last_used ? entry.last_used : null;
  return { used: count > 0 && Boolean(last), count, last };
}

/** The short reason an entry is in the list, from its provenance: { kind, chat } with kind typed | userMessage | answer |
 * chat | deletedChat | accepted | acceptedFrom | legacy (a suggestion not yet accepted is not in the list of memories). */
export function whyHere(entry) {
  const { kind, chat } = provenance(entry);
  return { kind, chat };
}

/** The chat a memory can link to (it still exists), or null. */
export function sourceChatId(entry) {
  return entry && entry.chat_id && entry.chat_exists !== false ? entry.chat_id : null;
}
